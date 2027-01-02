#!/usr/bin/env python3
"""Contratos del 0.2.0, transición de locks y probes del consumidor en copias."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

P = argparse.ArgumentParser()
P.add_argument('--package', type=Path, required=True)
P.add_argument('--repository', type=Path, required=True)
P.add_argument('--legacy-commit', default='142e0be56c4ead06e9ec0c28fc455f3c37dfa58b')
P.add_argument('--base-compiler', type=Path, required=True)
P.add_argument('--target-compiler', type=Path, required=True)
P.add_argument('--base-ref', type=Path, required=True)
P.add_argument('--target-ref', type=Path, required=True)
P.add_argument('--output', type=Path, required=True)
P.add_argument('--cpu', type=int, default=4)
a = P.parse_args()
package, output, repo = a.package.resolve(), a.output.resolve(), a.repository.resolve()
output.mkdir(parents=True, exist_ok=True)
os.sched_setaffinity(0, {a.cpu})
clients = ('tests/stream', 'examples/consumer', 'bench/nexo')
probe_dir = Path(__file__).resolve().parent / 'probes'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def env(compiler_ref):
    e = os.environ.copy()
    e.update({'NEXO_REF': str(compiler_ref.resolve()), 'NEXO_CACHE': 'no', 'LC_ALL': 'C'})
    for key in ('NEXO_PROPIO', 'NEXO_UNIT', 'NEXO_RELOAD'):
        e.pop(key, None)
    return e

def run(name, compiler, ref, cwd, args, expect=None):
    p = subprocess.run([str(compiler.resolve()), *args], cwd=cwd, env=env(ref),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    record = {'name': name, 'args': args, 'rc': p.returncode,
              'stdout_sha256': sha(p.stdout), 'stderr_sha256': sha(p.stderr),
              'stdout_bytes': len(p.stdout), 'stderr_bytes': len(p.stderr)}
    (output / (name + '.stdout')).write_bytes(p.stdout)
    (output / (name + '.stderr')).write_bytes(p.stderr)
    if expect is not None and p.returncode != expect:
        raise RuntimeError((name, p.returncode, expect, p.stderr.decode(errors='replace')))
    return p, record

archive = subprocess.check_output(['git', '-C', str(repo), 'archive', a.legacy_commit,
                                   '--', 'Nexo.Compression'])
with tempfile.TemporaryDirectory(prefix='compression-legacy-') as raw:
    legacy_root = Path(raw)
    with tarfile.open(fileobj=__import__('io').BytesIO(archive)) as tar:
        tar.extractall(legacy_root, filter='data')
    legacy = legacy_root / 'Nexo.Compression'
    all_records = []
    for label, compiler, ref in (('bc58b9b', a.base_compiler, a.base_ref),
                                 ('66b077bf', a.target_compiler, a.target_ref)):
        # Exact package docs and semantic reports come from the original extraction.
        doc, rd = run(label + '-doc', compiler, ref, package, ['doc', '--json'], 0)
        cost, rc = run(label + '-costs', compiler, ref, package, ['check', '--costs', '--json'], 0)
        trust, rt = run(label + '-trust', compiler, ref, package, ['check', '--trust'], 0)
        costs = json.loads(cost.stdout)
        by_name = {fn['name']: fn for fn in costs['functions']}
        for state in ('Encoder', 'Decoder'):
            for method in ('Feed', 'Finish'):
                f = by_name[f'{state}.{method}']
                assert (f['allocates'], f['certainty'], f['max_allocations']) == ('never', 'verified', 0)
                assert f['promises'] == ['no_alloc', 'no_io', 'no_block', 'no_suspend']
                assert not f['allocations']
            f = by_name['New' + state]
            assert (f['allocates'], f['certainty'], f['max_allocations']) == ('maybe', 'estimated', None)
            assert f['promises'] == ['no_io', 'no_block', 'no_suspend']
        f = by_name['engine.TryFill']
        assert f['certainty'] == 'unknown' and f['promises'] == ['no_io', 'no_block', 'no_suspend']
        assert {use['types']: use['allocates'] for use in f['uses']} == {'U8': 'maybe', 'U32': 'maybe', 'I64': 'maybe'}
        all_records.extend((rd, rc, rt))

        # 0.1 lock must fail in a 0.2 client copy; lock regeneration must equal the frozen current lock.
        with tempfile.TemporaryDirectory(prefix='compression-locks-') as rawcopy:
            candidate = Path(rawcopy) / 'Nexo.Compression'
            shutil.copytree(package, candidate, ignore=shutil.ignore_patterns('results', 'replica', 'target', '__pycache__'))
            for client in clients:
                original_lock = (package / client / 'nexo.lock').read_bytes()
                lock = candidate / client / 'nexo.lock'
                lock.write_bytes((legacy / client / 'nexo.lock').read_bytes())
                p, item = run(f'{label}-legacy-{client.replace("/", "-")}-lock', compiler, ref,
                              candidate / client, ['lock', '--check'])
                if p.returncode == 0:
                    raise RuntimeError(f'legacy lock accepted: {client}')
                p, item = run(f'{label}-legacy-{client.replace("/", "-")}-check', compiler, ref,
                              candidate / client, ['check'])
                if p.returncode == 0 or b'NX-E1311' not in p.stderr:
                    raise RuntimeError(f'expected NX-E1311 for legacy lock: {client}')
                all_records.append(item)
                run(f'{label}-legacy-{client.replace("/", "-")}-lock-write', compiler, ref,
                    candidate / client, ['lock'], 0)
                if lock.read_bytes() != original_lock:
                    raise RuntimeError(f'regenerated lock differs from frozen lock: {client}')
                run(f'{label}-legacy-{client.replace("/", "-")}-lock-restored', compiler, ref,
                    candidate / client, ['lock', '--check'], 0)
                run(f'{label}-legacy-{client.replace("/", "-")}-build', compiler, ref,
                    candidate / client, ['build', '--no-hot'], 0)

        # A source-only edit with unchanged package version must invalidate the client lock.
        for client in clients:
            with tempfile.TemporaryDirectory(prefix='compression-source-lock-') as rawcopy:
                candidate = Path(rawcopy) / 'Nexo.Compression'
                shutil.copytree(package, candidate, ignore=shutil.ignore_patterns('results', 'replica', 'target', '__pycache__'))
                source = candidate / 'compression.n'
                source.write_bytes(source.read_bytes() + b'\n// migration probe: source changes without version change\n')
                lock = candidate / client / 'nexo.lock'
                original_lock = lock.read_bytes()
                p, item = run(f'{label}-source-{client.replace("/", "-")}-lock', compiler, ref,
                              candidate / client, ['lock', '--check'])
                if p.returncode == 0 or lock.read_bytes() != original_lock:
                    raise RuntimeError(f'source-only edit was not rejected without rewriting lock: {client}')
                p, item2 = run(f'{label}-source-{client.replace("/", "-")}-check', compiler, ref,
                               candidate / client, ['check'])
                if p.returncode != 0:
                    raise RuntimeError(f'client check failed after source-only edit: {client}')
                all_records.extend((item, item2))

        # Private field and effect promises reject; generic OrErr and MapErr run on Ok and Err.
        for probe in ('access', 'effect', 'results'):
            with tempfile.TemporaryDirectory(prefix='compression-contract-') as rawcopy:
                candidate = Path(rawcopy) / 'Nexo.Compression'
                shutil.copytree(package, candidate, ignore=shutil.ignore_patterns('results', 'replica', 'target', '__pycache__'))
                main = candidate / 'tests/stream/main.n'
                main.write_bytes(main.read_bytes() + b'\n' + (probe_dir / (probe + '.n')).read_bytes())
                command = ['test'] if probe == 'results' else ['check']
                p, item = run(f'{label}-probe-{probe}', compiler, ref, candidate / 'tests/stream', command)
                if probe == 'results':
                    if p.returncode != 0: raise RuntimeError((probe, p.stderr.decode(errors='replace')))
                elif p.returncode == 0:
                    raise RuntimeError(f'negative probe unexpectedly passed: {probe}')
                all_records.append(item)
(output / 'summary.json').write_text(json.dumps(all_records, sort_keys=True, indent=2) + '\n')
print(f'{len(all_records)} contract and lock controls recorded; no source in the package was changed')
