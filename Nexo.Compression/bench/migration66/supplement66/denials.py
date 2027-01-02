#!/usr/bin/env python3
"""Capture every malloc event for the 44 checked pressure denial cases."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pressure-tsv', type=Path, action='append', required=True)
parser.add_argument('--worker', action='append', required=True, metavar='LABEL=PATH')
parser.add_argument('--floor', action='append', required=True, metavar='LABEL=INSTRUMENTED_KIB,PLAIN_KIB')
parser.add_argument('--observer', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--cpu', default='4')
a = parser.parse_args()
if len(a.worker) != 2 or len(a.floor) != 2:
    raise SystemExit('provide exactly two --worker and two --floor entries')
workers = {k: Path(v).resolve() for item in a.worker for k, v in [item.split('=', 1)]}
floors = {}
for item in a.floor:
    label, values = item.split('=', 1)
    observed, plain = values.split(',', 1)
    floors[label] = (int(observed), int(plain))
labels = {'bc58b9b', '66b077bf'}
if set(workers) != labels or set(floors) != labels or not a.observer.is_file():
    raise SystemExit('exactly bc58b9b and 66b077bf workers/floors and an observer are required')
output = a.output.resolve()
if output.exists():
    raise SystemExit(f'output directory must not exist; refusing to rewrite: {output}')
commands = {name: shutil.which(name) for name in ('taskset', 'strace', 'prlimit', 'env')}
if any(value is None for value in commands.values()):
    raise SystemExit('taskset, strace, prlimit, and env are required')
size_requests = {'D': [32768, 8672, 1024, 1328, 318], 'S': [32768, 32774], 'F': [65536, 131072, 524288, 32774]}
plans = []
table_paths = set()
for table in a.pressure_tsv:
    resolved = table.resolve()
    if resolved in table_paths:
        raise SystemExit(f'duplicate pressure TSV: {table}')
    table_paths.add(resolved)
    label = resolved.parent.name
    if label not in labels:
        raise SystemExit(f'pressure TSV parent directory must match a required worker label: {table}')
    with resolved.open(newline='') as handle:
        for row in csv.DictReader(handle, delimiter='\t'):
            if row['ruta'] == 'checked.worker':
                plans.append((label, row))
expected = {(label, state, client, slot)
            for label in labels
            for state, count in (('D', 5), ('S', 2), ('F', 4))
            for client in (0, 1)
            for slot in range(1, count + 1)}
actual = {(label, row['estado'], int(row['cliente']), int(row['lista'])) for label, row in plans}
if len(plans) != len(expected) or actual != expected:
    raise SystemExit(f'pressure tables must contain the exact 44 unique checked cells; got {len(plans)} rows, missing={sorted(expected - actual)}, extra={sorted(actual - expected)}')
output.mkdir(parents=True)
rows = []
for label, row in plans:
    state = row['estado']
    client = int(row['cliente'])
    slot = int(row['lista'])
    observed, plain = floors[label]
    limit = int(row['tope_KiB']) + observed - plain
    mode = state + ('+' if client else '!')
    stem = f'{label}-{state}-client{client}-slot{slot}'
    alloc, syscalls = output / f'{stem}.alloc', output / f'{stem}.syscalls'
    stdout, stderr = output / f'{stem}.stdout', output / f'{stem}.stderr'
    env = os.environ.copy()
    env.pop('LD_PRELOAD', None)
    env.pop('ALLOC_TRACE', None)
    env.update({'MODE': mode, 'MALLOC_ARENA_MAX': '1', 'MALLOC_MMAP_THRESHOLD_': '1', 'LC_ALL': 'C'})
    cmd = [commands['taskset'], '-c', a.cpu, commands['strace'], '-f', '-e',
           'trace=mmap,mremap,munmap,brk', '-o', str(syscalls), commands['prlimit'],
           f'--as={limit * 1024}', '--core=0', '--', commands['env'],
           f'LD_PRELOAD={a.observer.resolve()}', f'ALLOC_TRACE={alloc}', str(workers[label])]
    proc = subprocess.run(cmd, env=env, capture_output=True, timeout=20)
    stdout.write_bytes(proc.stdout)
    stderr.write_bytes(proc.stderr)
    events = alloc.read_text(errors='replace').splitlines() if alloc.exists() else []
    failed = [int(line.split()[2]) for line in events if line.startswith('X ')]
    wanted = size_requests[state][slot - 1]
    if proc.returncode != 0 or proc.stdout or failed != [wanted] * 8 or any(line.startswith('! ') for line in events):
        raise SystemExit(f'case failed {stem}: rc={proc.returncode}, failed_malloc={failed}, size={wanted}')
    rows.append({'case': stem, 'compiler': label, 'state': state, 'client': client, 'slot': slot,
                 'mode': mode, 'AS_limit_kib': limit, 'rc': proc.returncode,
                 'alloc_sha256': hashlib.sha256(alloc.read_bytes()).hexdigest(),
                 'syscall_sha256': hashlib.sha256(syscalls.read_bytes()).hexdigest(),
                 'stdout_sha256': hashlib.sha256(proc.stdout).hexdigest(),
                 'stderr_sha256': hashlib.sha256(proc.stderr).hexdigest()})
    print(f'{stem}: rc={proc.returncode}, 8 failed mallocs of {wanted} bytes', flush=True)
if len(rows) != 44:
    raise SystemExit(f'expected 44 checked denial children, got {len(rows)}')
(output / 'index.json').write_text(json.dumps(rows, sort_keys=True, indent=2) + '\n')
