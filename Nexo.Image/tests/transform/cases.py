"""Entradas independientes. Formato por filas HWC, capa duplicada y dos orígenes de vista."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
import math
from random import Random
import struct
import sys

import numpy as np

Q = 2**30
M = 2**63 - 1
MIN = -2**63
K = (0., .125, 0., .125, .5, .125, 0., 0., .125)
SHAPES = [(1, 1), (1, 17), (18, 1), (2, 3), (3, 2), (7, 5), (8, 6), (17, 13)]
ANGLES = [0., -0., 90., 180., 270., -90., 450., 45., -30., 17., 89.999999, 90.000001]
EXTRA = [360. * 2**40, -360. * 2**40, 5e-324, sys.float_info.max]


def pattern(w, h, b, k=0, layer=False):
    y, x, c = np.ogrid[:h, :w, :b]
    a = (17*x + 37*y + 53*c + 11 + 71*layer).astype('u1')
    if k == 1:
        a[:] = (c*47 + 127).astype('u1')
    if k in (2, 3):
        a[:] = 0
        a[h//2 if k == 2 else 0, w//2 if k == 2 else 0] = 255
    if k == 4:
        a[:] = ((x+y) % 2) * 255
    if k == 5:
        a[:] = (np.arange(b) % 2) * 255
        a[:, ::2] = 255 - a[:, ::2]
        if b % 2 == 0:
            a[:, ::2, -1], a[:, 1::2, -1] = 0, 255
    return a


@dataclass
class Case:
    label: str
    src: np.ndarray
    steps: list
    layout: int = 1
    linear: bool = False
    front: np.ndarray = None

    def __post_init__(self):
        if self.front is None:
            self.front = pattern(3, 2, 4, layer=True)

    def packet(self):
        h, w, b = self.src.shape
        lh, lw, lb = self.front.shape
        words = [w, h, b, self.layout, int(self.linear), lw, lh, lb, len(self.steps)]
        for op in self.steps:
            words.extend(op)
        return b''.join(struct.pack('<d' if isinstance(x, float) else '<q', x) for x in words) + self.src.tobytes() + self.front.tobytes()

    def describe(self):
        return dict(label=self.label, shape=self.src.shape, layer=self.front.shape, layout=self.layout,
                    linear=self.linear, steps=self.steps, sha256=sha256(self.packet()).hexdigest())


def recipes(path):
    g = Random(20731)
    tags, rows = bytearray(), []
    for j in range(1024):
        b, w, h = 1+j%4, 7, 5
        tags.extend([b, j%9])
        ops = []
        for i in range(j%9):
            t = i+j
            k = g.randrange(11)
            tags.append(k)
            e = t % 3
            if k == 0:
                w, h = max(1, w-1), max(1, h-1)
                op = (0, 0, 0, w, h)
            elif k == 1:
                op = (1, t%8)
                if t%8 >= 4:
                    w, h = h, w
            elif k == 2:
                w, h = 2+t%7, 1+t%5
                op = (2, w, h, t%5)
            else:
                op = {3: (3, 17., 0, t%2, e), 4: (4, 0, t%5-2, t%3-1, 128),
                      5: (5,), 6: (6, 1.25, -.125), 7: (7,), 8: (8, *K, e),
                      9: (9, 2, 1., e), 10: (10, 2, 1., .5, e)}[k]
            ops.append(op)
        rows.append([b, j//4%2, ops])
        for mode in (0, 1):
            yield Case(f'chain-{j}', pattern(7, 5, b), ops, mode, bool(j//4%2))
    assert sha256(tags).hexdigest() == 'f2256df73d90563ce05c7a1fb5aa23f4bd45832c2ba3215f73bbc2696fbebb42'
    assert sum(len(r[2]) for r in rows) == 4089
    path.write_text(''.join(json.dumps(r, separators=(',', ':'))+'\n' for r in rows))


def geometry():
    for b, (w, h) in product(range(1, 5), SHAPES):
        src = pattern(w, h, b, 5)
        for orient in range(8):
            yield Case('orient', src, [(1, orient)], 2)
        yield Case('right-4', src, [(1, 5)]*4, 2)
        yield Case('invert-2', src, [(5,)]*2)
        for first, second in product(range(8), repeat=2):
            yield Case('d4', src, [(1, first), (1, second)], 2)
    for b, w, h, pad in product(range(1, 5), [1, 2, 5, 17, 31], [1, 2, 4, 9], [0, 1, 3, 17]):
        y, x, c = np.ogrid[:h, :w, :b]
        src = (11+17*x+37*y+61*c).astype('u1')
        a, d = int(w > 2), int(h > 2)
        if not b % 2:
            src[d, a, -1] = 0
        yield Case('crop', src, [(0, a, d, max(1, w-2), max(1, h-2))], 10+pad)
    for n, m, vertical, b, s in product(range(1, 17), range(1, 17), range(2), range(1, 5), range(5)):
        src = pattern(1 if vertical else n, n if vertical else 1, b)
        yield Case('axis', src, [(2, 1 if vertical else m, m if vertical else 1, s)])
    pairs = [*zip(SHAPES, SHAPES[1:]+SHAPES[:1]), ((31, 19), (7, 5)),
             ((5, 13), (17, 3)), ((257, 129), (33, 17))]
    for ((w, h), (W, H)), b, k, s in product(pairs, range(1, 5), range(6), range(5)):
        yield Case('resize', pattern(w, h, b, k), [(2, W, H, s)], 2, bool(k%2))
    for (w, h), b, canvas, interp, edge, a in product([(3, 2), (4, 3), (1, 1), (1, 7)],
                                                     range(1, 5), range(2), range(2), range(3), ANGLES+EXTRA):
        yield Case('rotate', pattern(w, h, b), [(3, a, canvas, interp, edge)], 2, bool((b+edge)%2))


def colors():
    y, x = np.ogrid[:256, :256]
    bg = np.empty((256, 256, 4), 'u1')
    top = bg.copy()
    bg[..., :3], bg[..., 3] = [21, 197, 86], y
    top[..., :3], top[..., 3] = [253, 13, 97], x
    for opacity in (0, 1, 127, 128, 254, 255):
        yield Case('grid', bg, [(4, 0, 0, 0, opacity)], 1, False, top)
    levels = [0, 1, 127, 128, 254, 255]
    for b, q, linear in product(range(1, 5), range(1, 5), (False, True)):
        a = np.array(levels, 'u1')
        src = np.stack([np.roll(a, k) for k in range(b)], axis=1).reshape(2, 3, b)
        top = np.stack([np.roll(a, k+3) for k in range(q)], axis=1).reshape(2, 3, q)
        for i, (x, y) in enumerate([(0, 0), (-1, 0), (1, -1), (2, 1), (0, 1), (MIN, M), (M, MIN), (MIN, 0), (0, M)]):
            for alpha in levels:
                yield Case('over', src, [(4, i%2, x, y, alpha)], 2, linear, top)
        yield Case('convert', src, [], 3, linear)
    for b in range(1, 5):
        yield Case('convert', pattern(13, 9, b), [], 3)
    for linear, a in product([True, False], [4, 5]):
        yield Case('half', np.array([[[255, a], [0, 0]]], 'u1'), [(2, 5, 1, 1)], 1, linear)
    yield Case('red25', pattern(2, 2, 3), [(2, 4, 4, 1)])
    for linear in (False, True):
        yield Case('srgb', np.arange(256, dtype='u1').reshape(1, 256, 1), [(6, 1., 0.)], 1, linear)
        yield Case('red', np.array([[[255, 0, 0, 0]]], 'u1'), [(7,)], 1, linear)
        yield Case('mid', np.array([[[0], [255]]], 'u1'), [(2, 1, 1, 2)], 1, linear)
        for s in (1, 2):
            for v in (0, 255):
                yield Case('halo', np.array([[[v, 0, 0, 0], [0, 0, 255, 255]]], 'u1'), [(2, 1, 1, s)], 1, linear)


def filters():
    kernels = [(0.,)*4+(1.,)+(0.,)*4, (1.,)+(0.,)*8, (1./9,)*9,
               (0., -1., 0., -1., 4., -1., 0., -1., 0.),
               tuple((-1.)**i for i in range(9)), (64., -64.)*4+(64.,), K]
    for b, edge, linear, k in product(range(1, 5), range(3), (False, True), (0, 1, 2, 3, 5)):
        src = pattern(4, 3, b, k)
        for matrix in kernels:
            yield Case('kernel', src, [(8, *matrix, edge)], 2, linear)
        for r, sigma in product((1, 2, 3, 64), (.25, 1., 32.)):
            if r == 64 and k not in (0, 1):
                continue
            yield Case('gaussian', src, [(9, r, sigma, edge)], 2, linear)
            for t in (0., .5, 4.):
                yield Case('sharp', src, [(10, r, sigma, t, edge)], 2, linear)
        for op in [(6, 16., 1.), (6, 0., -1.), (6, 1.25, -.125), (7,)]:
            yield Case('point', src, [op], 1, linear)
    for w, edge in product((127, 128, 129, 257), range(3)):
        gray = pattern(w, 7, 1)
        for r in (1, 3, 64):
            yield Case('block', gray, [(9, r, 1., edge)], 2)
            yield Case('block', gray, [(10, r, 1., .5, edge)], 2)
        for b in (1, 3):
            src = pattern(w, 7, b)
            yield Case('block', src, [(8, *K, edge)], 2)
            if edge == 0:
                yield Case('double', src, [(2, 2*w, 14, 1)], 2)
        for factor in (1, 3, 4):
            if edge == 0:
                yield Case('repeat', gray, [(2, factor*w, 23, 0)], 2)
    for b, linear in product(range(1, 5), (True, False)):
        yield Case('levels-copy', pattern(31, 5, b), [(6, 1., 0.)], 2, linear)
    a = pattern(7, 5, 4)
    yield Case('crop-blur', a, [(0, 1, 1, 3, 3), (9, 2, 1., 0)])
    yield Case('blur-crop', a, [(9, 2, 1., 0), (0, 1, 1, 3, 3)])
    yield Case('nested-flip', a, [(0, 1, 1, 5, 3), (0, 1, 1, 3, 1), (1, 1), (1, 1)], 2)


def serialize(base, cases):
    with base.with_suffix('.bin').open('wb') as f, base.with_suffix('.jsonl').open('w') as log:
        for case in cases:
            f.write(case.packet())
            print(json.dumps(case.describe(), separators=(',', ':')), file=log)
