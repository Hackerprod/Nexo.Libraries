"""Campaña pareada sobre las extracciones verificadas. Reanuda por par completo."""
import argparse
import fcntl
from fractions import Fraction
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess

from common import (COMPILERS, DEFAULT, ENV, PRODUCT, ROOT, digest, dump, git, load,
                    script_hashes, sha, stamp, system, text, tree)

TARGET = 250_000_000
WARM = 2
ROUNDS = 16
SEEDS = {'C': 0x1951C307, 'D': 0x1951D307}
SIDES = ('A', 'B')
INIT = ('classic', 'checked')
FIELDS = 'used made fnv opens copies copied'.split()


def chosen(r):
    phase, op, fmt, data = (r[k] for k in ('phase', 'operation', 'fmt', 'data'))
    kind = r['label'] if op == 'c' else r['variant']
    if phase in ('ram', 'archivos'):
        return True
    if phase == 'memoria':
        return fmt == 0 and kind in ('Fast', 'Store', 'dynamic')
    if phase == 'conocido':
        return data == 'R' and fmt == 0 and kind in ('Store', 'stored')
    if phase == 'mensajes':
        return data in ('m1', 'm32767', 'm32768', 'm32769') and kind in ('Fast', 'z6')
    return kind in {('P', 1): ['Fast', 'Store', 'dynamic'], ('L', 2): ['Fast', 'multi'],
                    ('R', 0): ['Store', 'stored'], ('Z', 0): ['fixed']}.get((data, fmt), [])


def plan(report):
    index = {}
    for key, row in load(report / 'A/cases.json').items():
        if not chosen(row):
            continue
        index[key] = row
        if row['phase'].startswith('flujo'):
            tag = 'sumidero.{}.{}'.format(row['chunk'], row['output_sha'])
            data = row['made']
            index[tag] = dict(mode='sink', phase='sumidero', orig=data, used=data, made=data,
                              compressed=None, chunk=row['chunk'], input_sha=row['output_sha'],
                              output_sha=row['output_sha'], fmt=0, operation='d', level=0, repeat=1,
                              fnv=row['fnv'], opens=0, copies=0, copied=0, limits=None)
    for key, row in load(report / 'A/init.json').items():
        index['inicio.' + key] = dict(row, mode='init', phase='inicio', limits=DEFAULT, orig=row['raw'],
                                      compressed=row['used' if key.startswith('D') else 'made'])
    for key in load(report / 'A/io.json'):
        if key.startswith('ejemplo'):
            row = index[key.replace('ejemplo', 'archivos')]
            index[key] = dict(row, mode='example', phase='ejemplo', limits=DEFAULT)
    assert len(index) == 106 and sum(2 if r['mode'] == 'init' else 1 for r in index.values()) == 115
    return index


def timetable(keys, chosen_keys, seed, replica):
    stable = sorted(keys)
    for r in range(WARM + ROUNDS):
        active = sorted(chosen_keys)
        random.Random(seed + 1000 * replica + r).shuffle(active)
        for k in active:
            i = stable.index(k)
            rev = (i + r + replica) % 2
            families = INIT if keys[k]['mode'] == 'init' else ('main',)
            group = [(family, side) for family in (families[::-1] if rev else families)
                     for side in (SIDES[::-1] if rev ^ (family == 'checked') else SIDES)]
            yield r, k, group


