"""Controles de E/S de la biblioteca estándar en intérprete y nativo."""
import argparse
from pathlib import Path
import os
import signal
import shutil
import subprocess

from common import HERE, compiler, digest, dump, load, sha, text


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=['A', 'B'])
    args = p.parse_args()
    side, report = args.work.resolve() / args.side, args.work.resolve() / 'report' / args.side
    assert compiler(args.side) == load(report / 'compiler.json')
    root = side / 'stdio'
    root.mkdir(exist_ok=True)
    official = Path(os.environ['NEXO_REF_B']) / 'compilador/tests/programas/leer_en_lo_reservado.n'
    shutil.copyfile(official, root / 'official.n')
    shutil.copyfile(HERE / 'stdio.n.in', root / 'test.n')
    sample = bytes(range(256)) * 20 + b'!!abc'
    (root / 'sample').write_bytes(sample)
    for source in ['official', 'test']:
        text('nexo', 'build', '--no-hot', source + '.n', '-o', source, cwd=root)
    results = {name: digest(root / name) for name in ['official', 'official.n', 'test', 'test.n', 'sample']}
    for engine in ['interp', 'native']:
        def call(source, action, stdin=b'', closed=False, limited=False):
            args_ = ['nexo', 'run', '--no-hot', source + '.n'] if engine == 'interp' else ['./' + source]
            if action:
                args_.append(action)
            if limited:
                args_ = ['prlimit', '--as=1073741824', '--', *args_]
            if closed:
                r, fd = os.pipe()
                os.close(r)
            try:
                proc = subprocess.run(args_, input=stdin, cwd=root, stdout=fd if closed else subprocess.PIPE,
                                      stderr=subprocess.PIPE, timeout=30)
            finally:
                if closed:
                    os.close(fd)
            key = engine + '-' + (action or 'official') + ('-closed' if closed else '')
            results[key] = dict(status=proc.returncode, stderr=proc.stderr.decode(),
                                stdout=sha(proc.stdout or b'') if action == 'pipe' else proc.stdout.decode())
            return proc
        old = engine == 'interp' and args.side == 'A'
        official_bytes = official.with_suffix('.in').read_bytes()
        x = call('official', '', official_bytes, limited=True)
        assert x.returncode == 0 and x.stdout.count(b'false' if old else b'true') == 12, x
        x = call('test', 'pipe')
        assert x.returncode == 0 and x.stdout == bytes(range(256)), x
        x = call('test', 'pipe', closed=True)
        if args.side == 'A' and engine == 'native':
            assert x.returncode == -signal.SIGPIPE, x
        else:
            assert x.returncode == 1 and b'Err(-9002)' in x.stderr, x
        x = call('test', 'full')
        assert x.returncode == 1 and b'-9207' in x.stderr, x
        x = call('test', 'view', limited=True)
        assert x.returncode == 0 and (root / 'view').read_bytes() == b'\x00\xff\x80\x63', x
        (root / 'view').unlink()
        x = call('test', 'read', sample)
        assert x.returncode == 0, x
        rows = [line.split() for line in x.stdout.decode().splitlines()]
        assert [int(row[0]) for row in rows] == [1, 2, 5120, 2, 0], x
        assert all(row[-2:] == ['true', 'true'] for row in rows)
        assert all(row[1:3] == ['true', 'true'] for row in rows) or old
    results['under_1GiB'] = text('prlimit', '--as=1073741824', '--', 'nexo', '--version')
    dump(report / 'stdio.json', results)
    print(args.side, 'Archivos, consola y CLI comprobados')


if __name__ == '__main__':
    main()
