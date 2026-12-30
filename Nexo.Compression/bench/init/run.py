"""Cronometra lotes en serie. No usa el ejecutable instrumentado de auditoría."""
import argparse
import csv
import datetime
from fractions import Fraction
from itertools import permutations
import json
import os
from pathlib import Path
import platform
import random
import resource
import shutil
from statistics import median
import subprocess

from prepare import HERE, ROOT, ROUTES, digest, dump, sha, text

SEED = 0x1951c3
TARGET = 250_000_000
ENV = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}
FIELDS = 'round order case route ns calls used made steps fnv probe rss_kib control_kib'.split()


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')


def plan(keys, replica):
    routes = list(permutations(ROUTES))
    for r in range(9):
        ids = sorted(keys)
        cases = ids.copy()
        random.Random(SEED + 1000 * replica + r).shuffle(cases)
        order = 0
        for key in cases:
            for name in routes[(ids.index(key) + r + replica) % 6]:
                yield r, order, key, name
                order += 1


def alarms(rows):
    counts = {(r['round'], r['case'], r['route']): Fraction(r['ns'], r['calls'])
              for r in rows if r['round'] >= 2}
    return {(key, upper, lower) for key in {r['case'] for r in rows}
            for lower, upper in zip(ROUTES, ROUTES[1:])
            if median(counts[i, key, upper] / counts[i, key, lower] for i in range(2, 9)) > Fraction(11, 10)}


def worker(work, route, key, case, target, binary='worker'):
    exe = work / route / binary
    args = [work / 'launch', exe, *key.split('-'), str(target), str(case['made']), str(case['fnv'])]
    result = subprocess.run(args, cwd=work / 'current', env=ENV, text=True, capture_output=True, timeout=30)
    if result.returncode or result.stderr:
        raise RuntimeError((args, result.returncode, result.stderr))
    stats = list(map(int, result.stdout.split()))
    ns, calls, used, made, steps, fnv, probe, rss = stats
    assert rss > 0
    if target < 0:
        assert stats[:-1] == [0, 0, case['used'], 0 if key.endswith('create') else 4096, 0, 0, 0]
    else:
        assert ns >= target and calls > 0
        assert [used, made, steps, fnv] == [case[f] for f in ('used', 'made', 'steps', 'fnv')]
        assert probe == (fnv + steps) * calls & 0xffffffff
    return stats


def select(work, key):
    dst = work / 'current/input'
    dst.unlink(missing_ok=True)
    os.link(work / 'inputs' / key, dst)


def series(work, cases, replica):
    rows = []
    path = work / 'results' / ('replica.tsv' if replica else 'samples.tsv')
    with path.open('x') as file:
        table = csv.DictWriter(file, fieldnames=FIELDS, delimiter='\t', lineterminator='\n')
        table.writeheader()
        for r, i, key, route in plan(cases, replica):
            if i == 0:
                print(stamp(), 'réplica' if replica else 'principal', r, flush=True)
            select(work, key)
            control = worker(work, route, key, cases[key], -1)[-1]
            stats = worker(work, route, key, cases[key], TARGET)
            row = dict(zip(FIELDS, (r, i, key, route, *stats, control), strict=True))
            table.writerow(row)
            file.flush()
            rows.append(row)
    return alarms(rows)


def profile(work, cases):
    # La compilación con gprof va aparte y solo se activa para ternas señaladas.
    target = 500_000_000
    destination = work / 'results/profile'
    destination.mkdir()
    for route in ROUTES:
        folder = work / route
        text('gcc', '-O2', '-std=gnu11', '-pg', 'worker.c', '-lm', '-pthread', '-o', 'profile', cwd=folder)
        for key in sorted(cases):
            select(work, key)
            result = worker(work, route, key, cases[key], target, 'profile')
            output = text('gprof', '-b', '-p', folder / 'profile', work / 'current/gmon.out')
            assert 'Flat profile:' in output
            lines = [' '.join(map(str, result)), *(line.rstrip() for line in output.splitlines())]
            (destination / f'{key}-{route}.txt').write_text('\n'.join(lines) + '\n')


def validate(work, cases, info):
    assert text('nexo', 'version', '--verbose') == info['compiler']
    assert digest(shutil.which('nexo')) == info['nexo_sha']
    assert digest(work / 'launch') == info['launch_sha']
    for filename, value in info['sources'].items():
        assert digest(ROOT / filename) == value, filename
    for route, hashes in info['workers'].items():
        for name, value in hashes.items():
            assert digest(work / route / name) == value, name
    for key, case in cases.items():
        assert digest(work / 'inputs' / key) == case['input_sha']


def environment(work, cpu, info):
    head = text('git', 'rev-parse', 'HEAD')
    files = dict(info['sources'], **{'bench/init/run.py': digest(HERE / 'run.py')})
    for name, expected in files.items():
        data = subprocess.check_output(['git', 'show', f'{head}:{ROOT.name}/{name}'], cwd=ROOT)
        assert sha(data) == expected, name
    assert resource.getrlimit(resource.RLIMIT_AS)[0] == resource.RLIM_INFINITY
    assert os.sched_getaffinity(0) == {cpu}
    stanza = Path('/proc/cpuinfo').read_text().split('\n\n')[0]
    fields = {k.strip(): v.strip() for k, v in (line.split(':', 1) for line in stanza.splitlines() if ':' in line)}
    cg = Path('/sys/fs/cgroup')
    return dict(revision=head, run_sha=files['bench/init/run.py'], platform=platform.platform(),
                machine=platform.machine(), cpu=fields['model name'], flags=fields['flags'], affinity=cpu,
                cpu_max=(cg / 'cpu.max').read_text().strip(), memory_max=(cg / 'memory.max').read_text().strip(),
                env=ENV, target_ns=TARGET, seed=SEED, warm=2, rounds=7, started=stamp(),
                launch_rss_kib=int(text(work / 'launch', work / 'launch', 'empty')))


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--cpu', type=int, required=True)
    parser.add_argument('--check', action='store_true', help='Solo comprueba huellas y procesos de control')
    args = parser.parse_args()
    work = args.work.resolve()
    assert args.cpu in os.sched_getaffinity(0)
    os.sched_setaffinity(0, {args.cpu})
    results = work / 'results'
    info = json.loads((results / 'build.json').read_text())
    cases = json.loads((results / 'cases.json').read_text())
    validate(work, cases, info)
    (work / 'current').mkdir(exist_ok=True)
    if args.check:
        for key, case in cases.items():
            select(work, key)
            for route in ROUTES:
                worker(work, route, key, case, -1)
        print('27 controles de proceso sin cronometraje')
        return
    assert not (results / 'system.json').exists()
    system = environment(work, args.cpu, info)
    dump(results / 'system.json', system)
    first = alarms_seen = series(work, cases, 0)
    if first:
        affected = {key: cases[key] for key, _, _ in first}
        print('Repetir y perfilar', sorted(first), flush=True)
        second = series(work, affected, 1)
        alarms_seen = first & second
        profile(work, affected)
    system.update(finished=stamp(), flagged=sorted(first), persistent=sorted(alarms_seen))
    dump(results / 'system.json', system)
    if alarms_seen:
        raise SystemExit(f'Regresión reproducida en {sorted(alarms_seen)}')
    print('Sin regresión reproducida > 10 %')


if __name__ == '__main__':
    main()
