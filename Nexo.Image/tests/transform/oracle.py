"""Oráculo de C. Enteros ilimitados por muestra, planos F64 y convolución directa sin anillo."""

from functools import cache
from fractions import Fraction
import math
from pathlib import Path
import shutil
import struct
import subprocess

import numpy as np

from cases import Q, ANGLES, EXTRA

STD = {}
pi = math.pi
LUT = tuple(c / 12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in (i/255 for i in range(256)))
FLOAT_LUT = np.array(LUT)
Z = np.zeros(4, dtype='u1')


def prepare_math(tmp, cases):
    """Primero fijar los valores elementales de std.math, sin importar el paquete."""
    args = set()
    def request(k, x):
        args.add((k, x))
    for case in cases:
        h, w = case.src.shape[:2]
        for op in case.steps:
            if op[0] in (9, 10):
                r, s = op[1:3]
                for i in range(r+1):
                    request(1, -i*i/(2*s*s))
            if op[0] == 2 and op[3] == 4:
                for n, m in zip((w, h), op[1:3], strict=True):
                    for j in range(m):
                        f = ((2*j+1)*n-m) % (2*m) / (2*m)
                        for k in range(-2, 4):
                            t = abs(k-f)
                            if t not in (0., 1., 2., 3.):
                                request(0, pi*t)
                                request(0, pi*(t/3))
            w, h = shape(w, h, op)
    data = sorted(args)
    shutil.copyfile(Path(__file__).with_name('numeric.n.txt'), tmp/'numeric.n')
    (tmp/'numeric.bin').write_bytes(b''.join(struct.pack('<Bd', *row) for row in data))
    res = subprocess.run(['nexo', 'run', '--no-hot', 'numeric.n', 'numeric.bin'],
                         cwd=tmp, check=True, capture_output=True, text=True, timeout=120)
    for row, bits in zip(data, res.stdout.splitlines(), strict=True):
        y = struct.unpack('<d', int(bits).to_bytes(8, 'little'))[0]
        ref = (math.exp if row[0] else math.sin)(row[1])
        assert abs(y-ref) <= 2*math.ulp(ref), (row, ref, y)
        STD[row] = y
    return len(data)


def half(n, d):
    q, r = divmod(n, d)
    return q + (r >= d-r)


def q(v):
    z = np.clip(v, 0., 1.) * 255.
    b = np.floor(z)
    return (b + (z-b >= .5)).astype('u1')


def encode(v, linear):
    if linear:
        v = np.clip(v, 0., 1.)
        v = np.where(v <= .0031308, 12.92*v, 1.055*v**(1./2.4)-.055)
    return q(v)


def byte(v):
    v = min(max(0., v), 1.)
    z = 255*(12.92*v if v <= .0031308 else 1.055*v**(1./2.4)-.055)
    return int(z) + (z-int(z) >= .5)


def matrix(a):
    theta = math.fmod(a, 360.)*pi/180.
    def nearest(x):
        return int(math.copysign(math.floor(abs(x)*Q+.5), x))
    return nearest(math.cos(theta)), nearest(math.sin(theta))


