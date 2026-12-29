"""Calendario cerrado, contratos observables y cálculo independiente de presupuestos."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import permutations
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REVISION = '4badaa41d921902731fe644de9a8f8d27aefe680'
PLAN = '1ee8d863335be332b2e2c7d72ebb9cd02e497fb1233230610e10e818672b23bb'
WARM = '80f456bf8b1f65a53958350610c89e774216f1ce20dc6339bd5ae30372a6f984'
MEASURED = '6a05677f4106efdcb522fafcbaddbfc62082a6c77f89a9c4018c89761a5bc4f0'
THREADS = {'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'RAYON_NUM_THREADS': '1'}
OUTPUT = ('cycles', 'inner_ns', 'warm', 'sum', 'src_len', 'src_cap', 'layer_len', 'layer_cap',
          'out_len', 'out_cap', 'first', 'second', 'values', 'reallocated')
MARKS = 'ABPWESF'
METRICS = ('Rss', 'Anonymous', 'Swap')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Job:
    n: int
    engines: str
    w: int
    h: int
    b: int
    width: int
    height: int
    mode: str

    @property
    def pixels(self):
        return self.width*self.height


JOBS = {
    'r': Job(4, 'NRO', 1024, 768, 4, 768, 1024, 'new'),
    'g': Job(8, 'NRO', 320, 180, 1, 1280, 720, 'new'),
    'b': Job(4, 'NRO', 512, 384, 3, 1024, 768, 'new'),
    'c': Job(16, 'NO', 1920, 1080, 2, 1280, 720, 'into'),
    'a': Job(8, 'NO', 1920, 1080, 1, 480, 270, 'into'),
    'p': Job(4, 'NR', 512, 384, 4, 512, 384, 'new'),
    'i': Job(4, 'NR', 1920, 1080, 4, 1920, 1080, 'local'),
    'k': Job(4, 'NO', 1024, 768, 3, 1024, 768, 'into'),
    'u': Job(2, 'NO', 1280, 720, 1, 1280, 720, 'into'),
    'q': Job(2, 'NO', 1280, 720, 1, 1280, 720, 'new'),
    't': Job(8, 'NO', 640, 480, 3, 640, 480, 'into'),
    'h': Job(2, 'NR', 384, 512, 4, 512, 384, 'new'),
    'x': Job(4, 'N', 257, 129, 2, 284, 199, 'into'),
    'z': Job(2, 'N', 257, 129, 4, 321, 181, 'new'),
}


def costs(key):
    j = JOBS[key]
    a = b = f = 0
    src, output = j.w*j.h*j.b, j.pixels*j.b
    layer = 512*384*4 if key in ('h', 'p') else 0
    work = j.pixels*{'b': 4, 'a': 25, 'p': 2, 'k': 9, 'x': 4, 'z': 36}.get(key, 1)
    if key == 'c':
        src += (j.h-1)*11
        output += (j.height-1)*13
    if key == 'h':
        a = b = 512*384*4
        work = j.w*j.h+256*192+4*j.pixels
    if key in ('u', 'q'):
        f = 7*(j.w+1)
        work = 7*j.w*(2*j.h+6)+j.pixels*(key == 'q')
    if key == 't':
        output *= 4
    if key == 'i':
        output = 0
    scratch = a+b+8*f
    return dict(work=work, scratch=scratch, live=src+layer+scratch+output,
                first=a, second=b, values=f, pixels=j.pixels)


def schedule():
    groups = {}
    for j, (key, job) in enumerate(JOBS.items()):
        e = job.engines
        orders = [(f, ''.join(p)) for f in (1, 2) for p in permutations(e)]*(6//math.factorial(len(e)))
        random.Random(9200+j).shuffle(orders)
        groups[key] = [(1, e), (2, e[::-1]), *orders]
    for r in range(14):
        rows = list(JOBS)
        random.Random(9300+r).shuffle(rows)
        for key in rows:
            factor, engines = groups[key][r]
            for engine in engines:
                yield r, key, engine, factor*JOBS[key].n


def manifest():
    rows = list(schedule())
    text = [','.join(map(str, row))+'\n' for row in rows]
    for values, expected in [(text, PLAN), (text[:58], WARM), (text[58:], MEASURED)]:
        require(sha256(''.join(values).encode('ascii')).hexdigest() == expected, 'Calendario incorrecto')
    require(len(set(rows)) == 406 and sum(row[-1] for row in rows) == 3234, 'Número de ejecuciones')
    require(sum(row[-1] for row in rows[58:]) == 2772, 'Número de ciclos')
    return ''.join(text).encode('ascii')


def sources():
    paths = [*ROOT.glob('*.n'), ROOT/'nexo.toml', ROOT/'bench/launch.c', ROOT/'docs/propuesta-02.md',
             ROOT/'tests/requirements.txt', ROOT/'bench/rust/Cargo.lock',
             *(ROOT/'tests/transform'/name for name in ['cases.py', 'oracle.py', 'numeric.n.txt'])]
    for folder in (HERE/'rust', HERE/'nexo'):
        paths += [p for p in folder.rglob('*') if p.is_file() and 'target' not in p.parts]
    paths += [*HERE.glob('*.py'), HERE/'opencv.cpp']
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}


if __name__ == '__main__':
    sys.stdout.buffer.write(manifest())
