"""Auditor independiente del generador y del planificador. No compila ni mide."""
import argparse
import csv
from datetime import datetime
from fractions import Fraction
import hashlib
from io import StringIO
import json
from pathlib import Path
import random
import re
from statistics import median
import subprocess
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROUTES = ('base', 'classic', 'checked')
SEED = 0x1951c3
MIN_NS = 250_000_000
BASE = '142e0be56c4ead06e9ec0c28fc455f3c37dfa58b'
PRODUCT = '1147d95239b5227ffa0959d5795058f60c9c80f6'
NEXO = 'bc58b9b20bae1bdea09893579591d61b54f5f867'
SAMPLES = {'P': '65e7a6eea3e2ecbbbb07e8c5f047356b5a175e367992239e4c949c41a43662ba',
           'empty': 'aca503def43dc086a5aaa5c3d6f86bcbbc2aa6a80007ddea4a81bce2b376fceb'}
FIELDS = 'round order case route ns calls used made steps fnv probe rss_kib control_kib'.split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def table(path, fields):
    with path.open() as f:
        data = csv.DictReader(f, delimiter='\t')
        assert data.fieldnames == fields
        for row in data:
            assert None not in row and None not in row.values(), row
            yield row


def fnv(data):
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) % (2 ** 32)
    return h


def stored(plain):
    result = bytearray.fromhex('78 01')
    for start in range(0, max(len(plain), 1), 32768):
        chunk = plain[start:start + 32768]
        result.append(int(start + len(chunk) == len(plain)))
        result.extend(len(chunk).to_bytes(2, 'little'))
        result.extend((65535 - len(chunk)).to_bytes(2, 'little'))
        result.extend(chunk)
    return bytes(result) + zlib.adler32(plain).to_bytes(4, 'big')


def expected_cases(dest):
    # La fila de P contiene cuatro periodos precedidos del filtro 0.
    ramp = bytes(range(256)) * 5
    plain = b''.join(b'\0' + ramp[i:i+1024] for i in (3 * y % 256 for y in range(1024)))
    assert sha(plain) == 'efd6be7107d622bbdb37fd3daf10a7fc3a34ff2831aed8c3aecdb96083e9e73a'
    expected = {}
    reference = read(ROOT / 'bench/results/cases.json')
    for state in 'DSF':
        for task, raw in [('create', b''), ('empty', b''), ('P', plain)]:
            if task == 'create':
                src = dst = b''
                steps = 0
            else:
                if state == 'D':
                    packet = (HERE / 'samples' / (task + '.zlib')).read_bytes()
                    assert sha(packet) == SAMPLES[task]
                    src, dst = packet, raw
                else:
                    packet = (dest / f'{state}-{task}.zlib').read_bytes()
                    if state == 'S':
                        assert packet == stored(raw)
                    elif task == 'empty':
                        assert packet == bytes.fromhex('7801030000000001')
                    if task == 'P':
                        key = 'flujo4.c.zlib.P.-.nexo.' + ('0' if state == 'S' else '1')
                        assert sha(packet) == reference[key]['output_sha']
                    src, dst = raw, packet
                reader = zlib.decompressobj(15)
                assert reader.decompress(packet) + reader.flush() == raw
                assert reader.eof and not reader.unused_data and not reader.unconsumed_tail
                assert int.from_bytes(packet[-4:], 'big') == zlib.adler32(raw)
                steps = ({'D': 258, 'S': 514, 'F': 258} if task == 'P' else {'D': 1, 'S': 2, 'F': 2})[state]
            expected[f'{state}-{task}'] = dict(input_sha=sha(src), output_sha=sha(dst),
                                                used=len(src), made=len(dst), raw=len(raw), steps=steps,
                                                fnv=1 if task == 'create' else fnv(dst))
    assert read(dest / 'cases.json') == expected
    return expected


