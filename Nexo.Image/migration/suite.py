"""Reproduce las baterías públicas. El puente de verificación sólo se activa tras el rechazo original."""
import argparse
import gzip
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess as sp
import sys
import tempfile

from origin import (HERE, INITIAL, PRODUCT, TARGET, activate, check, digest, git, inventory,
                    read, require, signature, write)

SERIES = {'results': ('7178ae53f72446778a34e0e1ee79454c701c203a',
                      '575b03225992eb909459b9e798bed1c1f723d07204f51c0d31e2a68e36ed94e0'),
          'replica': ('247567124d53a15daa87055422d9b1b6b8f428d0',
                      '4b66ec367ed98a75a9236a1795d5f828306d3a096ec48c153c2696322434a569')}


def history(image):
    import hashlib
    sys.path.insert(0, str(image/'tests'))
    from history import mutation, results
    output = {}
    for phase, (commit, expected) in SERIES.items():
        path = image/'codecs/bench'/phase
        base = f'Nexo.Image/codecs/bench/{phase}'
        paths = git('ls-tree', '-r', '--name-only', commit, '--', base).splitlines()
        original = {}
        for key in paths:
            blob = sp.check_output(['git', 'cat-file', 'blob', f'{commit}:{key}'], cwd=HERE)
            original[Path(key).name] = hashlib.sha256(blob).hexdigest()
        require(len(original) == 6 and original == inventory(path), phase)
        index = original['SHA256SUMS']
        with gzip.open(path/'rows.jsonl.gz') as f:
            require(hashlib.file_digest(f, 'sha256').hexdigest() == expected, phase)
        with tempfile.TemporaryDirectory() as t:
            scratch = shutil.copytree(path, Path(t)/phase)
            for change_index in (False, True):
                mutation(scratch, lambda: results(scratch, original, index), change_index)
        print('Histórico, seis archivos y cinco controles', phase, flush=True)
        output[phase] = dict(commit=commit, files=original, content=expected)
    return output


def core_reference(contracts):
    previous = contracts.inventory
    def updated():
        baseline = previous()
        changed = []
        for project, item in baseline.items():
            symbols = item['symbols']
            if 'file_write' in symbols and 'file_finish' not in symbols:
                item['symbols'] = sorted([*symbols, 'file_finish'])
                changed.append(project)
        require(set(changed) == {'tests/properties', 'bench/nexo', 'tests/transform',
                                 'bench/transform/nexo'}, changed)
        return baseline
    contracts.inventory = updated


def bridge(folder, program, args):
    image = folder/'source/Nexo.Image'
    require(read(folder/'local.json')['revision'] == TARGET and
            read(folder/'sources.json')['commit'] == PRODUCT, 'Sólo para la herramienta nueva con 0.3 inicial')
    sys.path[:0] = [str(image/program.parent), str(image/'tests')]
    import contracts
    require(contracts.COMPILER == INITIAL, 'Estado del controlador de partida')
    contracts.COMPILER = TARGET
    contracts.toolchain()
    sys.argv = [str(image/program), *args]
    if program.as_posix() == 'codecs/tests/gate.py':
        import gate
        initial = json.loads((image/'codecs/tests/inventory.json').read_text())
        require(signature(initial) == gate.INVENTORY, 'Inventario histórico')
        approved = read(HERE/'reference.json')['formats']
        require(initial.keys() == approved.keys() == gate.PROJECTS.keys(), 'Proyectos de formatos')
        for key, source in initial.items():
            require(all(source[k] == approved[key][k] for k in ('functions', 'api')), key)
        reports = {key: gate.inspect_one(key, approved[key]) for key in gate.PROJECTS}
        gate.guards(reports['codecs'], approved['codecs'])
        with tempfile.TemporaryDirectory() as tmp:
            base = gate.copy_sources(Path(tmp))
            gate.compile_cases(base/'codecs/tests/client')
            gate.package_cases(base)
            gate.in_package(reports['codecs'][0], gate.instance_probe(base/'codecs'))
        print('172 firmas, 25 genéricos × 5 tipos, 8 mutaciones y 8 rechazos de compilación verificados.')
    else:
        if program.as_posix() in ('tests/verify.py', 'tests/transform/run.py'):
            core_reference(contracts)
        else:
            require(program.as_posix() == 'codecs/tests/cross.py', 'Puente no aplicable')
        runpy.run_path(str(image/program), run_name='__main__')


