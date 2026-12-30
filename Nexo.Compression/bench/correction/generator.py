"""Identificar el ejecutable C que genera el corpus, incluida su ruta de diagnóstico."""
import argparse
from pathlib import Path
import re

import baseline as b
from common import ROOT, digest, dump, load, sha, text, tree


def section(table, name):
    start, size = re.findall(r'\]\s+' + re.escape(name) + r'\s+\w+\s+[0-9a-f]+\s+([0-9a-f]+)\s+([0-9a-f]+)',
                             table)[0]
    return int(start, 16), int(size, 16)


def observe(root):
    source = root / 'A' / ROOT.name / 'bench/worker.c'
    worker = root / 'assets/bin/c-worker'
    assert digest(source) == b.original()['bench/worker.c']
    data = worker.read_bytes()
    assert sha(data) == load(root / 'report/assets.json')['workers']['c-worker']
    # Las secciones solo se leen. CHECK conserva __FILE__ como cadena de
    # diagnóstico del generador, que depende del directorio de extracción.
    table = text('readelf', '-SW', worker)
    start, size = section(table, '.note.gnu.build-id')
    assert size == 36 and data[start + 12:start + 16] == b'GNU\0'
    note = start + 16
    payload = data[note:note + 20]
    assert payload.hex() in text('readelf', '-n', worker)
    code, length = section(table, '.text')
    rodata, count = section(table, '.rodata')
    path = str(source).encode()
    assert data.count(path + b'\0') == 1
    offset = data.index(path + b'\0')
    end = offset + len(path)
    while end < len(data) and data[end] == 0:
        end += 1
    assert note + 20 <= code < code + length <= rodata <= offset < end <= rodata + count
    regions = [(0, note), (note + 20, offset), (end, len(data))]
    return dict(worker=sha(data), source=digest(source), size=len(data), text=sha(data[code:code + length]),
                build_id=payload.hex(), path_bytes=len(path), path_sha=sha(path),
                regions=[[a, z, sha(data[a:z])] for a, z in regions])


def verify(work, owner=None):
    original = load(b.ORIGIN / 'assets.json')
    before = load(work / 'O/report/assets.json')
    assert before == load(work / 'K/report/assets.json')
    record = load(work / 'O/report/generator.json')
    if owner:
        assert record['owner'] == owner
    active = record['current']
    assert active['source'] == b.original()['bench/worker.c']
    # El único campo dependiente de la ruta es la huella de este auxiliar.
    assert before == dict(original, workers=dict(original['workers'], **{'c-worker': active['worker']}))
    if record['owner'] == 'C':
        old = record['previous']
        assert old['worker'] == original['workers']['c-worker']
        for field in ['source', 'text', 'size', 'regions']:
            assert old[field] == active[field], field
    else:
        assert record['owner'] == 'D'


def build(work, owner, previous):
    assert (previous is not None) == (owner == 'C')
    directory = work / 'O'
    assert tree(directory / 'assets/sources') == load(directory / 'report/assets.json')['sources']
    record = dict(owner=owner, current=observe(directory))
    if previous:
        record['previous'] = observe(previous)
    dump(directory / 'report/generator.json', record)
    verify(work, owner)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--owner', choices=['C', 'D'], required=True)
    p.add_argument('--previous', type=Path)
    args = p.parse_args()
    build(b.owned(args.work), args.owner, b.owned(args.previous) if args.previous else None)
