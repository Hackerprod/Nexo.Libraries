"""Construye el corpus, comprueba contenido y errores y conserva el primer caso discrepante."""
import argparse
from dataclasses import replace
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import vectors
import qoi_vectors
import mutation

HERE = Path(__file__).resolve().parent


def verdict(line):
    return line.replace('Kind.','').replace('Field.','')


def reduce_case(case,path,exe,actual,stderr):
    """Guarda el primer desacuerdo y vuelve a calcular el oráculo en cada eliminación."""
    first = path.with_suffix('.failure')
    first.write_bytes(case.wire(0))
    meta = dict(case=case.name,partition=case.seed,expected=case.error,actual=actual,diagnostic=stderr)
    first.with_suffix('.failure.json').write_text(json.dumps(meta,indent=2)+'\n')
    if not case.mutation:
        return
    reduced = path.with_suffix('.reduced')
    current = case
    block = len(case.src)//2
    while block > 0:
        for i in range(0,len(current.src),block):
            if i>=len(current.src):
                break
            raw = current.src[:i]+current.src[i+block:]
            try:
                out,error = mutation.model(raw),'ok'
            except mutation.Reject as failure:
                out,error = b'',str(failure)
            trial = replace(current,src=raw,output=out,error=error)
            reduced.write_bytes(trial.wire(0))
            try:
                child = subprocess.run([exe,reduced],capture_output=True,text=True,timeout=5)
                lines = child.stdout.splitlines()
                if child.returncode or len(lines)!=2 or verdict(lines[1])!=error:
                    current = trial
            except subprocess.TimeoutExpired:
                current = trial
        block //= 2
    reduced.write_bytes(current.wire(0))
    for label,cmd in [('native',[exe]),('interpreter',['nexo','run','--no-hot','--'])]:
        with reduced.with_suffix('.'+label).open('wb') as output:
            try:
                subprocess.run([*cmd,reduced.resolve()],cwd=HERE,timeout=60,stdout=output,stderr=subprocess.STDOUT)
            except subprocess.TimeoutExpired:
                output.write(b'timeout\n')


def check(batch, path, exe, timeout=90):
    with path.open('wb') as stream:
        for i,c in enumerate(batch):
            stream.write(c.wire(i))
    try:
        proc = subprocess.run([exe,path],text=True,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired as failure:
        proc = subprocess.CompletedProcess(failure.cmd,124,(failure.stdout or b'').decode(), 'Tiempo agotado')
    lines = proc.stdout.splitlines()
    stats = Counter()
    verdicts = []
    for i,c in enumerate(batch):
        actual = verdict(lines[2*i+1]) if len(lines)>2*i+1 else ''
        if lines[2*i:2*i+1] != [f'caso {i}'] or (c.error != '*' and c.error != actual) or not actual:
            reduce_case(c,path,exe,actual,proc.stderr)
            raise AssertionError((i,c.name,c.error,actual,path,proc.stderr[-800:]))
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
    qoi = list(qoi_vectors.cases())
    summary['qoi'] = check(qoi,root/'qoi.bin',exe)
    for key,group in mutation.groups(batch,qoi):
        summary[key] = check(group,root/(key+'.bin'),exe)
    subprocess.run([exe,'bounds'],check=True,timeout=90)
    subprocess.run([exe,'policy'],check=True,timeout=90)
    approved = json.loads((HERE/'corpus.json').read_text())
    assert summary == approved, (summary,approved)
    print(json.dumps(summary,indent=2))
    (root/'corpus.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__ == '__main__':
    main()
