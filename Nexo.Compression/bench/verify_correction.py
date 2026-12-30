"""Auditoría independiente de los ocho trabajadores y las dos series de construcción."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
import gzip
import json
from pathlib import Path
import random
import re
import subprocess
from statistics import median
import sys

import verify_migration as v

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH / 'correction'))
import baseline as b

SEEDS = {'C': 0x1951C407, 'D': 0x1951D407}
HISTORIC = ['inicio.D-create', 'inicio.D-empty', 'inicio.S-create']
ORDERS = [s.split() for s in [
    'LOA LOB LKB LKA RKA RKB ROB ROA',
    'LKA LKB LOB LOA ROA ROB RKB RKA',
    'LOB LOA LKA LKB RKB RKA ROA ROB',
    'LKB LKA LOA LOB ROB ROA RKA RKB',
]]
PAIRS = sorted(tuple(s.split('/')) for s in [
    'RKA/LKA', 'RKB/LKB', 'RKA/LOA', 'RKB/LOB', 'LKA/LOA', 'LKB/LOB',
    'RKA/ROA', 'RKB/ROB', 'LKB/LKA', 'RKB/RKA',
    'ROA/LOA', 'ROB/LOB', 'LOB/LOA', 'ROB/ROA',
])
RULES = dict(target=250_000_000, warm=2, rounds=16, clock='time.Ticks', threshold=[11, 10], mandatory_repeat=True)
FIELDS = set('key round variant position ns calls steps control rss empty idle used made fnv probe'.split())


@lru_cache
def selection():
    tasks = {k: row for k, row in v.selection().items() if k.startswith('inicio.')}
    assert len(tasks) == 9 and set(tasks) == {f'inicio.{s}-{t}' for s in 'DSF' for t in ['create', 'empty', 'P']}
    assert [tasks[f'inicio.{s}-P']['steps'] for s in 'DSF'] == [258, 514, 258]
    return tasks


@lru_cache
def prepared(bank, owner):
    name = 'bench/correction/prepared-' + owner.lower() + '.json'
    exists = subprocess.run(['git', 'cat-file', '-e', bank + ':' + b.ROOT.name + '/' + name],
                            cwd=b.ROOT, capture_output=True)
    assert exists.returncode == 0
    manifest = v.show(bank, name)
    assert manifest == (b.ROOT / name).read_bytes()
    record = json.loads(manifest)
    parent = b.git('rev-parse', bank + '^')
    assert record['parent'] == parent and (owner != 'C' or parent == b.K)
    assert subprocess.run(['git', 'merge-base', '--is-ancestor', b.K, bank], cwd=b.ROOT).returncode == 0
    if owner == 'C':
        added = b.git('diff', '--name-only', b.K, bank).splitlines()
        paths = {name, 'bench/correction/README.md', 'bench/verify_correction.py', 'bench/test_verify_correction.py'}
        paths.update(k for k in record['scripts'] if k.startswith('bench/correction/'))
        assert set(added) == {b.ROOT.name + '/' + k for k in paths}
    assert (record['owner'], record['seed'], record['origin'], record['correction']) == (
        owner, SEEDS[owner], v.PRODUCT, b.K)
    assert record['comparison'] == 'eac86ce638547c506bbd1c55633185b41cb501ab'
    assert record['review'] == '0d6f60cb058e686e10dc11bc940299edf759f221'
    assert {k: record[k] for k in RULES} == RULES
    for path, fingerprint in record['scripts'].items():
        assert v.sha(v.show(bank, path)) == fingerprint == v.digest(b.ROOT / path), path
    frozen = v.read(b.ORIGIN / 'system.json')
    assert len(frozen['scripts']) == 23
    for path, expected in frozen['scripts'].items():
        assert record['scripts']['bench/migration/' + path] == expected
    for name in ('constructors', 'contracts', 'baseline', 'history', 'maps', 'mechanism', 'review',
                 'freeze', 'profiles', 'setup_core', 'emission', 'footprint', 'generator', 'test_plan'):
        assert 'bench/correction/' + name + '.py' in record['scripts']
    assert all(k in record['scripts'] for k in ['bench/verify_correction.py', 'bench/test_verify_correction.py'])
    return v.sha(manifest), record


def identity(folder, owner, full):
    data = v.read(folder / 'system.json')
    assert data['owner'] == owner and data['seed'] == SEEDS[owner]
    assert data['origin'] == v.PRODUCT and data['correction'] == b.K
    assert {k: data[k] for k in RULES} == RULES
    assert re.fullmatch('[0-9a-f]{40}', data['bank']) and b.git('rev-parse', data['bank']) == data['bank']
    expected, manifest = prepared(data['bank'], owner)
    assert data['preparation'] == expected
    area = folder / 'preparation'
    assert v.files(area) == manifest['records']
    cpu = data['machine']['affinity']
    assert type(cpu) is int and cpu >= 0
    assert data['machine'] == dict(v.read(b.ORIGIN / 'system.json')['machine'], affinity=cpu)
    assert v.read(folder / 'selection.json') == selection()
    if full:
        import review
        import generator
        generator.verify(area, owner)
        review.verify(area)
    return data


def sequence(seed, t):
    stable = sorted(selection())
    for r in range(18):
        keys = stable.copy()
        random.Random(seed + r + t * 1000).shuffle(keys)
        for key in keys:
            idx = stable.index(key)
            group = ORDERS[(idx + r // 2) % 4]
            yield r, key, (group[::-1] if (idx + r + t) % 2 else group)


def parse(folder, owner, t):
    label = ['main', 'repeat'][t]
    file = folder / (label + '.jsonl')
    assert file.read_bytes().endswith(b'\n')
    lines = file.read_text().splitlines()
    assert len(lines) == 162
    rows = defaultdict(list)
    orders = []
    head = v.seal(v.digest(folder / 'system.json'), label)
    for i, ((r, key, order), text) in enumerate(zip(sequence(SEEDS[owner], t), lines, strict=True)):
        item = json.loads(text)
        stamp = item.pop('seal')
        head = v.seal(head, item)
        assert head == stamp
        samples = item.pop('samples')
        assert item == dict(index=i, round=r, key=key, order=order)
        orders.append([label, r, i, key, *order])
        for pos, (variant, sample) in enumerate(zip(order, samples, strict=True)):
            assert set(sample) == FIELDS
            assert (sample['key'], sample['round'], sample['position'], sample['variant']) == (key, r, pos, variant)
            v.sample(sample, selection()[key], None)
            if r >= 2:
                rows[key, variant].append(sample)
    assert len(rows) == 72
    for entries in rows.values():
        assert [r['round'] for r in entries] == list(range(2, 18))
    for key in selection():
        actual = [x[4:] for x in orders if x[3] == key and x[1] >= 2]
        assert all(actual[i] == actual[i + 1][::-1] for i in range(0, 16, 2))
        assert Counter(tuple(group) for group in actual) == {
            tuple(order): 2 for base in ORDERS for order in (base, base[::-1])}
    return rows, orders


def rate(record):
    return Fraction(record['ns'], record['calls'])


def summary(rows, label):
    for (key, variant), raw in sorted(rows.items()):
        spec = selection()[key]
        n, size = spec['orig'], spec['compressed']
        times = list(map(rate, raw))
        throughput = [Fraction(n * 10**9, 1 << 20) / t for t in times] if n else []
        data = [label, key, variant, n, size, Fraction(size, n) if n else None,
                sum(x['calls'] for x in raw), *v.stats(times), *(v.stats(throughput) if n else [None] * 4)]
        for target in ['rss', 'idle', 'empty']:
            data.extend(v.stats([x[target] for x in raw]))
        yield data + [str(t) for t in times]


def relative(rows, label):
    flags = dict(time=[], rss=[], lower_above_one=[])
    data, memory = [], []
    for key in sorted(selection()):
        for variant, reference in PAIRS:
            tag = [key, variant, reference]
            top, base = rows[key, variant], rows[key, reference]
            ratios = [rate(vr) / rate(ref) for vr, ref in zip(top, base, strict=True)]
            forward = [x['position'] < y['position'] for x, y in zip(top, base, strict=True)]
            assert len(ratios) == 16 and sum(forward) == 8
            by_order = [median(r for r, val in zip(ratios, forward) if val == sense) for sense in [True, False]]
            early, late = median(ratios[:8]), median(ratios[8:])
            lo, hi = sorted(ratios)[3], sorted(ratios)[12]
            if median(ratios) > Fraction(11, 10):
                flags['time'].append(tag)
            if lo > 1:
                flags['lower_above_one'].append(tag)
            if median(x['rss'] for x in top) > median(x['rss'] for x in base):
                flags['rss'].append(tag)
            data.append([label, *tag, 'K' if variant[1] == 'K' else 'control_O', *v.stats(ratios), lo, hi,
                         *by_order, early, late, late / early, int(min(by_order) <= 1 <= max(by_order)),
                         int(lo <= 1 <= hi), int(hi >= v.MAX), int(tag in flags['time']),
                         str(median(ratios)), *(str(r) for r in ratios)])
            for field in ['rss', 'idle', 'empty']:
                later = [r[field] for r in top]
                prior = [r[field] for r in base]
                differences = [x - y for x, y in zip(later, prior, strict=True)]
                memory.append([label, *tag, field, median(later), median(prior), median(later) - median(prior),
                               *v.stats(differences), *differences])
    return flags, data, memory


def events(folder):
    lines = [json.loads(line) for line in (folder / 'events.jsonl').read_text().splitlines()]
    assert [e['stamp'] for e in lines] == sorted(e['stamp'] for e in lines)
    assert [e['series'] for e in lines] == sorted(e['series'] for e in lines)
    assert {e['series'] for e in lines} == {'main', 'repeat'}
    for label in ['main', 'repeat']:
        records = [e for e in lines if e['series'] == label]
        assert records[0]['event'] == 'start' and records[0]['offset'] == 0
        assert records[-1]['event'] == 'finish' and records[-1]['offset'] == 162
        assert sum(e['event'] == 'finish' for e in records) == 1
        offsets = [e['offset'] for e in records if 'offset' in e]
        assert offsets == sorted(offsets)
        for row in records:
            event = row['event']
            if event == 'start':
                assert row['total'] == 162
            elif event == 'incomplete':
                path = folder / row['stored']
                assert path.parent == folder and path.stat().st_size == row['bytes']
                assert path.name == label + '-' + v.digest(path) + '.partial'
            elif event == 'failure':
                assert row['error'] and row['key'] in selection() and len(row['partial']) <= 8
            else:
                assert event == 'finish'


def requested(flags):
    keys = set(HISTORIC)
    for series in flags:
        keys.update(row[0] for row in series['time'])
    keys.update(row[0] for row in flags[0]['lower_above_one'] if row in flags[1]['lower_above_one'])
    return sorted(keys)


def profiles(folder, flags):
    directory = folder / 'profiles'
    meta = v.read(directory / 'index.json')
    expected = {f'{key}.{variant}' for key in requested(flags) for variant in ORDERS[0]}
    assert set(meta) == expected
    assert {f.name for f in directory.iterdir()} == {'index.json', *(name + '.txt.gz' for name in expected)}
    binaries = {}
    for key, record in meta.items():
        case, variant = key.rsplit('.', 1)
        family, product, side = variant
        build = v.read(folder / 'preparation' / product / 'report' / side / 'init-build.json')
        assert record['source'] == build[b.FAMILIES[family] + '/worker.c']
        assert re.fullmatch('[0-9a-f]{64}', record['program'])
        assert binaries.setdefault(variant, record['program']) == record['program']
        assert record['stats']['ns'] >= 500_000_000
        v.sample(dict(key=case, **record['stats']), selection()[case], None)
        path = directory / (key + '.txt.gz')
        data = gzip.decompress(path.read_bytes())
        assert record['sha256'] == v.sha(data) and data.startswith(b'Flat profile:')
        work, = [line.split() for line in data.decode().splitlines() if re.search(r' f\d+_Work$', line)]
        assert int(work[3]) == record['stats']['calls']
    return len(meta)


def decision(folder, owner, flags):
    def repeated(field):
        return [x for x in flags[0][field] if x in flags[1][field]]
    blocked = [x for x in repeated('time') if x[1][1] == 'K']
    control = [x for x in repeated('time') if x[1][1] == 'O']
    classical = [x for x in repeated('lower_above_one') if x[1].startswith('LK')]
    return dict(owner=owner, lots=[1296, 1296], comparisons=126, limits_per_series=90, controls_per_series=36,
                blocks=blocked, original_control=control, persistent_rss=repeated('rss'),
                persistent_lower=repeated('lower_above_one'), classical_review=classical,
                single_series=[[t, *x] for t in (0, 1) for x in flags[t]['time']
                               if x not in flags[1 - t]['time']],
                profile_count=profiles(folder, flags), time_gate='FAIL' if blocked else 'REVIEW' if classical else 'PASS')


def outputs(folder, owner):
    events(folder)
    raw, ratios, memory, positions = [], [], [], []
    signals = []
    for t, label in enumerate(['main', 'repeat']):
        rows, order = parse(folder, owner, t)
        positions.extend(order)
        raw.extend(summary(rows, label))
        flags, observations, growth = relative(rows, label)
        assert flags == v.read(folder / ['alerts.json', 'again.json'][t])
        signals.append(flags)
        ratios.extend(observations)
        memory.extend(growth)
    verdict = decision(folder, owner, signals)
    rounds = ' '.join('r' + str(i) for i in range(2, 18))
    generated = {
        'summary.tsv': v.csv_table(
            'series key variant bytes compressed fraction calls ns_op mad min max MiB_s mad_MiB_s min_MiB_s max_MiB_s '
            'rss_kib mad_rss min_rss max_rss idle_kib mad_idle min_idle max_idle empty_kib mad_empty min_empty max_empty '
            + rounds, raw),
        'ratios.tsv': v.csv_table(
            'series key variant reference scope median mad min max q04 q13 variant_first reference_first first8 last8 '
            'drift order_disagrees includes_1 reaches_1_10 alert exact_median ' + rounds, ratios),
        'memory.tsv': v.csv_table(
            'series key variant reference metric current prior difference paired mad min max ' + rounds, memory),
        'positions.tsv': v.csv_table('series round index key p0 p1 p2 p3 p4 p5 p6 p7', positions),
        'decision.json': json.dumps(verdict, ensure_ascii=False, sort_keys=True, indent=2) + '\n',
    }
    return generated, verdict


def audit(folder, owner, write=False, full=True):
    manifest = folder / 'SHA256SUMS'
    if not write:
        assert manifest.read_text() == v.sums(folder)
    identity(folder, owner, full)
    generated, verdict = outputs(folder, owner)
    for filename, content in generated.items():
        if write:
            (folder / filename).write_text(content)
        assert (folder / filename).read_text() == content
    if write:
        manifest.write_text(v.sums(folder))
    assert manifest.read_text() == v.sums(folder)
    return verdict


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--owner', choices=SEEDS, required=True)
    p.add_argument('--write', action='store_true')
    args = p.parse_args()
    verdict = audit(args.folder.resolve(), args.owner, args.write)
    print(json.dumps(verdict, indent=2))
    if verdict['blocks']:
        raise SystemExit('FAIL de K por exceso de tiempo repetido')
    if verdict['classical_review']:
        raise SystemExit('Se requiere investigar un encarecimiento persistente del clásico')
