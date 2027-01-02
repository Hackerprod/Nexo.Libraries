"""Predice los respaldos antes de cronometrar. La validación se repite en n y 2n."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from jobs import (ALL, JOBS, MARKS, STORAGE, args, formats, load, parse, reference, seconds,
                  semantic, subset, transform)
from origin import activate, check, digest, inventory, line, read, require, signature, write
from instrument import recheck


def expected_storage(key, n):
    job = STORAGE[int(key[1])][0]
    a, b = reference.final_bytes(job)
    sizes = dict(src_len=len(a), src_cap=len(a), out_len=len(b), out_cap=len(b))
    require((len(a), len(b)) == (job.shape(False)[3], job.shape(True)[3]), key)
    return {'src.bin': a, 'dst.bin': b}, dict(cycles=n, sum=n*reference.cycle(job), **sizes), {}


def expected_format(folder, key, n):
    j = formats.JOBS[key[1]]
    src = (folder/j.path).read_bytes()
    wire = ('l.bin' if key == 'Fl' else j.base+('.bin' if j.write else '.raw'))
    dst = (folder/wire).read_bytes()
    require((len(src), len(dst)) == (j.source, j.output), key)
    def value(i):
        return dst[(31*i+7)%len(dst)]
    def total(count):
        return sum(value(i) for i in range(count))
    require((value(0), total(j.n), total(2*j.n)) == j.sums, key)
    cap = j.output+2*j.guard
    sizes = dict(in_len=j.source, in_cap=j.source, out_len=j.output, out_cap=cap,
                 warm_len=j.output, warm_cap=cap, guard=j.guard)
    blobs = {phase+'.'+name: data for phase in 'wf' for name, data in (('src', src), ('out', dst))}
    return blobs, dict(cycles=n, warm=value(0), sum=total(n), **sizes), {}


def prepare_transform(image, folder):
    path = image/'bench/transform'
    sys.path.insert(0, str(path))
    model = load('transform_model', path/'model.py')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        model.oracle.prepare_math(Path(tmp), [model.Case('weights', model.pattern(257, 129, 4),
                                                [(9, 3, 1., 1), (2, 321, 181, 4)])])
    return model


def expected_transform(model, tmp, key, n):
    import numpy as np
    k = key[1]
    j = transform.JOBS[k]
    src = model.pattern(j.w, j.h, j.b)
    layer = model.pattern(512, 384, 4, layer=True) if k in 'ph' else None
    expected, steps = model.answer(k, src, layer)
    require(expected.shape == ((j.b, j.height, j.width) if k == 't' else (j.height, j.width, j.b)), k)
    if k == 'c':
        actual = np.ndarray(expected.shape, 'u1', buffer=(tmp/'fd').read_bytes(),
                            offset=5, strides=(2573, 2, 1))
    else:
        actual = np.fromfile(tmp/('ws' if k == 'i' else 'fd'), dtype=expected.dtype).reshape(expected.shape)
    stats = model.compare(expected, actual, int(k in 'kuqz'), k == 't')
    if k == 'z':
        require(np.array_equal(actual[..., 3] == 0, expected[..., 3] == 0), 'Cruce de cero')
    if k == 'h':
        require(np.array_equal(actual, model.invert(steps['step4'])), 'Inversión final')
    extra = {name: data.tobytes() for name, data in steps.items()}
    a = model.backing(src, k)
    b = model.backing(actual, k, True)
    top = layer.tobytes() if layer is not None else b''
    if k in model.PILOT:
        require(sha256(b).hexdigest() == model.PILOT[k], k)
    blobs = {}
    for phase in 'wf':
        blobs[phase+'s'] = b if k == 'i' and phase == 'w' else a
        if k != 'i':
            blobs[phase+'d'] = b
        if top:
            blobs[phase+'l'] = top
    # La suma se deriva de los bytes contrastados con el modelo en esta misma
    # ejecución. Guardar además la predicción del modelo y las diferencias.
    def sample(array):
        def value(i):
            values = src if k == 'i' and i%2 else array
            return int(values.flat[(31*i+7)%values.size])
        return sum(map(value, range(n)))
    out = 0 if k == 'i' else j.pixels*j.b
    need = transform.costs(k)
    workspace = {t: need[t] if j.mode == 'into' else 0 for t in ('first', 'second', 'values')}
    fields = dict(cycles=n, warm=int(actual.flat[0]), sum=sample(actual), src_len=len(a),
                  src_cap=len(a), out_len=out+(12+13*(j.height-1) if k == 'c' else 0),
                  layer_len=len(top), layer_cap=len(top), reallocated=0, **workspace)
    fields['out_cap'] = fields['out_len']
    if k == 'i':
        require(n%2 == 0 and (n not in (4, 8) or fields['sum'] == {4: 539, 8: 1108}[n]), 'Paridad')
    stats.update(model_sum=sample(expected), model_sha256=sha256(expected.tobytes()).hexdigest(),
                 steps={name: sha256(data).hexdigest() for name, data in extra.items()})
    return {**blobs, **extra}, fields, stats


def control(folder, key, n, model):
    bank = folder/'bank'
    cmd = [bank/key[0], *(v.replace('<bin>', str(bank)) for v in args(key, n, -2))]
    prefix = '' if key[0] == 'T' else ''.join(m+'\n' for m in MARKS)
    with tempfile.TemporaryDirectory(dir=folder) as t:
        tmp = Path(t)
        proc = sp.run(cmd, capture_output=True, text=True, cwd=tmp, input='GO\n'*7 if prefix else '',
                      timeout=seconds(key))
        require(proc.returncode == 0 and not proc.stderr and proc.stdout.startswith(prefix),
                (cmd, proc.returncode, proc.stdout, proc.stderr))
        fields = parse(key, proc.stdout[len(prefix):])
        if key[0] == 'A':
            data, expected, stats = expected_storage(key, n)
        elif key[0] == 'F':
            data, expected, stats = expected_format(bank/'data', key, n)
        else:
            data, expected, stats = expected_transform(model, tmp, key, n)
        require(semantic(key, fields) == expected, (key, fields, expected))
        require(fields['wall_end'] > fields['wall_start'] > 0 and
                fields['cpu_end'] >= fields['cpu_start'] > 0, fields)
        require({p.name for p in tmp.iterdir()} == set(data), 'Volcados extra o ausentes')
        for name, blob in data.items():
            require((tmp/name).read_bytes() == blob, (key, n, name))
        dumps = {k: digest(tmp/k) for k in data if not k.startswith('step')}
        return dict(report=expected, dumps=dumps, model=stats)


def run(folder, plan, keys):
    image = activate(folder)
    bank = recheck(folder)
    checks = {}
    if plan:
        data = read(plan)
        active = subset(data['selected'])
    else:
        active = subset(keys)
    model = prepare_transform(image, folder) if any(k[0] == 'T' for k in active) else None
    for key in active:
        n = data['calibration'][key]['n'] if plan else JOBS[key].n0
        controls = {str(t): control(folder, key, t, model) for t in ((n, 2*n) if plan else (n,))}
        checks[key] = controls
        print(key, n, signature(controls), flush=True)
    require(bank == recheck(folder), 'Construcción')
    check(folder)
    write(folder/('controls-'+signature(data)+'.json' if plan else 'pilots-'+signature(active)+'.json'), checks)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--calendar', type=Path)
    p.add_argument('--active', nargs='+', default=ALL)
    a = p.parse_args()
    run(a.folder.resolve(), a.calendar, a.active)
