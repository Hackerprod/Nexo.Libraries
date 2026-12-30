"""Preparación ordinaria sobre proyecciones privadas y fuentes publicadas O y K."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import shutil
import sys

import clients as c
import baseline as b
from common import CLIENTS, DEFAULT, LARGE, ROOT, compiler, digest, dump, extract, load, stamp, text, tree
import delivery
import functional
import stage


def assets(work, source):
    # Entradas del banco de construcción, verificadas también contra el primer corte.
    official = load(b.ORIGIN / 'assets.json')
    assert official['sources'] == load(c.CLOSURE / 'O/report/assets.json')['sources']
    assert tree(source) == official['sources']
    shutil.copytree(source, work / 'assets/sources')
    assert tree(work / 'assets/sources') == official['sources']
    dump(work / 'assets/report.json', official['sources'])


def prepare(work, product):
    info = compiler('B')
    assert info == load(b.ORIGIN / 'B/compiler.json')
    report = work / product / 'report/B'
    side = work / product / 'B'
    side.mkdir(parents=True)
    root = extract(side)
    if product != 'O':
        for name in b.CHANGES:
            (root / name).write_bytes(b.blob(b.K, name))
    if product in 'VWG':
        for role, path in c.CLIENTS.items():
            shutil.copyfile(c.template(product, role), root / path)
    assert tree(root) == c.inventory(product)
    for name in ['bin', 'current', 'sink']:
        (side / name).mkdir()
    dump(report / 'compiler.json', info)
    dump(report / 'sources.json', tree(root))
    for client in CLIENTS:
        text('nexo', 'lock', '--check', cwd=root / client)
    binaries = side / 'bin'
    if product == 'G':
        parent = work / 'W/B'
        assert digest(root / c.CLIENTS['worker']) == digest(parent / ROOT.name / c.CLIENTS['worker'])
        for entry in ('nexo-worker', 'nexo-worker.c'):
            shutil.copy2(parent / 'bin' / entry, binaries / entry)
    else:
        stage.build(root / 'bench/nexo', binaries / 'nexo-worker')
    stage.build(root / 'examples/consumer', binaries / 'consumer')
    stage.build(root / 'tests/stream', binaries / 'stream')
    for file, target in [(root / 'bench/launch.c', 'launch'), (b.MIGRATION / 'launch_example.c', 'example'),
                         (b.MIGRATION / 'io_control.c', 'control')]:
        text('gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-I', root / 'bench', file, '-o', binaries / target)
    dump(report / 'binaries.json', {'bin/' + k: v for k, v in tree(binaries).items()})


def contracts(work, product):
    side, report = work / product / 'B', work / product / 'report/B'
    root = side / ROOT.name
    assert tree(root) == c.inventory(product)
    assert compiler('B') == load(report / 'compiler.json')
    functional.WORK = work
    functional.OUTPUT = report / 'routine'
    functional.LOG.clear()
    command = functional.command
    # Las otras 173 rutas de K conservan sus pruebas y contratos por SHA.
    for role, source in c.CLIENTS.items():
        folder = (root / source).parent
        results = functional.OUTPUT / role
        command(folder, 'nexo', 'lock', '--check')
        command(folder, 'nexo', 'check')
        for flag in ('costs', 'trust'):
            command(folder, 'nexo', 'check', '--' + flag, '--json', target=results / (flag + '.json'))
            assert not load(results / (flag + '.json'))['errors']
        command(folder, 'nexo', 'test')
        command(folder, 'nexo', 'test', '--doc')
        command(folder, 'nexo', 'fmt', '.', '--check')
        exe = side / ('checked-' + role)
        command(folder, 'nexo', 'build', '--no-hot', '-o', exe)
        assert digest(exe) == digest(side / 'bin' / ('consumer' if role == 'example' else 'nexo-worker'))
    assert tree(root) == c.inventory(product)


def check(work, product):
    side, report = work / product / 'B', work / product / 'report/B'
    root = side / ROOT.name
    assert tree(root) == c.inventory(product)
    assert compiler('B') == load(report / 'compiler.json')
    assert {f'bin/{k}': v for k, v in tree(side / 'bin').items()} == load(report / 'binaries.json')
    source = work / 'assets/sources'
    assert tree(source) == load(b.ORIGIN / 'assets.json')['sources']
    for_measurement = work / product / "assets/sources"
    for_measurement.parent.mkdir(exist_ok=True)
    if not for_measurement.exists():
        for_measurement.symlink_to(source, target_is_directory=True)
    assert for_measurement.resolve() == source
    if not (side / 'sources').exists():
        (side / 'sources').symlink_to(source, target_is_directory=True)
    assert (side / 'sources').resolve() == source
    sys.path.insert(0, str(root / 'bench'))
    import run
    from plan import plan
    ref = load(root / 'bench/results/cases.json')
    mapping = load(b.ORIGIN / 'B/cases.json')
    observed = load(b.ORIGIN / 'B/captures.json')
    original_io = load(b.ORIGIN / 'B/io.json')
    cache, rows, captures, actions, logs = {}, {}, {}, {}, {}
    worker = run.worker

    def inspect(folder, case, target, expected):
        record = worker(folder, case, target, expected)
        old = observed[case.key]
        assert target == 0 and record[1] == 1 and record[0] > 0 and record[-1] > 0
        assert len(record) == len(old) == 10
        assert record[1:5] == old[1:5] and record[8] == old[8]
        assert record[5:8] == c.counters(old, mapping[case.key], product), (case.key, record, old)
        captures[case.key] = record
        if case.phase == 'mensajes':
            saved = side / 'sink' / ref[case.key]['output_sha']
            if not saved.exists():
                os.link(side / 'current/output', saved)
        return record

    run.worker = inspect

    def opened(key, row):
        actions[key], logs[key] = delivery.delivery(side, product, key, row)
        assert actions[key] == dict(original_io[key], opens=row['opens']), key

    if product == 'G':
        # Usar la salida y el ejecutable W sin repetir ni atribuir al ejemplo una quinta rama.
        parent = work / 'W/report/B'
        assert digest(side / 'bin/nexo-worker') == load(parent / 'binaries.json')['bin/nexo-worker']
        assert digest(side / 'bin/nexo-worker.c') == load(parent / 'binaries.json')['bin/nexo-worker.c']
        for key, row in c.selection().items():
            if row['mode'] == 'example':
                from measure import select
                select(work, side, key, row)
                opened(key, c.row_for(row, product))
        assert len(actions) == 3
    else:
        for case in plan():
            if case.engine != 'nexo':
                continue
            key = case.key
            row = run.prepare_case(side, case, rows, cache)
            assert row == c.row_for(ref[key], product), (key, row, ref[key])
            row['limits'] = DEFAULT if case.mode == 'own' else LARGE
            assert row == c.row_for(mapping[key], product)
            rows[key] = row
            if case.mode == 'file':
                opened(key, row)
                example = key.replace('archivos', 'ejemplo')
                if example in original_io:
                    opened(example, dict(row, mode='example', phase='ejemplo', limits=DEFAULT))
            if len(rows) % 50 == 0 or case.phase == 'ram':
                print(stamp(), product, len(rows), key, flush=True)
        assert Counter(r['phase'] for r in rows.values()) == dict(
            memoria=88, conocido=88, flujo4=88, flujo64=88, mensajes=33, archivos=28, ram=12)
        assert rows.keys() == observed.keys() == captures.keys() and len(rows) == 425
        assert actions.keys() == original_io.keys()
        assert all(digest(p) == p.name for p in (side / 'sink').iterdir())
        dump(report / 'sink.json', tree(side / 'sink'))
        dump(report / 'cases.json', rows)
        dump(report / 'captures.json', captures)
    dump(report / 'io.json', actions)
    raw = json.dumps(logs, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    (report / 'traces.json.gz').write_bytes(gzip.compress(raw, mtime=0))
    assert tree(root) == c.inventory(product)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('action', choices=['assets', 'prepare', 'contracts', 'check'])
    p.add_argument('argument', help='Carpeta de entradas o una variante O K V W G')
    args = p.parse_args()
    work = b.owned(args.work)
    if args.action == 'assets':
        assets(work, Path(args.argument).resolve(strict=True))
    else:
        assert args.argument in tuple(c.PRODUCTS)
        {'prepare': prepare, 'contracts': contracts, 'check': check}[args.action](work, args.argument)