def capabilities(dest, cases):
    fields = 'route state task width allocs steps used made fnv inline'.split()
    pending = {(route, key, width) for key in cases for route in ROUTES
               for width in ([7, 4096] if key.endswith('-P') else [4096])}
    calls = 0
    for row in table(dest / 'capacity.tsv', fields):
        state, task, width = row['state'], row['task'], int(row['width'])
        key = f'{state}-{task}'
        pending.remove((row['route'], key, width))
        count, inline = {'D': (5, 504), 'S': (2, 248), 'F': (4, 248)}[state]
        case = cases[key]
        steps = case['steps'] if width == 4096 else {'D': 150547, 'S': 299883, 'F': 151616}[state]
        assert [int(row[f]) for f in fields[4:]] == [count, steps, case['used'], case['made'], case['fnv'], inline]
        calls += steps
    assert not pending and calls == 1_809_243


def check_git(revision, files):
    for name, value in files.items():
        data = subprocess.check_output(['git', 'show', f'{revision}:{ROOT.name}/{name}'], cwd=ROOT)
        assert sha(data) == value, (revision, name)


def provenance(dest, git, work):
    build = read(dest / 'build.json')
    system = read(dest / 'system.json')
    assert build['base'] == BASE and build['product'] == PRODUCT and NEXO in build['compiler']
    assert build['worker_flags'] == 'nexo build --no-hot' and build['zlib'] == '1.3.2'
    assert system['env'] == {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}
    assert (system['target_ns'], system['warm'], system['rounds'], system['seed']) == (MIN_NS, 2, 7, SEED)
    assert isinstance(system['affinity'], int) and system['affinity'] >= 0
    assert datetime.fromisoformat(system['started']) < datetime.fromisoformat(system['finished'])
    assert re.fullmatch(r'[0-9a-f]{40}', system['revision'])
    source = dict(build['sources'])
    source['bench/init/run.py'] = system['run_sha']
    for name, value in source.items():
        assert sha((ROOT / name).read_bytes()) == value, name
    assert set(build['workers']) == set(ROUTES)
    for route in ROUTES:
        files = build['workers'][route]
        template = (HERE / 'worker.n.in').read_bytes()
        if route == 'checked':
            template = template.replace(b'compression.New', b'compression.TryNew')
        assert sha(template) == files['Nexo.Compression/bench/nexo/main.n']
        for name, value in files.items():
            assert re.fullmatch(r'[0-9a-f]{64}', value)
            if work:
                assert sha((work / route / name).read_bytes()) == value
    if work:
        assert sha((work / 'launch').read_bytes()) == build['launch_sha']
    if git:
        check_git(BASE, build['base_sources'])
        check_git(PRODUCT, {f: source[f] for f in build['base_sources']})
        check_git(system['revision'], source)
    return system


def validate_sample(stats, case, target):
    ns, calls, used, made, steps, h, probe, rss = stats
    assert ns >= target and calls > 0 and rss > 0
    assert [used, made, steps, h] == [case[k] for k in ('used', 'made', 'steps', 'fnv')]
    assert probe == (h + steps) * calls % 4294967296


