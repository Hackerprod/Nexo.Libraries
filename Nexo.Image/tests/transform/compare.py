"""Comprueba cada prefijo a partir de sus bytes anteriores, sin acumular tolerancia."""

from collections import Counter
from hashlib import sha256
from itertools import chain
import json
import os
from pathlib import Path
import struct
import subprocess

import numpy as np

from cases import geometry, filters, colors, recipes, serialize
import oracle
import precision

ROOT = Path(__file__).resolve().parent
DIGESTS = {
    0: '3671f46ff3b139a12166b28fe2dbcc2048af1517c1ca842e4c702244003cb62e',
    1: '5e452226a1a0c418af430024f109e33f3b3334635f26ed43ef9b1e718a7f9921',
    127: '9efef4bdb3cd61a9921c94831ee83db413eebf279f9fceba32d4bbccbd2a8884',
    128: '51e1b3f890627c092799ed649ac2d2b93ab9b3832324de374ab1e6fd3eefa78e',
    254: 'c0d6c6b89a59e0d58f8be43728576a8522d06e5a536eb75446cf1c28af2b792c',
    255: '0523cf81142eb337e3e2344e3f5a8ac965244df6574712cf8b57e8a359994fef'
}


def cost(case):
    h, w, b = case.src.shape
    lh, lw, lb = case.front.shape
    pad = {0: 0, 1: 11, 2: 11+4*b}.get(case.layout, case.layout-10)
    live = w*h*b + (h-1)*pad + 2*(lh*lw*lb + (lh-1)*11)
    work = f = 0
    slots = [0, 0]
    ops = case.steps or [(1, 0)]
    for i, op in enumerate(ops):
        W, H = oracle.shape(w, h, op)
        pixels = W*H
        add = pixels
        if op[0] == 2:
            support = (1, 4, ((w-1)//W+2)*((h-1)//H+2), 16, 36)
            add = pixels*support[op[3]]
        elif op[0] == 3 and op[3]:
            add = 4*pixels
        elif op[0] == 4:
            add = 2*pixels
        elif op[0] == 8:
            add = 9*pixels
        elif op[0] in (9, 10):
            k = 2*op[1]+1
            f = max(f, k*(w*b+1))
            add = k*w*2*(h+op[1])+(pixels if op[0] == 10 else 0)
        work += add
        aux = sum(slots)+8*f
        yield (W, H, *slots, f, aux, live+pixels*b+aux, work)
        slots[i%2] = max(slots[i%2], pixels*b)
        w, h = W, H


def converted(case, data, pos):
    h, w, b = case.src.shape
    stride = w*b+11
    raw = bytearray([173])*(3+(h-1)*stride+w*b)
    src = np.ndarray((h, w, b), dtype='u1', buffer=raw, offset=3, strides=(stride, b, 1))
    src[:] = case.src
    for keep in (False, True):
        expected = oracle.gray(src, case.linear, keep)
        actual = np.frombuffer(data, 'u1', expected.size, pos).reshape(expected.shape)
        assert np.max(np.abs(expected.astype(int)-actual)) <= int(case.linear and b >= 3)
        if b >= 3:
            achromatic = (src[..., :3] == src[..., :1]).all(axis=-1)
            assert np.array_equal(expected[achromatic], actual[achromatic])
        if keep:
            assert np.array_equal(expected[..., -1], actual[..., -1])
        pos += expected.size
    means = np.array([0, 127.125, -2, 83.7], 'f4')[:b].astype('f8')
    scales = np.array([1, 0, -.03125, 1/255], 'f4')[:b].astype('f8')
    values = ((src.astype('f8')-means)*scales).astype('<f4')
    for expected in [values, values.transpose(2, 0, 1)]:
        assert data[pos:pos+expected.nbytes] == expected.tobytes()
        pos += expected.nbytes
    return pos


def compare(case, op, actual, expected, previous=None):
    assert expected.shape == actual.shape
    diff = np.abs(actual.astype('i2')-expected)
    exact = (op[0] in (0, 1, 5) or
             op[0] in (4, 7) and not case.linear or
             op[0] in (2, 3) and (op[3] == 0 or op[3] <= 2 and not case.linear))
    src = case.src if previous is None else previous
    h, w, b = src.shape
    if op[0] == 2 and (w, h) == op[1:3]:
        exact = True
    if op[0] == 3:
        c, s = oracle.matrix(op[1])
        if (s == 0 and abs(c) == oracle.Q or
                c == 0 and abs(s) == oracle.Q and (op[2] == 1 or w == h)):
            exact = True
    if op[0] == 10 and op[3] == 0 or op[0] == 7 and b <= 2:
        exact = True
    if op == (6, 1., 0.) or op[0] == 8 and op[1:10] == (0.,)*4+(1.,)+(0.,)*4:
        exact = True
    err = diff > (0 if exact else 1)
    if op[0] == 7 and b >= 3:
        achromatic = (src[..., :3] == src[..., :1]).all(axis=-1)
        err[achromatic] |= diff[achromatic] != 0
    if op[0] == 4:
        # Fuera del cruce y ante una contribución nula se conserva el fondo exacto.
        _, _, dx, dy, opacity = op
        fh, fw, channels = case.front.shape
        copied = np.ones((h, w), dtype=bool)
        x, y = max(dx, 0), max(dy, 0)
        right, bottom = min(w, dx+fw), min(h, dy+fh)
        if opacity and x < right and y < bottom:
            copied[y:bottom, x:right] = (False if channels % 2 else
                case.front[y-dy:bottom-dy, x-dx:right-dx, -1] == 0)
        err[copied] |= diff[copied] != 0
    if not actual.shape[-1] % 2:
        if op[0] in (2, 3) and op[3] <= 2 or op[0] in (4, 5, 6, 7, 10):
            err[..., -1] |= diff[..., -1] != 0
        # Un canal con alfa cuantizado a cero no admite ni un nivel de diferencia.
        # Esto incluye tanto el negro obligatorio como las copias de color oculto.
        transparent = expected[..., -1] == 0
        err[transparent] |= diff[transparent] != 0
        err[..., -1] |= (actual[..., -1] == 0) != (expected[..., -1] == 0)
    if np.any(err):
        y, x, c = map(int, np.argwhere(err)[0])
        raise AssertionError(dict(x=x, y=y, c=c, expected=int(expected[y, x, c]), actual=int(actual[y, x, c])))
    return int(np.count_nonzero(diff))


def replay(tmp, exe, case, index, step, error):
    reduced = tmp/'reduced'
    reduced.mkdir(exist_ok=True)
    serialize(reduced/'case', [case])
    meta = dict(index=index, step=step, error=str(error), input=case.describe(), seeds=[20731, 20732],
                version=subprocess.check_output(['nexo', '--version'], text=True).strip())
    for kind, cmd in [('native', [str(exe)]), ('run', ['nexo', 'run', '--no-hot', '--'])]:
        result = subprocess.run([*cmd, 'file', str(reduced/'case')], cwd=ROOT,
                                capture_output=True, text=True, timeout=90)
        meta[kind] = [result.returncode, result.stdout, result.stderr]
        if (reduced/'case.out').exists():
            (reduced/'case.out').replace(reduced/f'{kind}.out')
    (reduced/'failure.json').write_text(json.dumps(meta, indent=2))


def suite(tmp):
    return chain(geometry(), colors(), filters(), precision.cases(), recipes(tmp/'recipes.jsonl'))


def check(tmp, exe):
    data = (tmp/'full.out').read_bytes()
    counts, deltas = Counter(), Counter()
    pos = prefixes = channels = 0
    crops = sha256()
    for i, case in enumerate(suite(tmp)):
        label = 'chain' if case.label.startswith('chain-') else case.label
        counts[label] += 1
        if case.layout == 3:
            pos = converted(case, data, pos)
            continue
        h, w, b = case.src.shape
        previous = case.src
        for j, (op, need) in enumerate(zip(case.steps or [(1, 0)], cost(case), strict=True)):
            try:
                info = struct.unpack_from('<8q', data, pos)
                assert info == need, (info, need)
                W, H = info[:2]
                pos += 64
                actual = np.frombuffer(data, 'u1', W*H*b, pos).reshape(H, W, b)
                pos += actual.size
                expected = oracle.apply(previous, op, case.front, case.linear)
                differences = compare(case, op, actual, expected, previous)
                if differences:
                    deltas[label] += differences
                if label == 'grid':
                    assert sha256(actual.tobytes()).hexdigest() == DIGESTS[op[-1]]
                if label == 'crop':
                    crops.update(actual.tobytes())
                if label == 'mid':
                    assert actual.item() == (188 if case.linear else 128)
                if label == 'half':
                    assert actual[0, 3].tolist() == ([255, 1] if case.src[0, 0, 1] == 5 else [0, 0])
                if label == 'red25':
                    assert actual[1, 1, 0] == 25
                if label == 'halo':
                    assert actual[0, 0].tolist() == [0, 0, 255, 128]
                if label == 'red':
                    assert actual[0, 0, 0] == (127 if case.linear else 54)
                if label == 'crop-blur' and j == 1:
                    early = actual
                if label == 'blur-crop' and j == 1:
                    assert not np.array_equal(early, actual)
                if label in ('right-4', 'invert-2') and j+1 == len(case.steps):
                    assert np.array_equal(actual, case.src)
                prefixes += 1
                channels += actual.size
                previous = actual
            except Exception as error:
                print('Primer caso divergente', i, j, case.describe(), error, flush=True)
                replay(tmp, exe, case, i, j, error)
                raise
    assert pos == len(data)
    assert crops.hexdigest() == '43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42'
    assert counts['chain'] == 2048 and counts['axis'] == 10240 and counts['crop'] == 320
    return dict(cases=sum(counts.values()), prefixes=prefixes, channels=channels, counts=counts, one=deltas,
                input=sha256((tmp/'full.bin').read_bytes()).hexdigest(), output=sha256(data).hexdigest(),
                recipes=sha256((tmp/'recipes.jsonl').read_bytes()).hexdigest())


def verify(tmp, exe):
    serialize(tmp/'full', suite(tmp))
    subprocess.run([exe, 'file', tmp/'full'], check=True, timeout=120)
    total = oracle.prepare_math(tmp, suite(tmp))
    precision.verify(tmp)
    result = dict(**check(tmp, exe), std_math_entries=total)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    (tmp/'corpus.json').write_text(json.dumps(result, indent=2)+'\n')
    return result