def validate(work, owner, cpu, measured):
    report = work / 'report'
    from observations import inspect
    assert inspect(report, True) == load(report / 'divergences.json')
    parts = {}
    for name in SIDES:
        side = work / name
        record = report / name
        rev, exe = COMPILERS[name]
        info = load(record / 'compiler.json')
        assert (info['cli']['revision'], info['sha256']) == (rev, exe)
        assert info['cli']['dirty'] is False
        assert digest(os.environ['NEXO_EXE_' + name]) == exe
        assert text('git', '-C', os.environ['NEXO_REF_' + name], 'rev-parse', 'HEAD') == rev
        assert json.loads(text(os.environ['NEXO_EXE_' + name], 'version', '--json')) == info['cli']
        assert load(record / 'sources.json') == tree(side / ROOT.name)
        for p in ('binaries.json', 'init-build.json'):
            for relative, fingerprint in load(record / p).items():
                assert digest(side / relative) == fingerprint, relative
        files = ['compiler', 'sources', 'binaries', 'init-build', 'cases', 'captures', 'init', 'io']
        parts[name] = {p: digest(record / (p + '.json')) for p in files}
        for path in (side / 'sink').iterdir():
            assert digest(path) == path.name
        for key, row in load(record / 'init.json').items():
            assert digest(side / 'inputs' / key) == row['input_sha']
        assert int(text(side / 'bin/launch', side / 'bin/launch', 'empty')) > 0
    for item in ['sources', 'cases', 'init', 'io']:
        assert parts['A'][item] == parts['B'][item], item
    a, b = (load(report / n / 'captures.json') for n in SIDES)
    assert a.keys() == b.keys()
    assert all(a[k][1:-1] == b[k][1:-1] for k in a)
    assert tree(work / 'assets/sources') == load(report / 'assets.json')['sources']
    scripts = script_hashes()
    revision = git('rev-parse', 'HEAD')
    if measured:
        for path, expected in scripts.items():
            obj = f'{revision}:{ROOT.name}/bench/migration/{path}'
            assert sha(subprocess.check_output(['git', 'show', obj], cwd=ROOT)) == expected, obj
    return dict(product=PRODUCT, bank=revision, scripts=scripts, machine=system(cpu), owner=owner,
                assets=digest(report / 'assets.json'), inputs=parts, seeds=SEEDS, seed=SEEDS[owner],
                target=TARGET, warm=WARM, rounds=ROUNDS, clock='time.Ticks / CLOCK_MONOTONIC')


def source(work, side, key, row):
    if row['mode'] == 'init':
        return side / 'inputs' / key.split('.')[1]
    if row['mode'] == 'sink':
        return side / 'sink' / row['input_sha']
    name = row['data'][0] if row['phase'] == 'ram' else row['data']
    if row['operation'] == 'd':
        name += '.' + ('raw', 'zlib', 'gzip')[row['fmt']] + '.' + row['variant']
    return work / 'assets/sources' / name


def select(work, side, key, row):
    src = source(work, side, key, row)
    assert digest(src) == row['input_sha']
    target = side / 'current/input'
    target.unlink(missing_ok=True)
    os.link(src, target)
    (side / 'current/output').unlink(missing_ok=True)
    assert not (side / 'current/output.part').exists()


def execute(side, *args):
    proc = subprocess.run(list(map(str, args)), cwd=side / 'current', env=ENV, capture_output=True,
                          timeout=150, text=True)
    if proc.returncode or proc.stderr:
        raise RuntimeError((proc.returncode, proc.stderr, proc.stdout[:256]))
    return proc.stdout


def example(side, key, row, controls, target, binary=None):
    launch = side / 'bin/example'
    output = side / 'current/output'
    ctl = execute(side, launch, side / 'bin/control', int(row['opens'] == 2), row['used'],
                  row['made'], *controls['actions'])
    used, made, elapsed, rss = map(int, ctl.split())
    assert (used, made) == (row['used'], row['made']) and elapsed > 0 and rss > 0
    assert output.read_bytes() == bytes(made)
    output.unlink()
    records, ns = [], 0
    while ns < target:
        reply = execute(side, launch, binary or side / 'bin/consumer', 'gzip' if row['fmt'] == 2 else 'zlib',
                        'input', 'output')
        assert reply.startswith(controls['stdout']) and digest(output) == row['output_sha']
        assert not (side / 'current/output.part').exists()
        elapsed, peak = map(int, reply[len(controls['stdout']):].split())
        assert elapsed > 0 and peak > 0
        records.append([elapsed, peak])
        ns += elapsed
        output.unlink()
    return dict(control=list(map(int, ctl.split())), children=records, ns=ns, calls=len(records),
                used=used, made=made, rss=max(x[1] for x in records), idle=rss,
                stdout=controls['stdout'], file=row['output_sha'])


