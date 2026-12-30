"""Ejecutar y registrar los ensayos de compatibilidad, cuotas y cruces históricos."""
import argparse
import ast
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zlib

from common import (CLIENTS, COMPILERS, EARLIER, HERE, ROOT, compiler, digest, dump, extract, git,
                    load, sha, stamp, text, tree)

LOG = []
OUTPUT = None
WORK = None


def command(folder, *args, code=0, env=None, data=None, timeout=900, target=None):
    proc = subprocess.run(args, env=env, cwd=folder, input=data, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout)
    stdout = proc.stdout.decode()
    stderr = proc.stderr.decode()
    if target:
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(proc.stdout)
    def clean(value):
        for path, prefix in [(WORK, '$work'), (HERE, '$scripts'), (ROOT, '$package'),
                             (os.environ['NEXO_REF_B'], '$ref'), (os.environ.get('ARCHIVES', '/archives'), '$archives'),
                             (sys.executable, 'python3')]:
            value = value.replace(str(path), prefix)
        return value
    LOG.append(dict(cwd=clean(str(folder)), command=[clean(str(a)) for a in args], rc=proc.returncode,
                    stdout=clean(stdout) if not target else str(target.relative_to(OUTPUT)),
                    stderr=clean(stderr), stdout_sha=sha(proc.stdout)))
    dump(OUTPUT / 'log.json', LOG)
    assert proc.returncode == code, LOG[-1]
    return stdout + stderr


def history(work):
    python = (sys.executable, '-B')
    old = extract(work / 'history/old', EARLIER)
    base = extract(work / 'history/recent')
    command(old, *python, 'bench/verify.py')
    env = dict(os.environ, GIT_DIR=git('rev-parse', '--absolute-git-dir'))
    command(base, *python, 'bench/init/test_verify.py', env=env)
    for root, sub, expected in (
        (old, 'bench/results', '5b0da5f2b4c38f1316019775a3b3144a8432818783ace6da2a279961bd78bf9e'),
        (base, 'bench/init/results', '1f149f40afc5dcc220d5a6b9d87def0366cba23dbdcad3d7c5941ccf8d13de42'),
        (base, 'bench/init/replica', 'ea73579f740c2e68d9dd6c1831862656362ebcc23b2e145fd2ddf61174c5db09'),
    ):
        if root == base:
            command(root, *python, 'bench/init/verify.py', sub, '--git', env=env)
        assert digest(root / sub / 'SHA256SUMS') == expected
        command(root / sub, 'sha256sum', '--check', 'SHA256SUMS')


def routine(root, side):
    expected = {
        'doc': '84b449e1f3ea4319e90d8511400a06a2a9f7ae0a74e9aaa2b6249dbef7ca493e',
        'internal': '97ff9b71d7b41b3362cb95119b5ef33adeb1bd6e02b19a5dc6384d47369a5820',
        'costs': '722002ddc6ff868442bf959e45c83c7402f32348dfe706118a1b9f0ddeda10b6',
        'trust': '752d2505c9236f52edf2533d7b68dd038b11dc4a0d302dabab7e23e4405eb85c',
    }
    for relative in ('', *CLIENTS):
        folder = root / relative
        out = OUTPUT / (folder.name if relative else 'package')
        if relative:
            command(folder, 'nexo', 'lock', '--check')
            assert digest(folder / 'nexo.lock') == load(side / '../report' / side.name / 'sources.json')[relative + '/nexo.lock']
        command(folder, 'nexo', 'check')
        if not relative:
            command(folder, 'nexo', 'doc', '--json', target=out / 'doc.json')
            command(folder, 'nexo', 'doc', '--all', '--json', target=out / 'internal.json')
        for flag in ('costs', 'trust'):
            command(folder, 'nexo', 'check', '--' + flag, '--json', target=out / (flag + '.json'))
        command(folder, 'nexo', 'test')
        command(folder, 'nexo', 'test', '--doc')
        command(folder, 'nexo', 'fmt', '.', '--check')
        if relative:
            command(folder, 'nexo', 'build', '--no-hot', '-o', side / ('checked-' + folder.name))
        else:
            for name, value in expected.items():
                assert digest(out / (name + '.json')) == value, name
            items = [item for mod in load(out / 'doc.json')['modules'] for item in mod['items']]
            functions = load(out / 'costs.json')['functions']
            assert len(items) == 29 and len(functions) == 119
            assert Counter((f['allocates'], f['certainty']) for f in functions) == {
                ('never', 'verified'): 90, ('maybe', 'estimated'): 25, ('always', 'verified'): 3,
                ('maybe', 'unknown'): 1}
            for f in functions:
                if f['name'] == 'binary.Check':
                    assert f['max_allocations'] == 0 and not f['promises']
                elif f['name'].startswith('binary.') or f['name'] in ('DefaultLimits', 'Adler32', 'Crc32', 'EncodedBound'):
                    assert f['max_allocations'] == 0 and set(f['promises']) == {
                        'no_alloc', 'no_io', 'no_block', 'no_suspend'}


