"""Prueba de ayudantes en una copia aislada. Ningún auxiliar se expone al consumidor."""

from fractions import Fraction
from hashlib import sha256
from itertools import chain, product
import json
import math
from pathlib import Path
import random
import shutil
import struct
import subprocess

from cases import geometry, filters, colors, serialize, ANGLES, EXTRA, Q, M, Case, pattern
import oracle

ROOT = Path(__file__).resolve().parent
PRODUCT = ROOT.parents[1]


def pair_vectors():
    g = random.Random(20732)
    for q in [2, 10, 2**16, 2**20, 2**23, 2**24, Q-1, Q, 2*Q-1, 2*Q]:
        for _ in range(1000):
            x, y = g.randrange(q+1), g.randrange(q+1)
            values = bytes(g.randrange(256) for _ in range(8))
            yield q*q, [a*b for b in [y, q-y] for a in [x, q-x]], values
    limit = M//130050
    for den in (1, 2, 3, 10, 16, limit-1, limit, limit+1, 2**62-1, 2**62):
        for w in [0, 1, den//2-1, den//2, den//2+1, den-1, den]:
            w = min(den, max(0, w))
            for a, b in product((0, 1, 127, 128, 254, 255), repeat=2):
                for samples in [bytes([a, 255, b, 255]), bytes([255, a, 1, b])]:
                    yield den, [w, den-w, 0, 0], samples+bytes(4)
        yield den, [den-1, 1, 0, 0], bytes([255])*8


def pairs(path):
    def rounded(v):
        low = math.floor(v)
        return low + int(v-low >= Fraction(1, 2))
    payload = bytearray()
    expected = bytearray()
    for d, weights, samples in pair_vectors():
        assert sum(weights) == d
        payload.extend(struct.pack('<5q8s', d, *weights, samples))
        t = sum(w*a for w, a in zip(weights, samples[1::2], strict=True))
        num = sum(w*a*v for w, a, v in zip(weights, samples[1::2], samples[::2], strict=True))
        a = rounded(Fraction(t, d))
        expected.extend([rounded(Fraction(num, t)) if a else 0, a])
    assert sha256(expected[:20000]).hexdigest() == 'cefe36434905870468489b2e70958ad249f077e30233c384f5fb9410bf36085f'
    (path/'pairs.bin').write_bytes(payload)
    return bytes(expected)


def maps(path):
    d = bytearray()
    matrices = []
    counts = [0]*4
    def add(tag, *args):
        counts[tag] += 1
        for v in (tag, *args):
            d.extend(struct.pack('<d' if isinstance(v, float) else '<q', v))
    for a in ANGLES+EXTRA:
        c, s = oracle.matrix(a)
        matrices.append((a, c, s))
        add(0, a, c, s)
        for w, h in ((3, 2), (4, 3), (Q, Q), (Q-1, Q)):
            for x, y in product((0, w//2, w-1), (0, h//2, h-1)):
                u = w*Q+c*(2*x+1-w)+s*(2*y+1-h)
                v = h*Q-s*(2*x+1-w)+c*(2*y+1-h)
                add(3, a, w, h, x, y, u, v)
    for n in [*range(1, 66), 2**62, 2**62+1, M]:
        for x, delta in product([0, n//2, n-1], range(-64, 65)):
            add(1, n, x, delta, oracle.index(x+delta, n, 1))
    for n, m in product([1, 2, 3, 15, Q-1, Q], repeat=2):
        if n == m:
            continue
        for j in (0, m//2, m-1):
            point = Fraction((2*j+1)*n, 2*m)
            low = math.floor(point-Fraction(1, 2))
            r = (point-low-Fraction(1, 2))*(2*m)
            add(2, n, m, j, low, int(r), math.floor(point))
    (path/'maps.bin').write_bytes(d)
    return counts, matrices


def tile_cases():
    for c in chain(geometry(), filters(), colors()):
        block = c.label in ('double', 'repeat', 'block') and c.src.shape[1] == 129
        if len(c.steps) != 1 or c.front.shape[-1] != 4 or max(c.src.shape) > 33 and not block:
            continue
        if c.steps[0][0] in [9, 10] and c.steps[0][1] == 64 and c.linear:
            continue
        yield c
    for dx, dy in [(0, 0), (1, 2), (3, -1), (-1, 0), (-M-1, M), (M, -M-1)]:
        yield Case('layer', pattern(7, 5, 3), [(4, 0, dx, dy, 128)])


def contains(span, x, y):
    a, b, w, h = span
    return a <= x < a+w and b <= y < b+h


def windows(path):
    raw = (path/'tiles.out').read_bytes()
    pos = total = 0
    for case in tile_cases():
        h, w = case.src.shape[:2]
        op = case.steps[0]
        W, H = oracle.shape(w, h, op)
        front_h, front_w = case.front.shape[:2]
        seen = set()
        while len(seen) < W*H:
            record = struct.unpack_from('<12q', raw, pos)
            pos += 96
            left, top, wide, high = record[:4]
            source, layer = record[4:8], record[8:]
            assert 0 <= source[0] <= source[0]+source[2]-1 < w
            assert 0 <= source[1] <= source[1]+source[3]-1 < h
            assert 0 <= layer[0] <= layer[0]+layer[2] <= front_w
            assert 0 <= layer[1] <= layer[1]+layer[3] <= front_h
            for x, y in product(range(left, left+wide), range(top, top+high)):
                assert 0 <= x < W and 0 <= y < H and (x, y) not in seen
                seen.add((x, y))
                match op:
                    case (0, a, b, _, _):
                        assert contains(source, x+a, y+b)
                    case (1, o):
                        u, v = [(x, y), (w-1-x, y), (w-1-x, h-1-y), (x, h-1-y),
                                (y, x), (y, h-1-x), (w-1-y, h-1-x), (w-1-y, x)][o]
                        assert contains(source, u, v)
                    case (2, *_) | (3, *_):
                        xt, yt = oracle.taps(w, h, W, H, op, x, y)
                        for (u, p), (v, q) in product(xt, yt):
                            if min(u, v) >= 0 and p*q:
                                assert contains(source, u, v), (case.describe(), record, x, y, u, v)
                    case (4, _, dx, dy, _):
                        assert contains(source, x, y)
                        if 0 <= x-dx < front_w and 0 <= y-dy < front_h:
                            assert contains(layer, x-dx, y-dy)
                    case (8, *_) | (9, *_) | (10, *_):
                        r = 1 if op[0] == 8 else op[1]
                        for i in range(-r, r+1):
                            u, v = oracle.index(x+i, w, op[-1]), oracle.index(y+i, h, op[-1])
                            assert u < 0 or contains(source, u, y)
                            assert v < 0 or contains(source, x, v)
                    case _:
                        assert contains(source, x, y)
        total += 1
    assert pos == len(raw)
    return total, pos//96


def verify(tmp, quick=False):
    private = tmp/'private'
    private.mkdir(exist_ok=True)
    for source in [*PRODUCT.glob('*.n'), PRODUCT/'nexo.toml']:
        shutil.copy2(source, private)
    with (private/'image.n').open('a') as f:
        f.write('\n'+(ROOT/'probes.n.txt').read_text())
    (private/'wire.n').write_text((ROOT/'wire.n').read_text().replace('use image.', 'use package.'))
    subprocess.run(['nexo', 'build', '--no-hot', '--stack', '8', '-o', tmp/'probes'],
                   check=True, cwd=private, timeout=180)
    expected = pairs(tmp)
    # Los primeros registros y las fronteras aritméticas también en el intérprete.
    short = tmp/'short'
    short.mkdir(exist_ok=True)
    ids = [*range(10), 9999, 10000, 12527, 13029, 15049]
    data = (tmp/'pairs.bin').read_bytes()
    (short/'pairs.bin').write_bytes(b''.join(data[i*48:i*48+48] for i in ids))
    subprocess.run(['nexo', 'run', '--no-hot', '--', short, 'short'], check=True,
                   cwd=private, timeout=120)
    assert (short/'pairs.out').read_bytes() == b''.join(expected[i*2:i*2+2] for i in ids)
    stats = dict(pairs=len(expected)//2, sha256=sha256(expected).hexdigest())
    if not quick:
        stats['maps'], stats['matrices'] = maps(tmp)
        serialize(tmp/'tiles', tile_cases())
    subprocess.run([tmp/'probes', tmp, 'short' if quick else 'full'], check=True, timeout=120)
    assert (tmp/'pairs.out').read_bytes() == expected
    if not quick:
        stats['cases'], stats['windows'] = windows(tmp)
    (tmp/'probes.json').write_text(json.dumps(stats, indent=2)+'\n')
    print('Sondas internas', stats, flush=True)
