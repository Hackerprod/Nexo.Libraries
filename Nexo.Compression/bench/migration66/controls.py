#!/usr/bin/env python3
"""Corre controles iniciales en una extracción exacta, conserva stdout/stderr."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--package', type=Path, required=True)
parser.add_argument('--base-compiler', type=Path, required=True)
parser.add_argument('--target-compiler', type=Path, required=True)
parser.add_argument('--base-ref', type=Path, required=True)
parser.add_argument('--target-ref', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--cpu', type=int, default=4)
a = parser.parse_args()
package, output = a.package.resolve(), a.output.resolve()
output.mkdir(parents=True, exist_ok=True)
os.sched_setaffinity(0, {a.cpu})
root_commands = [
    ('check', ['check']), ('costs', ['check', '--costs', '--json']), ('trust', ['check', '--trust']),
    ('test', ['test']), ('test-doc', ['test', '--doc']), ('fmt', ['fmt', '.', '--check']),
    ('doc', ['doc', '--json']), ('root-build-negative', ['build', '--no-hot']),
]
client_commands = [('lock', ['lock', '--check']), *root_commands[:3],
    ('test', ['test']), ('test-doc', ['test', '--doc']), ('fmt', ['fmt', '.', '--check']),
    ('build', ['build', '--no-hot'])]
clients = ('tests/stream', 'examples/consumer', 'bench/nexo')
records = {}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def run(label, compiler, ref, cwd, args):
    env = os.environ.copy()
    env.update({'NEXO_REF': str(ref.resolve()), 'NEXO_CACHE': 'no', 'LC_ALL': 'C'})
    for name in ('NEXO_PROPIO', 'NEXO_UNIT', 'NEXO_RELOAD'):
        env.pop(name, None)
    trace = None
    command = [str(compiler.resolve()), *args]
    if args and args[0] == 'build' and cwd != package:
        trace = output / (f'{label}__{cwd.relative_to(package).as_posix()}__{name_for(args)}'.replace('/', '__') + '.execve')
        command = ['strace', '-f', '-qq', '-o', str(trace), '-e', 'trace=execve', *command]
    result = subprocess.run(command, cwd=cwd, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    relative = cwd.relative_to(package).as_posix()
    if relative == '.': relative = 'root'
    key = f'{label}/{relative}/{name_for(args)}'
    (output / (key.replace('/', '__') + '.stdout')).write_bytes(result.stdout)
    (output / (key.replace('/', '__') + '.stderr')).write_bytes(result.stderr)
    expected = 1 if args == ['build', '--no-hot'] and cwd == package else 0
    if result.returncode != expected:
        raise RuntimeError(f'{key}: rc {result.returncode}, expected {expected}')
    if expected and b'NX-E0112' not in result.stderr:
        raise RuntimeError(f'{key}: missing expected NX-E0112')
    record = {'command': [name_for(args)], 'cwd': cwd.relative_to(package).as_posix() or '.',
              'rc': result.returncode, 'stdout_sha256': digest(result.stdout),
              'stderr_sha256': digest(result.stderr), 'stdout_bytes': len(result.stdout),
              'stderr_bytes': len(result.stderr)}
    if trace is not None:
        lines = trace.read_text(errors='replace').splitlines()
        execs = [line for line in lines if 'execve(' in line]
        external = [line for line in execs if any(token in line for token in ('/gcc', '/cc1', '/as', '/ld'))]
        record.update({'execve_count': len(execs), 'external_c_compiler_execs': len(external),
                       'generator': 'C' if external else 'own', 'trace_sha256': digest(trace.read_bytes())})
    return record

def name_for(args):
    if args == ['check']: return 'check'
    if args[:1] == ['check']: return 'check-' + '-'.join(x.lstrip('-') for x in args[1:])
    if args == ['build', '--no-hot']: return 'build-no-hot'
    if args == ['doc', '--json']: return 'doc-json'
    return args[0] + ('-' + '-'.join(args[1:]) if len(args) > 1 else '')

for label, compiler, ref in (('bc58b9b', a.base_compiler, a.base_ref),
                             ('66b077bf', a.target_compiler, a.target_ref)):
    version = subprocess.run([str(compiler.resolve()), 'version', '--json'],
        env={**os.environ, 'NEXO_REF': str(ref.resolve()), 'NEXO_CACHE': 'no', 'LC_ALL': 'C'},
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    verbose = subprocess.run([str(compiler.resolve()), 'version', '--verbose'],
        env={**os.environ, 'NEXO_REF': str(ref.resolve()), 'NEXO_CACHE': 'no', 'LC_ALL': 'C'},
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    (output / f'{label}.version.json').write_bytes(version.stdout)
    (output / f'{label}.version.verbose').write_bytes(verbose.stdout)
    records[label] = {'version_json_sha256': digest(version.stdout),
                      'version_verbose_sha256': digest(verbose.stdout), 'commands': {}}
    for where, commands in [('.', root_commands), *[(name, client_commands) for name in clients]]:
        cwd = package if where == '.' else package / where
        for _, args in commands:
            item = run(label, compiler, ref, cwd, args)
            records[label]['commands'][f'{where}/{item["command"][0]}'] = item

# Contract-preserving comparison. Only source positions are removed from cost JSON.
def without_positions(data):
    for fn in data['functions']:
        for key in ('line', 'column', 'start', 'end'):
            fn.pop(key, None)
    return data

# Full raw outputs remain in the capture directory. Re-read them by explicit names.
for command_name in ('doc-json', 'check-costs-json'):
    old = output / f'bc58b9b__root__{command_name}.stdout'
    new = output / f'66b077bf__root__{command_name}.stdout'
    x, y = old.read_bytes(), new.read_bytes()
    if command_name == 'doc-json':
        if x != y: raise RuntimeError('doc --json differs byte-for-byte')
    else:
        a_json, b_json = json.loads(x), json.loads(y)
        if without_positions(a_json) != without_positions(b_json):
            raise RuntimeError('cost JSON differs after source-position-only normalization')
# All files except the separately reviewed root rejection must have status zero.
(output / 'summary.json').write_text(json.dumps(records, sort_keys=True, indent=2) + '\n')
print(json.dumps({'compilers': list(records), 'root_doc_sha256': digest((output/'bc58b9b__root__doc-json.stdout').read_bytes()),
                  'costs_equal_after_positions_only': True}, indent=2))
