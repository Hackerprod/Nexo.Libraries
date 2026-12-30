"""Cierre y errores del trabajador de archivo y de la captura del flujo, sin medir lotes."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zlib

import clients as c
from common import ROOT, compiler, digest, load, sha, text, tree

TRACE = 'openat,read,write,close'
SIZES = [0, 1, 65535, 65536, 65537, 202041]


def fnv(data):
    h = 2166136261
    for byte in data:
        h = ((h ^ byte) * 16777619) & 0xffffffff
    return h


def execute(folder, project, binary, label, engine, mode, payload, source, target, fault, real, limit):
    src, dst = project / 'input', project / 'output'
    src.write_bytes(source)
    dst.unlink(missing_ok=True)
    args = [binary] if engine == 'native' else ['nexo', 'run', '--no-hot', '.']
    args.extend([mode, '0', '1', '0', '65536', '1', str(len(payload)), '0', 'nexo'])
    if limit:
        args = [sys.executable, '-B', c.b.MIGRATION / 'files.py', '--child', *args]
    env = os.environ.copy()
    if real:
        env.update(LD_PRELOAD=str(folder / 'close.so'), TEST_OUTPUT=str(dst), TEST_ORDINAL=str(real))
    logfile = folder / (label + '.trace')
    command = ['strace', '-f', '-e', 'quiet=attach,exit,path-resolution', '-y', '-o', logfile, '-e', 'trace=' + TRACE]
    for path in ([target] if target else ['input', 'output']):
        command.extend(['-P', path, '-P', project / path])
    if fault:
        command.extend(['-e', 'inject=' + fault])
    reply = subprocess.run([*command, *args], cwd=project, env=env, capture_output=True, text=True, timeout=90)

    def clean(s):
        return s.replace(str(project), '.').replace(str(folder), '$probe').replace(os.environ['NEXO_REF_B'], '$ref')

    rows = [clean(re.sub(r'^\d+\s+', '', s)) for s in logfile.read_text().splitlines()]
    assert src.read_bytes() == source and not (project / 'output.part').exists()
    answer = []
    if reply.stdout:
        fields = list(map(int, reply.stdout.split()))
        assert len(fields) == 9 and fields[0] > 0
        answer = fields[1:]
    return dict(engine=engine, mode=mode, payload=len(payload), source=sha(source), output=digest(dst) if dst.exists() else None,
                rc=reply.returncode, answer=answer, stderr=clean(reply.stderr), trace=rows,
                target=target, inject=fault, real=real, limit=limit)


def suite(folder=None, project=None, binary=None, saved=None):
    result = {}

    def trial(key, *, size=1, target='', fault='', real=0, limit=False, status=None, residual=None):
        name = engine + '-' + mode + '-' + key
        assert name not in result
        payload = bytes((i * 53 + i // 256 + 65) & 255 for i in range(size))
        source = zlib.compress(payload)
        if saved is None:
            data = execute(folder, project, binary, name, engine, mode, payload, source, target, fault, real, limit)
        else:
            assert name in saved
            data = saved[name]
        assert (data['engine'], data['mode'], data['payload'], data['source']) == (engine, mode, size, sha(source))
        assert (data['target'], data['inject'], data['real'], data['limit']) == (target, fault, real, limit)
        trace, err = data['trace'], data['stderr']
        assert trace and '/workspace/' not in str(data)
        if status is None:
            assert data['rc'] == 0 and data['output'] == sha(payload), (name, data)
            assert data['answer'] == [1, len(source), size, fnv(payload if mode == 'flow' else b''),
                                      1 if mode == 'flow' else 2, 0, 0, 0], (name, data)
            assert err == ('close ok\n' if real else '')
            if not target:
                opened = [s for s in trace if s.startswith('openat(') and 'output' in s]
                closed = [s for s in trace if s.startswith('close(') and 'output' in s]
                writes = [s for s in trace if s.startswith('write(') and 'output' in s]
                assert len(opened) == len(closed) == 1 and 'O_TRUNC' in opened[0] and closed[0].endswith('= 0')
                assert sum(int(s.split(' = ')[-1]) for s in writes) == size
                assert all(int(s.split(' = ')[-1]) > 0 for s in writes)
        else:
            assert data['rc'] == 101 and not data['answer'] and f'error: {status}' in err, (name, data)
            assert data['output'] == (None if residual is None else sha(residual)), (name, data)
        count = sum('(INJECTED)' in s for s in trace)
        assert count == int(bool(fault and status))
        if fault and status:
            call, errno, _ = fault.split(':')
            line, = [s for s in trace if '(INJECTED)' in s]
            assert line.startswith(call + '(') and target in line and errno[6:] in line
        if real:
            assert err.count('close ok\n') == 1 and err.count('EIO\n') == int(real == 1)
            assert any(s.startswith('close(') and 'output' in s and s.endswith('= 0') for s in trace)
        if limit:
            assert any(s.startswith('write(') and s.endswith('= 1') for s in trace)
            assert any(s.startswith('write(') and 'EFBIG' in s for s in trace)
        result[name] = data

    for engine in ['native', 'interp']:
        for mode in ['file', 'flow']:
            for size in SIZES:
                trial('success-' + str(size), size=size)
            for call, target, error, status, residual in [
                    ('openat', 'output', 'EACCES', -9202, None),
                    ('read', 'input', 'EIO', -9299, b'' if mode == 'file' else None),
                    ('write', 'output', 'EIO', -9299, b''),
                    ('close', 'output', 'EIO', -9299, b'A')]:
                marker = f'{call}:error={error}:when='
                trial(call + '-outside', target=target, fault=marker + '99')
                trial(call + '-failed', target=target, fault=marker + '1', status=status, residual=residual)
            trial('empty-close', size=0, target='output', real=1, status=-9299, residual=b'')
            trial('close-real-1', target='output', real=1, status=-9299, residual=b'A')
            trial('close-real-2', target='output', real=2)
            if engine == 'native':
                trial('short-write', size=4, target='output', status=-9299, residual=b'A', limit=True)
    assert len(result) == 70 and (saved is None or saved == result)
    return result


def verify(path):
    return len(suite(saved=json.loads(gzip.decompress(path.read_bytes()))))


def main(work):
    stage = work / 'W/B'
    report = work / 'W/report/B'
    assert compiler('B') == load(report / 'compiler.json')
    assert tree(stage / ROOT.name) == c.inventory('W')
    binary = stage / 'bin/nexo-worker'
    assert digest(binary) == load(report / 'binaries.json')['bin/nexo-worker']
    folder = work / 'probes/worker'
    root = folder / ROOT.name
    shutil.copytree(stage / ROOT.name, root)
    project = root / 'bench/nexo'
    text('gcc', '-fPIC', '-shared', '-o', folder / 'close.so', c.b.MIGRATION / 'close.c')
    data = suite(folder, project, binary)
    output = work / 'probes/report/worker.json.gz'
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    output.write_bytes(gzip.compress(raw, mtime=0))
    print(verify(output), 'controles del trabajador')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    main(c.b.owned(parser.parse_args().work))
