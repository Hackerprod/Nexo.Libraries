"""Controles de sensibilidad y segunda referencia escalar de 80 decimales."""

import json
from itertools import product

from mpmath import mp
import numpy as np

from cases import Case, pattern, K
import oracle

mp.dps = 80
D = mp.mpf


def cases():
    for b, lin in product((2, 4), (False, True)):
        for op in [(2, 7, 5, 3), (2, 7, 5, 4), (8, *K, 1), (9, 3, 1., 1), (10, 3, 1., .5, 1)]:
            yield Case('precision', pattern(4, 3, b), [op], 2, lin)
    # El coeficiente recibido se representa en F64. En alta precisión, 3 veces ese
    # valor queda justo por debajo de 1/2. En F64 su contribución da exactamente 1/2.
    yield Case('crossing', np.array([[[255, 3]]], 'u1'), [(8, 0., 0., 0., 0., 1./6, 0., 0., 0., 0., 0)])


def gray(v, linear):
    c = D(int(v))/255
    if not linear:
        return c
    return c/D('12.92') if c <= D('.04045') else ((c+D('.055'))/D('1.055'))**D('2.4')


def code(c, linear):
    v = min(max(c, 0), 1)
    if linear:
        v = D('12.92')*v if v <= D('.0031308') else D('1.055')*v**(1/D('2.4'))-D('.055')
    return int(mp.floor(255*v+D('.5')))


def weights(j, n, m, sampler):
    u = (D(j)+D('.5'))*n/m-D('.5')
    def kernel(t):
        if sampler == 4:
            return mp.sincpi(t)*mp.sincpi(t/3)
        if t < 1:
            return 1-D('2.5')*t**2+D('1.5')*t**3
        return 2-4*t+D('2.5')*t**2-D('.5')*t**3
    i = int(mp.floor(u))
    taps = [(min(n-1, max(0, i+k)), kernel(abs(i+k-u))) for k in range(2-sampler, sampler)]
    norm = mp.fsum(v for _, v in taps)
    return [(i, v/norm) for i, v in taps]


def pixel(case, x, y):
    op = case.steps[0]
    h, w, b = case.src.shape
    def samples():
        if op[0] == 2:
            xt = weights(x, w, op[1], op[3])
            yt = weights(y, h, op[2], op[3])
            for (i, u), (j, v) in product(xt, yt):
                yield case.src[j, i], u*v
        elif op[0] == 8:
            for j, i in product(range(3), repeat=2):
                u, v = oracle.index(x+1-i, w, op[-1]), oracle.index(y+1-j, h, op[-1])
                yield case.src[v, u], D(op[1+j*3+i])
        else:
            grid = range(-op[1], op[1]+1)
            taps = [(i, j, mp.exp(-D(i*i+j*j)/(2*D(op[2])**2))) for i, j in product(grid, grid)]
            norm = mp.fsum(t[2] for t in taps)
            for i, j, z in taps:
                yield case.src[oracle.index(y+j, h, 1), oracle.index(x+i, w, 1)], z/norm
    contributions = [(p, z*D(int(p[-1]))/255) for p, z in samples()]
    coverage = min(1, max(0, mp.fsum(a for _, a in contributions)))
    if op[0] == 10:
        original = case.src[y, x]
        if not original[-1] or not coverage:
            return original.tolist(), coverage
    result = []
    for c in range(b-1):
        p = mp.fsum(gray(row[c], case.linear)*a for row, a in contributions)
        v = min(1, max(0, p/coverage)) if coverage else D(0)
        if op[0] == 10:
            init = gray(original[c], case.linear)
            v = init + D(op[3])*(init-v)
        result.append(code(v, case.linear))
    return result+[int(original[-1]) if op[0] == 10 else code(coverage, False)], coverage


def verify(tmp):
    errors = count = 0
    crossings = []
    for case in cases():
        out = oracle.apply(case.src, case.steps[0], None, case.linear)
        for y, x in product(range(out.shape[0]), range(out.shape[1])):
            expected, a = pixel(case, x, y)
            actual = out[y, x].tolist()
            if (expected[-1] == 0) != (actual[-1] == 0):
                assert case.label == 'crossing' and actual == [255, 1]
                crossings.append(dict(mp80=str(a*255), f64=(3/255)*(1/6)*255,
                                      alpha_mp=expected[-1], bytes_f64=actual))
            if expected[-1] or case.label == 'crossing':
                assert all(abs(u-v) <= 1 for u, v in zip(expected, actual, strict=True))
            else:
                assert not any(actual)
            count += 1
            errors += int(expected != actual)
    assert len(crossings) == 1
    controls()
    result = dict(points=count, differences=errors, crossings=crossings, controls=5)
    print('Referencia MP80', result, flush=True)
    (tmp/'precision.json').write_text(json.dumps(result, indent=2)+'\n')


def controls():
    halo = np.array([[[255, 0, 0, 0], [0, 0, 255, 255]]], dtype='u1')
    assert oracle.sample(halo, (2, 1, 1, 1), False)[0, 0].tolist() != [128, 0, 128, 128]
    src = pattern(7, 5, 3)
    kernel = (1.,)+(0.,)*8
    right = oracle.blur(src, (8, *kernel, 0), False)
    assert not np.array_equal(right, oracle.blur(src, (8, *kernel[::-1], 0), False))
    assert not np.array_equal(right[1:-1, 1:-1], oracle.blur(src[1:-1, 1:-1], (8, *kernel, 0), False))
    assert not np.array_equal(np.rot90(src, -1), np.rot90(src[:-1], -1))
    weights64 = oracle.gaussian(2, 1.)
    padded = np.pad(src, ((2, 2), (2, 2), (0, 0)), mode='reflect')
    row = sum(z*padded[:, i:i+7] for i, z in enumerate(weights64))
    rounded = np.floor(row+.5)
    wrong = np.floor(sum(z*rounded[i:i+5] for i, z in enumerate(weights64))+.5).astype('u1')
    assert not np.array_equal(oracle.blur(src, (9, 2, 1., 1), False), wrong)
