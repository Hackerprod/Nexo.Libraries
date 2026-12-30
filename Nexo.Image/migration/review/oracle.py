"""Oráculos de D para las 35 claves, independientes de los modelos de C.

Usan solo los parámetros del diseño y los archivos de entrada reconstruidos por D.
Las funciones de esta página no consultan los informes hasta calcular su predicción.
"""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

SIZES = [(32, 32), (257, 129), (1920, 1080), (3840, 2160)]
A = [(0, 0, 0, 0, 0), (6, 1, 2, 1, 1), (9, 2, 1, 1, 1),
     (11, 3, 2, 1, 0), (13, 3, 3, 0, 0), (14, 2, 2, 0, 0),
     (9, 0, 2, 0, 0), (9, 1, 1, 1, 1), (4, 3, 2, 1, 1)]
T = dict(r=(1024, 768, 4), g=(320, 180, 1), b=(512, 384, 3), c=(1920, 1080, 2),
         a=(1920, 1080, 1), p=(512, 384, 4), i=(1920, 1080, 4), k=(1024, 768, 3),
         u=(1280, 720, 1), q=(1280, 720, 1), t=(640, 480, 3), h=(384, 512, 4),
         x=(257, 129, 2), z=(257, 129, 4))
F = dict(a=(1025, 768, 3), c=(1001, 513, 3), d=(1024, 768, 4), e=(1024, 768, 4),
         g=(1920, 1080, 3), i=(257, 129, 3), j=(257, 129, 4), k=(1020, 768, 3))
KEYS = [f'A{i}' for i in range(9)] + ['T'+c for c in T] + ['F'+c for c in 'abcdefghijkl']


def packed(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)+'\n').encode()


def digest(data):
    return sha256(data).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def grid(w, h, b, start=11, step=53):
    x = np.arange(w, dtype='u2')*17
    y = np.arange(h, dtype='u2')*37
    channels = np.arange(b, dtype='u2')*step + start
    return ((y[:, None]+x)[:, :, None]+channels).astype('u1')


def border(a, prefix, pad, suffix, fill):
    rows = a.reshape(a.shape[0], -1)
    sep = bytes([fill])*pad
    return bytes([fill])*prefix + sep.join(row.tobytes() for row in rows) + bytes([fill])*suffix


def storage(index, lengths):
    action, fmt, size, spaced, pattern = A[index]
    w, h = SIZES[size]
    b = fmt+1
    src = None if index == 4 else grid(w, h, b, step=61)
    if not pattern and src is not None:
        src[:] = (17, 54, 91, 128)[:b]
    if pattern and b % 2 == 0:
        src[0, 0, -1] = 0
    dst = None
    total = 0
    if index == 0:
        total = 17*1024
    elif index == 4:
        dst = np.full((h, w, b), 2, dtype='u1')
        total = 3*b
    else:
        for i in range(1024 if index == 5 else 2):
            mark = bytes((47*i+7+29*c) % 256 for c in range(b))
            if action == 6:
                src[i, i] = list(mark)
                if not i:
                    src[1:, 1:] = src[:-1, :-1].copy()
                else:
                    src[:-1, :-1] = src[1:, 1:].copy()
            elif action == 9:
                src[0, 0] = list(mark)
                dst = np.full((h, w, 4), 255, dtype='u1')
                if b == 3:
                    dst[:, :, :3] = src
                else:
                    dst[:, :, :3] = src[:, :, :1]
                    if b == 2:
                        dst[:, :, 3] = src[:, :, 1]
                mark = dst[0, 0].tobytes()
            elif action == 11:
                src[0, 0] = list(mark)
                dst = src
            elif action == 14:
                src[(53*i+11) % h, (37*i+7) % w] = list(mark)
            elif action == 4:
                src[:] = list(mark)
            total += sum(mark)
    raw = b'' if src is None else (border(src, 5, 3-w*b % 2, 11, 165) if spaced else src.tobytes())
    result = b'' if dst is None else (border(dst, 7, 7, 13, 165) if spaced else dst.tobytes())
    fields = dict(src_len=len(raw), src_cap=len(raw), out_len=len(result), out_cap=len(result))
    blobs = {'src.bin': digest(raw), 'dst.bin': digest(result)}
    return [(dict(**fields, cycles=n, sum=n*total), blobs, {}) for n in lengths]