def probe_bytes(data, calls):
    if not data:
        return 0
    n, extra = divmod(calls, len(data))
    return (n * sum(data) + sum(data[:extra])) & 0xffffffff


def batch(work, key, row, side_name, family, target=TARGET, profile=None):
    side = work / side_name
    launch = side / 'bin/launch'
    select(work, side, key, row)
    first = int(execute(side, launch, launch, 'empty'))
    assert first > 0
    mode = row['mode']
    if mode == 'example':
        ctl = load(work / 'report' / side_name / 'io.json')[key]
        return dict(empty=first, **example(side, key, row, ctl, target, profile))

    def run(goal):
        if mode == 'init':
            args = [profile or side / family / 'worker', *key.split('.')[1].split('-'),
                    goal, row['made'], row['fnv']]
        else:
            args = [profile or side / 'bin/nexo-worker', mode, int(row['operation'] == 'c'),
                    row['fmt'], row['level'], row['chunk'], row['repeat'], row['made'], goal, 'nexo']
        return list(map(int, execute(side, launch, *args).split()))

    control = run(-1)
    stats = run(target)
    ns, calls, used, made = stats[:4]
    assert ns >= target and calls > 0 and stats[-1] > 0 and control[-1] > 0
    data = dict(control=control, empty=first, ns=ns, calls=calls, used=used, made=made,
                rss=stats[-1], idle=control[-1])
    if mode == 'init':
        assert control[:-1] == [0, 0, row['used'], 0 if key.endswith('create') else 4096, 0, 0, 0]
        assert stats[2:6] == [row[k] for k in ('used', 'made', 'steps', 'fnv')]
        assert stats[6] == (row['fnv'] + row['steps']) * calls & 0xffffffff
        return dict(data, steps=stats[4], fnv=stats[5], probe=stats[6])
    resident = 0 if mode == 'file' else row['used'] // row['repeat']
    room = made + 1 if mode == 'pre' else row['chunk'] if mode in ('flow', 'file') else 0
    assert control[:-1] == [0, 0, resident, room, 0, 0, 0, 0, row['chunk'] if mode == 'file' else 0]
    assert stats[2:8] == [row[k] for k in FIELDS]
    if mode in ('pre', 'own'):
        raw = (side / 'sink' / row['output_sha']).read_bytes()
        assert len(raw) == made and stats[8] == probe_bytes(raw, calls)
    else:
        assert stats[8] == 0
    if mode == 'file':
        data['file'] = digest(side / 'current/output')
        assert data['file'] == row['output_sha']
    return dict(data, fnv=stats[4], opens=stats[5], copies=stats[6], copied=stats[7], probe=stats[8])


def alerts(rows):
    table = {(x['round'], x['key'], x['family'], x['side']): x for x in rows if x['round'] >= WARM}
    times, memory = [], []
    rounds = range(WARM, WARM + ROUNDS)
    for key in sorted({r['key'] for r in rows}):
        families = INIT if key.startswith('inicio') else ('main',)
        pairs = [((family, 'A'), (family, 'B')) for family in families]
        if families == INIT:
            pairs.extend((('classic', s), ('checked', s)) for s in SIDES)
        for a, b in pairs:
            left, right = ([table[r, key, *tag] for r in rounds] for tag in (a, b))
            ratios = [Fraction(y['ns'] * x['calls'], y['calls'] * x['ns']) for x, y in zip(left, right)]
            if not key.startswith('ram.') and median(ratios) > Fraction(11, 10):
                times.append([key, *a, *b])
            if median(x['rss'] for x in right) > median(x['rss'] for x in left):
                memory.append([key, *a, *b])
        if key.startswith('ram.') and '128.' in key:
            small = key.replace('128.', '8.')
            if (WARM, small, 'main', 'A') not in table:
                continue
            for s in SIDES:
                peaks = [median(table[r, k, 'main', s]['rss'] for r in rounds) for k in (small, key)]
                if peaks[1] > peaks[0]:
                    memory.append([key, 'growth', s, small, s])
    return dict(time=times, rss=memory)