def shape(w, h, op):
    match op:
        case (0, _, _, W, H) | (2, W, H, _):
            return W, H
        case (1, o) if o >= 4:
            return h, w
        case (3, a, 1, _, _):
            c, s = map(abs, matrix(a))
            return -(-(c*w+s*h)//Q), -(-(s*w+c*h)//Q)
    return w, h


def index(i, n, e=0):
    if 0 <= i < n:
        return i
    if e == 2:
        return -1
    if not e:
        return min(n-1, max(i, 0))
    if n == 1:
        return 0
    return n-1-abs(i % (2*n-2) - (n-1))


def linear_axis(p, d, n, e=0):
    i, r = divmod(p, d)
    return [(index(i, n, e), d-r), (index(i+1, n, e), r)]


@cache
def axis(n, m, s, j):
    if n == m:
        return [(j, 1)]
    p, d = (2*j+1)*n-m, 2*m
    if s == 0:
        return [((p+m)//d, 1)]
    if s == 1:
        return linear_axis(p, d, n)
    if s == 2:
        u, v = Fraction(j*n, m), Fraction((j+1)*n, m)
        result = []
        for i in range(math.floor(u), math.ceil(v)):
            span = (min(v, i+1)-max(u, i))*m
            assert span.denominator == 1
            result.append((i, span.numerator))
        return result
    i, r = divmod(p, d)
    fraction = r/d
    def kernel(k):
        t = abs(k-fraction)
        if s == 3:
            if t < 1:
                return 1.-2.5*t*t+1.5*t*t*t
            return 2.-4.*t+2.5*t*t-.5*t*t*t if t < 2 else 0.
        if t == 0:
            return 1.
        if t >= 3 or t == 1 or t == 2:
            return 0.
        a, b = pi*t, pi*(t/3)
        return STD[(0, a)]/a * (STD[(0, b)]/b)
    taps = [(index(i+k, n), kernel(k)) for k in range(2-s, s)]
    norm = 0.
    for _, v in taps:
        norm += v
    return [(i, v/norm) for i, v in taps]


def taps(w, h, W, H, op, x, y):
    if op[0] == 2:
        return axis(w, W, op[3], x), axis(h, H, op[3], y)
    _, a, _, s, e = op
    c, t = matrix(a)
    dx, dy = 2*x+1-W, 2*y+1-H
    u, v = w*Q+c*dx+t*dy, h*Q+c*dy-t*dx
    if s == 0:
        return [(index(u//(2*Q), w, e), 1)], [(index(v//(2*Q), h, e), 1)]
    return linear_axis(u-Q, 2*Q, w, e), linear_axis(v-Q, 2*Q, h, e)


def rational(src, xt, yt, linear, nearest=False):
    b = src.shape[-1]
    colors = b if b % 2 else b-1
    if nearest:
        # La copia exacta sólo corresponde a Nearest o a la identidad.
        x, y = xt[0][0], yt[0][0]
        return src[y, x] if min(x, y) >= 0 else Z[:b]
    t = d = 0
    sums = [0]*colors
    for y, v in yt:
        for x, u in xt:
            p = src[y, x] if min(x, y) >= 0 else Z[:b]
            weight = u*v
            a = int(p[-1]) if b > colors else 255
            t += weight*a
            d += weight
            for k in range(colors):
                if linear:
                    sums[k] += (float(weight)*a)*LUT[p[k]]
                else:
                    sums[k] += weight*a*int(p[k])
    alpha = half(t, d)
    if alpha == 0:
        return Z[:b]
    rgb = [byte(v/float(t)) if linear else half(v, t) for v in sums]
    return rgb if b == colors else rgb+[alpha]


def associated(src, linear):
    colors = 1 if src.shape[-1] < 3 else 3
    v = src.astype('f8')/255
    if linear:
        v[..., :colors] = FLOAT_LUT[src[..., :colors]]
    if colors < src.shape[-1]:
        v[..., :colors] *= v[..., -1:]
    return v


def finish(mix, linear):
    if mix.shape[-1] % 2:
        return encode(mix, linear)
    a = np.clip(mix[..., -1:], 0, 1)
    rgb = mix[..., :-1]/np.where(a == 0, 1., a)
    alpha = q(a)
    return np.concatenate([np.where(alpha == 0, 0, encode(rgb, linear)), alpha], axis=2)


def smooth(src, op, linear):
    h, w, b = src.shape
    _, W, H, s = op
    m = associated(src, linear)
    row = np.zeros((h, W, b), 'f8')
    for j in range(W):
        for x, v in axis(w, W, s, j):
            row[:, j] += m[:, x]*v
    out = np.zeros((H, W, b), 'f8')
    for j in range(H):
        for y, v in axis(h, H, s, j):
            out[j] += row[y]*v
    return finish(out, linear)


def sample(src, op, linear):
    h, w, b = src.shape
    W, H = shape(w, h, op)
    if op[0] == 2:
        if (w, h) == (W, H):
            return src
        if op[3] >= 3:
            return smooth(src, op, linear)
    else:
        c, s = matrix(op[1])
        if abs(c) == Q and s == 0:
            return src if c > 0 else src[::-1, ::-1]
        if abs(s) == Q and c == 0 and W == h:
            return np.rot90(src, 1 if s < 0 else -1)
    out = np.empty((H, W, b), 'u1')
    for y in range(H):
        for x in range(W):
            out[y, x] = rational(src, *taps(w, h, W, H, op, x, y), linear, op[3] == 0)
    return out


def gray(src, linear, keep=False):
    if src.shape[-1] < 3:
        y = src[..., :1]
    else:
        colors = src[..., :3]
        scale = [2126, 7152, 722]
        if linear:
            y = encode(np.sum(FLOAT_LUT[colors]*scale, axis=-1, keepdims=True)/10000, True)
        else:
            y = ((np.sum(colors*scale, axis=-1, keepdims=True)+5000)//10000).astype('u1')
    if not keep:
        return y
    a = src[..., -1:] if not src.shape[-1] % 2 else np.full_like(y, 255)
    return np.concatenate([y, a], axis=2)


def over(bg, top, dx, dy, opacity, linear=False):
    h, w, b = bg.shape
    H, W, B = top.shape
    dst = bg.copy()
    if not opacity or dx >= w or dy >= h or dx+W <= 0 or dy+H <= 0:
        return dst
    x, y, right, bottom = max(dx, 0), max(dy, 0), min(w, dx+W), min(h, dy+H)
    back = bg[y:bottom, x:right].astype('i8')
    front = top[y-dy:bottom-dy, x-dx:right-dx].astype('i8')
    sc, dc = (1 if B < 3 else 3), (1 if b < 3 else 3)
    sa = front[..., -1:] if B > sc else np.full_like(front[..., :1], 255)
    da = back[..., -1:] if b > dc else np.full_like(back[..., :1], 255)
    sa = sa*opacity
    wa, wb = sa*255, (65025-sa)*da
    total = wa+wb
    alpha = (total+32512)//65025
    den = np.where(total == 0, 1, total)
    fg, base = front[..., :sc], back[..., :dc]
    if linear:
        fg, base = FLOAT_LUT[fg], FLOAT_LUT[base]
    if sc == 3 and dc == 1:
        fg = np.sum(fg*[2126, 7152, 722], axis=-1, keepdims=True)
        if linear:
            fg = fg/10000
        else:
            wb, den = wb*10000, den*10000
    values = wa*fg + wb*base
    color = encode(values/den, True) if linear else (values+den//2)//den
    color = np.where(alpha == 0, 0, color)
    if dc < b:
        color = np.concatenate([color, alpha], axis=2)
    dst[y:bottom, x:right] = np.where(sa == 0, back, color).astype('u1')
    return dst


@cache
def gaussian(r, sigma):
    vals = [STD[(1, -i*i/(2*sigma*sigma))] for i in range(-r, r+1)]
    norm = 0.
    for v in vals:
        norm += v
    return [x/norm for x in vals]


def blur(src, op, linear):
    h, w, b = src.shape
    r = 1 if op[0] == 8 else op[1]
    mode = ['edge', 'reflect', 'constant'][op[-1]]
    a = np.pad(associated(src, linear), ((r, r), (r, r), (0, 0)), mode=mode)
    mix = np.zeros_like(src, dtype='f8')
    if op[0] == 8:
        for k, v in enumerate(op[1:10]):
            y, x = divmod(8-k, 3)
            mix += v*a[y:y+h, x:x+w]
    else:
        kernel = gaussian(r, op[2])
        rows = np.zeros((h+2*r, w, b), 'f8')
        for i, v in enumerate(kernel):
            rows += v*a[:, i:i+w]
        for j, v in enumerate(kernel):
            mix += v*rows[j:j+h]
    if op[0] != 10:
        return finish(mix, linear)
    t = op[3]
    out = src.copy()
    colors = 1 if b < 3 else 3
    a = np.clip(mix[..., -1:], 0, 1) if not b%2 else np.ones((h, w, 1))
    blurred = np.clip(mix[..., :colors]/np.where(a == 0, 1., a), 0, 1)
    c = FLOAT_LUT[src[..., :colors]] if linear else src[..., :colors]/255.
    keep = (a == 0) | (t == 0.) | ((not b%2) & (src[..., -1:] == 0))
    out[..., :colors] = np.where(keep, src[..., :colors], encode(c+t*(c-blurred), linear))
    return out


def apply(src, op, front, linear):
    match op:
        case (0, x, y, w, h):
            return src[y:y+h, x:x+w]
        case (1, o):
            return [src, src[:, ::-1], src[::-1, ::-1], src[::-1], src.transpose(1, 0, 2),
                    np.rot90(src, -1), src.transpose(1, 0, 2)[::-1, ::-1], np.rot90(src)][o]
        case (2, *_) | (3, *_):
            return sample(src, op, linear)
        case (4, _, x, y, a):
            return over(src, front, x, y, a, linear)
        case (8, *_) | (9, *_) | (10, *_):
            return blur(src, op, linear)
    dst = src.copy()
    colors = 1 if src.shape[-1] < 3 else 3
    c = src[..., :colors]
    if op[0] == 5:
        dst[..., :colors] = 255-c
    elif op[0] == 6:
        v = FLOAT_LUT[c] if linear else c/255.
        dst[..., :colors] = encode(v*op[1]+op[2], linear)
    else:
        dst[..., :colors] = gray(src, linear)
    return dst
