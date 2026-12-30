"""Plan por parejas y protocolo común a los tres consumidores de Nexo.Image."""
from dataclasses import dataclass, asdict
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from random import Random
import re
import sys

from origin import HERE, line, require

IMAGE = HERE.parent
MARKS = 'ABPWESF'
WAIT = 20_000_000
PAGE = {'A': ('A3', 16599626), 'T': ('Tc', 6011638), 'F': ('Ff', 3145728)}
FOLDERS = {'A': 'bench/nexo', 'T': 'bench/transform/nexo', 'F': 'codecs/bench/nexo'}
ORDER = '1a71fa289fac0c6b307c52463b6392ba8f9844c334d6f73172e528cc59443523'
CLOCKS = ('cpu_start', 'wall_start', 'wall_end', 'cpu_end')
FIELDS = {'A': ('sum', 'src_len', 'src_cap', 'out_len', 'out_cap'),
          'T': ('warm', 'sum', 'src_len', 'src_cap', 'layer_len', 'layer_cap', 'out_len',
                'out_cap', 'first', 'second', 'values', 'reallocated'),
          'F': ('warm', 'sum', 'in_len', 'in_cap', 'warm_len', 'warm_cap', 'out_len',
                'out_cap', 'guard')}


def load(name, path):
    spec = spec_from_file_location(name, path)
    mod = module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


spec = load('storage_spec', IMAGE/'bench/spec.py')
reference = load('storage_reference', IMAGE/'bench/reference.py')
transform = load('transform_design', IMAGE/'bench/transform/design.py')
formats = load('codecs_design', IMAGE/'codecs/bench/design.py')
STORAGE = (
    (spec.Job(0, 0, 0, 0, 0), 1024), (spec.Job(6, 1, 2, 1, 1), 16),
    (spec.Job(9, 2, 1, 1, 1), 128), (spec.Job(11, 3, 2, 1, 0), 16),
    (spec.Job(13, 3, 3, 0, 0), 1), (spec.Job(14, 2, 2, 0, 0), 1024),
    (spec.Job(9, 0, 2, 0, 0), 2), (spec.Job(9, 1, 1, 1, 1), 128),
    (spec.Job(4, 3, 2, 1, 1), 2),
)


@dataclass(frozen=True)
class Job:
    name: str
    n0: int
    per_cycle: int
    pixels: int
    raster: int
    file: int


JOBS = {**{'A'+str(i): Job(str(j), n, j.per_cycle, j.area, j.active, 0)
           for i, (j, n) in enumerate(STORAGE)},
        **{'T'+k: Job(k, j.n, 1, j.pixels, j.pixels*j.b*(4 if k == 't' else 1), 0)
           for k, j in transform.JOBS.items()},
        **{'F'+k: Job(k, j.n, 1, j.pixels, j.raster, j.file) for k, j in formats.JOBS.items()}}
ALL = list(JOBS)
require(''.join(ALL) == 'A0A1A2A3A4A5A6A7A8TrTgTbTcTaTpTiTkTuTqTtThTxTzFaFbFcFdFeFfFgFhFiFjFkFl',
        'Orden de trabajos')


def seconds(key):
    return 10 if key[0] == 'A' else 20


def args(key, n, r):
    if key[0] == 'A':
        job = STORAGE[int(key[1])][0]
        mode = 'correccion' if r in (-2, 0) else 'comun'
        return spec.Route(job, 'nexo').command(Path('.'), mode, n, reference.cycle(job))[1:]
    if key[0] == 'T':
        return [key[1], str(n), 'check' if r == -2 else 'measure']
    return formats.arguments(key[1], n, Path('<bin>'))


def parse(key, text):
    fields = ('cycles', *CLOCKS, *FIELDS[key[0]])
    require(re.fullmatch(r'\d+( \d+){'+str(len(fields)-1)+r'}\n', text), text)
    return dict(zip(fields, map(int, text.split()), strict=True))


def semantic(key, observed):
    return {f: observed[f] for f in ('cycles', *FIELDS[key[0]])}


def schedule():
    choices = {}
    for j, key in enumerate(ALL):
        steps = [(1, 0), (2, 1)]
        for half in range(2):
            block = [(s, o) for s in (1, 2) for o in (0, 1)]*3
            Random(73000+100*half+j).shuffle(block)
            steps += block
        choices[key] = steps
    result = []
    for r in range(26):
        keys = ALL.copy()
        Random(74000+r).shuffle(keys)
        result.extend((r, key, *choices[key][r]) for key in keys)
    data = ''.join(f'{r},{ALL.index(key)},{s},{o}\n' for r, key, s, o in result)
    require(len(result) == 910 and sha256(data.encode()).hexdigest() == ORDER, 'Calendario')
    return result


def subset(active):
    require(active == [k for k in ALL if k in active] and active, 'Selección inválida')
    for key in active:
        require(PAGE[key[0]][0] in active, 'Falta el control de páginas')
    return active


def calibration(pilots, active):
    require(len(pilots) == 2*len(active), 'Pilotos')
    result = {}
    for key, a, b in zip(subset(active), pilots[::2], pilots[1::2], strict=True):
        require(a['key'] == b['key'] == key and (a['side'], b['side']) == ('L', 'R'), key)
        n = JOBS[key].n0
        t = min(x['signals']['F']['cpu_in'] - x['signals']['S']['cpu_out'] for x in (a, b))
        require(t > 0, 'CPU exterior no positiva en la calibración')
        factor = min(8192//n, max(1, (80000000+t-1)//t))
        result[key] = dict(n0=n, n=n*factor, factor=factor, minimum_ns=t)
    return result


def plan(active, calibration=None):
    active = subset(active)
    rows = []
    pairs = schedule() if calibration else [(-1, k, 1, 0) for k in active]
    for r, key, scale, order in pairs:
        if key not in active:
            continue
        job = JOBS[key]
        n = job.n0 if calibration is None else calibration[key]['n']*scale
        require(type(n) is int and 1 <= n <= 16384 and (key != 'Ti' or n%2 == 0), key)
        for side in ('RL' if order else 'LR'):
            rows.append(dict(index=len(rows), key=key, round=r, order=order, scale=scale,
                             j=ALL.index(key), side=side, cycles=n, operations=n*job.per_cycle,
                             discard=r < 2, args=args(key, n, r), seconds=seconds(key)))
    return rows


def calendar(active, calibrated):
    rows = plan(active, calibrated)
    return dict(jobs={k: asdict(JOBS[k]) for k in active}, selected=active,
                calibration=calibrated, order=ORDER, plan=rows,
                sha256=sha256(b''.join(map(line, rows))).hexdigest())
