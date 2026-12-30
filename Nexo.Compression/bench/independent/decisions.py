"""Reconstruir los bits decisivos sin usar el lector ni el analizador del paquete."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import zlib

LIMIT = 65536


def fingerprint(data):
    return [len(data), hashlib.sha256(data).hexdigest()]


def tree(widths):
    """Código canónico en el orden en que se transmiten los bits del símbolo."""
    pairs = {}
    value = previous = 0
    for width, token in sorted((n, i) for i, n in enumerate(widths) if n):
        assert previous <= width <= 15
        value <<= width - previous
        assert value < 1 << width
        pairs[width, value] = token
        value += 1
        previous = width
    assert len(pairs) <= 1 or value == 1 << previous
    return pairs


FIXED = (tree([8]*144 + [9]*112 + [7]*24 + [8]*8), tree([5]*32))


class Read:
    def __init__(self, data):
        self.raw = data
        self.pos = 0
        self.issue = None
        self.member = 0
        self.block = -1

    def get(self, n):
        assert 0 <= n <= 16 and self.pos+n <= len(self.raw)*8
        start, offset = divmod(self.pos, 8)
        self.pos += n
        return (int.from_bytes(self.raw[start:start+3], 'little') >> offset) & ((1 << n)-1)

    def keep(self, reason, **details):
        if not self.issue:
            self.issue = dict(cause=reason, cursor=self.pos, member=self.member,
                              block=self.block, **details)

    def decode(self, book):
        key = 0
        for width in range(1, 16):
            key = 2*key + self.get(1)
            if (width, key) in book:
                return book[width, key]
            if width == key == len(book) == 1:
                self.keep('singleton', valid=book[1, 0])
                return book[1, 0]
        raise AssertionError(('Código ausente', self.pos))

    def dynamic(self):
        nl, nd, nc = self.get(5)+257, self.get(5)+1, self.get(4)+4
        assert nl <= 286 and nd <= 32
        lengths = [0] * 19
        order = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]
        for i in order[:nc]:
            lengths[i] = self.get(3)
        meta = tree(lengths)
        out = []
        while len(out) < nl+nd:
            code = self.decode(meta)
            if code < 16:
                out.append(code)
            else:
                repeat = {16: (2, 3), 17: (3, 3), 18: (7, 11)}[code]
                out.extend([out[-1] if code == 16 else 0] * (repeat[1]+self.get(repeat[0])))
        assert len(out) == nl + nd and out[256]
        return tree(out[:nl]), tree(out[nl:])

    def inflate(self):
        memory = bytearray()
        last = False
        while not last:
            last, self.block = self.get(1), self.get(2)
            if self.block == 0:
                self.get((-self.pos) % 8)
                n = self.get(16)
                assert n + self.get(16) == 65535
                begin = self.pos // 8
                assert begin + n <= len(self.raw) and len(memory) + n <= LIMIT
                memory += self.raw[begin:begin+n]
                self.pos += 8*n
                continue
            assert self.block in (1, 2)
            lit, dist = FIXED if self.block == 1 else self.dynamic()
            while True:
                value = self.decode(lit)
                if value == 256:
                    break
                if value < 256:
                    memory.append(value)
                    assert len(memory) <= LIMIT
                    continue
                if value > 285:
                    assert self.block == 1 and value in (286, 287)
                    self.keep('reserved', symbol=value, begin=self.pos-8)
                if value >= 285:
                    length = 258
                elif value <= 264:
                    length = value-254
                else:
                    exponent, rest = divmod(value - 265, 4)
                    width = exponent+1
                    length = 3 + ((4+rest) << width) + self.get(width)
                distance_start = self.pos
                number = self.decode(dist)
                assert number < 30
                if number < 4:
                    distance = number+1
                else:
                    width = number//2-1
                    distance = 1 + ((2+number%2) << width) + self.get(width)
                if distance > len(memory):
                    self.keep('distance', history=len(memory), distance=distance,
                              length=length, begin=distance_start)
                assert len(memory)+length <= LIMIT
                # Para contrastar la respuesta externa se simula el historial nulo.
                # El lector de Nexo debe rechazar antes de hacer esta copia.
                for _ in range(length):
                    memory.append(0 if distance > len(memory) else memory[-distance])
        self.get((-self.pos) % 8)
        return bytes(memory)

    def header(self, op):
        if op == 3:
            value = self.get(8)*256 + self.get(8)
            assert value % 31 == 0 and value & 0x0f00 == 0x0800 and not value & 32
        elif op == 5:
            self.member += 1
            first = self.pos//8
            assert self.get(16) == 0x8b1f and self.get(8) == 8
            flags = self.get(8)
            if flags & 224:
                self.keep('flags', bits=flags & 224)
            self.pos += 48
            if flags & 4:
                n = self.get(16)
                self.pos += n*8
            for bit in (8, 16):
                if flags & bit:
                    while self.get(8):
                        pass
            if flags & 2:
                crc = zlib.crc32(self.raw[first:self.pos//8]) & 65535
                stored = self.get(16)
                if crc != stored:
                    self.keep('header_crc', actual=stored, expected=crc)
        else:
            assert op == 1

    def examine(self, op):
        pieces = bytearray()
        while self.pos < 8*len(self.raw):
            assert not self.pos or op == 5
            self.header(op)
            piece = self.inflate()
            if op != 1:
                n = 4 if op == 3 else 8
                start = self.pos//8
                expected = (zlib.adler32(piece).to_bytes(4, 'big') if op == 3 else
                            zlib.crc32(piece).to_bytes(4, 'little') + len(piece).to_bytes(4, 'little'))
                assert self.raw[start:start+n] == expected
                self.pos += n*8
            pieces.extend(piece)
            assert len(pieces) <= LIMIT
        assert self.pos == 8*len(self.raw) and self.issue
        return self.issue, pieces


def certify(path):
    checks = []
    for raw in gzip.decompress(Path(path).read_bytes()).splitlines():
        batch = json.loads(raw)
        for record in batch.get('divergences', []):
            data = bytes.fromhex(record['source'])
            head, kind, at, bit, member, identifier = record['status'].split()
            assert head == 'err' and int(identifier) == 0 and 0 < len(data) <= LIMIT
            assert record['used'] == len(data)
            proof, actual = Read(data).examine(record['op'])
            assert proof['cursor'] == 8*int(at) + int(bit) and proof['member'] == int(member)
            assert fingerprint(actual) == record['output']
            cause = proof['cause']
            assert (batch['engine'], kind) == {
                'distance': ('oracle-rs', 'Kind.InvalidDistance'),
                'reserved': ('libdeflate', 'Kind.InvalidCode'),
                'singleton': ('libdeflate', 'Kind.InvalidCode'),
                'flags': ('oracle', 'Kind.InvalidHeader'),
                'header_crc': ('libdeflate', 'Kind.HeaderCrc'),
            }[cause]
            checks.append(dict(proof, format=record['op']//2, status=record['status'],
                               oracle=batch['engine'], source=fingerprint(data), output=fingerprint(actual)))
    distinct = {(x['format'], x['source'][1], x['oracle']) for x in checks}
    assert len(distinct) == len(checks)
    return dict(cases=checks, counts=dict(Counter(x['cause'] for x in checks)))


if __name__ == '__main__':
    import sys
    if not __debug__:
        raise SystemExit('Faltan aserciones')
    for path in sys.argv[1:]:
        print(Path(path).name, certify(path)['counts'])
