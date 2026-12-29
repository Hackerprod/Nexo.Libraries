"""Construcción de vectores RFC 1951 independiente del código Nexo."""

import struct

LENGTH = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43,
          51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258)
LBITS = (0,) * 8 + (1,) * 4 + (2,) * 4 + (3,) * 4 + (4,) * 4 + (5,) * 4 + (0,)
DIST = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257,
        385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577)
DBITS = (0, 0) + tuple(i for i in range(14) for _ in (0, 1))
ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)
FIXED = [8] * 144 + [9] * 112 + [7] * 24 + [8] * 8


def codes(lengths):
    """Asignar las palabras en orden de la longitud y del símbolo."""
    value, depth = 0, 0
    result = {}
    for width, symbol in sorted((w, i) for i, w in enumerate(lengths) if w):
        value <<= width - depth
        assert value < 1 << width
        result[symbol] = format(value, f'0{width}b')
        value += 1
        depth = width
    return result


class Bits:
    def __init__(self):
        self.data = bytearray()
        self.off = 0
        self.lit = codes(FIXED)
        self.dist = codes([5] * 32)

    def field(self, n, width):
        assert 0 <= n < 1 << width
        for b in range(width):
            if self.off == 0:
                self.data.append(0)
            self.data[-1] |= ((n >> b) & 1) << self.off
            self.off = (self.off + 1) % 8
        return self

    def code(self, word):
        for b in word:
            self.field(int(b), 1)
        return self

    def fixed(self, last=1):
        self.lit = codes(FIXED)
        self.dist = codes([5] * 32)
        return self.field(last + 2, 3)

    def stored(self, data, last=1):
        self.field(last, 3)
        self.off = 0
        self.data += struct.pack('<HH', len(data), 65535 - len(data)) + data
        return self

    def header(self, nl, nd, aux, size=19, last=1):
        self.field(last + 4, 3).field(nl - 257, 5).field(nd - 1, 5).field(size - 4, 4)
        for i in ORDER[:size]:
            self.field(aux[i], 3)
        return self

    def dynamic(self, lengths, distances, records=None, aux=None, size=19,
                last=1, invalid=False):
        if aux is None:
            aux = [4] * 13 + [5] * 6
        self.header(len(lengths), len(distances), aux, size, last)
        table = codes(aux)
        for value in records if records is not None else lengths + distances:
            if isinstance(value, tuple):
                symbol, count = value
                self.code(table[symbol])
                self.field(count - (11 if symbol == 18 else 3), {16: 2, 17: 3, 18: 7}[symbol])
            else:
                self.code(table[value])
        if not invalid:
            self.lit, self.dist = codes(lengths), codes(distances)
        return self

    def symbol(self, symbol):
        return self.code(self.lit[symbol])

    def match(self, length, distance, alternative=False):
        i = 27 if length == 258 and alternative else max(i for i, n in enumerate(LENGTH) if n <= length)
        j = max(j for j, n in enumerate(DIST) if n <= distance)
        self.symbol(i + 257).field(length - LENGTH[i], LBITS[i])
        return self.code(self.dist[j]).field(distance - DIST[j], DBITS[j])

    def finish(self):
        return bytes(self.symbol(256).data)


def sample(n):
    return bytes((31 * i) % 256 for i in range(n))


def distance(n, alternative=False):
    history = sample(n)
    flow = Bits().stored(history, 0).fixed().match(258, n, alternative).finish()
    return flow, history + bytes(history[i % n] for i in range(258))


def unit(count=1, literal=True, empty=False, last=1):
    lengths = [0] * 257
    lengths[65], lengths[256] = int(literal), 1
    distances = [int(not empty)] + [0] * (count - 1)
    bits = Bits().dynamic(lengths, distances, aux=[1, 1] + [0] * 17, size=18, last=last)
    if literal:
        bits.symbol(65)
    return bits


