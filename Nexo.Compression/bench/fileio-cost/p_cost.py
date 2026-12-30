"""Contabilidad de CPU separada del reloj de decisión, lectura dinámica de P con zlib."""
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

sys.path.insert(0, str(Path.cwd() / 'bench'))
import verify_fileio as bank

v = bank.v
HERE = Path(__file__).resolve().parent
KEY = 'archivos.d.zlib.P.dynamic.nexo.-'
ENV = {'LC_ALL': 'C', 'PATH': '/usr/bin:/bin', 'TZ': 'UTC'}
COMPILE = ['gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror']
TRACE = ['strace', '-f', '-qq', '-y', '-e', 'trace=newfstatat,statx,openat,read,write,close,rename,unlink,unlinkat']
USAGE = ['minflt', 'majflt', 'inblock', 'oublock', 'nvcsw', 'nivcsw']
PLAN = ['README.md', 'p_cost.py', 'replay.c']
REFERENCES = ['system.json', 'selection.json', 'main.jsonl', 'repeat.jsonl', 'profiles/index.json',
              'events.jsonl', 'alerts.json', 'again.json', 'replica.json']


def archive(path, data):
    assert not path.exists()
    path.write_text(json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + '\n')


def identity(folder, owner):
    system = bank.identity(folder, owner, full=False)
    case = bank.selection()[KEY]
    assert (case['chunk'], case['used'], case['made'], case['fmt'], case['level']) == (65536, 7039, 1049600, 1, 0)
    workers, logs = {}, {}
    for variant in 'VW':
        prefix = folder / 'preparation' / variant / 'report/B'
        workers[variant] = v.read(prefix / 'binaries.json')['bin/nexo-worker']
        logs[variant] = json.loads(gzip.decompress((prefix / 'traces.json.gz').read_bytes()))[KEY]
    assert workers['V'] != workers['W']
    setup = dict(owner=owner, key=KEY, machine=system['machine'], bank=system['bank'], workers=workers,
                 input=case['input_sha'], output=case['output_sha'], environment=ENV, compile=COMPILE,
                 trace=TRACE, reference={k: v.digest(folder / k) for k in REFERENCES},
                 plan={k: v.digest(HERE / k) for k in PLAN})
    return setup, logs


