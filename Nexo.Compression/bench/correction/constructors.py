"""Intercalar ocho trabajadores y conservar dos series completas de las nueve tareas."""
import argparse
import fcntl
from fractions import Fraction
import json
import os
from pathlib import Path
import random
from statistics import median

import baseline as b
from common import DEFAULT, digest, dump, load, sha, stamp
import freeze
from measure import batch, chain, encoded, execute, save_event, select


def selection():
    records = load(b.ORIGIN / 'selection.json')
    selected = {key: spec for key, spec in records.items() if spec['mode'] == 'init'}
    assert len(selected) == 9
    for key, row in selected.items():
        assert row['limits'] == DEFAULT and key.startswith('inicio.')
    return selected


def schedule(keys, seed, t):
    ordered = sorted(keys)
    for r in range(18):
        active = ordered.copy()
        random.Random(seed + r + 1000 * t).shuffle(active)
        for key in active:
            i = ordered.index(key)
            h = (i + r // 2) % 4
            p, q = 'KO' if h % 2 else 'OK'
            a, z = 'AB' if h < 2 else 'BA'
            base = [p + a, p + z, q + z, q + a]
            group = ['L' + pair for pair in base] + ['R' + pair for pair in reversed(base)]
            if (i + r + t) % 2:
                group.reverse()
            yield r, key, group


def conditions():
    for side in 'AB':
        for top, bottom in [('RK', 'LK'), ('RK', 'LO'), ('LK', 'LO'), ('RK', 'RO'), ('RO', 'LO')]:
            yield top + side, bottom + side
    for prefix in ['LK', 'RK', 'LO', 'RO']:
        yield prefix + 'B', prefix + 'A'


def alerts(rows):
    lookup = {(row['key'], row['variant'], row['round']): row for row in rows if row['round'] >= 2}
    result = dict(time=[], rss=[], lower_above_one=[])
    for key in sorted({row['key'] for row in rows}):
        for a, z in sorted(conditions()):
            x, y = [[lookup[key, v, r] for r in range(2, 18)] for v in (a, z)]
            tag = [key, a, z]
            ratios = [Fraction(p['ns'] * q['calls'], q['ns'] * p['calls']) for p, q in zip(x, y, strict=True)]
            if median(ratios) > Fraction(11, 10):
                result['time'].append(tag)
            if sorted(ratios)[3] > 1:
                result['lower_above_one'].append(tag)
            if median(r['rss'] for r in x) > median(r['rss'] for r in y):
                result['rss'].append(tag)
    return result


def controls(work, keys):
    for product in 'OK':
        root = work / product
        for name in 'AB':
            side = root / name
            launch = side / 'bin/launch'
            assert int(execute(side, launch, launch, 'empty')) > 0
            for key, row in keys.items():
                select(root, side, key, row)
                for role in b.FAMILIES.values():
                    exe = side / role / 'worker'
                    args = [*key.split('.')[1].split('-'), -1, row['made'], row['fnv']]
                    reply = list(map(int, execute(side, launch, exe, *args).split()))
                    assert reply[:-1] == [0, 0, row['used'], 0 if key.endswith('create') else 4096, 0, 0, 0]
                    assert reply[-1] > 0


def prefix(path, report, series, expected):
    seal = chain(digest(report / 'system.json'), series)
    if not path.exists():
        return [], 0, seal
    raw = path.read_bytes()
    if raw and not raw.endswith(b'\n'):
        size = raw.rfind(b'\n') + 1
        suffix = raw[size:]
        saved = series + '-' + sha(suffix) + '.partial'
        (report / saved).write_bytes(suffix)
        save_event(report, series=series, event='incomplete', bytes=len(suffix), stored=saved)
        with path.open('r+b') as stream:
            stream.truncate(size)
    rows = []
    records = path.read_text().splitlines()
    assert len(records) <= len(expected)
    for n, line in enumerate(records):
        item = json.loads(line)
        signature = item.pop('seal')
        seal = chain(seal, item)
        assert seal == signature and item['index'] == n
        assert (item['round'], item['key'], item['order']) == expected[n]
        assert [p['variant'] for p in item['samples']] == item['order']
        rows.extend(item['samples'])
    return rows, len(records), seal


def series(work, keys, identity, t):
    report = work / 'evidence'
    label = 'repeat' if t else 'main'
    path = report / (label + '.jsonl')
    planned = list(schedule(keys, identity['seed'], t))
    rows, cursor, head = prefix(path, report, label, planned)
    if cursor == len(planned):
        events = [json.loads(line) for line in (report / 'events.jsonl').read_text().splitlines()]
        if not any(e['series'] == label and e['event'] == 'finish' for e in events):
            save_event(report, series=label, offset=cursor, event='finish')
        return rows
    save_event(report, series=label, offset=cursor, total=len(planned), event='start')
    with path.open('a', buffering=1) as stream:
        for index, (r, key, group) in enumerate(planned[cursor:], cursor):
            if index % len(keys) == 0:
                print(stamp(), label, 'ronda', r, flush=True)
            samples = []
            try:
                for position, variant in enumerate(group):
                    family, product, name = variant
                    sample = batch(work / product, key, keys[key], name, b.FAMILIES[family])
                    samples.append(dict(key=key, round=r, variant=variant, position=position, **sample))
                item = dict(round=r, key=key, order=group, index=index, samples=samples)
                head = chain(head, item)
                print(encoded(dict(item, seal=head)), file=stream)
                rows.extend(samples)
            except BaseException as exc:
                save_event(report, series=label, offset=index, event='failure', key=key,
                           error=type(exc).__name__, partial=samples)
                raise
    save_event(report, series=label, offset=len(planned), event='finish')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--cpu', type=int, required=True)
    p.add_argument('--owner', choices=freeze.SEEDS, required=True)
    p.add_argument('--measure', action='store_true')
    args = p.parse_args()
    work = b.owned(args.work)
    report = work / 'evidence'
    lock = (work / 'lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert args.cpu in os.sched_getaffinity(0)
    os.sched_setaffinity(0, {args.cpu})
    identity = freeze.live(work, args.owner, args.cpu)
    keys = selection()
    controls(work, keys)
    if not args.measure:
        print('Preparados y 72 controles sin códec comprobados. Ningún lote medido.')
        return
    for name, record in [('system', identity), ('selection', keys)]:
        out = report / (name + '.json')
        if out.exists():
            assert load(out) == record
        else:
            dump(out, record)
    flags = []
    for t in [0, 1]:
        if t:
            assert freeze.live(work, args.owner, args.cpu) == identity
        rows = series(work, keys, identity, t)
        assert len(rows) == 1296
        flags.append(alerts(rows))
        dump(report / ('again.json' if t else 'alerts.json'), flags[-1])
        print(stamp(), 'Excesos de esta serie', flags[-1]['time'], flush=True)
    failures = [key for key in flags[0]['time'] if key in flags[1]['time'] and key[1][1] == 'K']
    if failures:
        raise SystemExit('FAIL de K por exceso repetido ' + str(failures))


if __name__ == '__main__':
    main()
