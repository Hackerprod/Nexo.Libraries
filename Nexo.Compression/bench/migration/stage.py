"""Extraer, construir y validar sin cronometrar lotes de la campaña."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zlib

from common import (DEFAULT, LARGE, HERE, ROOT, compiler, digest, dump, extract, load,
                    stamp, text, tree)


def init(work, side, root, report):
    # Cargar las herramientas de la extracción histórica. La plantilla se expande
    # sobre copias externas, una por familia de constructores.
    sys.path.insert(0, str(root / 'bench/init'))
    from prepare import inputs, check_output
    from audit import compile_auditors, examine

    actual = {}
    sources, plain = inputs()
    inputs_dir = side / 'inputs'
    inputs_dir.mkdir()
    for (kind, task), data in sources.items():
        (inputs_dir / f'{kind}-{task}').write_bytes(data)
    shutil.copytree(root / 'bench/init/results', side / 'results')
    ref = load(root / 'bench/init/results/cases.json')
    with (report / 'capacity.tsv').open('w') as table, (report / 'addresses.tsv').open('w') as checks:
        print('family\tstate\ttask\twidth\tallocs\tsteps\tused\tmade\tfnv\tinline', file=table)
        print('family\tstate\ttask\twidth\tallocs\tsteps\terrors\tused\tmade\tfnv', file=checks)
        for family in ('classic', 'checked'):
            folder = side / family
            client = folder / ROOT.name / 'bench/nexo'
            shutil.copytree(root, folder / ROOT.name)
            code = (root / 'bench/init/worker.n.in').read_text()
            assert code.count('compression.New') == 2
            if family == 'checked':
                code = code.replace('compression.New', 'compression.TryNew')
            (client / 'main.n').write_text(code)
            text('nexo', 'fmt', 'main.n', '--check', cwd=client)
            text('nexo', 'lock', '--check', cwd=client)
            build(client, folder / 'worker')
            compile_auditors(folder, family == 'checked')
            for program, flags in (('check', ['-O2']), ('asan', ['-O1', '-fsanitize=address,undefined',
                                                                  '-fno-sanitize-recover=all',
                                                                  '-fno-omit-frame-pointer'])):
                text('gcc', '-std=gnu11', *flags, '-DNX_AUDIT', '-I', '.', HERE / 'addresses.c',
                     '-o', program, '-lm', '-pthread', cwd=folder)
            names = ['worker', 'worker.c', 'names.h', 'audit', 'sanitize', 'check', 'asan',
                     f'{ROOT.name}/bench/nexo/main.n']
            for (kind, task), src in sources.items():
                case = check_output(folder, kind, task, src, plain.get(task, b''))
                assert case == ref[f'{kind}-{task}']
                examine(folder, kind, task, case, table)
                names.append(f'{kind}-{task}.trace')
                for width in ([4096, 7] if task == 'P' else [4096]):
                    values = addresses(folder, kind, task, width, checks)
                    assert not values[2] and values[3:] == [case[k] for k in ('used', 'made', 'fnv')]
                    assert width == 7 or values[1] == case['steps']
            for kind in 'DSF':
                out = b'A' if kind == 'D' else (b'x\x01\x01\x01\x00\xfe\xffA\x00B\x00B'
                                               if kind == 'S' else bytes.fromhex('780173040000420042'))
                src = bytes.fromhex('780173040000420042') if kind == 'D' else b'A'
                (folder / 'input').write_bytes(src)
                values = addresses(folder, kind, 'ok', 1, checks)
                from prepare import fnv
                assert values[2:] == [2, len(src), len(out), fnv(out)]
                assert addresses(folder, kind, 'reject', 1, checks)[2] == 3
            actual.update({str((folder / p).relative_to(side)): digest(folder / p) for p in names})
    dump(report / 'init.json', ref)
    return actual


def addresses(folder, kind, task, width, file):
    rows = []
    for program in ('check', 'asan'):
        p = subprocess.run([folder / program, kind, task, str(width)], cwd=folder, timeout=30,
                           capture_output=True, text=True)
        assert not p.returncode and not p.stderr, (program, kind, task, width, p.stderr)
        rows.append(list(map(int, p.stdout.split())))
    assert rows[0] == rows[1] and rows[0][0] == dict(D=5, S=2, F=4)[kind]
    print(folder.name, kind, task, width, *rows[0], sep='\t', file=file, flush=True)
    return rows[0]


def build(client, exe):
    text('nexo', 'lock', '--check', cwd=client)
    for args, target in (([], exe), (['--emit-c'], exe.with_suffix('.c'))):
        text('nexo', 'build', '--no-hot', *args, '-o', target, cwd=client)


def create(work, name):
    info = compiler(name)
    side = work / name
    root = extract(side)
    report = work / 'report' / name
    report.mkdir(parents=True)
    dump(report / 'compiler.json', info)
    dump(report / 'sources.json', tree(root))
    for folder in ['bin', 'current', 'sink']:
        (side / folder).mkdir()
    binaries = side / 'bin'
    build(root / 'bench/nexo', binaries / 'nexo-worker')
    build(root / 'examples/consumer', binaries / 'consumer')
    build(root / 'tests/stream', binaries / 'stream')
    for file, target in [(root / 'bench/launch.c', 'launch'), (HERE / 'launch_example.c', 'example'),
                         (HERE / 'io_control.c', 'control')]:
        text('gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-I', root / 'bench', file, '-o', binaries / target)
    dump(report / 'binaries.json', {'bin/' + k: v for k, v in tree(binaries).items()})


def assets(work, archives):
    # Una sola construcción del corpus, incluidas las variantes R de literales.
    compiler('A')
    side = work / 'A'
    root = side / ROOT.name
    sys.path.insert(0, str(root / 'bench'))
    import run
    from native import CFLAGS, build_c, command, ARCHIVES
    assets = work / 'assets'
    for folder in ('sources', 'current', 'bin'):
        (assets / folder).mkdir(parents=True)
    binary = assets / 'bin'
    _, include, libraries = build_c(binary, archives)
    command(['gcc', *CFLAGS, '-Wall', '-Wextra', *include, root / 'bench/worker.c',
             *libraries, '-o', binary / 'c-worker'])
    for name in ('nexo-worker', 'launch'):
        os.link(side / 'bin' / name, binary / name)
    run.initial(assets)
    assert load(assets / 'corpus.json') == load(root / 'bench/results/corpus.json')
    report = work / 'report'
    dump(report / 'assets.json', dict(sources=tree(assets / 'sources'), archives=ARCHIVES,
                                       workers={k: digest(binary / k) for k in
                                                ('c-worker', 'nexo-worker', 'launch', 'zlib.a', 'libdeflate.a')},
                                       corpus=load(assets / 'corpus.json')))


def trace(current, program, args, part, log):
    src, dst = current / 'input', current / part
    proc = subprocess.run(['strace', '-f', '-qq', '-y', '-o', log,
                           '-e', 'trace=read,write,openat,close,rename,unlink,unlinkat',
                           program, *map(str, args)], cwd=current, capture_output=True, timeout=90)
    assert proc.returncode == 0 and not proc.stderr, (proc.returncode, proc.stderr)
    lines = log.read_text().splitlines()
    actions, files = [], 0
    for line in lines:
        if f'<{src}>' not in line and f'<{dst}>' not in line:
            continue
        if 'openat(' in line:
            assert ' = -1 ' not in line
            files += 1
        if item := re.search(r'\b(read|write)\(\d+<([^>]+)>.*\)\s+= (\d+)$', line):
            path = src if item[1] == 'read' else dst
            assert Path(item[2]).samefile(path) if path.exists() else item[2] == str(path)
            actions.append(item[1][0] + item[3])
    return files, actions, proc.stdout.decode()


def physical(side, sample, row, example):
    current = side / 'current'
    record = current / 'output'
    record.unlink(missing_ok=True)
    assert not (current / 'output.part').exists()
    case = sample
    if example:
        args = ['gzip' if case.fmt == 2 else 'zlib', 'input', 'output']
        program, part = 'consumer', 'output.part'
    else:
        args = ['file', int(case.operation == 'c'), case.fmt, case.level, case.chunk, 1,
                row['made'], 0, 'nexo']
        program, part = 'nexo-worker', 'output'
    n, actions, stdout = trace(current, side / 'bin' / program, args, part, current / 'record.trace')
    assert digest(record) == row['output_sha'] and not (current / 'output.part').exists()
    writes = [int(x[1:]) for x in actions if x[0] == 'w']
    reads = [int(x[1:]) for x in actions if x[0] == 'r']
    assert (sum(reads), sum(writes), n) == (row['used'], row['made'], row['opens']), (actions, n, case.key)
    assert n == 2 + len(writes) and row['copies'] == sum(x < 65536 for x in writes)
    assert row['copied'] == sum(x for x in writes if x < 65536)
    if example:
        assert stdout == f"bytes={row['made']} crc32={zlib.crc32(record.read_bytes())}\n"
    else:
        assert list(map(int, stdout.split()))[1:] == [1, *(row[k] for k in
               ('used', 'made', 'fnv', 'opens', 'copies', 'copied')), 0]
    record.unlink()
    return dict(actions=actions, opens=n, stdout=stdout if example else None)


def check(work, name):
    side, report = work / name, work / 'report' / name
    root = side / ROOT.name
    assert compiler(name) == load(report / 'compiler.json')
    assert tree(root) == load(report / 'sources.json')
    assets_dir = work / 'assets/sources'
    assert tree(assets_dir) == load(work / 'report/assets.json')['sources']
    if not (side / 'sources').exists():
        (side / 'sources').symlink_to(assets_dir, target_is_directory=True)
    assert (side / 'sources').resolve() == assets_dir
    sys.path.insert(0, str(root / 'bench'))
    import run
    from plan import plan
    ref = load(root / 'bench/results/cases.json')
    cache, cases, captures, traces = {}, {}, {}, {}
    original_worker = run.worker

    def inspect(workdir, case, target, expected):
        output = original_worker(workdir, case, target, expected)
        assert target == 0 and output[1] == 1 and output[0] > 0 and output[-1] > 0
        captures[case.key] = output
        if case.phase == 'mensajes':
            saved = side / 'sink' / ref[case.key]['output_sha']
            if not saved.exists():
                os.link(side / 'current/output', saved)
        return output

    run.worker = inspect
    for case in plan():
        if case.engine != 'nexo':
            continue
        key = case.key
        row = run.prepare_case(side, case, cases, cache)
        assert row == ref[key], (key, row, ref[key])
        cases[key] = row
        if case.mode == 'file':
            traces[key] = physical(side, case, row, False)
            if (case.operation == 'd' and (case.data, case.fmt, case.variant) in
                    [('L', 2, 'multi'), ('P', 1, 'dynamic'), ('R', 1, 'dynamic')]):
                traces[key.replace('archivos', 'ejemplo')] = physical(side, case, row, True)
        if len(cases) % 50 == 0 or case.phase == 'ram':
            print(stamp(), name, len(cases), key, flush=True)
    assert Counter(x['phase'] for x in cases.values()) == dict(
        memoria=88, conocido=88, flujo4=88, flujo64=88, mensajes=33, archivos=28, ram=12)
    assert all(digest(p) == p.name for p in (side / 'sink').iterdir())
    for key, row in cases.items():
        row['limits'] = DEFAULT if row['mode'] == 'own' else LARGE
        if row['phase'] == 'memoria' and row['fmt'] == 0 and row['level'] == 1:
            if row['data'] == 'R':
                assert row['blocks']['types'][1:] == [0, 0]
            else:
                limit = .6 if row['data'] == 'L' else .05
                assert row['made'] < row['orig'] * limit and row['blocks']['pairs'] > 0
    dump(report / 'cases.json', cases)
    dump(report / 'captures.json', captures)
    dump(report / 'io.json', traces)
    assert tree(root) == load(report / 'sources.json')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('action', choices=('create', 'assets', 'check', 'init'))
    p.add_argument('side', choices=('A', 'B'))
    p.add_argument('--archives', type=Path)
    args = p.parse_args()
    work, name = args.work.resolve(), args.side
    assert work != ROOT and ROOT not in work.parents and zlib.ZLIB_RUNTIME_VERSION == '1.3.2'
    if args.action == 'create':
        create(work, name)
    elif args.action == 'assets':
        assert name == 'A' and args.archives
        assets(work, args.archives.resolve())
    elif args.action == 'init':
        report, side = work / 'report' / name, work / name
        assert compiler(name) == load(report / 'compiler.json')
        dump(report / 'init-build.json', init(work, side, side / ROOT.name, report))
    else:
        check(work, name)


if __name__ == '__main__':
    main()
