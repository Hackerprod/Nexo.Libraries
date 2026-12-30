"""Fijar el informe previo, rutas relativas y controles negativos de identidad."""
import argparse
import gzip
import os
from pathlib import Path
import subprocess
import sys

from common import HERE, ROOT, dump, load
from observations import inspect


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    args = p.parse_args()
    work = args.work.resolve()
    report = work / 'report'
    tools = {}
    for name in 'AB':
        directory = report / name
        source = os.environ['NEXO_REF_' + name]
        executable = os.environ['NEXO_EXE_' + name]
        env = dict(os.environ, NEXO_REF=source, NEXO_EXE=executable,
                   PATH=str(Path(executable).parent) + os.pathsep + os.environ['PATH'])
        for probe in 'AB':
            proc = subprocess.run([sys.executable, '-B', '-c', f'from common import compiler; compiler("{probe}")'],
                                  cwd=HERE, env=env, text=True, capture_output=True, timeout=30)
            assert proc.returncode == int(name != probe)
            if name != probe:
                assert 'AssertionError' in proc.stderr
            tools[f'active-{name}-expected-{probe}'] = proc.returncode
        path = directory / 'cross/log.json'
        data = load(path)
        for entry in data:
            lines = entry['stderr'].splitlines(keepends=True)
            # Cargo imprime la carpeta aleatoria de cada compilación de los oráculos.
            for i, line in enumerate(lines):
                if 'Compiling compression-oracle ' in line and ' (' in line:
                    prefix, source = line.split(' (', 1)
                    assert source.rstrip().endswith('/Nexo.Compression/tests/rust)') or source.startswith('$')
                    lines[i] = prefix + ' ($package/tests/rust)\n'
            entry['stderr'] = ''.join(lines)
        dump(path, data)
    dump(report / 'identity-controls.json', tools)
    for item in report.rglob('*'):
        if item.is_file():
            data = item.read_bytes()
            if item.suffix == '.gz':
                data = gzip.decompress(data)
            assert str(work.parent).encode() not in data and str(ROOT.parent).encode() not in data, item
    proofs = inspect(report, True)
    dump(report / 'divergences.json', proofs)
    print('Se rechazaron las dos identificaciones cruzadas. Todos los controles previos pasaron.')


if __name__ == '__main__':
    main()
