"""Verificación autónoma de las comparaciones de producto, sin importar el planificador."""
import argparse
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
import gzip
import json
from pathlib import Path
import random
import re
from statistics import median
import subprocess
import sys

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH / 'fileio'))
import clients as c
import admission
import verify_migration as v

SEEDS = {'C': 0x1951C507, 'D': 0x1951D507}
RSS_FIELDS = ('rss', 'idle', 'empty')
MEASURES = ('rss', 'idle', 'empty')
RULES = dict(target=250_000_000, warm=2, rounds=16, clock='time.Ticks',
             example_clock='CLOCK_MONOTONIC', threshold=[11, 10], rss=list(RSS_FIELDS),
             samples=7038, general=78, sink=16, memory_only=12, examples=3)
ORDER = [['OKVW', 'KVWO', 'VWOK', 'WOKV'], ['OKVWG', 'KVWGO', 'VWGOK', 'WGOKV', 'GOKVW']]
BASE = set('ns calls control used made rss idle empty'.split())
CODEC = set('fnv opens copies copied probe'.split())
POSITION = set('key variant round position'.split())
AUXILIARY = 'bench/fileio/'


def exact(left, right):
    assert json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def natural(n, positive=False):
    assert type(n) is int and n >= int(positive), n


@lru_cache
def selection():
    result = {k: row for k, row in v.selection().items() if not k.startswith('inicio.')}
    exact(result, c.selection())
    assert sum(len(versions(k)) for k in result) == 391
    return result


def versions(key):
    return 'OKVWG' if key.startswith('ejemplo.') else 'OKVW'


def contrast(key):
    series = versions(key)
    for j, product in enumerate(series):
        for k in range(j):
            yield product, series[k]


def expected(key, product):
    assert product in versions(key)
    row = selection()[key]
    if key.startswith(('archivos.', 'ejemplo.')):
        if product in 'VWG':
            row = dict(row, copies=0, copied=0)
        if product in 'WG':
            row = dict(row, opens=2)
    return row


@lru_cache
def prepared(bank, owner):
    assert re.fullmatch('[0-9a-f]{40}', bank)
    name = AUXILIARY + 'prepared-' + owner.lower() + '.json'
    exists = subprocess.run(['git', 'cat-file', '-e', bank + ':' + v.PACKAGE.name + '/' + name],
                            cwd=v.PACKAGE, capture_output=True)
    assert exists.returncode == 0
    reference = v.show(bank, name)
    assert reference == (v.PACKAGE / name).read_bytes()
    record = json.loads(reference)
    assert record.keys() == RULES.keys() | {'owner', 'parent', 'origin', 'correction', 'review',
                                            'comparison', 'previous', 'memory', 'candidates', 'records', 'scripts', 'seed'}
    c.bind()
    parent = c.b.git('rev-parse', bank + '^')
    assert record['parent'] == parent
    if owner == 'C':
        assert parent == c.CANDIDATES
        added = c.b.git('diff', '--name-only', parent, bank, '--', '.').splitlines()
        new_paths = [k for k in record['scripts'] if k.startswith(AUXILIARY) and not k.startswith(c.CANDIDATE_PATH + '/')]
        new_paths += ['bench/verify_fileio.py', 'bench/test_verify_fileio.py', name]
        assert set(added) == {v.PACKAGE.name + '/' + k for k in new_paths}
    assert subprocess.run(['git', 'merge-base', '--is-ancestor', c.CANDIDATES, bank], cwd=v.PACKAGE).returncode == 0
    assert record['owner'] == owner and record['seed'] == SEEDS[owner]
    assert record['origin'] == v.PRODUCT and record['comparison'] == c.b.FIRST
    assert record['review'] == c.b.REVIEW and record['correction'] == c.b.K
    assert record['previous'] == c.REFERENCE and record['memory'] == c.REVIEW and record['candidates'] == c.CANDIDATES
    exact({k: record[k] for k in RULES}, RULES)
    for path, value in record['scripts'].items():
        assert v.sha(v.show(bank, path)) == value == v.digest(v.PACKAGE / path), path
    historical = v.read(c.b.ORIGIN / 'system.json')['scripts']
    assert len(historical) == 23
    for path, value in historical.items():
        assert record['scripts']['bench/migration/' + path] == value
    required = ['bench/correction/baseline.py', 'bench/diagnostico/pages.py', 'bench/verify_migration.py', 'bench/verify_fileio.py',
                'bench/test_verify_fileio.py']
    required += [AUXILIARY + p for p in ('clients.py', 'admission.py', 'guards.py', 'cli_examples.py',
                 'after_close.c', 'controls.py', 'controls.md', 'write_view.c', 'delivery.py', 'prepare_io.py',
                 'seal_io.py', 'series_io.py', 'profile_io.py', 'resident_io.py', 'worker_io.py', 'test_io.py', 'README.md')]
    required += [c.CANDIDATE_PATH + '/' + p for p in c.TEMPLATES]
    assert set(required) <= record['scripts'].keys()
    return v.sha(reference), record