def compatibility(root, side):
    name = side.name
    trial = side / 'compat' / ROOT.name
    shutil.copytree(root, trial)
    file = trial / 'tests/init/compat.py'
    original = load(WORK / 'report' / name / 'sources.json')
    assert digest(file) == original['tests/init/compat.py']
    body = file.read_text()
    assert body.count(COMPILERS['A'][0]) == 1 and COMPILERS[name][0] == compiler(name)['tree_revision']
    if name != 'A':
        file.write_text(body.replace(COMPILERS['A'][0], COMPILERS[name][0]))
    files = tree(trial)
    assert all(k == 'tests/init/compat.py' or value == original[k] for k, value in files.items())
    dump(OUTPUT / 'adapter.json', dict(original=original['tests/init/compat.py'], actual=digest(file),
                                       compiler=COMPILERS[name][0]))
    env = dict(os.environ, GIT_DIR=git('rev-parse', '--absolute-git-dir'))
    command(trial, sys.executable, '-B', 'tests/init/compat.py', env=env)
    work = side / 'pressure'
    command(trial, sys.executable, '-B', 'tests/init/pressure.py', work, env=env)
    shutil.copyfile(work / 'pressure.tsv', OUTPUT / 'pressure.tsv')
    rows = (work / 'pressure.tsv').read_text().splitlines()[1:]
    assert len(rows) == 44 and sum(x.endswith('\t101') for x in rows) == 22
    dump(OUTPUT / 'traces.json', {p.name: digest(p) for p in work.glob('*.trace')})
    assert tree(trial) == files
    engine = trial / 'engine.n'
    before = engine.read_bytes()
    engine.write_bytes(before + b'\n// control\n')
    for client in CLIENTS:
        command(trial / client, 'nexo', 'lock', '--check', code=1)
    engine.write_bytes(before)
    (trial / 'README.md').write_text('Control de documentación\n')
    (trial / 'tests/README.md').write_text('Control de ensayos\n')
    for client in CLIENTS:
        with (trial / client / 'main.n').open('a') as f:
            f.write('\n// control\n')
        command(trial / client, 'nexo', 'lock', '--check')
    folder = trial / 'examples/consumer'
    toml = folder / 'nexo.toml'
    for version in ('0.1.0', '0.2.0'):
        toml.write_text((root / 'examples/consumer/nexo.toml').read_text().replace(
            'path = "../.."', f'path = "../..", version = "{version}"'))
        reply = command(folder, 'nexo', 'check', code=int(version == '0.1.0'))
        if version == '0.1.0':
            assert 'NX-E1311' in reply
        else:
            command(folder, 'nexo', 'build', '--no-hot', '-o', side / 'exact')
    command(root, 'nexo', 'build', '--no-hot', 'tests/init/classic.n', '-o', side / 'classic-client')