def over(bg, fg):
    a = fg.astype('i4')
    b = bg.astype('i4')
    left = a[..., 3:]*255
    right = b[..., 3:]*(255-a[..., 3:])
    alpha = left + right
    rgb = (a[..., :3]*left+b[..., :3]*right+alpha//2)//np.maximum(1, alpha)
    out = np.concatenate((rgb, (alpha+127)//255), axis=2)
    return np.where(left == 0, b, out).astype('u1')


def bilinear(src):
    # En la ampliación 2x los cuatro pesos enteros son 9, 3, 3 y 1.
    a = src.astype('i4')
    b = np.pad(a, ((1, 1), (1, 1), (0, 0)), 'edge')
    h, w, c = src.shape
    out = np.empty((2*h, 2*w, c), 'u1')
    for row in (0, 1):
        for col in (0, 1):
            y = 2*row
            x = 2*col
            num = 9*a+3*b[y:y+h, 1:1+w]+3*b[1:1+h, x:x+w]+b[y:y+h, x:x+w]
            out[row::2, col::2] = (num+8)//16
    return out


def rounded(v):
    t = np.clip(v, 0, 1)*255
    low = np.trunc(t)
    return (low+(t-low >= .5)).astype('u1')


def filter_pixels(k, src):
    a = src.astype('f8')/255
    h, w = src.shape[:2]
    if k == 'k':
        p = np.pad(a, ((1, 1), (1, 1), (0, 0)), 'reflect')
        value = np.zeros_like(a)
        for y, x, factor in ((2, 1, .125), (1, 2, .125), (1, 1, .5), (1, 0, .125), (0, 0, .125)):
            value += p[y:y+h, x:x+w]*factor
    else:
        ks = [math.exp(-i*i/2) for i in range(-3, 4)]
        denom = 0.
        for x in ks:
            denom += x
        value = a
        for axis, n in ((1, w), (0, h)):
            start = np.arange(n)
            nxt = np.zeros_like(a)
            for i, coef in enumerate(ks):
                pos = start+i-3
                folded = np.where(pos >= n, 2*n-2-pos, np.abs(pos))
                nxt += np.take(value, folded, axis=axis)*(coef/denom)
            value = nxt
        if k == 'q':
            value = a+(a-value)*.5
    return rounded(value)


def turn(src):
    # La acumulación del numerador de cobertura excede 64 bits.
    h, w, _ = src.shape
    unit = 1 << 30
    c = round(math.cos(math.radians(17))*unit)
    s = round(math.sin(math.radians(17))*unit)
    W, H = math.ceil((w*c+h*s)/unit), math.ceil((w*s+h*c)/unit)
    require((W, H) == (284, 199), 'Lienzo del giro')
    out = np.zeros((H, W, 2), 'u1')
    d = 2*unit
    for y in range(H):
        a = 2*y+1-H
        for x in range(W):
            b = 2*x+1-W
            col, u = divmod(c*b+s*a+(w-1)*unit, d)
            row, v = divmod(c*a-s*b+(h-1)*unit, d)
            alpha = num = 0
            for iy, wy in ((row, d-v), (row+1, v)):
                for ix, wx in ((col, d-u), (col+1, u)):
                    if 0 <= ix < w and 0 <= iy < h:
                        gray, opacity = src[iy, ix]
                        mass = int(opacity)*wy*wx
                        num += mass*int(gray)
                        alpha += mass
            coverage = (alpha+(d*d)//2)//(d*d)
            if coverage:
                out[y, x] = ((num+alpha//2)//alpha, coverage)
    return out


def lanczos(src):
    def sinc(t):
        if t == 0:
            return 1.
        if t >= 3 or t in (1., 2.):
            return 0.
        x, y = math.pi*t, math.pi*(t/3)
        return math.sin(x)/x*(math.sin(y)/y)

    v = src.astype('f8')/255
    rgb, opacity = v[:, :, :3], v[:, :, 3:]
    rgb[:] = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)*opacity
    for n in (321, 181):
        v = v.swapaxes(0, 1)
        m = len(v)
        nxt = np.zeros((n, *v.shape[1:]), 'f8')
        for j in range(n):
            i, rem = divmod((2*j+1)*m-n, 2*n)
            values = [sinc(abs(k-rem/(2*n))) for k in range(-2, 4)]
            norm = 0.
            for q in values:
                norm += q
            for k, value in enumerate(values, -2):
                nxt[j] += v[max(0, min(i+k, m-1))]*(value/norm)
        v = nxt
    alpha = np.clip(v[:, :, 3:], 0, 1)
    a = rounded(alpha)
    rgb = np.clip(v[:, :, :3]/np.where(alpha == 0, 1., alpha), 0, 1)
    colors = rounded(np.where(rgb <= .0031308, rgb*12.92, 1.055*rgb**(1/2.4)-.055))
    return np.concatenate((np.where(a == 0, 0, colors), a), axis=2)


def transform(k, lengths):
    src = grid(*T[k])
    layer = b''
    stages = {}
    if k == 'r':
        dst = src[::-1].swapaxes(0, 1)
    elif k == 'g':
        dst = np.kron(src, np.ones((4, 4, 1), 'u1'))
    elif k == 'b':
        dst = bilinear(src)
    elif k == 'c':
        dst = src[179:899, 319:1599]
    elif k == 'a':
        dst = ((sum(src[y::4, x::4].astype('i4') for y in range(4) for x in range(4))+8)//16).astype('u1')
    elif k == 'i':
        dst = src ^ np.array([255, 255, 255, 0], 'u1')
    elif k in 'ph':
        front = grid(512, 384, 4, start=82)
        layer = front.tobytes()
        if k == 'p':
            dst = over(src, front)
        else:
            stage1 = src[::-1].swapaxes(0, 1)
            stage2 = stage1[96:288, 128:384]
            stage3 = np.kron(stage2, np.ones((2, 2, 1), 'u1'))
            stage4 = over(stage3, front)
            dst = stage4 ^ np.array([255, 255, 255, 0], 'u1')
            stages = {f'step{i}': digest(s.tobytes()) for i, s in enumerate(
                      (stage1, stage2, stage3, stage4), 1)}
    elif k in 'kuq':
        dst = filter_pixels(k, src)
    elif k == 't':
        scale = float(np.float32(1/255))
        dst = (src.astype('f8')*scale).astype('<f4').view('<u4').transpose(2, 0, 1)
    elif k == 'x':
        dst = turn(src)
    elif k == 'z':
        dst = lanczos(src)
    else:
        raise ValueError(k)
    raw = border(src, 3, 11, 7, 173) if k == 'c' else src.tobytes()
    out = border(dst, 5, 13, 7, 173) if k == 'c' else dst.tobytes()
    blobs = dict(ws=digest(out if k == 'i' else raw), fs=digest(raw))
    if k != 'i':
        blobs.update(fd=digest(out), wd=digest(out))
    if layer:
        blobs.update(fl=digest(layer), wl=digest(layer))
    size = 0 if k == 'i' else len(out)//dst.itemsize
    fields = dict(src_len=len(raw), src_cap=len(raw), out_len=size, out_cap=size,
                  warm=int(dst.flat[0]), layer_len=len(layer), layer_cap=len(layer),
                  first=0, second=0, values=8967 if k == 'u' else 0, reallocated=0)
    result = []
    for n in lengths:
        require(k != 'i' or n % 2 == 0, 'Ciclos de inversión')
        samples = [int((src if k == 'i' and i % 2 else dst).flat[(31*i+7) % dst.size]) for i in range(n)]
        result.append((dict(**fields, cycles=n, sum=sum(samples)), blobs, stages))
    return result


def verify_inputs(data):
    # Las dos imágenes de ruido usan el mismo prefijo. La cabecera QOI se
    # contrasta también por lectura completa con una biblioteca independiente.
    state = 731
    noise = bytearray()
    for _ in range(1024*768*4):
        state = (1664525*state+1013904223) % (1 << 32)
        noise.append(state >> 24)
    palette = grid(256, 1, 3)[0]
    for key, (w, h, b) in F.items():
        if key == 'k':
            expected = palette[(np.arange(h)[::-1, None]+np.arange(4)) % 256].repeat(255, 1)
        elif key == 'c':
            expected = palette[(np.arange(w)+3*np.arange(h)[:, None]) % 16]
        elif key == 'g':
            expected = palette[(np.arange(w*h)//71) % 256].reshape(h, w, b)
        elif key in 'ej':
            expected = np.frombuffer(noise, dtype='u1', count=w*h*b).reshape(h, w, b)
        else:
            expected = grid(w, h, b)
        require((data/(key+'.raw')).read_bytes() == expected.tobytes(), 'Ráster '+key)
        with Image.open(data/(key+'.bin')) as image:
            require(image.size == (w, h), key)
            require(image.convert('RGBA' if b == 4 else 'RGB').tobytes() == expected.tobytes(), key)
    # Redondeo a 565 antes de guardar, filas inferiores primero y dos bytes de relleno.
    rgb = grid(*F['a'])[::-1].astype('i4')
    r, g, b = np.moveaxis((rgb*np.array([31, 63, 31])+127)//255, 2, 0)
    words = ((r << 11)+(g << 5)+b).astype('<u2')
    wire = (data/'l.bin').read_bytes()
    require(wire[:2] == b'BM' and int.from_bytes(wire[10:14], 'little') == 66 and
            wire[66:] == b''.join(row.tobytes()+bytes(2) for row in words), 'RGB565')


def formats(k, lengths, data):
    base = dict(b='a', f='e', h='g', l='a').get(k, k)
    src = (data/(base+('.raw' if k in 'bfhjl' else '.bin'))).read_bytes()
    dst = (data/('l.bin' if k == 'l' else base+('.bin' if k in 'bfhj' else '.raw'))).read_bytes()
    guard = 0 if k in 'efgh' else 16
    cap = len(dst)+2*guard
    fields = dict(in_len=len(src), in_cap=len(src), out_len=len(dst), out_cap=cap,
                  warm_len=len(dst), warm_cap=cap, guard=guard, warm=dst[7])
    hashes = {'w.src': digest(src), 'f.src': digest(src), 'w.out': digest(dst), 'f.out': digest(dst)}
    return [(dict(**fields, cycles=n, sum=sum(dst[(31*i+7) % len(dst)] for i in range(n))),
             hashes, {}) for n in lengths]


def main(folder, calendar):
    data = folder/'bank/data'
    verify_inputs(data)
    plan = json.loads(calendar.read_bytes())
    require(plan['selected'] == KEYS, 'Orden y selección')
    pilots, = folder.glob('pilots-*.json')
    controls = folder/('controls-'+digest(calendar.read_bytes())+'.json')
    expected = {}
    for key in KEYS:
        choice = plan['calibration'][key]
        lengths = [choice['n0'], choice['n'], choice['n']*2]
        if key[0] == 'A':
            cases = storage(int(key[1:]), lengths)
        elif key[0] == 'F':
            cases = formats(key[1], lengths, data)
        else:
            cases = transform(key[1], lengths)
        expected[key] = [dict(report=report, dumps=dumps, steps=steps) for report, dumps, steps in cases]
    for index, file in enumerate((pilots, controls, controls)):
        observed = json.loads(file.read_bytes())
        require(set(observed) == set(KEYS), 'Cobertura del control')
        for key in KEYS:
            want = expected[key][index]
            test = observed[key][str(want['report']['cycles'])]
            got = dict(report=test['report'], dumps=test['dumps'], steps=test['model'].get('steps', {}))
            require(got == want, (key, index, want, got))
    write = packed(expected)
    (folder/'review-oracle.json').write_bytes(write)
    print('Predicciones de D, tres longitudes y 35 trabajos', digest(write))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
