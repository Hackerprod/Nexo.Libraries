"""Perfil aislado de los componentes y de las reservas del estado Nexo."""

import argparse
import csv
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import zlib

from corpus import collisions, corpus
from run import (ENV, HERE, ROOT, ROUNDS, SEED, TARGET, check_state, command, put,
                 read, require, sha, stamp, state_id)

CAPACITIES = {'reader': 44110, 'store': 65542, 'fast': 753670}
SIZES = {'reader': 504, 'store': 248, 'fast': 248}  # Nexo 0.9.0, x86-64
JOBS = [(mode, 'm0') for mode in CAPACITIES]
JOBS += [(mode, 'R') for mode in ('copy', 'adler', 'crc', 'fixed')]
JOBS += [('search', name) for name in 'ZRLPC']
CONTROL = ('name', 'data', 'repeat', 'initial', 'final', 'calls', 'read', 'made',
           'state', 'u8', 'u32', 'i64', 'rss')
SAMPLES = ('round', 'order', 'name', 'data', 'ns', 'calls', 'result', 'probe', 'rss')


def schedule(r):
    jobs = JOBS.copy()
    random.Random(SEED + 900 + r).shuffle(jobs)
    return jobs


def compile_profile(dest):
    for path in ('nexo.toml', 'engine.n', 'binary.n'):
        shutil.copy2(ROOT/path, dest/path)
    shutil.copytree(ROOT/'engine', dest/'engine')
    template = (HERE/'profile.n.in').read_text()
    require(template.count('// @compression') == 1, 'Plantilla del perfil')
    code = template.replace('// @compression', (ROOT/'compression.n').read_text().strip())
    (dest/'compression.n').write_text(code)
    command(['nexo', 'fmt', '.', '--check'], cwd=dest)
    command(['nexo', 'check'], cwd=dest)
    command(['nexo', 'build', '--no-hot', '-o', dest/'measure'], cwd=dest)
    return dest/'measure'


def run(launcher, exe, name, source, arg):
    result = subprocess.run([launcher, exe, name, source, str(arg)], env=ENV, text=True,
                            capture_output=True, timeout=120)
    require(result.returncode == 0 and not result.stderr, name, source, result.stderr[:1000])
    return list(map(int, result.stdout.split()))


def controls():
    for repeat in (8, 128):
        for data in 'ZR':
            for name in CAPACITIES:
                yield name, data, repeat


def verify_control(rows, name, data, repeat, counters):
    initial, final, calls, used, made, state, u8, u32, i64, rss = counters
    op = 'd' if name == 'reader' else 'c'
    variant = 'member' if name == 'reader' else '-'
    level = '-' if name == 'reader' else int(name == 'fast')
    case = rows[f'ram.{op}.gzip.{data}{repeat}.{variant}.nexo.{level}']
    require(initial == final == CAPACITIES[name], name, data, repeat, 'capacidad')
    require(state == SIZES[name] and [u8, u32, i64] == [1, 4, 8], name, counters, 'elementos')
    require((used, made) == (case['used'], case['made']) and
            calls >= (max(used, made)+65535)//65536 and rss > 0, name, counters, 'control')


def verify_sample(rows, plain, name, data, counters):
    ns, calls, result, probe, rss = counters
    require(ns >= TARGET and calls > 0 and rss > 0, name, data, counters)
    if name == 'copy':
        src = plain[data]
        n, left = divmod(calls, len(src))
        require(result == src[(calls-1) % len(src)] and
                probe == sum(src) * n + sum(src[:left]), name, counters)
        return
    require(result * calls == probe, name, data, counters)
    if name == 'search':
        phase = 'mensajes' if data == 'C' else 'memoria'
        row = rows[f'{phase}.c.raw.{data}.-.nexo.1']
        # En un flujo enteramente fijo se conoce el coste salvo el
        # relleno del último byte. Si se almacenó, el coste fijo fue mayor.
        size = (result+7)//8
        if row['blocks']['types'][0]:
            require(size >= row['compressed'], data, result, row['compressed'])
        else:
            require(size == row['compressed'], data, result, row['compressed'])
    else:
        expected = dict(CAPACITIES, crc=zlib.crc32(plain['R']), adler=zlib.adler32(plain['R']),
                        fixed=sum(plain['R']))
        require(result == expected[name], name, result, expected[name])


def inputs():
    return dict(corpus(), C=collisions(), m0=b'')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    cpu = read(work/'system.json')['affinity']
    os.sched_setaffinity(0, {cpu})
    rows = read(work/'cases.json')
    check_state(work, rows, cpu)
    require(not (work/'profile').exists(), 'Ya existe un perfil en esta carpeta')
    launcher = work/'bin/launch'
    plain = inputs()
    with tempfile.TemporaryDirectory(dir=work) as temp:
        dest = Path(temp)
        exe = compile_profile(dest)
        out = dest/'profile'
        out.mkdir()
        meta = dict(start=stamp(), cpu=cpu, seed=SEED, target=TARGET, rounds=ROUNDS,
                    identity=state_id(work), binary=sha(exe), template=sha(HERE/'profile.n.in'),
                    script=sha(HERE/'components.py'), root=sha(dest/'compression.n'))
        with (out/'capacity.tsv').open('w') as stream:
            table = csv.writer(stream, delimiter='\t', lineterminator='\n')
            table.writerow(CONTROL)
            for name, data, repeat in controls():
                source = work/'sources'/(data + '.gzip.member' if name == 'reader' else data)
                counters = run(launcher, exe, name, source, repeat)
                verify_control(rows, name, data, repeat, counters)
                table.writerow([name, data, repeat, *counters])
                print('Capacidad', name, data, repeat, counters, flush=True)
        with (out/'components.tsv').open('w') as stream:
            table = csv.writer(stream, delimiter='\t', lineterminator='\n')
            table.writerow(SAMPLES)
            for r in range(ROUNDS):
                for i, (name, data) in enumerate(schedule(r)):
                    source = work/'sources'/('R.raw.fixed' if name == 'fixed' else data)
                    counters = run(launcher, exe, name, source, TARGET)
                    verify_sample(rows, plain, name, data, counters)
                    table.writerow([r, i, name, data, *counters])
                print('Perfil', r+1, '/', ROUNDS, flush=True)
        put(out/'profile.json', dict(meta, end=stamp()))
        out.rename(work/'profile')


if __name__ == '__main__':
    main()
