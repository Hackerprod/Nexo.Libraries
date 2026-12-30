"""Contrastar cuerpos del trabajador emitido y aristas del ejecutable ya medido."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

if not __debug__:
    raise SystemExit('Se necesitan las aserciones de Python.')

SAME = ('Run', 'Main', 'Work', 'Own', 'Encode', 'NewEncoder', 'Writer_Seal',
        'Encoder_Advance', 'Part_Encoder', 'Crc', 'Save', 'Pump_Encoder')


def sha(content):
    return hashlib.sha256(content).hexdigest()


def extract(work, side):
    exe = work / side / 'bin/nexo-worker'
    source = exe.with_suffix('.c').read_bytes()
    manifest = json.loads((work / 'report' / side / 'binaries.json').read_bytes())
    assert sha(exe.read_bytes()) == manifest['bin/nexo-worker']
    assert sha(source) == manifest['bin/nexo-worker.c']
    bodies = {}
    for name in (*SAME, 'Raw_Copy'):
        pattern = rb'^static [^\n]*?\bf[0-9]+_' + name.encode() + rb'\([^\n]*?\{\n.*?^\}'
        matches = re.findall(pattern, source, flags=re.M | re.S)
        assert len(matches) == 1
        bodies[name] = sha(matches[0])
    edges = []
    data = subprocess.check_output(['objdump', '-d', '-Mintel', '--no-show-raw-insn', exe], text=True)
    for line in data.splitlines():
        header = re.match(r'^[0-9a-f]+ <([^>]+)>:', line)
        if header:
            caller = header[1]
        target = re.search(r'\bcall\s+[0-9a-f]+ <(f[0-9]+_(?:Work|Run|Encode|NewEncoder|Main)(?:\.(?:isra|constprop)\.0)?)>', line)
        if target:
            edges.append([caller, target[1]])
    return dict(binary=manifest['bin/nexo-worker'], emitted=sha(source), bodies=bodies, calls=edges)


def verify(data):
    a, b = data['A'], data['B']
    assert all(a['bodies'][name] == b['bodies'][name] for name in SAME)
    assert a['bodies']['Raw_Copy'] != b['bodies']['Raw_Copy']
    common = [['nx_thread', 'f83_Main'], ['f80_Work', 'f93_NewEncoder.constprop.0']]
    assert sorted(a['calls']) == sorted(common + [
        ['f83_Main', 'f80_Work'], ['f83_Main', 'f95_Encode.constprop.0'],
        ['f95_Encode.constprop.0', 'f93_NewEncoder.constprop.0']])
    assert sorted(b['calls']) == sorted(common + [
        ['f83_Main', 'f82_Run.isra.0'], ['f82_Run.isra.0', 'f80_Work'],
        ['f82_Run.isra.0', 'f93_NewEncoder.constprop.0']])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', type=Path)
    p.add_argument('--work', type=Path)
    args = p.parse_args()
    if args.work:
        data = {side: extract(args.work, side) for side in 'AB'}
        verify(data)
        with args.path.open('x') as out:
            print(json.dumps(data, sort_keys=True, indent=2), file=out)
    verify(json.loads(args.path.read_bytes()))
    print('Doce cuerpos idénticos, control diferente y aristas de ambos binarios')


if __name__ == '__main__':
    main()
