"""Publicación del ejemplo y fallos de E/S limitados a archivos temporales propios."""
import clients as c
import argparse
import gzip
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time
import zlib

from common import HERE, ROOT, compiler, digest, dump, load, sha, text

DATA = bytes.fromhex('780173040000420042')
SENTINEL = b'no reemplazar'
TRACE = 'openat,read,write,close,dup,rename,unlink,unlinkat'


def partial():
    resource.setrlimit(resource.RLIMIT_FSIZE, (1, 1))
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)


def test(side, report, name):
    folder = side / 'files'
    folder.mkdir(exist_ok=True)
    output, part, src = (folder / p for p in ('out', 'out.part', 'data'))
    lib = folder / 'close.so'
    text('gcc', '-shared', '-fPIC', '-o', lib, HERE / 'close.c')
    evidence = {}
    client = side / ROOT.name / 'examples/consumer'

    def clean():
        for file in (src, output, part):
            file.unlink(missing_ok=True)

    def run(key, source=DATA, fmt='zlib', expect=None, error=None, left=None, engine='native',
            trace=(), fail=(), ordinal=None, limited=False, pre=None, control=False):
        clean()
        if source is not None:
            src.write_bytes(source)
        if pre:
            pre.write_bytes(SENTINEL)
        args = [side / 'bin/consumer'] if engine == 'native' else ['nexo', 'run', '--no-hot', '.']
        args += [fmt, src, output]
        env = os.environ.copy()
        if ordinal:
            env.update(TEST_OUTPUT=str(part), TEST_ORDINAL=str(ordinal), LD_PRELOAD=str(lib))
        tracefile = folder / (key + '.trace')
        if trace:
            if limited:
                args = [sys.executable, '-B', HERE / 'files.py', '--child', *args]
            args = ['strace', '-f', '-qq', '-y', '-o', tracefile, '-e', 'trace=' + TRACE,
                    *(a for path in trace for a in ('-P', path)),
                    *(a for fault in fail for a in ('-e', 'inject=' + fault)), *args]
        p = subprocess.run(args, env=env, cwd=client if engine == 'interp' else folder,
                           capture_output=True, timeout=60, preexec_fn=partial if limited and not trace else None)
        def clean_path(s):
            return s.replace(str(folder), '.').replace(str(client), '$client')
        item = dict(engine=engine, rc=p.returncode, stdout=p.stdout.decode(), stderr=clean_path(p.stderr.decode()),
                    input=sha(source) if source is not None else None, format=fmt,
                    output=digest(output) if output.exists() else None, part=digest(part) if part.exists() else None)
        if trace:
            rows = [clean_path(re.sub(r'^\d+\s+', '', line))
                    for line in tracefile.read_text().splitlines()]
            item.update(trace=rows, inject=list(fail))
            assert sum('INJECTED' in line for line in rows) == (0 if control else len(fail)), (key, rows)
        evidence[key] = item
        dump(report / 'files.json', evidence)
        if ordinal:
            assert p.stderr.count(b'close ok') >= (ordinal if not control else 1)
            assert p.stderr.count(b'EIO\n') == int(not control), item
        if pre:
            assert pre.read_bytes() == SENTINEL
        if expect is not None:
            assert p.returncode == 0 and output.read_bytes() == expect, (key, item)
            assert p.stdout == f'bytes={len(expect)} crc32={zlib.crc32(expect)}\n'.encode()
        else:
            assert p.returncode == 1 and not p.stdout and (pre == output or not output.exists()), (key, item)
            assert error is None or error in item['stderr'], (key, item)
        if left is None:
            assert pre == part or not part.exists(), (key, item)
        else:
            assert part.exists() and part.read_bytes() == left, (key, item)
        return item

    for size in [0, 1, 65535, 65536, 65537, 202041]:
        payload = bytes((i * 71 + i // 256) & 255 for i in range(size))
        run('valid-' + str(size), zlib.compress(payload), expect=payload)
    run('empty', b'', error='Kind.Truncated')
    run('missing', None)
    run('dst-exists', pre=output, error='ya existen')
    run('part-exists', pre=part, error='ya existen')
    run('trailing', DATA + b'\x00', error='Kind.TrailingData')
    gz = gzip.compress(b'A', mtime=0)
    run('multi', gz + gz, 'gzip', b'AA')
    run('multi-broken', gz + gz[:-1], 'gzip', error='Kind.Truncated')
    run('gzip-extra', gz + b'\x00', 'gzip', error='Kind.TrailingData')
    for engine in ('native', 'interp'):
        run(engine + '-valid', expect=b'A', engine=engine)
        for k in (1, 2, 3):
            sentinel = k > (1 if name in ("W", "G") else 2)
            ignore = sentinel
            expected = dict(expect=b'A') if ignore else dict(error='-9299', left=b'' if k == 1 and name in ('O', 'K', 'V') else None)
            run(engine + '-after-close-' + str(k), engine=engine, ordinal=k, control=sentinel, **expected)
            if engine == 'native':
                observation = run('strace-close-' + str(k), trace=[part], control=sentinel,
                                  fail=[f'close:error=EIO:when={k}'], **expected)
                if not sentinel:
                    assert any('close(' in l and 'out.part>' in l and 'EIO' in l and 'INJECTED' in l
                               for l in observation['trace'])
        data = zlib.compress(b'ABCD', 1)
        observed = run(engine + '-partial', data, engine=engine, limited=True, error='-9299',
                       trace=[part] if engine == 'native' else [])
        if engine == 'native':
            assert any('write(' in s and re.search(r'= 1$', s) for s in observed['trace'])
            assert any('write(' in s and 'EFBIG' in s for s in observed['trace'])
    run('opening', trace=[part], fail=['openat:error=EACCES:when=1'])
    run('reading', trace=[src], fail=['read:error=EIO:when=1'], error='-9299')
    run('writing', trace=[part], fail=['write:error=EIO:when=1'], error='-9299')
    run('renaming', trace=[part], fail=['rename:error=EIO:when=1'], error='-9299')
    run('delete-failed', trace=[part], fail=['rename:error=EIO:when=1', 'unlink:error=EACCES:when=1'],
        error='-9299', left=b'A')
    clean()
    # El escritor entrega algunos bytes y conserva el temporal hasta recibir Adler.
    data = bytes(range(256)) * 3
    stream = zlib.compress(data, level=0)
    os.mkfifo(src)
    child = subprocess.Popen([side / 'bin/consumer', 'zlib', src, output], cwd=folder,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with src.open('wb', buffering=0) as pipe:
            assert pipe.write(stream[:-4]) == len(stream) - 4
            deadline = time.monotonic() + 10
            while not part.exists() or part.stat().st_size != len(data):
                assert time.monotonic() < deadline and child.poll() is None
                try:
                    child.wait(timeout=.01)
                except subprocess.TimeoutExpired:
                    pass
            assert not output.exists() and part.read_bytes() == data
            assert pipe.write(stream[-4:]) == 4
        stdout, stderr = child.communicate(timeout=10)
        assert child.returncode == 0 and not stderr and output.read_bytes() == data and not part.exists()
        assert stdout == f'bytes={len(data)} crc32={zlib.crc32(data)}\n'.encode()
        evidence['fifo'] = dict(held=len(data), unpublished=True, output=digest(output), stdout=stdout.decode())
        dump(report / 'files.json', evidence)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        clean()
    assert len(evidence) == 33
    print(name, len(evidence), 'pruebas del ejemplo')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('product', choices=list('OKVWG'))
    args = p.parse_args()
    side, report = c.b.owned(args.work) / args.product / 'B', c.b.owned(args.work) / args.product / 'report' / 'B'
    assert compiler('B') == load(report / 'compiler.json')
    test(side, report, args.product)


if __name__ == '__main__':
    main()
