"""Inspección independiente de bloques de muestras ya validadas con zlib.

Solo cuenta símbolos y referencias. La integridad y los bytes se contrastan
por separado con los lectores externos.
"""

from collections import Counter
from streams import codes, ORDER, FIXED, LENGTH, LBITS, DIST, DBITS


def lookup(lengths):
    # Expandir los prefijos de la muestra en orden de transmisión.
    width = max(lengths)
    limit = 1 << width
    table = [None] * limit
    for symbol, word in codes(lengths).items():
        count = len(word)
        for key in range(int(word[::-1], 2), limit, 1 << count):
            table[key] = (symbol, count)
    return table


LIT = lookup(FIXED)
DISTS = lookup([5] * 32)


class Reader:
    def __init__(self, data):
        self.data = data + b'\0\0\0'
        self.pos = 0

    def peek(self):
        i = self.pos >> 3
        a = self.data
        return (a[i] | a[i + 1] << 8 | a[i + 2] << 16) >> (self.pos & 7)

    def read(self, width):
        n = self.peek() & ((1 << width) - 1)
        self.pos += width
        return n

    def sym(self, table):
        code, n = table[self.peek() & (len(table) - 1)]
        self.pos += n
        return code

    def trees(self):
        nlit = 257 + self.read(5)
        ndist = 1 + self.read(5)
        naux = 4 + self.read(4)
        lengths = [0] * 19
        for i in ORDER[:naux]:
            lengths[i] = self.read(3)
        aux = lookup(lengths)
        lengths = []
        while len(lengths) < nlit + ndist:
            symbol = self.sym(aux)
            if symbol < 16:
                lengths.append(symbol)
            elif symbol == 16:
                lengths.extend([lengths[-1]] * (3 + self.read(2)))
            elif symbol == 17:
                lengths.extend([0] * (3 + self.read(3)))
            else:
                lengths.extend([0] * (11 + self.read(7)))
        assert len(lengths) == nlit + ndist
        return lookup(lengths[:nlit]), lookup(lengths[nlit:])


def inspect(data, fmt=0, own=False, fixed_285=None, singletons=None):
    """fmt = 0 raw, 1 zlib o 2 gzip. Retorna el detalle de cada bloque."""
    reader = Reader(data)
    blocks = []
    while True:
        if fmt == 1:
            if own:
                assert data[:2] == b'\x78\x01'
            reader.pos += 16
        elif fmt == 2:
            at = reader.pos // 8
            if own:
                assert data[at:at+10] == bytes.fromhex('1f8b08000000000000ff')
            flags = data[at + 3]
            reader.pos += 80
            if flags & 4:
                extra = reader.read(16)
                reader.pos += extra * 8
            for flag in (8, 16):
                if flags & flag:
                    while reader.read(8):
                        pass
            if flags & 2:
                reader.pos += 16
        last = False
        while not last:
            start = reader.pos
            last = reader.read(1)
            kind = reader.read(2)
            assert kind in (0, 1, 2)
            made, pairs, far = 0, 0, 0
            if kind == 0:
                pad = reader.read(-reader.pos % 8)
                if own:
                    assert not pad
                made = reader.read(16)
                assert made + reader.read(16) == 65535
                reader.pos += 8 * made
            else:
                lit, dist = (LIT, DISTS) if kind == 1 else reader.trees()
                while True:
                    symbol = reader.sym(lit)
                    if singletons is not None and kind == 2 and len(lit) == 2 and lit[1] is None:
                        singletons.add(reader.pos)
                    if fixed_285 is not None and kind == 1 and symbol == 285:
                        fixed_285.add(reader.pos)
                    if symbol < 256:
                        made += 1
                    elif symbol == 256:
                        break
                    else:
                        i = symbol - 257
                        length = LENGTH[i] + reader.read(LBITS[i])
                        j = reader.sym(dist)
                        if singletons is not None and kind == 2 and len(dist) == 2 and dist[1] is None:
                            singletons.add(reader.pos)
                        distance = DIST[j] + reader.read(DBITS[j])
                        if own and length == 258:
                            assert symbol == 285
                        far = max(far, distance)
                        pairs += 1
                        made += length
            if last:
                pad = reader.read(-reader.pos % 8)
                if own:
                    assert not pad
            if own:
                assert kind in (0, 1) and (made <= 32768 if last else made == 32768)
                if kind == 1:
                    assert reader.pos - start < 3 + (-(start + 3)) % 8 + 32 + 8 * made
            assert reader.pos <= 8 * len(data)
            blocks.append((kind, made, pairs, far))
        reader.pos += (0, 32, 64)[fmt]
        if fmt != 2 or reader.pos >= 8 * len(data):
            break
    assert reader.pos == 8 * len(data)
    return blocks


def summary(blocks):
    types = Counter(b[0] for b in blocks)
    return dict(types=[types[i] for i in range(3)], bytes=sum(b[1] for b in blocks),
                pairs=sum(b[2] for b in blocks), max_distance=max(b[3] for b in blocks))
