"""Preparar O y K sin ejecutar ninguna serie de tiempo."""
import argparse
from pathlib import Path
import subprocess
import sys

import baseline as b
from common import CLIENTS, compiler, digest, dump, extract, load, text, tree
import stage


def identity(name):
    info = compiler(name)
    results = {}
    for probe in 'AB':
        p = subprocess.run([sys.executable, '-B', '-c', f'from common import compiler; compiler("{probe}")'],
                           cwd=b.MIGRATION, capture_output=True, text=True, timeout=30)
        assert p.returncode == int(probe != name)
        if name != probe:
            assert 'AssertionError' in p.stderr
        results[probe] = p.returncode
    return dict(active=info, tested=results)


def prepare(folder, report, product, candidate):
    root = extract(folder)
    log = []

    def lock(client, *cmd, fails=False):
        path = root / client
        result = subprocess.run(['nexo', *cmd], cwd=path, capture_output=True, text=True, timeout=120)
        combined = (result.stdout + result.stderr).replace(str(root), '$package')
        log.append(dict(client=client, args=list(cmd), status=result.returncode, output=combined,
                        lock=digest(path / 'nexo.lock')))
        assert result.returncode == int(fails), log[-1]
        return combined

    assert tree(root) == b.original()
    for client in CLIENTS:
        lock(client, 'lock', '--check')
    if product == 'K':
        # El camino privado solo se usa hasta publicar las once diferencias de K.
        if candidate:
            assert set(tree(candidate)) == set(b.SOURCES)
        for path in b.SOURCES:
            data = (candidate / path).read_bytes() if candidate else b.blob(b.K, path)
            (root / path).write_bytes(data)
        for client in CLIENTS:
            path = root / client / 'nexo.lock'
            old = path.read_bytes()
            lock(client, 'lock', '--check', fails=True)
            assert path.read_bytes() == old
            lock(client, 'lock')
            lock(client, 'lock', '--check')
            assert old != path.read_bytes()
        projected = b.project({k: (root / k).read_bytes() for k in b.CHANGES})
        assert tree(root) == projected
        if not candidate:
            assert projected == b.inventory('K')
    else:
        assert product == 'O' and not candidate
    dump(report / 'locks.json', log)
    return root


def create(work, name, product, candidate):
    site = identity(name)
    side = work / name
    report = work / 'report' / name
    assert not side.exists() and not report.exists()
    root = prepare(side, report, product, candidate)
    dump(report / 'compiler.json', site['active'])
    dump(report / 'identity.json', site)
    dump(report / 'sources.json', tree(root))
    for folder in ('bin', 'current', 'sink'):
        (side / folder).mkdir()
    binaries = side / 'bin'
    for rel, program in [('bench/nexo', 'nexo-worker'), ('examples/consumer', 'consumer'),
                         ('tests/stream', 'stream')]:
        stage.build(root / rel, binaries / program)
    for file, target in [(root / 'bench/launch.c', 'launch'), (b.MIGRATION / 'launch_example.c', 'example'),
                         (b.MIGRATION / 'io_control.c', 'control')]:
        text('gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-I', root / 'bench', file, '-o', binaries / target)
    dump(report / 'binaries.json', {'bin/' + k: v for k, v in tree(binaries).items()})
    assert tree(root) == load(report / 'sources.json')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('product', choices=['O', 'K'])
    p.add_argument('side', choices=['A', 'B'])
    p.add_argument('--private', type=Path)
    args = p.parse_args()
    candidate = b.owned(args.private) if args.private else None
    create(b.owned(args.work) / args.product, args.side, args.product, candidate)


if __name__ == '__main__':
    main()
