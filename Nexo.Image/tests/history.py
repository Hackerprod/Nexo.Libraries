"""Audita las cuatro series en sus fuentes exactas y conserva controles negativos aislados."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'bench'/'transform'))
from archive import inventory, BASE, INVENTORY, INDICES

PREVIOUS = '142e0be56c4ead06e9ec0c28fc455f3c37dfa58b'
TOOLS = '6716196dc33609c3463b06a413426bb8f680ae84'
EXPORTS = {
    BASE: (331, INVENTORY),
    PREVIOUS: (416, 'ca73aefec8f901b7ff0447949d91953f663c0cae91dc921c908dcbdb53211fba'),
    TOOLS: (392, '4cc0b8bab06819543aa133fba3cc74996d573a68da09ba570556d999c30da2dd'),
}
TRANSFORM = {
    'bench/transform/results': 'd10670a406665f1f3cb3274731a9b71e6cf2f0f551f4ea397a05f454989d4508',
    'bench/transform/replica': 'b555531d31971cbcde3456efb49da93d553d75e70e9706e7b9a6ceec6ad7eb2d',
}


def check_export(root, revision):
    if root.is_symlink():
        raise ValueError(root)
    files = inventory(root)
    raw = ''.join(f'{v}  {k}\n' for k, v in files.items())
    if (len(files), sha256(raw.encode()).hexdigest()) != EXPORTS[revision]:
        raise ValueError(f'Exportación distinta de {revision}')


def exported(tmp, revision, source=None):
    output = tmp/revision
    if source is None:
        cmd = ['git', '-C', ROOT.parent, 'archive', revision, 'Nexo.Image', 'Nexo.UI']
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode:
            raise SystemExit(f'Auditoría pendiente. Falta una exportación de {revision}')
        with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
            tar.extractall(output, filter='data')
    else:
        check_export(source, revision)
        shutil.copytree(source, output, symlinks=True)
    check_export(output, revision)
    return output


def results(path, original, checksum):
    if path.is_symlink() or original.get('SHA256SUMS') != checksum or inventory(path) != original:
        raise ValueError(f'Serie modificada en {path}')


def mutation(path, check, index=False):
    entry = path/'SHA256SUMS' if index else next(p for p in sorted(path.rglob('*'))
                                               if p.is_file() and p.name != 'SHA256SUMS')
    data = entry.read_bytes()
    new = path/'prueba-extra'
    for operation in ['change'] if index else ['change', 'delete', 'new', 'link']:
        check()
        try:
            if operation == 'change':
                entry.write_bytes(data+b'!')
            elif operation == 'delete':
                entry.unlink()
            elif operation == 'new':
                new.write_bytes(data)
            else:
                new.symlink_to(entry)
            try:
                check()
            except ValueError:
                pass
            else:
                raise AssertionError((path, operation))
        finally:
            new.unlink(missing_ok=True)
            entry.write_bytes(data)
        check()


def compare(tmp, base, revision, series):
    mutation(base, lambda: check_export(base, revision))
    count = 0
    for name, checksum in series.items():
        folder = base/'Nexo.Image'/name
        original = inventory(folder)
        results(ROOT/name, original, checksum)
        subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], check=True, cwd=folder)
        copy = shutil.copytree(ROOT/name, tmp/'changes'/name)
        for index in (False, True):
            mutation(copy, lambda: results(copy, original, checksum), index)
        count += len(original)
    print(revision, count, 'archivos de resultados y 14 alteraciones comprobadas.', flush=True)
    return count


def audit(args, tmp):
    one = exported(tmp, BASE, args.base01)
    two = exported(tmp, PREVIOUS, args.base02)
    tools = exported(tmp, TOOLS, args.tools)
    n = compare(tmp, one, BASE, INDICES)
    assert n + compare(tmp, two, PREVIOUS, TRANSFORM) == 66
    project = two/'Nexo.Image'
    for folder in TRANSFORM:
        manifest = json.loads((project/folder/'build.json').read_text())
        assert manifest['revision'] == TOOLS
        for path, expected in manifest['sources'].items():
            assert sha256((tools/'Nexo.Image'/path).read_bytes()).hexdigest() == expected
    for cmd in [('bench/transform/archive.py', '--export', one),
                ('bench/transform/verify.py', *list(TRANSFORM)[:1], '--replica', list(TRANSFORM)[1])]:
        subprocess.run([sys.executable, '-B', *cmd], check=True, cwd=project, timeout=360)


if __name__ == '__main__':
    if not __debug__ or sys.version_info[:3] != (3, 12, 14):
        raise SystemExit('Se requiere Python 3.12.14 con assert.')
    parser = argparse.ArgumentParser(description=__doc__)
    for key, revision in zip(('base01', 'base02', 'tools'), EXPORTS, strict=True):
        parser.add_argument('--'+key, type=Path, help=f'Exportación Nexo.Image y Nexo.UI de {revision}')
    with tempfile.TemporaryDirectory() as folder:
        audit(parser.parse_args(), Path(folder))
