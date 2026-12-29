"""Construye el corpus, comprueba contenido y errores y conserva el primer caso discrepante."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import vectors
import qoi_vectors

HERE = Path(__file__).resolve().parent


def check(batch, path, exe, timeout=90):
    offsets = []
    with path.open('wb') as stream:
        for i,c in enumerate(batch):
            offsets.append(stream.tell())
            stream.write(c.wire(i))
    proc = subprocess.run([exe,path],text=True,capture_output=True,timeout=timeout)
    lines = proc.stdout.splitlines()
    stats = Counter()
    verdicts = []
    for i,c in enumerate(batch):
        actual = lines[2*i+1].replace('Kind.','').replace('Field.','') if len(lines)>2*i+1 else ''
        if lines[2*i:2*i+1] != [f'caso {i}'] or (c.error != '*' and c.error != actual) or not actual:
            one = path.with_suffix('.failure')
            one.write_bytes(c.wire(i))
            raise AssertionError((i,c.name,c.error,actual,one,proc.stderr[-800:]))
        verdicts.append(actual)
        stats[actual.split(' ')[0]] += 1
        stats['cases'] += 1
        stats['active_bytes'] += len(c.output)
        if c.deep:
            stats['prefixes'] += len(c.src)
            stats['cuts'] += len(c.src)+1
            stats['deep'] += 1
    assert proc.returncode == 0 and len(lines)==len(batch)*2, proc.stderr
    return dict(stats=stats,sha256=sha256(path.read_bytes()).hexdigest(),
                verdicts=sha256(('\n'.join(verdicts)+'\n').encode()).hexdigest())


def main():
    if not __debug__ or sys.version_info[:3] != (3,12,14):
        raise SystemExit('Se requiere Python 3.12.14 con assert.')
    assert version('Pillow') == '13.0.0'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--exe',type=Path)
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(parents=True,exist_ok=True)
    exe = args.exe.resolve() if args.exe else root/'test'
    if not args.exe:
        subprocess.run(['nexo','build','--no-hot','--stack','8','-o',exe],cwd=HERE,check=True)
    batch = list(vectors.bitmap())
    summary = {'bmp':check(batch,root/'bmp.bin',exe)}
    summary['qoi'] = check(list(qoi_vectors.cases()),root/'qoi.bin',exe)
    subprocess.run([exe,'bounds'],check=True,timeout=90)
    print(json.dumps(summary,indent=2))
    (root/'corpus.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__ == '__main__':
    main()
