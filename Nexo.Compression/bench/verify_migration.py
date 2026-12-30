"""Reconstrucción de las series de compilador sin ejecutar ni importar su planificador."""
import argparse
import csv
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
import hashlib
from io import StringIO
import json
from pathlib import Path
import random
import re
from statistics import median
import subprocess
import sys

if not __debug__:
    raise SystemExit('Se requieren las aserciones de Python.')

BENCH = Path(__file__).resolve().parent
PACKAGE = BENCH.parent
BANK = '7c71b8e28c911671fb9f053af4d4670085027334'
PRODUCT = '21d076782fa7366942353c1609618c8b67202fbd'
DEFAULT = [67108864, 268435456, 65536, 1024, 131072]
LARGE = [536870912, 536870912, 65536, 1024, 131072]
SEEDS = {'C': 0x1951C307, 'D': 0x1951D307}
TARGET = 250000000
MAX = Fraction(11, 10)
SOURCES = {
    'A': ('bc58b9b20bae1bdea09893579591d61b54f5f867',
          'ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910'),
    'B': ('07ac8865adada732f82f264d90a5fce9d33709a0',
          '186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d'),
}


def read(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    return sha(path.read_bytes())


def files(folder):
    return {str(p.relative_to(folder)): digest(p) for p in sorted(folder.rglob('*'))
            if p.is_file() and p.name != 'SHA256SUMS'}


def sums(folder):
    return ''.join(f'{digest}  {name}\n' for name, digest in files(folder).items())


@lru_cache
def show(ref, relative):
    return subprocess.check_output(['git', 'show', ref + ':' + PACKAGE.name + '/' + relative], cwd=PACKAGE)


@lru_cache
def history():
    for path in ['bench/corpus.py', 'tests/writer.py', 'tests/streams.py',
                 'bench/results/cases.json', 'bench/init/results/cases.json']:
        assert (PACKAGE / path).read_bytes() == show(PRODUCT, path)
    worker = show(PRODUCT, 'bench/nexo/main.n').decode()
    own = worker[worker.index('fn Own('):worker.index('fn Run(')]
    pump = worker[worker.index('fn Work('):worker.index('fn Own(')]
    assert 'compression.DefaultLimits()' in own
    assert 'compression.Limits(536870912, 536870912, 65536, 1024, 131072)' in pump
    assert pump.index('return stats;') < pump.index('compression.Limits')
    for path in ['examples/consumer/main.n', 'bench/init/worker.n.in']:
        assert b'compression.DefaultLimits()' in show(PRODUCT, path)
    return read(BENCH / 'results/cases.json'), read(BENCH / 'init/results/cases.json')


def selection():
    historical, constructors = history()
    result = {}
    streams = ['c.zlib.P.-.nexo.1', 'c.zlib.P.-.nexo.0', 'd.zlib.P.dynamic.nexo.-',
               'c.gzip.L.-.nexo.1', 'd.gzip.L.multi.nexo.-', 'c.raw.R.-.nexo.0',
               'd.raw.R.stored.nexo.-', 'd.raw.Z.fixed.nexo.-']
    keys = [key for key, row in historical.items() if row['engine'] == 'nexo'
            and row['phase'] in ('ram', 'archivos')]
    for data in 'ZRLP':
        keys.extend([f'memoria.c.raw.{data}.-.nexo.1', f'memoria.c.raw.{data}.-.nexo.0',
                     f'memoria.d.raw.{data}.dynamic.nexo.-'])
    for size in [1, 32767, 32768, 32769]:
        keys.extend([f'mensajes.c.raw.m{size}.-.nexo.1', f'mensajes.d.raw.m{size}.z6.nexo.-'])
    keys.extend(['conocido.c.raw.R.-.nexo.0', 'conocido.d.raw.R.stored.nexo.-'])
    for width in ('4', '64'):
        keys.extend(['flujo' + width + '.' + suffix for suffix in streams])
    assert len(keys) == len(set(keys)) == 78
    for key in keys:
        row = historical[key]
        result[key] = dict(row, limits=DEFAULT if key.startswith(('memoria.', 'mensajes.')) else LARGE)
        if key.startswith('flujo'):
            fingerprint, n = row['output_sha'], row['made']
            result['sumidero.{}.{}'.format(row['chunk'], fingerprint)] = {
                'mode': 'sink', 'phase': 'sumidero', 'orig': n, 'used': n, 'made': n, 'compressed': None,
                'chunk': row['chunk'], 'input_sha': fingerprint, 'output_sha': fingerprint, 'fmt': 0,
                'operation': 'd', 'level': 0, 'repeat': 1, 'fnv': row['fnv'], 'opens': 0, 'copies': 0,
                'copied': 0, 'limits': None}
    for key in ['d.gzip.L.multi.nexo.-', 'd.zlib.P.dynamic.nexo.-', 'd.zlib.R.dynamic.nexo.-']:
        result['ejemplo.' + key] = dict(historical['archivos.' + key], limits=DEFAULT, mode='example',
                                        phase='ejemplo')
    for task, row in constructors.items():
        compressed = row['used' if task[0] == 'D' else 'made']
        result['inicio.' + task] = dict(row, orig=row['raw'], limits=DEFAULT, mode='init',
                                         phase='inicio', compressed=compressed)
    assert len(result) == 106
    return result


@lru_cache
def material():
    sys.path.insert(0, str(PACKAGE / 'tests'))
    from corpus import corpus
    from writer import reference
    data = corpus()
    by_hash = {sha(v): v for v in data.values()}
    for size in [1, 32767, 32768, 32769]:
        data['m' + str(size)] = data['L'][:size]
    for key, row in sorted(selection().items()):
        if row['mode'] not in ('own', 'pre'):
            continue
        identity = row['output_sha']
        if identity not in by_hash:
            plain = data[row['data']]
            if row['operation'] == 'c':
                plain, visits = reference(plain, bool(row['level']))
                assert visits <= 16
            assert sha(plain) == identity
            by_hash[identity] = plain
    return by_hash


def bank_revision(actual, owner):
    assert re.fullmatch(r'[0-9a-f]{40}', actual)
    if actual == BANK:
        return
    parent = subprocess.run(['git', 'rev-parse', '--verify', actual + '^'], cwd=PACKAGE,
                            capture_output=True, text=True)
    assert parent.returncode == 0
    if owner == 'C':
        assert parent.stdout.strip() == BANK
        added = subprocess.check_output(['git', 'diff', '--name-only', BANK, actual],
                                        cwd=PACKAGE, text=True).splitlines()
        assert set(added) == {PACKAGE.name + '/' + x for x in [
            'bench/verify_migration.py', 'bench/test_verify_migration.py', 'docs/verificacion-migracion.md']}
    else:
        assert subprocess.run(['git', 'merge-base', '--is-ancestor', BANK, actual], cwd=PACKAGE).returncode == 0


def identity(report, owner):
    info = read(report / 'system.json')
    assert (info['product'], info['owner']) == (PRODUCT, owner)
    bank_revision(info['bank'], owner)
    assert info['seeds'] == SEEDS and info['seed'] == SEEDS[owner]
    assert (info['target'], info['warm'], info['rounds']) == (TARGET, 2, 16)
    assert info['assets'] == digest(report / 'assets.json')
    machine = info['machine']
    assert machine['pages'] == 4096 and machine['libc'] == ['glibc', '2.41']
    assert isinstance(machine['affinity'], int) and machine['limits']['AS'][0] == -1
    assert machine['child_env'] == {'LC_ALL': 'C', 'TZ': 'UTC', 'PATH': '/usr/bin:/bin'}
    known = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', BANK, '--', 'bench/migration'],
                                    cwd=PACKAGE, text=True).splitlines()
    known = {n.removeprefix('bench/migration/') for n in known if not n.endswith('.md')}
    assert len(known) == 23 and known == set(info['scripts'])
    for name, expected in info['scripts'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert sha(show(BANK, 'bench/migration/' + name)) == expected == sha(show(info['bank'], 'bench/migration/' + name))
    for compiler, (revision, fingerprint) in SOURCES.items():
        directory = report / compiler
        ident = read(directory / 'compiler.json')
        assert ident['sha256'] == fingerprint
        assert ident['cli'] == {'version': '0.9.0', 'revision': revision, 'dirty': False}
        assert set(info['inputs'][compiler]) == {'compiler', 'sources', 'binaries', 'init-build',
                                                'cases', 'captures', 'init', 'io'}
        for key, expected in info['inputs'][compiler].items():
            assert digest(directory / (key + '.json')) == expected
    assert read(report / 'selection.json') == selection()
    return info


def sample(row, spec, io):
    key = row['key']
    for name in ('ns', 'calls', 'empty', 'idle', 'rss'):
        assert type(row[name]) is int and row[name] > 0, (key, name)
    ns, calls = row['ns'], row['calls']
    assert ns >= TARGET and ns >= calls
    assert [row['used'], row['made']] == [spec['used'], spec['made']]
    assert row['control'][-1] == row['idle']
    mode = spec['mode']
    if mode == 'example':
        duration = row['control'][2]
        assert duration > 0 and row['control'][:2] == [spec['used'], spec['made']]
        assert len(row['children']) == calls
        assert all(t > 0 and p > 0 for t, p in row['children'])
        assert sum(t for t, _ in row['children']) == ns
        assert ns - row['children'][-1][0] < TARGET
        assert max(p for _, p in row['children']) == row['rss']
        assert row['stdout'] == io[key]['stdout'] and row['file'] == spec['output_sha']
        return
    assert spec['fnv'] == row['fnv']
    if mode == 'init':
        assert row['control'][:-1] == [0, 0, spec['used'], 0 if key.endswith('-create') else 4096, 0, 0, 0]
        assert row['steps'] == spec['steps']
        expected = calls * (spec['steps'] + spec['fnv'])
    else:
        assert all(row[k] == spec[k] for k in ['opens', 'copies', 'copied'])
        source = 0 if mode == 'file' else spec['used'] // spec['repeat']
        room = spec['made'] + 1 if mode == 'pre' else spec['chunk'] * (mode in ('file', 'flow'))
        assert row['control'][:-1] == [0, 0, source, room, 0, 0, 0, 0, spec['chunk'] * (mode == 'file')]
        if mode == 'file':
            assert row['file'] == spec['output_sha'] and spec['opens'] == io[key]['opens']
        expected = 0
        if mode in ('own', 'pre'):
            data = material()[spec['output_sha']]
            q, n = divmod(calls, len(data))
            expected = q * sum(data) + sum(data[:n])
    assert row['probe'] == expected % 2**32, key


def sequence(main, enabled, seed, again):
    index = {name: i for i, name in enumerate(sorted(main))}
    for r in range(18):
        keys = sorted(enabled)
        random.Random(seed + r + 1000 * again).shuffle(keys)
        for k in keys:
            odd = (index[k] + r + again) % 2
            order = ('B', 'A') if odd else ('A', 'B')
            if k.startswith('inicio.'):
                classic = [('classic', s) for s in order]
                checked = [('checked', s) for s in reversed(order)]
                variants = checked + classic if odd else classic + checked
            else:
                variants = [('main', s) for s in order]
            yield r, k, variants


def seal(previous, item):
    canonical = json.dumps(item, separators=(',', ':'), ensure_ascii=False, sort_keys=True)
    return sha((previous + canonical).encode())


def series(report, label, owner, enabled):
    expected = selection()
    io = read(report / 'A/io.json')
    if not enabled:
        assert not (report / (label + '.jsonl')).exists()
        return {}
    lines = (report / (label + '.jsonl')).read_text().splitlines()
    assert len(lines) == 18 * len(enabled)
    selected = sequence(expected, enabled, SEEDS[owner], label == 'repeat')
    chain = seal(digest(report / 'system.json'), label)
    collected = defaultdict(list)
    for i, (line, (r, key, variants)) in enumerate(zip(lines, selected, strict=True)):
        group = json.loads(line)
        stated = group.pop('seal')
        chain = seal(chain, group)
        assert stated == chain, (label, i)
        assert [group['round'], group['key'], group['index']] == [r, key, i]
        assert len(group['pairs']) == len(variants), (label, key, i)
        for pos, (row, (family, side)) in enumerate(zip(group['pairs'], variants, strict=True)):
            assert [row[k] for k in ['round', 'key', 'family', 'side']] == [r, key, family, side]
            sample(row, expected[key], io)
            if r >= 2:
                collected[key, family, side].append(dict(row, pos=pos, time=Fraction(row['ns'], row['calls'])))
    for data in collected.values():
        assert [x['round'] for x in data] == list(range(2, 18))
        assert sum(x['pos'] % 2 for x in data) == 8
    return collected


def comparisons(rows):
    for key in sorted({key for key, _, _ in rows}):
        if key.startswith('inicio.'):
            pairs = [('classic', 'A', 'classic', 'B'), ('checked', 'A', 'checked', 'B'),
                     ('classic', 'A', 'checked', 'A'), ('classic', 'B', 'checked', 'B')]
        else:
            pairs = [('main', 'A', 'main', 'B')]
        for f, a, g, b in pairs:
            base, contender = rows[key, f, a], rows[key, g, b]
            ratios = [y['time'] / x['time'] for x, y in zip(base, contender, strict=True)]
            forward = [x['pos'] < y['pos'] for x, y in zip(base, contender, strict=True)]
            assert len(ratios) == 16 and sum(forward) == 8
            yield [key, f, a, g, b], base, contender, ratios, forward


def decisions(rows):
    time, memory = [], []
    for tag, base, contender, ratios, _ in comparisons(rows):
        if not tag[0].startswith('ram.') and median(ratios) > MAX:
            time.append(tag)
        if median(x['rss'] for x in contender) > median(x['rss'] for x in base):
            memory.append(tag)
        key = tag[0]
        if key.startswith('ram.') and '128.' in key:
            small = key.replace('128.', '8.')
            for side in 'AB':
                eight, large = (median(x['rss'] for x in rows[k, 'main', side]) for k in (small, key))
                if large > eight:
                    memory.append([key, 'growth', side, small, side])
    return dict(time=time, rss=memory)


def retest(first):
    enabled = {x[0] for x in first['rss'] + first['time']}
    for key in sorted(enabled):
        if key.startswith('ram.'):
            enabled.add(key.replace("128.", "8.") if "128." in key else key.replace("8.", "128."))
    return enabled


def display(value):
    if value is None:
        return '-'
    if isinstance(value, (float, Fraction)):
        return f'{float(value):.8f}'
    return str(value)


def csv_table(columns, rows):
    stream = StringIO()
    table = csv.writer(stream, delimiter='\t', lineterminator='\n')
    table.writerow(columns.split())
    for row in rows:
        assert len(row) == len(columns.split()), (columns, row)
        table.writerow(map(display, row))
    return stream.getvalue()


def stats(values):
    middle = median(values)
    return [middle, median(abs(x - middle) for x in values), min(values), max(values)]


def tables(first, second):
    specs = selection()
    raw, relative, growth = [], [], []
    for label, rows in [('main', first), ('repeat', second)]:
        for (key, family, side), values in sorted(rows.items()):
            spec = specs[key]
            original, size = spec['orig'], spec['compressed']
            times = [x['time'] for x in values]
            rate = ([Fraction(original * 10**9, 1 << 20) / t for t in times] if original else [])
            row = [label, key, family, side, original, size, size / original if size and original else None,
                   sum(x['calls'] for x in values), *stats(times), *(stats(rate) if rate else [None] * 4)]
            for k in ['rss', 'idle', 'empty']:
                row.extend(stats([v[k] for v in values]))
            raw.append(row)
            if key.startswith('ram.') and '128.' in key:
                small = rows[key.replace('128.', '8.'), family, side]
                rss = [x['rss'] for x in values]
                control = [x['rss'] for x in small]
                deltas = [b - a for a, b in zip(control, rss, strict=True)]
                growth.append([label, key, side, median(control), median(rss), median(rss) - median(control),
                               *stats(deltas), median(x['idle'] for x in small), median(x['idle'] for x in values)])
        for tag, left, right, ratios, forward in comparisons(rows):
            lower, upper = sorted(ratios)[3], sorted(ratios)[12]
            by_order = [median(t for t, f in zip(ratios, forward) if f == flag) for flag in [True, False]]
            early, late = median(ratios[:8]), median(ratios[8:])
            slower = median(ratios) > MAX
            memory = median(x['rss'] for x in right) - median(x['rss'] for x in left)
            if tag[0].startswith('ram.'):
                status = 'solo_RSS'
            elif slower:
                status = 'alerta'
            elif lower <= 1 <= upper:
                status = 'incluye_1'
            else:
                status = 'menor' if upper < 1 else 'mayor'
            relative.append([label, *tag, *stats(ratios), lower, upper, *by_order, early, late,
                             late / early, int(upper >= MAX), int(min(by_order) <= 1 <= max(by_order)),
                             memory, status, *ratios])
    return {
        'summary.tsv': csv_table(
            'series key family side bytes compressed fraction calls ns_op mad min max '
            'MiB_s mad_MiB_s min_MiB_s max_MiB_s rss_kib mad_rss min_rss max_rss '
            'idle_kib mad_idle min_idle max_idle empty_kib mad_empty min_empty max_empty', raw),
        'ratios.tsv': csv_table(
            'series key base_family base_side family side median mad min max q04 q13 AB BA first8 last8 '
            'drift reaches_1_10 order_disagrees delta_rss_kib state ' + ' '.join('r' + str(i) for i in range(2, 18)),
            relative),
        'growth.tsv': csv_table(
            'series key side small large delta median_paired mad min max control_small control_large', growth),
    }


def verify_events(folder, repeat):
    events = [json.loads(line) for line in (folder / 'events.jsonl').read_text().splitlines()]
    assert [x['stamp'] for x in events] == sorted(x['stamp'] for x in events)
    for label, total in [('main', 106 * 18), ('repeat', 18 * len(repeat))]:
        actions = [x for x in events if x['series'] == label]
        if not total:
            assert not actions
            continue
        assert actions[0]['offset'] == 0 and actions[0]['event'] == 'start'
        assert actions[-1]['event'] == 'finish' and actions[-1]['offset'] == total
        offsets = [x['offset'] for x in actions if 'offset' in x]
        assert offsets == sorted(offsets)
        for item in actions:
            if item['event'] == 'start':
                assert item['total'] == total
            elif item['event'] == 'incomplete':
                path = folder / item['stored']
                assert path.stat().st_size == item['bytes'] and digest(path) in path.name
            else:
                assert item['event'] in ('finish', 'failure')


def profiles(folder, flags):
    index = read(folder / 'profiles/index.json')
    alerts = {r[0] for r in flags['time']}
    names = set()
    specs = selection()
    for key in alerts:
        constructors = specs[key]['mode'] == 'init'
        for side in 'AB':
            for family in ('classic', 'checked') if constructors else ('main',):
                tag = '.'.join([key, family, side])
                names.add(tag)
                meta = index[tag]
                if constructors:
                    sha_c = read(folder / side / 'init-build.json')[family + '/worker.c']
                else:
                    exe = 'consumer' if specs[key]['mode'] == 'example' else 'nexo-worker'
                    sha_c = read(folder / side / 'binaries.json')['bin/' + exe + '.c']
                assert meta['source'] == sha_c and meta['stats']['ns'] >= 500000000
                assert meta['stats']['made'] == specs[key]['made']
                assert 'Flat profile:' in (folder / 'profiles' / (tag + '.txt')).read_text()
    assert set(index) == names


def measurements(folder, owner):
    info = identity(folder, owner)
    first = series(folder, 'main', owner, selection())
    flags = decisions(first)
    assert read(folder / 'alerts.json') == flags
    enabled = retest(flags)
    second = series(folder, 'repeat', owner, enabled)
    repeated = decisions(second)
    assert read(folder / 'again.json') == repeated
    verify_events(folder, enabled)
    profiles(folder, flags)
    blocks = [r for r in flags['time'] if r in repeated['time']]
    generated = tables(first, second)
    verdict = dict(owner=info['owner'], bank=info['bank'], samples=18 * len(first), repeated=18 * len(second),
                   first_time=len(flags['time']), first_rss=len(flags['rss']),
                   repeats=len(enabled), blocks=blocks, persistent_rss=[
                       r for r in flags['rss'] if r in repeated['rss']])
    generated['decision.json'] = json.dumps(verdict, indent=2, sort_keys=True, ensure_ascii=False) + '\n'
    return generated, verdict


def audit(folder, owner, write=False, full=True):
    manifest = folder / 'SHA256SUMS'
    if not write:
        assert manifest.read_text() == sums(folder)
    generated, verdict = measurements(folder, owner)
    if full:
        sys.path.insert(0, str(BENCH / 'migration'))
        from observations import inspect
        assert inspect(folder, True) == read(folder / 'divergences.json')
    for key, output in generated.items():
        if write:
            (folder / key).write_text(output)
        assert (folder / key).read_text() == output
    if write:
        manifest.write_text(sums(folder))
    assert manifest.read_text() == sums(folder)
    return verdict


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--owner', required=True, choices=SEEDS)
    p.add_argument('--write', action='store_true', help='Crear tablas y manifiesto en la nueva serie')
    args = p.parse_args()
    result = audit(args.folder.resolve(), args.owner, args.write)
    print(json.dumps(result, indent=2))
    if result['blocks']:
        raise SystemExit('FAIL por exceso de tiempo repetido')


if __name__ == '__main__':
    main()
