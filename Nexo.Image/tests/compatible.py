"""Prueba únicamente el núcleo actual sin codecs ni Compression con compiladores de 0.2 y 0.1."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import contracts
from history import exported, PREVIOUS

OLD = 'fc1d71fd9028b034fa278e92670b1e399c59214f'
NEXT = '4badaa41d921902731fe644de9a8f8d27aefe680'


def verify(tmp, args):
    tree = Path(os.environ['NEXO_REF'])
    revision = subprocess.check_output(['git', '-C', tree, 'rev-parse', 'HEAD'], text=True).strip()
    assert revision in (OLD, NEXT)
    assert not subprocess.check_output(['git', '-C', tree, 'status', '--porcelain'])
    source = exported(tmp, PREVIOUS, args.base02)/'Nexo.Image'
    root = contracts.ROOT
    # Los informes de costes y las pruebas de entonces se ejecutan en su revisión.
    # Sólo esta copia recibe la versión y la implementación actuales en el segundo paso.
    if args.previous:
        cmd = [sys.executable, '-B', 'tests/transform/run.py', args.out.resolve()]
        subprocess.run(cmd+(['--compat'] if revision == OLD else []), cwd=source, check=True)
        return
    for file in [*root.glob('*.n'), root/'nexo.toml']:
        shutil.copy2(file, source)
    for project in (*contracts.OLD, *contracts.NEW):
        shutil.copy2(root/project/'nexo.lock', source/project)
        subprocess.run(['nexo', 'lock', '--check'], check=True, cwd=source/project)
        subprocess.run(['nexo', 'check'], check=True, cwd=source/project)
    for cmd in [('fmt', '.', '--check'), ('check',), ('test',), ('test', '--doc')]:
        subprocess.run(['nexo', *cmd], check=True, cwd=source)
    doc = json.loads(subprocess.check_output(['nexo', 'doc', '--json'], cwd=source))
    assert doc['version'] == '0.3.0'
    assert contracts.fingerprint(contracts.signatures(doc)) == 'f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589'
    example = source/'examples/transform'
    target = tmp/'client'
    subprocess.run(['nexo', 'build', '--no-hot', '--stack', '8', '-o', target], check=True, cwd=example)
    assert subprocess.check_output([target]) == subprocess.check_output(['nexo', 'run', '--no-hot'], cwd=example)
    subprocess.run([target, 'all'], check=True, cwd=example)


if __name__ == '__main__':
    if not __debug__ or sys.version_info[:3] != (3, 12, 14):
        raise SystemExit('Se requiere Python 3.12.14 con assert.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base02', type=Path)
    parser.add_argument('--previous', action='store_true', help='Ejecuta el perfil histórico intacto')
    parser.add_argument('out', type=Path)
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder), parser.parse_args())