def batches():
    for r in range(8):
        for role in (('worker', 'replay') if r % 2 == 0 else ('replay', 'worker')):
            for variant in ('VW' if r // 2 % 2 == 0 else 'WV'):
                yield r, role, variant


def prepare(side, source, role):
    side.mkdir()
    os.link(source / 'P.zlib.dynamic', side / 'input')
    if role == 'replay':
        os.link(source / 'P', side / 'payload')
    assert not (side / 'output').exists()


def execute(args, side):
    with subprocess.Popen(args, cwd=side, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        pid, result, usage = os.wait4(proc.pid, 0)
        assert pid == proc.pid
        proc.returncode = os.waitstatus_to_exitcode(result)
        out, err = proc.communicate(timeout=10)
        assert proc.returncode == 0 and not err, (proc.returncode, err)
    data = {k: getattr(usage, 'ru_' + k) for k in USAGE}
    data.update(user_us=round(usage.ru_utime * 1e6), system_us=round(usage.ru_stime * 1e6))
    return dict(pid=pid, status=result, cpu=data, stdout=list(map(int, out.split())))


def read_trace(trace, side):
    events, metadata = [], []
    for row in trace.read_text().splitlines():
        line = re.sub(r'^\d+\s+', '', row.replace(str(side), '.'))
        if line.startswith(('newfstatat(', 'statx(')):
            name = re.search(r'"(input|output)"', line)
            if name:
                outcome = 'ENOENT' if ' = -1 ENOENT ' in line else 'OK' if line.endswith('= 0') else 'ERROR'
                metadata.append([name[1], outcome])
        elif '<./input>' in line or '<./output>' in line:
            events.append(line)
    assert '/workspace/' not in repr(events)
    return dict(events=events, metadata=metadata)


def validate(row, setup, expected, role, variant, reference, trace):
    answers = row['stdout']
    assert type(answers) is list and all(type(k) is int for k in answers)
    assert all(row[k] == expected[k] for k in expected)
    assert row['input'] == setup['input'] and row['output'] == setup['output']
    assert row['payload'] == (setup['output'] if role == 'replay' else None)
    opens = 19 if variant == 'V' else 2
    if role == 'worker':
        assert len(answers) == 9 and answers[2:] == [7039, 1049600, 2166136261, opens, 0, 0, 0]
        assert answers[0] >= (1 if trace else 250_000_000)
        count = answers[1]
        assert count > 0
    else:
        count = 1 if trace else 100
        assert answers == [count, 7039, 1049600, opens]
    if trace:
        assert count == 1
        assert row['events'] == reference
        assert row['metadata'] == [['output', 'ENOENT'], ['input', 'OK']] + [['output', 'OK']] * (opens - 2)
        assert Counter(x.split('(')[0] for x in row['events']) == {'openat': opens, 'read': 2, 'write': 17, 'close': opens}
    else:
        assert type(row['pid']) is int and row['pid'] > 0 and row['status'] == 0
        assert row['cpu'].keys() == set(USAGE) | {'system_us', 'user_us'}
        assert all(type(k) is int and k >= 0 for k in row['cpu'].values())
        assert row['cpu']['system_us'] + row['cpu']['user_us'] > 0
    return count


def collect(folder, dest, owner, work, raw):
    setup, traces = identity(folder, owner)
    assert os.sched_getaffinity(0) == {setup['machine']['affinity']}
    assert folder == work / 'evidence'
    assert not dest.exists() and not raw.exists()
    raw.mkdir()
    dest.mkdir()
    assets = work / 'assets/sources'
    assert v.digest(assets / 'P.zlib.dynamic') == setup['input']
    assert v.digest(assets / 'P') == setup['output']
    workers = {k: work / k / 'B/bin/nexo-worker' for k in 'VW'}
    assert {k: v.digest(path) for k, path in workers.items()} == setup['workers']
    replay = raw / 'replay'
    subprocess.run([*COMPILE, HERE / 'replay.c', '-o', replay], check=True, env=ENV)
    compiler = subprocess.check_output(['gcc', '--version'], text=True, env=ENV).splitlines()[0]
    assert compiler == setup['machine']['gcc']
    filesystem = subprocess.check_output(['stat', '-f', '-c', '%T', raw], text=True, env=ENV).strip()
    archive(dest / 'setup.json', dict(setup=setup, filesystem=filesystem, program=v.digest(replay)))
    queue = [(None, role, p) for role in ('worker', 'replay') for p in 'VW'] + list(batches())
    for index, (rep, role, variant) in enumerate(queue):
        side = raw / f'{index:02d}-{role}-{variant}'
        prepare(side, assets, role)
        trace = rep is None
        if role == 'worker':
            args = [workers[variant], 'file', '0', '1', '0', '65536', '1', '1049600', '1' if trace else '250000000', 'nexo']
        else:
            args = [replay, variant, '1' if trace else '100']
        request = dict(round=rep, variant=variant, role=role)
        result = dict(request)
        if trace:
            log = side / 'trace'
            proc = subprocess.run([*TRACE, '-o', log, *args], cwd=side, env=ENV, text=True, capture_output=True, timeout=15)
            assert proc.returncode == 0 and not proc.stderr, (proc.returncode, proc.stderr)
            result.update(read_trace(log, side), stdout=list(map(int, proc.stdout.split())))
        else:
            result.update(execute(args, side))
        result.update(input=v.digest(side / 'input'), output=v.digest(side / 'output'),
                      payload=v.digest(side / 'payload') if role == 'replay' else None)
        archive(dest / f'{index:02d}.json', result)
        validate(result, setup, request, role, variant, traces[variant], trace)
        assert not (side / 'output.part').exists()
        (side / 'output').unlink()
        (side / "input").unlink()
        if role == "replay":
            (side / "payload").unlink()
        print(index + 1, '/', len(queue), role, variant, flush=True)
    assert identity(folder, owner)[0] == setup


def read(folder, owner, dest, write):
    data, reference = identity(folder, owner)
    meta = v.read(dest / 'setup.json')
    bank.exact(meta['setup'], data)
    assert re.fullmatch('[0-9a-f]{64}', meta['program']) and meta['filesystem']
    ids = [(None, role, p) for role in ('worker', 'replay') for p in 'VW']
    roles = ['worker', 'replay']
    for rep in range(8):
        for role in roles[::1 if rep % 2 == 0 else -1]:
            for p in ['VW', 'VW', 'WV', 'WV'][rep % 4]:
                ids.append((rep, role, p))
    assert len(ids) == 36
    expected = {f'{i:02d}.json' for i in range(len(ids))} | {'setup.json', 'cpu.tsv', 'pairs.tsv', 'SHA256SUMS'}
    groups, rates, paired = [], {}, []
    fields = ['user_us', 'system_us', *USAGE]
    for index, (rep, role, variant) in enumerate(ids):
        row = v.read(dest / f'{index:02d}.json')
        tag = dict(round=rep, variant=variant, role=role)
        count = validate(row, data, tag, role, variant, reference[variant], rep is None)
        if rep is None:
            continue
        values = [Fraction(row['cpu'][name], count) for name in fields]
        groups.append([rep, role, variant, row['pid'], count, *values])
        rates[rep, role, variant] = values
    for role in roles:
        for rep in range(8):
            left, right = (rates[rep, role, p] for p in 'WV')
            paired.append([role, rep, *(i - j for i, j in zip(left, right, strict=True))])
        for k, column in enumerate(fields[:2]):
            medians = {p: median(rates[r, role, p][k] for r in range(8)) for p in 'VW'}
            differences = [rates[r, role, 'W'][k] - rates[r, role, 'V'][k] for r in range(8)]
            print(role, column, 'medianas V y W', *(round(float(n), 3) for n in medians.values()),
                  'mediana W menos V', round(float(median(differences)), 3), 'positivas', sum(d > 0 for d in differences))
    tables = {'cpu.tsv': v.csv_table('round role variant pid operations ' + ' '.join(fields), groups),
              'pairs.tsv': v.csv_table('role round ' + ' '.join('d_' + k for k in fields), paired)}
    if write:
        for name, text in tables.items():
            (dest / name).write_text(text)
        (dest / 'SHA256SUMS').write_text(v.sums(dest))
    assert {p.name for p in dest.iterdir()} == expected
    assert (dest / 'SHA256SUMS').read_text() == v.sums(dest)
    for name, text in tables.items():
        assert (dest / name).read_text() == text


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('target', type=Path)
    p.add_argument('--owner', choices=['C', 'D'], required=True)
    p.add_argument('--collect', type=Path, nargs=2)
    args = p.parse_args()
    folder = args.folder.resolve(strict=True)
    target = args.target.resolve()
    if args.collect:
        collect(folder, target, args.owner, *[path.resolve() for path in args.collect])
    read(folder, args.owner, target, args.collect is not None)
