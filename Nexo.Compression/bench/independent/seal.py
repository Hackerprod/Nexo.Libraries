"""Comprobar el inventario de evidencia complementaria. Se incluyen las sumas de los subdirectorios."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
O_TOOLS = ['arithmetic.c','arithmetic.py','controls.py','control_io.py','decisions.py','diagnosis.py','exercise.py',
           'memory.py','explain_o.py','original.py','readback_api.py','states.c','tables.py','archive_o.py','seal.py']
K_TOOLS = ['compare_builds.py','identity_k.py','maps_negative.py','resident_k.py','archive_k.py']
IO_TOOLS = ['io_clock.py']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def files(path):
    root=path.resolve(strict=True)
    for file in sorted(root.rglob('*')):
        assert not file.is_symlink(), file.name
        if file.is_dir() or file == root/'SHA256SUMS':
            continue
        assert file.is_file(), file.name
        assert file.name == 'SHA256SUMS' or file.suffix not in (
            '', '.pyc', '.o', '.so', '.a', '.part', '.log'), file.name
        name=file.relative_to(root).as_posix()
        assert re.fullmatch(r'[A-Za-z0-9/_+!.\-]+',name),name
        yield name,file


def validate(path,phase,write=False):
    record = path / 'scripts.json'
    expected = {'O':O_TOOLS,'K':O_TOOLS+K_TOOLS,'IO':['tables.py','seal.py',*IO_TOOLS]}[phase]
    if write:
        with record.open('x') as stream:
            json.dump({n:digest((ROOT/n).read_bytes()) for n in expected},stream,indent=2,sort_keys=True)
            stream.write('\n')
    stored=json.loads(record.read_text())
    for key,value in stored.items():
        assert key in expected and digest((ROOT/key).read_bytes())==value,key
    assert set(expected)==stored.keys()
    manifest=path/'SHA256SUMS'
    rows=[]
    for name,file in files(path):
        data=file.read_bytes()
        clear=gzip.decompress(data) if file.suffix=='.gz' else data
        assert not clear.startswith(b'\x7fELF')
        for fragment in [b'/workspace/',b'/home/',b'/tmp/',b'Authorization: Bearer ']:
            assert fragment not in clear, (name,fragment)
        rows.append(f'{digest(data)}  {name}\n')
    body=''.join(rows)
    if write:
        with manifest.open('x') as stream:
            stream.write(body)
    assert manifest.read_text()==body
    print(phase,len(rows),'archivos',digest(body.encode()))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Se necesitan aserciones')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['O','K','IO'])
    p.add_argument('evidence',type=Path)
    p.add_argument('--write', action='store_true')
    args=p.parse_args()
    validate(args.evidence,args.phase,args.write)