def run(a):
    folder = a.folder.resolve()
    image = activate(folder)
    identity = check(folder)
    new = read(folder/'local.json')['revision'] == TARGET and identity['commit'] == PRODUCT
    logs = folder/'logs'
    logs.mkdir(exist_ok=True)

    def execute(tag, cmd, cwd=image, reject=None):
        cmd = [str(s) for s in cmd]
        print(tag, flush=True)
        path = logs/(tag+'.json')
        if path.exists():
            old = read(path)
            require(old['command'] == cmd and old['cwd'] == str(cwd), tag)
            if old.get('verified'):
                print('Ya verificado', tag, flush=True)
                return
            i = 1
            while path.with_name(tag+f'.attempt-{i}.json').exists():
                i += 1
            path.rename(path.with_name(tag+f'.attempt-{i}.json'))
        proc = sp.run(cmd, capture_output=True, cwd=cwd, text=True, timeout=1800)
        result = dict(command=cmd, cwd=str(cwd), exit=proc.returncode,
                      stdout=proc.stdout, stderr=proc.stderr)
        ok = (proc.returncode == 0 if not reject else
              proc.returncode == 1 and reject in proc.stderr and 'AssertionError' in proc.stderr)
        write(path, dict(**result, verified=ok))
        require(ok, (tag, proc.returncode, proc.stdout[-500:], proc.stderr[-2500:]))
        print(proc.stdout[-420:], flush=True)

    def test(tag, program, *args, reject=None):
        execute(tag, [sys.executable, '-B', program, *args], reject=reject)

    def adapt(tag, program, *args):
        test(tag, HERE/'suite.py', '--bridge', folder, program, *args)

    if a.part == 'history':
        require(identity['commit'] == PRODUCT, 'Auditar a partir de 4b106d5')
        test('history', 'tests/history.py')
        test('archives', 'codecs/bench/verify.py', 'codecs/bench/results', '--replica',
             'codecs/bench/replica')
        write(folder/'history.json', history(image))
    elif a.part == 'core':
        program = 'tests/transform/run.py'
        if new:
            test('core.original', program, folder/'original', reject='contracts.py')
            test('storage.original', 'tests/verify.py', folder/'original', reject='contracts.py')
            adapt('storage', 'tests/verify.py', folder/'core')
            adapt('core', program, folder/'core', '--verified')
        else:
            test('core', program, folder/'core')
    elif a.part in ('gate', 'cross'):
        program = f'codecs/tests/{a.part}.py'
        if new:
            test(a.part+'.original', program, reject='contracts.py')
            adapt(a.part, program)
        else:
            test(a.part, program)
    elif a.part == 'corpus':
        test('corpus', 'codecs/tests/exercise.py', folder/'corpus')
        for mode in ('bounds', 'policy'):
            execute(mode, ['nexo', 'run', '--no-hot', '--', mode], cwd=image/'codecs/tests')
    elif a.part == 'external':
        test('external', 'codecs/tests/external/run.py', folder/'external', '--header', a.header.resolve())
    elif a.part == 'space':
        test('space', 'codecs/tests/space/run.py', folder/'space', '--cpu', a.cpu)
    elif a.part == 'publication':
        require(identity['commit'] == PRODUCT, 'Prueba del incidente en las fuentes iniciales')
        test('publication', HERE/'rename.py', folder, reject='#88, destino previo sustituido')
    elif a.part == 'io':
        program = 'codecs/tests/io/run.py'
        if new:
            test('io.original', program, folder/'io-old', '--photo', a.photo, reject='run.py')
        else:
            test('io', program, folder/'io', '--photo', a.photo)
        test('transport', HERE/'transport.py', folder, a.photo)
    check(folder)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--bridge']:
        bridge(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])
    else:
        p = argparse.ArgumentParser(description=__doc__)
        p.add_argument('folder', type=Path)
        p.add_argument('part', choices=['history', 'core', 'gate', 'cross', 'corpus', 'external', 'space', 'io', 'publication'])
        p.add_argument('--cpu', type=int, default=min(os.sched_getaffinity(0)))
        p.add_argument('--header', type=Path)
        p.add_argument('--photo', type=Path, default=Path('/usr/share/matplotlib/mpl-data/sample_data/grace_hopper.jpg'))
        run(p.parse_args())