def collect(path, cases, replica=False):
    a, b, c = ROUTES
    variants = [(a, b, c), (a, c, b), (b, a, c), (b, c, a), (c, a, b), (c, b, a)]
    result = {(key, name): [] for key in cases for name in ROUTES}
    records = list(table(path, FIELDS))
    assert len(records) == 27 * len(cases)
    keys = sorted(cases)
    for r in range(9):
        sequence = keys.copy()
        random.Random(SEED + r + (1000 if replica else 0)).shuffle(sequence)
        for i in range(len(keys) * 3):
            key = sequence[i // 3]
            route = variants[(keys.index(key) + r + int(replica)) % 6][i % 3]
            row = records[3 * len(keys) * r + i]
            assert [row[f] for f in FIELDS[:4]] == [str(r), str(i), key, route], row
            stats = [int(row[f]) for f in FIELDS[4:-1]]
            validate_sample(stats, cases[key], MIN_NS)
            control = int(row['control_kib'])
            assert control > 0
            if r >= 2:
                result[key, route].append((Fraction(stats[0], stats[1]), stats[-1], control))
    return result


def stats(values):
    m = median(values)
    return m, median([abs(x - m) for x in values])


def fmt(value):
    return f'{float(value):.6f}'


def summary(dest, cases, replica, times, ratios):
    samples = collect(dest / ('replica.tsv' if replica else 'samples.tsv'), cases, replica)
    tag = 'replica' if replica else 'main'
    alarms = set()
    for key in sorted(cases):
        case = cases[key]
        series = {}
        for route in ROUTES:
            ns, rss, control = zip(*samples[key, route])
            series[route] = ns
            rates = [Fraction(case['raw'] * 10**9, 2**20) / x for x in ns]
            speed = list(map(fmt, stats(rates))) if case['raw'] else ['-', '-']
            times.writerow([tag, key, route, case['used'], case['made'], *map(fmt, stats(ns)), *speed,
                            min(rss), median(rss), max(rss), min(control), median(control), max(control)])
        for upper, lower in [('classic', 'base'), ('checked', 'classic')]:
            paired = [a / b for a, b in zip(series[upper], series[lower], strict=True)]
            mid, mad = stats(paired)
            exceed = mid > Fraction(11, 10)
            if exceed:
                alarms.add((key, upper, lower))
            ratios.writerow([tag, key, upper, lower, *map(fmt, paired), fmt(mid), fmt(mad), int(exceed)])
    return alarms


def build_tables(dest, cases, system):
    times, ratios = StringIO(), StringIO()
    options = dict(delimiter='\t', lineterminator='\n')
    a, b = csv.writer(times, **options), csv.writer(ratios, **options)
    a.writerow('series case route used made ns_op mad_ns mib_s mad_mib_s rss_min rss_med rss_max ctrl_min ctrl_med ctrl_max'.split())
    b.writerow('series case upper lower r2 r3 r4 r5 r6 r7 r8 median mad gt_1_10'.split())
    first = summary(dest, cases, False, a, b)
    assert system['flagged'] == [list(item) for item in sorted(first)]
    second = set()
    if first:
        affected = {key: cases[key] for key, _, _ in first}
        second = summary(dest, affected, True, a, b)
        for key, case in affected.items():
            for route in ROUTES:
                profile = (dest / 'profile' / f'{key}-{route}.txt').read_text()
                assert 'Flat profile:' in profile
                validate_sample(list(map(int, profile.splitlines()[0].split())), case, 500_000_000)
                if 'no time accumulated' in profile:
                    more = (dest / 'profile' / f'extended-{key}-{route}.txt').read_text()
                    validate_sample(list(map(int, more.splitlines()[0].split())), case, 5_000_000_000)
                    start, end, image = more.splitlines()[1].split()
                    assert datetime.fromisoformat(start) < datetime.fromisoformat(end)
                    assert 'Flat profile:' in more and re.fullmatch(r'[0-9a-f]{64}', image)
    else:
        assert not (dest / 'replica.tsv').exists() and not (dest / 'profile').exists()
    assert system['persistent'] == [list(item) for item in sorted(first & second)]
    return {'summary.tsv': times.getvalue(), 'ratios.tsv': ratios.getvalue()}


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', nargs='?', type=Path, default=HERE / 'results')
    parser.add_argument('--git', action='store_true', help='Contrastar revisiones y código con Git')
    parser.add_argument('--work', type=Path, help='Contrastar también los ejecutables conservados')
    parser.add_argument('--write', action='store_true', help='Crear las tablas y sus huellas tras una campaña')
    args = parser.parse_args()
    dest = args.dest
    system = provenance(dest, args.git, args.work)
    cases = expected_cases(dest)
    capabilities(dest, cases)
    summaries = build_tables(dest, cases, system)
    for name, body in summaries.items():
        if args.write:
            (dest / name).write_text(body)
        assert (dest / name).read_bytes() == body.encode(), name
    files = sorted(p for p in dest.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
    manifest = ''.join(f'{sha(p.read_bytes())}  {p.relative_to(dest)}\n' for p in files)
    if args.write:
        (dest / 'SHA256SUMS').write_text(manifest)
    assert (dest / 'SHA256SUMS').read_bytes() == manifest.encode()
    print('27 configuraciones, 243 lotes, 189 medidas, 18 cocientes y 36 controles de capacidad')
    print('Ternas repetidas y perfiladas', len({item[0] for item in system['flagged']}))
    print('Bytes, sumas, orden, tiempos, RSS, tablas y huellas comprobados')
    if system['persistent']:
        raise SystemExit(f'Regresiones reproducidas {system["persistent"]}')


if __name__ == '__main__':
    main()
