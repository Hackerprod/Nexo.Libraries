"""Contratos públicos, costes, confianza y transición de los bloqueos."""
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASE = '142e0be56c4ead06e9ec0c28fc455f3c37dfa58b'
COMPILER = 'bc58b9b20bae1bdea09893579591d61b54f5f867'
CLIENTS = ('examples/consumer', 'tests/stream', 'bench/nexo')
PROMISES = ['no_io', 'no_block', 'no_suspend']


def command(root, *args, fail=False):
    proc = subprocess.run(args, cwd=root, timeout=240, capture_output=True, text=True)
    if proc.returncode != int(fail):
        raise RuntimeError((args, proc.returncode, proc.stdout, proc.stderr))
    return proc.stdout + proc.stderr


def base_copy(work):
    data = subprocess.check_output(['git', 'archive', BASE, '--', ROOT.name],
                                   cwd=ROOT.parent, timeout=60)
    with tarfile.open(fileobj=BytesIO(data)) as tar:
        tar.extractall(work, filter='data')
    return work / ROOT.name


def contracts(root, current):
    docs = json.loads(command(root, 'nexo', 'doc', '--json'))
    assert docs['name'] == 'compression' and docs['version'] == ('0.2.0' if current else '0.1.0')
    assert {m['name'] for m in docs['modules']} == {'compression', 'compression.binary'}
    items = {it['path']: it for m in docs['modules'] for it in m['items']}
    # Solo la posición en el archivo puede cambiar en los símbolos anteriores.
    items = json.loads(json.dumps(items), object_hook=lambda obj: {k: v for k, v in obj.items() if k != 'line'})
    assert len(items['compression.Kind']['members']) == 24
    report = json.loads(command(root, 'nexo', 'check', '--costs', '--json'))
    assert not report['errors']
    costs = {f['name']: f for f in report['functions']}
    for state in ('Encoder', 'Decoder'):
        for method in ('Feed', 'Finish'):
            f = costs[f'{state}.{method}']
            assert (f['allocates'], f['certainty'], f['max_allocations']) == ('never', 'verified', 0)
            assert f['promises'] == ['no_alloc', *PROMISES] and not f['allocations']
        for pre in (['', 'Try'] if current else ['']):
            f = costs[pre + 'New' + state]
            assert f['promises'] == PROMISES and f['allocates'] == 'maybe'
            assert f['certainty'] == 'estimated' and f['max_allocations'] is None
            if pre:
                assert any(a['calls'][-1].endswith('.TryReserve') for a in f['allocations'])
    trusted = json.loads(command(root, 'nexo', 'check', '--trust', '--json'))
    assert not trusted['errors'] and all(m['library'] and not m['links'] for m in trusted['modules'])
    assert all(f['kind'] == 'runtime' for f in trusted['functions'])
    symbols = {'list_room', 'mem_capacity', 'list_append'}
    if current:
        symbols.add('mem_try_room')
        error = items['compression.InitError']
        assert error['derives'] == ['Format', 'PartialEq']
        assert [m['name'] for m in error['members']] == ['InvalidArgument', 'ReserveFailed']
        for state in ('Encoder', 'Decoder'):
            old = items['compression.New' + state]['signature']
            assert items['compression.TryNew' + state]['signature'] == (
                old.replace('fn New', 'fn TryNew').replace(', Error>', ', InitError>'))
        helper = costs['engine.TryFill']
        assert helper['promises'] == PROMISES and helper['certainty'] == 'unknown'
        assert {s['types']: s['allocates'] for s in helper['uses']} == dict.fromkeys(('I64', 'U8', 'U32'), 'maybe')
        assert [a['calls'] for a in helper['allocations'] if a['kind'] == 'grow_list'] == [
            ['List<T>.TryReserve'], ['List<T>.Push']]
        init = [f for key, f in costs.items() if key.startswith('engine.') and '.Init' in key]
        assert len(init) == 7 and all(f['max_allocations'] == 0 and f['certainty'] == 'verified' for f in init)
    assert {f['symbol'] for f in trusted['functions']} == symbols
    return items


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    assert COMPILER in command(ROOT, 'nexo', 'version', '--verbose')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        base = base_copy(work)
        old, new = contracts(base, False), contracts(ROOT, True)
        extra = {'compression.' + x for x in ('TryNewEncoder', 'TryNewDecoder', 'InitError')}
        assert len(old) == 26 and new.keys() - old.keys() == extra
        assert all(item == new[key] for key, item in old.items())
        print('26 elementos idénticos, 3 añadidos, 4 avances sin reservas, 3 especializaciones de TryFill')
        # La transición se ensaya sobre copias. Nunca se arregla un bloqueo real en esta prueba.
        candidate = work / 'candidate'
        shutil.copytree(ROOT, candidate)
        for client in CLIENTS:
            dest = candidate / client
            lock = dest / 'nexo.lock'
            command(base / client, 'nexo', 'lock', '--check')
            shutil.copyfile(base / client / 'nexo.lock', lock)
            command(dest, 'nexo', 'lock', '--check', fail=True)
            assert 'NX-E1311' in command(dest, 'nexo', 'check', fail=True)
            command(dest, 'nexo', 'lock')
            assert lock.read_bytes() == (ROOT / client / 'nexo.lock').read_bytes()
            command(dest, 'nexo', 'lock', '--check')
            command(dest, 'nexo', 'build', '--no-hot', '-o', work / dest.name)
            print(client, '0.1.0 → NX-E1311 → 0.2.0 verificada')


if __name__ == '__main__':
    main()