def identity(folder, owner, full):
    record = v.read(folder / 'system.json')
    assert record.keys() == RULES.keys() | {'owner', 'machine', 'origin', 'correction', 'candidates',
                                           'bank', 'seed', 'preparation'}
    assert record['owner'] == owner and record['seed'] == SEEDS[owner]
    assert record['origin'] == v.PRODUCT and record['correction'] == c.b.K and record['candidates'] == c.CANDIDATES
    exact({k: record[k] for k in RULES}, RULES)
    cpu = record['machine']['affinity']
    natural(cpu)
    exact(record['machine'], dict(v.read(c.b.ORIGIN / 'system.json')['machine'], affinity=cpu))
    digest, fixed = prepared(record['bank'], owner)
    assert record['preparation'] == digest
    exact(v.read(folder / 'selection.json'), selection())
    root = folder / 'preparation'
    assert c.tree(root) == fixed['records']
    if full:
        admission.verify(root)
    return record


def sequence(seed, repeat, enabled):
    complete = sorted(selection())
    assert set(enabled) <= set(complete)
    for r in range(18):
        active = sorted(enabled)
        random.Random(seed + 1000 * repeat + r).shuffle(active)
        for key in active:
            rotations = ORDER[int(key.startswith('ejemplo.'))]
            i = complete.index(key)
            offset = (i + r // 2) % len(rotations)
            series = rotations[offset]
            if (i + repeat + r) % 2:
                series = series[::-1]
            yield r, key, list(series)


def sample(record, key, variant, physical, *, profile=False):
    spec = expected(key, variant)
    example = key.startswith('ejemplo.')
    fields = BASE | (set('children file stdout'.split()) if example else CODEC)
    if key.startswith('archivos.'):
        fields.add('file')
    assert record.keys() == (fields if profile else fields | POSITION)
    for name in fields - {'control', 'file', 'children', 'stdout'}:
        natural(record[name], name in ('calls', 'ns', 'rss', 'empty', 'idle'))
    assert type(record['control']) is list and len(record['control']) == (4 if example else 10)
    for value in record['control']:
        natural(value)
    if example:
        assert type(record['children']) is list and len(record['children']) == record['calls']
        for child in record['children']:
            assert type(child) is list and len(child) == 2
            natural(child[0], True)
            natural(child[1], True)
    if 'file' in fields:
        assert physical[key]['opens'] == spec['opens'] and record['file'] == spec['output_sha']
    data = dict(record, key=key)
    v.sample(data, spec, physical)


def parse(folder, owner, repeat, enabled):
    label = 'repeat' if repeat else 'main'
    activity = list(sequence(SEEDS[owner], repeat, enabled))
    path = folder / (label + '.jsonl')
    raw = path.read_bytes()
    assert not raw or raw.endswith(b'\n')
    lines = raw.decode().splitlines()
    assert len(lines) == len(activity)
    head = v.seal(v.digest(folder / 'system.json'), label)
    rows = defaultdict(list)
    openings = {k: v.read(folder / 'preparation' / k / 'report/B/io.json') for k in c.PRODUCTS}
    for index, (line, (number, key, group)) in enumerate(zip(lines, activity, strict=True)):
        entry = json.loads(line)
        assert json.dumps(entry, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False) == line
        assert entry.keys() == {'index', 'seal', 'round', 'key', 'order', 'samples'}
        claimed = entry.pop('seal')
        head = v.seal(head, entry)
        assert claimed == head
        natural(entry['index'])
        natural(entry['round'])
        assert (entry['index'], entry['key'], entry['round'], entry['order']) == (index, key, number, group)
        assert type(entry['samples']) is list and len(entry['samples']) == len(group)
        for pos, row in enumerate(entry['samples']):
            natural(row['round'])
            natural(row['position'])
            assert (row['key'], row['round'], row['variant'], row['position']) == (key, number, group[pos], pos)
            sample(row, key, group[pos], openings[group[pos]])
            if number >= 2:
                rows[key, group[pos]].append(row)
    for key in enabled:
        for product in versions(key):
            assert len(rows[key, product]) == 16
    return rows


def latency(s):
    return Fraction(s['ns'], s['calls'])


def summarize(rows, label):
    for (key, product), samples in sorted(rows.items()):
        spec = expected(key, product)
        n, size = spec['orig'], spec['compressed']
        times = [latency(s) for s in samples]
        rates = [Fraction(n * 10**9, 1 << 20) / t for t in times]
        numbers = [label, key, product, n, size, Fraction(size, n) if size is not None else None,
                   sum(s['calls'] for s in samples), *v.stats(times), *v.stats(rates)]
        for metric in MEASURES:
            numbers.extend(v.stats([x[metric] for x in samples]))
        yield numbers + [str(t) for t in times]


def center(values):
    assert len(values) == 16 and all(type(x) is int for x in values)
    return median(Fraction(n) for n in values)


def flags_and_tables(rows, label):
    memory, scale, time = [], [], []
    flags = dict(time=[], rss=[], scale=[], lower_above_one=[])
    for key in sorted({k for k, _ in rows}):
        for a, b in contrast(key):
            tag = [key, a, b]
            left, right = rows[key, a], rows[key, b]
            ratios = [latency(x) / latency(y) for x, y in zip(left, right, strict=True)]
            earlier = [x['position'] < y['position'] for x, y in zip(left, right, strict=True)]
            assert len(ratios) == 16 and sum(earlier) == 8
            orders = [median(t for t, first in zip(ratios, earlier) if first == f) for f in [True, False]]
            lo, hi = sorted(ratios)[3], sorted(ratios)[12]
            early, late = median(ratios[:8]), median(ratios[8:])
            ram = key.startswith('ram.')
            if not ram and median(ratios) > v.MAX:
                flags['time'].append(tag)
            if not ram and lo > 1:
                flags['lower_above_one'].append(tag)
            time.append([label, *tag, 'solo_RSS' if ram else 'tiempo_y_RSS', *v.stats(ratios), lo, hi,
                         *orders, early, late, late / early, int(min(orders) <= 1 <= max(orders)),
                         int(min(orders) <= v.MAX < max(orders)), int(lo <= 1 <= hi), int(hi >= v.MAX),
                         int(tag in flags['time']), str(median(ratios)), *(str(x) for x in ratios)])
            for metric in MEASURES:
                now, prior = ([s[metric] for s in group] for group in [left, right])
                diff = [x - y for x, y in zip(now, prior, strict=True)]
                change = center(now) - center(prior)
                if change > 0:
                    flags['rss'].append([*tag, metric])
                memory.append([label, *tag, metric, median(now), median(prior), change,
                               *v.stats(diff), *diff])
        if key.startswith('ram.') and '128.' in key:
            small = key.replace('128.', '8.')
            for product in versions(key):
                for metric in MEASURES:
                    low, high = ([s[metric] for s in rows[k, product]] for k in [small, key])
                    change = center(high) - center(low)
                    differences = [x - y for x, y in zip(high, low, strict=True)]
                    if change > 0:
                        flags['scale'].append([key, product, small, metric])
                    scale.append([label, key, product, small, metric, median(high), median(low),
                                  change, *v.stats(differences), *differences])
    if label == 'main':
        assert len(memory) == 3 * 594 and len(scale) == 3 * 24
        assert len(time) == 594 and sum(row[4] == 'tiempo_y_RSS' for row in time) == 522
        for field in MEASURES:
            assert sum(row[4] == field for row in memory + scale) == 618
    return flags, time, memory, scale


def repeat_keys(initial):
    keys = {item[0] for field in ['time', 'rss', 'scale'] for item in initial[field]}
    for key in list(keys):
        if key.startswith('ram.'):
            large = key.replace('8.', '128.') if '128.' not in key else key
            keys.update([large, large.replace('128.', '8.')])
    assert keys <= selection().keys()
    return sorted(keys)


def events(folder, owner, repeated):
    data = [json.loads(line) for line in (folder / 'events.jsonl').read_text().splitlines()]
    assert [e['stamp'] for e in data] == sorted(e['stamp'] for e in data)
    assert [e['series'] for e in data] == sorted(e['series'] for e in data)
    assert {e['series'] for e in data} == {'main', 'repeat'}
    for repeat, label in enumerate(['main', 'repeat']):
        selected = repeated if repeat else list(selection())
        keys = list(sequence(SEEDS[owner], repeat, selected))
        trace = [e for e in data if e['series'] == label]
        assert trace[0]['offset'] == 0 and trace[0]['event'] == 'start'
        assert trace[-1]['offset'] == len(keys) and trace[-1]['event'] == 'finish'
        assert sum(e['event'] == 'finish' for e in trace) == 1
        offsets = [e['offset'] for e in trace if 'offset' in e]
        assert offsets == sorted(offsets)
        for event in trace:
            action = event['event']
            if action == 'start':
                assert event['total'] == len(keys)
            elif action == 'incomplete':
                path = folder / event['stored']
                assert path.parent == folder and path.stat().st_size == event['bytes']
                assert path.name == label + '-' + v.digest(path) + '.partial'
            elif action == 'failure':
                natural(event['offset'])
                assert event['offset'] < len(keys) and event['error']
                number, key, order = keys[event['offset']]
                assert event['key'] == key and len(event['partial']) <= len(order)
                for pos, item in enumerate(event['partial']):
                    assert item['key'] == key and item['variant'] == order[pos]
                    assert item['position'] == pos and item['round'] == number
                    opening = v.read(folder / 'preparation' / order[pos] / 'report/B/io.json')
                    sample(item, key, order[pos], opening)
            else:
                assert action == 'finish'


def requested(flags):
    keys = {tag[0] for data in flags for tag in data['time']}
    keys.update(tag[0] for tag in flags[0]['lower_above_one'] if tag in flags[1]['lower_above_one'])
    return sorted(keys)


def profiles(folder, flags):
    logs = folder / 'profiles'
    records = v.read(logs / 'index.json')
    expected_paths = {'index.json'}
    for key in requested(flags):
        for product in versions(key):
            prefix = key + '.' + product
            record = records[prefix]
            assert record.keys() == {'source', 'program', 'stats', 'sha256', 'children', 'target'}
            archive = logs / (prefix + '.txt.gz')
            expected_paths.add(archive.name)
            data = gzip.decompress(archive.read_bytes())
            assert v.sha(data) == record['sha256'] and data.startswith(b'Flat profile:')
            side = folder / 'preparation' / product / 'report/B'
            name = 'consumer' if key.startswith('ejemplo.') else 'nexo-worker'
            assert record['source'] == v.read(side / 'binaries.json')['bin/' + name + '.c']
            assert re.fullmatch('[0-9a-f]{64}', record['program'])
            profile = record['stats']
            sample(profile, key, product, v.read(side / 'io.json'), profile=True)
            goal = v.TARGET if name == 'consumer' else 500_000_000
            assert record['target'] == goal and profile['ns'] >= goal
            assert record['children'] == (profile['calls'] if name == 'consumer' else 1)
    assert set(records) == {k + '.' + p for k in requested(flags) for p in versions(k)}
    assert {p.name for p in logs.iterdir()} == expected_paths


def decide(flags):
    first, second = flags
    result = {}
    for field in ('time', 'rss', 'scale', 'lower_above_one'):
        result[field] = {'primary': first[field], 'replica': second[field],
                         'repeated': [x for x in first[field] if x in second[field]],
                         'new_in_replica': [x for x in second[field] if x not in first[field]]}
    result['repeat_keys'] = repeat_keys(first)
    result['profile_keys'] = requested(flags)
    result['time_failures'] = result['time']['repeated']
    result['memory_review'] = bool(first['rss'] or second['rss'] or first['scale'] or second['scale'])
    return result


def verify_reasons(folder, marks, label):
    exact(marks, v.read(folder / ('alerts.json' if label == 'main' else 'again.json')))
    if label == 'main':
        exact(repeat_keys(marks), v.read(folder / 'replica.json'))


def outputs(folder, owner, check_profiles=True):
    groups, ratios, differences, growth, positions, flags = [], [], [], [], [], []
    repeated = []
    for repeat, label in enumerate(['main', 'repeat']):
        keys = repeated if repeat else sorted(selection())
        rows = parse(folder, owner, repeat, keys)
        for r, key, order in sequence(SEEDS[owner], repeat, keys):
            positions.append([label, r, sorted(selection()).index(key), key, *order, *([None] if len(order) == 4 else [])])
        groups.extend(summarize(rows, label))
        marks, times, memory, scales = flags_and_tables(rows, label)
        ratios.extend(times)
        differences.extend(memory)
        growth.extend(scales)
        flags.append(marks)
        verify_reasons(folder, marks, label)
        if not repeat:
            repeated = repeat_keys(marks)
    events(folder, owner, repeated)
    if check_profiles:
        profiles(folder, flags)
    result = decide(flags)
    rounds = ' '.join('r' + str(i) for i in range(2, 18))
    generated = {
        'summary.tsv': v.csv_table(
            'series key variant raw compressed fraction calls ns_op mad_ns min_ns max_ns MiB_s mad_MiB_s min_MiB_s max_MiB_s '
            'rss_kib mad_rss min_rss max_rss idle_kib mad_idle min_idle max_idle empty_kib mad_empty min_empty max_empty '
            + rounds, groups),
        'ratios.tsv': v.csv_table(
            'series key variant reference scope median mad min max q04 q13 variant_first reference_first first8 last8 drift '
            'order_disagrees threshold_by_order includes_1 reaches_1_10 alert exact_median ' + rounds, ratios),
        'memory.tsv': v.csv_table(
            'series key variant reference metric current prior difference paired mad min max ' + rounds, differences),
        'growth.tsv': v.csv_table(
            'series key variant small metric rss128 rss8 difference paired mad min max ' + rounds, growth),
        'positions.tsv': v.csv_table('series round index key p0 p1 p2 p3 p4', positions),
        'decision.json': json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n',
    }
    return generated, result


def audit(folder, owner, write=False, full=True):
    path = folder / 'SHA256SUMS'
    if not write:
        assert path.read_text() == v.sums(folder)
    identity(folder, owner, full)
    generated, verdict = outputs(folder, owner)
    for name, data in generated.items():
        if write:
            (folder / name).write_text(data)
        assert (folder / name).read_text() == data
    if write:
        path.write_text(v.sums(folder))
    assert path.read_text() == v.sums(folder)
    return verdict


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--owner', choices=SEEDS, required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = audit(args.folder.resolve(strict=True), args.owner, args.write)
    print('Pares con exceso repetido', result['time_failures'])
    print('Claves de réplica', len(result['repeat_keys']), 'perfiles', len(result['profile_keys']))
    print('Requieren análisis de memoria', result['memory_review'])
    if result['time_failures']:
        raise SystemExit('FAIL de las comparaciones indicadas')
