"""Grupos contiguos de producto y clientes. Ningún lote sin --measure y sin banco publicado."""
import argparse
import fcntl
from fractions import Fraction
import json
import os
from pathlib import Path
import random
import sys
from statistics import median

import clients as c
import seal_io as seal
from common import digest, dump, load, sha, stamp
from measure import TARGET, batch, chain, encoded, execute, save_event, select


def schedule(rows, enabled, seed, repeat):
    keys = sorted(rows)
    assert set(enabled) <= rows.keys()
    for r in range(18):
        order = sorted(enabled)
        random.Random(seed + r + 1000 * repeat).shuffle(order)
        for key in order:
            i = keys.index(key)
            base = list(c.versions(rows[key]))
            turn = (i + r // 2) % len(base)
            products = base[turn:] + base[:turn]
            if (i + r + repeat) % 2:
                products.reverse()
            yield r, key, products


def peak(samples, field):
    values = sorted(x[field] for x in samples)
    assert len(values) == 16
    return values[7] + values[8]


def alerts(rows):
    flags = {'time': [], 'rss': [], 'scale': [], 'lower_above_one': []}
    table = {(s['key'], s['variant'], s['round']): s for s in rows if s['round'] >= 2}
    keys = sorted({s['key'] for s in rows})
    choices = c.selection()

    def branch(k, product):
        return [table[k, product, r] for r in range(2, 18)]

    for key in keys:
        spec = choices[key]
        for later, prior in c.comparisons(spec):
            a, z = branch(key, later), branch(key, prior)
            if spec['phase'] != 'ram':
                ratios = [Fraction(p['ns'] * q['calls'], p['calls'] * q['ns']) for p, q in zip(a, z, strict=True)]
                if median(ratios) > Fraction(11, 10):
                    flags['time'].append([key, later, prior])
                if sorted(ratios)[3] > 1:
                    flags['lower_above_one'].append([key, later, prior])
            for field in seal.RSS_FIELDS:
                if peak(a, field) > peak(z, field):
                    flags['rss'].append([key, later, prior, field])
        if spec['phase'] == 'ram' and '128.' in key:
            paired = key.replace('128.', '8.')
            assert paired in keys
            for product in c.versions(spec):
                a, z = branch(key, product), branch(paired, product)
                for field in seal.RSS_FIELDS:
                    if peak(a, field) > peak(z, field):
                        flags['scale'].append([key, product, paired, field])
    return flags


def retest(flags):
    result = {v[0] for label in ['time', 'rss', 'scale'] for v in flags[label]}
    for key in list(result):
        if key.startswith('ram.'):
            result.add(key.replace('128.', '8.') if '128.' in key else key.replace('8.', '128.'))
    return sorted(result)


def count(rows, active):
    return 18 * sum(len(c.versions(rows[k])) for k in active)


def run_controls(work, rows):
    # Operaciones sin códec. No se inicia una operación cronometrada del producto.
    count = 0
    for variant in c.PRODUCTS:
        root = work / variant
        side = root / 'B'
        launch = side / 'bin/launch'
        actions = load(root / 'report/B/io.json')
        assert int(execute(side, launch, launch, 'empty')) > 0
        for key, spec in rows.items():
            if variant not in c.versions(spec):
                continue
            row = c.row_for(spec, variant)
            select(root, side, key, row)
            mode = row['mode']
            if mode == 'example':
                reply = execute(side, launch, side / 'bin/control', int(row['opens'] == 2), row['used'],
                                row['made'], *actions[key]['actions'])
                used, made, rss = map(int, reply.split())
                assert (used, made) == (row['used'], row['made']) and rss > 0
                output = side / 'current/output'
                assert output.read_bytes() == bytes(made) and not (side / 'current/output.part').exists()
                output.unlink()
            else:
                reply = execute(side, launch, side / 'bin/nexo-worker', mode, int(row['operation'] == 'c'),
                                row['fmt'], row['level'], row['chunk'], row['repeat'], row['made'], -1, 'nexo')
                numbers = list(map(int, reply.split()))
                src = 0 if mode == 'file' else row['used'] // row['repeat']
                dst = row['made'] + 1 if mode == 'pre' else row['chunk'] if mode in ('flow', 'file') else 0
                assert numbers[:-1] == [0, 0, src, dst, 0, 0, 0, 0, row['chunk'] if mode == 'file' else 0]
                assert numbers[-1] > 0
            count += 1
    assert count == 391
    return count


def resume(path, folder, label, expected):
    head = chain(digest(folder / 'system.json'), label)
    if not path.exists():
        return [], 0, head
    sys.path.insert(0, str(c.HERE.parent))
    import verify_fileio as checker
    physical = {v: load(folder / "preparation" / v / "report/B/io.json") for v in c.PRODUCTS}
    contents = path.read_bytes()
    if contents and not contents.endswith(b'\n'):
        size = contents.rfind(b'\n') + 1
        suffix = contents[size:]
        name = label + '-' + sha(suffix) + '.partial'
        (folder / name).write_bytes(suffix)
        save_event(folder, series=label, event='incomplete', bytes=len(suffix), stored=name)
        with path.open('r+b') as stream:
            stream.truncate(size)
    result = []
    lines = path.read_text().splitlines()
    assert len(lines) <= len(expected)
    for index, line in enumerate(lines):
        entry = json.loads(line)
        assert encoded(entry) == line and entry.keys() == {"index", "order", "round", "key", "samples", "seal"}
        assert type(entry["index"]) is int and type(entry["round"]) is int
        signature = entry.pop('seal')
        head = chain(head, entry)
        assert head == signature and entry['index'] == index
        r, key, variants = expected[index]
        assert (entry['round'], entry['key'], entry['order']) == (r, key, variants)
        assert len(entry['samples']) == len(variants)
        for pos, sample in enumerate(entry['samples']):
            assert (sample['key'], sample['round'], sample['variant'], sample['position']) == (key, r, variants[pos], pos)
            assert sample['ns'] >= TARGET and sample['calls'] > 0 and sample['rss'] > 0
            assert type(sample["position"]) is int and type(sample["round"]) is int
            checker.sample(sample, key, variants[pos], physical[variants[pos]])
        result.extend(entry['samples'])
    return result, len(lines), head


def one(work, key, spec, product, target=TARGET, profile=None):
    row = c.row_for(spec, product)
    root = work / product
    sample = batch(root, key, row, 'B', 'main', target=target, profile=profile)
    current = root / 'B/current'
    if row['mode'] == 'file':
        assert sample['file'] == row['output_sha']
        (current / 'output').unlink()
    assert not (current / 'output').exists() and not (current / 'output.part').exists()
    return sample


def series(work, rows, enabled, seed, repeat):
    folder = work / 'evidence'
    label = 'repeat' if repeat else 'main'
    expected = list(schedule(rows, enabled, seed, repeat))
    path = folder / (label + '.jsonl')
    results, cursor, head = resume(path, folder, label, expected)
    if cursor == len(expected):
        events = [json.loads(line) for line in (folder / 'events.jsonl').read_text().splitlines()]
        if not any(e['series'] == label and e['event'] == 'finish' for e in events):
            if not expected:
                save_event(folder, series=label, event='start', offset=0, total=0)
                path.touch()
            save_event(folder, series=label, event='finish', offset=cursor)
        return results
    save_event(folder, series=label, event='start', offset=cursor, total=len(expected))
    with path.open('a', buffering=1) as stream:
        for index, (r, key, order) in enumerate(expected[cursor:], cursor):
            if index % len(enabled) == 0:
                print(stamp(), label, 'ronda', r, 'grupos', index, '/', len(expected), flush=True)
            samples = []
            try:
                for pos, variant in enumerate(order):
                    stats = one(work, key, rows[key], variant)
                    samples.append(dict(key=key, round=r, variant=variant, position=pos, **stats))
                group = dict(round=r, key=key, order=order, index=index, samples=samples)
                head = chain(head, group)
                print(encoded(dict(group, seal=head)), file=stream)
                results.extend(samples)
            except BaseException as exc:
                save_event(folder, series=label, offset=index, event='failure', key=key,
                           error=type(exc).__name__, partial=samples)
                raise
    save_event(folder, series=label, event='finish', offset=len(expected))
    return results


def persist(folder, name, value):
    output = folder / (name + '.json')
    if output.exists():
        assert load(output) == value
    else:
        dump(output, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--owner', choices=seal.SEEDS, required=True)
    parser.add_argument('--cpu', type=int, required=True)
    parser.add_argument('--measure', action='store_true')
    args = parser.parse_args()
    work = c.b.owned(args.work)
    lock = (work / 'lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert args.cpu in os.sched_getaffinity(0)
    os.sched_setaffinity(0, {args.cpu})
    record = seal.live(work, args.owner, args.cpu)
    rows = c.selection()
    assert count(rows, rows) == 7038
    print(run_controls(work, rows), 'controles sin códec comprobados.', flush=True)
    if not args.measure:
        return
    folder = work / 'evidence'
    persist(folder, 'system', record)
    persist(folder, 'selection', rows)
    flags, selected = [], sorted(rows)
    for t in (0, 1):
        assert seal.live(work, args.owner, args.cpu) == record
        results = series(work, rows, selected, record['seed'], t)
        assert len(results) == count(rows, selected)
        flags.append(alerts(results))
        persist(folder, 'again' if t else 'alerts', flags[-1])
        print(stamp(), 'alertas', {k: len(v) for k, v in flags[-1].items()}, flush=True)
        if t == 0:
            selected = retest(flags[0])
            persist(folder, 'replica', selected)
            print('Réplica', len(selected), 'claves y', count(rows, selected), 'lotes', flush=True)
    failures = [x for x in flags[0]['time'] if x in flags[1]['time']]
    if failures:
        raise SystemExit('FAIL de los pares repetidos ' + str(failures))


if __name__ == '__main__':
    main()