def raw_valid():
    yield 'vacío', b'\x03\x00', b''
    yield 'relleno', b'\x03\xfc', b''
    yield 'fijo', bytes.fromhex('730400'), b'A'
    yield 'directo', bytes.fromhex('010100feff41'), b'A'
    yield 'directo-vacío', bytes.fromhex('010000ffff'), b''
    yield 'solapamiento-alternativo', *distance(1, True)
    for n in (1, 2, 3, 31, 256, 257, 16385, 32767, 32768):
        yield f'distancia-{n}', *distance(n)
    for count in (1, 30, 31, 32):
        yield f'hdist-{count}', unit(count).finish(), b'A'
    yield 'sin-distancias', unit(empty=True).finish(), b'A'
    yield 'fin-único', unit(literal=False, empty=True).finish(), b''
    yield 'rama-distancia-unitaria', bytes.fromhex('0dc081000000008020b6fca53e0b'), b'AAAA'
    yield 'cruce', bytes.fromhex('0583250100000080feefed380c'), b'\xfd'
    # 3 + 3 + 10 + 11 + 138 + 91 = 256, luego fin y distancia nula.
    runs = [(17, 3), (16, 3), (17, 10), (18, 11), (18, 138), (18, 91), 1, 0]
    yield 'repeticiones', Bits().dynamic([0] * 256 + [1], [0], runs).finish(), b''
    bits = unit(last=0).symbol(256).fixed(0).symbol(256).stored(b'', 0)
    bits.fixed(0).symbol(66).symbol(256).stored(b'CD', 0).fixed().match(4, 4)
    yield 'mixto', bits.finish(), b'ABCDABCD'
    bits = Bits().fixed()
    for i in (0, 143, 144, 255):
        bits.symbol(i)
    yield 'extremos', bits.finish(), bytes([0, 143, 144, 255])
    lengths = [0] * 258
    lengths[1:14] = range(2, 15)
    lengths[65] = lengths[256] = 15
    lengths[257] = 1
    dist = list(range(1, 15)) + [15, 15]
    history = sample(256)
    bits = Bits().stored(history, 0).dynamic(lengths, dist).symbol(65).match(3, 129)
    yield 'quince-bits', bits.finish(), history + b'A' + history[128:131]
    history = bytearray(sample(32768))
    bits = Bits().stored(history, 0).fixed()
    for k in range(60):
        i, j = (k // 2) % 29, k // 2
        length = LENGTH[i] + (2 ** LBITS[i] - 1) * (k % 2)
        d = DIST[j] + (2 ** DBITS[j] - 1) * (k % 2)
        bits.match(length, d, i == 27 and length == 258)
        for _ in range(length):
            history.append(history[-d])
    yield 'bases-y-extras', bits.finish(), bytes(history)
    yield 'len-máximo', bytes(Bits().stored(sample(65535)).data), sample(65535)
    bits = Bits().fixed().symbol(65)
    for _ in range(256):
        bits.match(258, 1)
    yield 'largo', bits.finish(), b'A' * 66049
    yield 'muchos-vacíos', b'\0\0\0\xff\xff' * 65535 + b'\x03\x00', b''


def raw_invalid():
    for name, text, kind in (
        ('tipo', '07', 'ReservedBlock'), ('complemento', '010100ffff41', 'StoredLength'),
        ('incompleto', '03', 'Truncated'), ('sin-historial', '030200', 'InvalidDistance'),
        ('literal-286', '1b0300', 'InvalidCode'), ('literal-287', '1b0700', 'InvalidCode'),
        ('literal-286-con-historial', '731c0300', 'InvalidCode'),
        ('literal-287-con-historial', '731c0700', 'InvalidCode'),
        ('distancia-30', '73043e00', 'InvalidCode'), ('distancia-31', '73047e00', 'InvalidCode'),
        ('desborde-repetición', '0581250100000080feefed380c', 'InvalidRepeat'),
        ('hlit', 'f5000000', 'InvalidTree'), ('aux-vacío', '05000000', 'InvalidTree')
    ):
        yield name, bytes.fromhex(text), kind
    single = unit(literal=False, empty=True).finish()
    assert len(single) == 42 and single[-1] == 0
    yield 'distancia-ausente', bytes.fromhex('0dc081000000008020b6fca53e0f'), 'InvalidCode'
    yield 'rama-ausente', single[:-1] + b'\x02', 'InvalidCode'
    for name, widths in (('aux-incompleto', [1]), ('aux-sobresuscrito', [1, 1, 1])):
        aux = widths + [0] * (19 - len(widths))
        yield name, bytes(Bits().header(257, 1, aux).data), 'InvalidTree'
    for name, lengths, dist, kind in (
        ('sin-fin', [1, 1] + [0] * 255, [0], 'MissingEndCode'),
        ('vacío', [0] * 257, [0], 'MissingEndCode'),
        ('lit-sobresuscrito', [1, 1] + [0] * 254 + [1], [1], 'InvalidTree'),
        ('lit-incompleto', [2] + [0] * 255 + [2], [1], 'InvalidTree'),
        ('dist-sobresuscrito', [0] * 256 + [1], [1, 1, 1], 'InvalidTree'),
        ('dist-incompleto', [0] * 256 + [1], [2], 'InvalidTree')
    ):
        yield name, bytes(Bits().dynamic(lengths, dist, invalid=True).data), kind
    for name, records in (
        ('repetición-inicial', [(16, 3)]),
        ('exceso-17', [(18, 138), (18, 118), (17, 3)]),
        ('exceso-18', [(18, 138), (18, 121)])
    ):
        flow = Bits().dynamic([0] * 257, [0], records, invalid=True)
        yield name, bytes(flow.data), 'InvalidRepeat'
    for dist, kind in (([0], 'InvalidDistance'), ([1], 'InvalidCode')):
        flow = Bits().dynamic([0] * 256 + [1, 1], dist).symbol(257).field(1, 1)
        yield 'pareja-' + kind, bytes(flow.data), kind
    for code in (30, 31):
        dist = [0] * (code + 1)
        dist[code] = 1
        flow = Bits().dynamic([0] * 256 + [1, 1], dist).symbol(257).field(0, 1)
        yield f'reservado-{code}', bytes(flow.data), 'InvalidCode'
