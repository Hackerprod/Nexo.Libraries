"""Aplicar el banco sin editar a O cuando el árbol de trabajo ya conserva los bloqueos de K."""
from pathlib import Path
import runpy
import subprocess
import sys

if not __debug__:
    raise SystemExit('Faltan aserciones')

HERE = Path.cwd().resolve() / 'bench/migration'
sys.path.insert(0, str(HERE))
from common import MANIFEST, ROOT, git, load, script_hashes, sha, sums, tree
import observations

HISTORY = 'eac86ce638547c506bbd1c55633185b41cb501ab'


def bind(work):
    frozen = script_hashes()
    assert len(frozen) == 23
    for path, checksum in frozen.items():
        name = ROOT.name + '/bench/migration/' + path
        for ref in (HISTORY, git('rev-parse', 'HEAD')):
            assert sha(subprocess.check_output(['git', 'show', ref + ':' + name], cwd=ROOT)) == checksum
    for compiler in 'AB':
        root = work / compiler / ROOT.name
        files = tree(root)
        assert files == load(work / 'report' / compiler / 'sources.json')
        assert len(files) == 175 and sha(sums(files).encode()) == MANIFEST
    # Conservar la ruta del banco en common para sus comprobaciones Git.
    # Solo cambia la procedencia de los archivos cotejados por observations.
    observations.ROOT = work / 'A' / ROOT.name


def main():
    _, script, work, *args = sys.argv
    assert script in ('measure', 'finalize_checks')
    base = Path(work).resolve(strict=True)
    bind(base)
    path = str(HERE / (script + '.py'))
    sys.argv = [path, str(base), *args]
    runpy.run_path(path, run_name='__main__')


if __name__ == '__main__':
    main()