def repeat_keys(flags):
    keys = {entry[0] for pair in flags.values() for entry in pair}
    for key in list(keys):
        if key.startswith('ram.'):
            keys.add(key.replace('128.', '8.') if '128.' in key else key.replace('8.', '128.'))
    return keys


def encoded(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def chain(head, record):
    return sha((head + encoded(record)).encode())


def save_event(report, **data):
    with (report / 'events.jsonl').open('a') as f:
        print(encoded(dict(stamp=stamp(), **data)), file=f)


def run_series(work, keys, subset, identity, replica):
    report = work / 'report'
    series = 'repeat' if replica else 'main'
    path = report / (series + '.jsonl')
    sequence = list(timetable(keys, subset, identity['seed'], replica))
    rows = []
    head = chain(digest(report / 'system.json'), series)
    prefix = []
    if path.exists():
        raw = path.read_bytes()
        if raw and not raw.endswith(b'\n'):
            at = raw.rfind(b'\n') + 1
            tail = raw[at:]
            evidence = series + '-' + sha(tail) + '.partial'
            (report / evidence).write_bytes(tail)
            save_event(report, series=series, event='incomplete', bytes=len(tail), stored=evidence)
            with path.open('r+b') as stream:
                stream.truncate(at)
        for line in path.read_text().splitlines():
            item = json.loads(line)
            seal = item.pop('seal')
            head = chain(head, item)
            assert head == seal
            rows.extend(item['pairs'])
            prefix.append((item['round'], item['key'], [(p['family'], p['side']) for p in item['pairs']]))
    assert prefix == sequence[:len(prefix)]
    if len(prefix) == len(sequence):
        return rows
    save_event(report, series=series, offset=len(prefix), total=len(sequence), event='start')
    with path.open('a', buffering=1) as stream:
        for index, (r, key, group) in enumerate(sequence[len(prefix):], start=len(prefix)):
            if index % len(subset) == 0:
                print(stamp(), series, r, len(subset), flush=True)
            try:
                pairs = []
                for family, name in group:
                    sample = batch(work, key, keys[key], name, family)
                    pairs.append(dict(round=r, key=key, side=name, family=family, **sample))
                item = dict(round=r, key=key, index=index, pairs=pairs)
                head = chain(head, item)
                print(encoded(dict(item, seal=head)), file=stream)
                rows.extend(pairs)
            except BaseException as exc:
                save_event(report, series=series, offset=index, event='failure', key=key,
                           error=type(exc).__name__, partial=pairs)
                raise
    save_event(report, series=series, offset=len(sequence), event='finish')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--cpu', type=int, required=True)
    p.add_argument('--owner', choices=SEEDS, required=True)
    p.add_argument('--measure', action='store_true')
    p.add_argument('--main-only', action='store_true')
    args = p.parse_args()
    work, report = args.work.resolve(), args.work.resolve() / 'report'
    lock = (work / 'lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert args.cpu in os.sched_getaffinity(0)
    os.sched_setaffinity(0, {args.cpu})
    identity = validate(work, args.owner, args.cpu, args.measure)
    keys = plan(report)
    for key, row in keys.items():
        for name in SIDES:
            select(work, work / name, key, row)
    if not args.measure:
        print('Huellas y directorios comprobados. No se ha cronometrado ningún lote.')
        return
    for file, data in [('system', identity), ('selection', keys)]:
        path = report / (file + '.json')
        if path.exists():
            assert load(path) == data
        else:
            dump(path, data)
    rows = run_series(work, keys, keys, identity, False)
    flags = alerts(rows)
    dump(report / 'alerts.json', flags)
    subset = repeat_keys(flags)
    print(stamp(), len(flags['time']), 'tiempos,', len(flags['rss']), 'RSS,', len(subset),
          'grupos para réplica', flush=True)
    if args.main_only:
        return
    assert validate(work, args.owner, args.cpu, True) == identity
    again = run_series(work, keys, subset, identity, True)
    final = alerts(again)
    dump(report / 'again.json', final)
    blocked = [x for x in flags['time'] if x in final['time']]
    print(stamp(), 'Excesos repetidos', blocked, flush=True)
    assert not blocked, blocked


if __name__ == '__main__':
    main()
