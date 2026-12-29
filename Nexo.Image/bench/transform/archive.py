"""Audita los resultados publicados con sus fuentes originales, sin repetir las mediciones."""

import argparse
from hashlib import sha256
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASE = '05bb3698cb5275b26b578b223573c4d8287f38d5'
INVENTORY = '82f6dcb2230be921385536f991c223e56ee941c8ffb4516934cd8233a959b3ce'
INDICES = {
    'bench/results': 'abf802007c0553f2772a503797679e852f339db3a944e94befcf15ec8ea9a0d0',
    'bench/fases/results': '79eb8de5ccaafa121aa8437583f31ec407d92d86eb1a17ae805b5129a74ed799',
}


def inventory(path):
    if not path.is_dir():
        raise ValueError(f'Falta {path}')
    files = {}
    for file in sorted(path.rglob('*')):
        if file.is_symlink():
            raise ValueError(f'Enlace inesperado en {file}')
        if file.is_file():
            files[file.relative_to(path).as_posix()] = sha256(file.read_bytes()).hexdigest()
    return files


def export(tmp, source=None):
    if source is None:
        run = subprocess.run(['git', '-C', ROOT.parent, 'archive', BASE, 'Nexo.Image', 'Nexo.UI'],
                             capture_output=True)
        if run.returncode:
            raise SystemExit(f'Auditoría histórica pendiente. Falta el objeto {BASE}. '
                             'Se admite --export con ambos directorios de esa revisión.')
        with tarfile.open(fileobj=io.BytesIO(run.stdout)) as archive:
            archive.extractall(tmp, filter='data')
        source = tmp
    files = inventory(source)
    index = ''.join(f'{v}  {k}\n' for k, v in files.items())
    if len(files) != 331 or sha256(index.encode()).hexdigest() != INVENTORY:
        raise ValueError(f'La exportación no corresponde a {BASE}')
    return source/'Nexo.Image'


def compare(base, current=ROOT):
    for rel, pinned in INDICES.items():
        original = inventory(base/rel)
        actual = inventory(current/rel)
        if original.get('SHA256SUMS') != pinned or actual != original:
            changed = sorted(set(actual) ^ set(original) |
                             {p for p in original.keys() & actual.keys() if original[p] != actual[p]})
            raise ValueError(f'Cambios en {rel} respecto a {BASE}: {changed}')
        print(rel, len(actual), pinned, flush=True)


def verify(source=None):
    if not __debug__:
        raise SystemExit('Activa las comprobaciones de Python.')
    with tempfile.TemporaryDirectory() as tmp:
        base = export(Path(tmp), source)
        compare(base)
        for check in ['bench/audit.py', 'bench/fases/verify.py']:
            subprocess.run([sys.executable, '-B', check], check=True, cwd=base, timeout=180)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path, help=f'Extracción íntegra de Nexo.Image y Nexo.UI en {BASE}')
    verify(parser.parse_args().export)
