"""Control previo de todos los respaldos, incluidas las cuatro etapas intermedias de h."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from design import ROOT, JOBS, OUTPUT, costs, digest, require
from record import output

sys.path.insert(0, str(ROOT/'tests/transform'))
from cases import K, Case, pattern
import oracle

PILOT = {
    'r': 'e8b8b2f97f62824f061011924bf193d769f2ce7f138e636d220528bd103f0457',
    'g': '6dc27dbda72afe6956b5d50bb9549615cb7cdb4eae212c2cae78f152cbdb2f20',
    'b': 'd04559858f31a8dfbb3b6390ed6bc8e73850c68f6b6d277263491137f9c0c0bc',
}


def invert(a):
    b = a.copy()
    b[..., :3] = 255-a[..., :3]
    return b


def double(src):
    image = src.astype('i2')
    for axis in (0, 1):
        base = np.arange(2*image.shape[axis])
        nxt = np.clip(base//2 + 2*(base%2)-1, 0, image.shape[axis]-1)
        image = 3*np.take(image, base//2, axis)+np.take(image, nxt, axis)
    return ((image+8)//16).astype('u1')


def rust_over(background, layer):
    """Modelo adicional de la cuantización de Blend en image 0.25.10."""
    bg, fg = (x.astype('f4')/255 for x in (background, layer))
    a, b = bg[..., 3:], fg[..., 3:]
    cov = a+b-a*b
    mass = fg[..., :3]*b+(bg[..., :3]*a)*(1-b)
    result = np.concatenate((mass/np.where(cov == 0, 1, cov), cov), axis=2)
    return np.where(b == 0, background, np.where(b == 1, layer, (result*255).astype('u1')))


def backing(image, key, dest=False):
    if key != 'c':
        return image.tobytes()
    h, w, b = image.shape
    prefix, gap = (5, 13) if dest else (3, 11)
    raw = bytearray([173])*(prefix+h*w*b+gap*(h-1)+7)
    np.ndarray(image.shape, 'u1', buffer=raw, offset=prefix, strides=(w*b+gap, b, 1))[:] = image
    return bytes(raw)


def answer(key, src, layer):
    extras = {}
    if key == 'r':
        dst = np.rot90(src, -1)
    elif key == 'g':
        dst = src.repeat(4, 0).repeat(4, 1)
    elif key == 'b':
        dst = double(src)
    elif key == 'c':
        dst = src[179:899, 319:1599]
    elif key == 'a':
        total = src.reshape(270, 4, 480, 4, 1).sum(axis=(1, 3), dtype='i4')
        dst = ((total+8)//16).astype('u1')
    elif key == 'i':
        dst = invert(src)
    elif key in ('p', 'h'):
        bg = src
        if key == 'h':
            extras['step1'] = np.rot90(src, -1)
            extras['step2'] = extras['step1'][96:288, 128:384]
            extras['step3'] = bg = extras['step2'].repeat(2, 0).repeat(2, 1)
        dst = oracle.over(bg, layer, 0, 0, 255)
        if key == 'h':
            extras['step4'] = dst
            dst = invert(dst)
    elif key in ('k', 'u', 'q'):
        op = {'k': (8, *K, 1), 'u': (9, 3, 1., 1), 'q': (10, 3, 1., .5, 1)}[key]
        dst = oracle.blur(src, op, False)
    elif key == 't':
        planes = (src.astype('f8')*float(np.float32(1/255))).astype('<f4').transpose(2, 0, 1)
        dst = planes.view('<u4')
    elif key == 'x':
        dst = oracle.sample(src, (3, 17., 1, 1, 2), False)
    elif key == 'z':
        dst = oracle.sample(src, (2, 321, 181, 4), True)
    else:
        raise ValueError(key)
    return dst, extras


def compare(expected, actual, limit, tensor=False):
    diff = np.abs(actual.astype('i8' if tensor else 'i2')-expected)
    axes = (1, 2) if tensor else (0, 1)
    maxima = diff.max(axis=axes).tolist()
    count = np.count_nonzero(diff, axis=axes).tolist()
    require(max(maxima) <= limit, ('Diferencia excesiva', count, maxima, limit))
    return dict(max=maxima, count=count, limit=limit, values=int(expected.size))


def storage(key, engine, src, dst, layer, fields):
    sizes = dict(src=len(src), out=0 if key == 'i' else len(dst)//(4 if key == 't' else 1),
                 layer=len(layer))
    for name, n in sizes.items():
        require(fields[name+'_cap'] >= fields[name+'_len'] == n, (key, engine, name, fields, n))
    for name in ('first', 'second', 'values'):
        use = engine == 'N' and JOBS[key].mode == 'into'
        require(fields[name] == (costs(key)[name] if use else 0), (key, engine, name, fields))
    require(not fields['reallocated'], (key, engine, fields))
    return {k: fields[k] for k in OUTPUT[4:]}


def check_one(tmp, exe, key, engine, src, layer, expected, extras):
    j = JOBS[key]
    run = subprocess.run([exe, key, str(j.n), 'check'], cwd=tmp, check=True,
                         capture_output=True, text=True, timeout=20)
    require(not run.stderr, run.stderr)
    fields = output(run.stdout)
    raw_src, raw_layer = backing(src, key), layer.tobytes() if layer is not None else b''
    if key == 'i':
        actual = np.fromfile(tmp/'ws', dtype='u1').reshape(expected.shape)
    elif key == 'c':
        actual = np.ndarray(expected.shape, 'u1', buffer=(tmp/'fd').read_bytes(),
                            offset=5, strides=(2573, 2, 1))
    else:
        actual = np.fromfile(tmp/'fd', dtype=expected.dtype).reshape(expected.shape)
    dims = (j.b, j.height, j.width) if key == 't' else (j.height, j.width, j.b)
    require(dims == expected.shape, (dims, expected.shape))
    tolerance = int(key in 'kuqz' or engine != 'N' and key in 'aph')
    stats = compare(expected, actual, tolerance, key == 't')
    steps = {}
    for name, wanted in extras.items():
        value = np.fromfile(tmp/name, dtype='u1').reshape(wanted.shape)
        steps[name] = compare(wanted, value, int(engine == 'R' and name == 'step4'))
        steps[name]['sha256'] = digest(tmp/name)
    if key == 'h':
        require(np.array_equal(actual, invert(value)), 'La inversión de h debe ser exacta')
    if key in ('p', 'h') and engine == 'R':
        ext = rust_over(extras.get('step3', src), layer)
        require(np.array_equal(invert(ext) if key == 'h' else ext, actual), 'Cuantización de overlay')
    raw_dst = backing(actual, key, True)
    if key in PILOT:
        require(sha256(raw_dst).hexdigest() == PILOT[key], key)
    blobs = {}
    for phase in ('w', 'f'):
        blobs[phase+'s'] = raw_dst if key == 'i' and phase == 'w' else raw_src
        if key != 'i':
            blobs[phase+'d'] = raw_dst
        if raw_layer:
            blobs[phase+'l'] = raw_layer
    require({p.name for p in tmp.iterdir()} == set(blobs) | set(steps), 'Respaldos ausentes o adicionales')
    for name, expected_bytes in blobs.items():
        require((tmp/name).read_bytes() == expected_bytes, (key, engine, name))
    flat = actual.ravel()
    def sample(i):
        a = src.ravel() if key == 'i' and i%2 else flat
        return int(a[(31*i+7)%a.size])
    sums = {str(n): sum(map(sample, range(n))) for n in (j.n, 2*j.n)}
    require(fields['warm'] == int(flat[0]) and fields['cycles'] == j.n
            and fields['sum'] == sums[str(j.n)] and fields['inner_ns'] > 0, (fields, sums))
    if key == 'i':
        require(sums == {'4': 539, '8': 1108}, sums)
    capacities = storage(key, engine, raw_src, raw_dst, raw_layer, fields)
    return dict(stats=stats, steps=steps, storage=capacities, warm=int(flat[0]), sums=sums,
                sha256={name: digest(tmp/name) for name in blobs})


def verify(folder):
    with TemporaryDirectory(dir=folder) as path:
        oracle.prepare_math(Path(path), [Case('weights', pattern(257, 129, 4),
                                             [(9, 3, 1., 1), (2, 321, 181, 4)])])
    report = {}
    for key, j in JOBS.items():
        src = pattern(j.w, j.h, j.b)
        layer = pattern(512, 384, 4, layer=True) if key in ('p', 'h') else None
        dst, extras = answer(key, src, layer)
        for engine in j.engines:
            with TemporaryDirectory(dir=folder) as path:
                row = check_one(Path(path), folder/engine, key, engine, src, layer, dst, extras)
                report[key+engine] = row
                print(key+engine, row['stats'], flush=True)
    require(len(report) == 29, 'Rutas ausentes')
    return report


if __name__ == '__main__':
    path = Path(sys.argv[1]).resolve()
    results = verify(path)
    (path/'check.json').write_text(json.dumps(results, indent=2)+'\n')