def cross(root, side, archives):
    versions = dict(python=sys.version, zlib=zlib.ZLIB_RUNTIME_VERSION, rust=text('rustc', '--version'),
                    cargo=text('cargo', '--version'), go=text('go', 'version'),
                    gzip=text('gzip', '--version').splitlines()[0],
                    gcc=text('gcc', '--version').splitlines()[0], ar=text('ar', '--version').splitlines()[0],
                    files={k: digest(shutil.which(k)) for k in ['rustc', 'cargo', 'go', 'gzip', 'gcc', 'ar']},
                    rust_locks={k: digest(root / k / 'rust/Cargo.lock') for k in ['tests', 'bench']})
    assert versions['zlib'] == '1.3.2' and '1.99.1' in versions['rust']
    assert '1.27.5' in versions['go'] and '1.13' in versions['gzip']
    dump(OUTPUT / 'versions.json', versions)
    records = {}
    for label, script, args in [('matrix', 'matrix', []), ('writer', 'writer', []), ('readers', 'readers', []),
                                ('pair', 'init/paired', [archives]),
                                ('seed1', 'differential', [archives, '--seed', '0x19501952']),
                                ('seed2', 'differential', [archives, '--seed', '0xd1950202'])]:
        print(stamp(), side.name, label, flush=True)
        record = side / (label + '.jsonl')
        output = OUTPUT / (label + '.jsonl.gz')
        if output.exists():
            assert record.exists() and gzip.decompress(output.read_bytes()) == record.read_bytes()
            records[label] = record
            continue
        record.unlink(missing_ok=True)
        env = dict(os.environ, PYTHONPATH=str(HERE / 'record'), RECORD=str(record),
                   NEXO_SHA=COMPILERS[side.name][1], ARCHIVES=str(archives))
        result = command(root, sys.executable, '-B', 'tests/' + script + '.py', *args, env=env, timeout=3600)
        if script in ('matrix', 'init/paired'):
            assert [int(n) for n in re.findall(r'· (\d+) ejecuciones', result)][:5] == [23953, 617, 2240, 9547, 175]
        if script in ('writer', 'init/paired'):
            assert 'Escritura · 4026 ejecuciones' in result
        if script in ('readers', 'init/paired'):
            assert '250 coincidencias' in result and '4 rechazos' in result and '15 cortes' in result
        if script in ('differential', 'init/paired'):
            summaries = [ast.literal_eval(m) for m in re.findall(r'10000 mutaciones · (.*)', result)]
            assert [s['ok'] for s in summaries] == ([1821, 1715] if label == 'pair' else
                                                      [1821 if label == 'seed1' else 1715])
            assert all(sum(s.values()) == 10000 for s in summaries)
        assert record.exists() and record.stat().st_size
        output.write_bytes(gzip.compress(record.read_bytes(), mtime=0))
        records[label] = record
    def stream(path):
        result = []
        for line in path.read_text().splitlines():
            data = json.loads(line)
            if data['tool'] == 'stream':
                result.append((data['input'], data['lines'], data['output']))
        return result
    paired = stream(records['pair'])
    assert paired[0][1] == 'ok 14 6\n' * 90
    plain = sum((stream(records[name]) for name in ['matrix', 'readers', 'writer', 'seed1', 'seed2']), [])
    assert paired[1:] == plain
    print(stamp(), side.name, len(plain), 'lotes directos y emparejados', flush=True)


def main():
    global OUTPUT, WORK
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=('A', 'B'))
    p.add_argument('action', choices=('history', 'routine', 'compat', 'cross'))
    p.add_argument('--archives', type=Path)
    args = p.parse_args()
    WORK = args.work.resolve()
    side = WORK / args.side
    root = side / ROOT.name
    OUTPUT = WORK / 'report' / args.side / args.action
    OUTPUT.mkdir(exist_ok=True, parents=True)
    if (OUTPUT / 'log.json').exists():
        LOG.extend(load(OUTPUT / 'log.json'))
    assert compiler(args.side) == load(WORK / 'report' / args.side / 'compiler.json')
    original = load(WORK / 'report' / args.side / 'sources.json')
    assert tree(root) == original
    if args.action == 'history':
        history(WORK)
    elif args.action == 'routine':
        routine(root, side)
    elif args.action == 'compat':
        compatibility(root, side)
    else:
        cross(root, side, args.archives.resolve())
    assert tree(root) == original
    print(stamp(), args.side, args.action, 'OK', flush=True)


if __name__ == '__main__':
    main()
