"""Capturas funcionales de Fast justo antes de devolver el mapa del índice."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

if not __debug__:
    raise SystemExit('Se necesitan las aserciones de Python.')

TRACE = ['-f', '-qq', '-e', 'trace=brk,mmap,munmap,mprotect,mremap',
         '-e', 'inject=munmap:delay_enter=60ms:when=1+']
SIZE = 528384  # 65536 I64 y la página de metadatos y redondeo del asignador.
ENV = dict(PATH='/usr/bin:/bin', LC_ALL='C', TZ='UTC')
N = 3


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def snapshot(text, address):
    # El hilo de trabajo tiene una pila de pthread independiente de [stack].
    maps, current = [], None
    for line in text.splitlines():
        if re.match('^[0-9a-f]+-', line):
            fields = line.split()
            lo, hi = [int(v, 16) for v in fields[0].split('-')]
            name = Path(fields[5]).name if len(fields) > 5 else 'anonymous'
            current = dict(name=name, access=fields[1], region=(hi - lo) // 1024,
                           contains_index=lo <= address and address + SIZE <= hi)
            maps.append(current)
        elif line.startswith(('Rss:', 'Private_Dirty:', 'Anonymous:', 'Size:')):
            field, count, unit = line.split()
            assert unit == 'kB'
            current[field[:-1]] = int(count)
    assert all(m['Size'] == m['region'] for m in maps)
    return maps


def classify(data, trace):
    assert re.search(r'mmap\(NULL, 268439552, PROT_NONE, .*MAP_STACK', trace)
    assert re.search(r'mprotect\(0x[0-9a-f]+, 268435456, PROT_READ\|PROT_WRITE\)\s+= 0', trace)
    stacks = [m for m in data if m['name'] == 'anonymous' and m['region'] == 262144 and m['access'] == 'rw-p']
    assert len(stacks) == 1
    thread = stacks[0]['Rss']
    assert 0 < thread < 262144
    assert sum(m['contains_index'] for m in data) == 1
    index_map = next(m for m in data if m['contains_index'])
    assert index_map['name'] == 'anonymous' and index_map['Rss'] >= SIZE // 1024
    assert re.search(r'mmap\(NULL, 528384, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS', trace)
    assert re.search(r'munmap\(0x[0-9a-f]+, 528384\)\s+= 0', trace)
    assert 'mremap(' not in trace
    program = sum(m['Rss'] for m in data if m['name'] == 'nexo-worker')
    primary = sum(m['Rss'] for m in data if m['name'] == '[stack]')
    anon = sum(m['Rss'] for m in data if m['name'] == 'anonymous') - thread
    return thread, primary, program, anon, sum(m['Rss'] for m in data)


def inspect(work, here, side, key, row, flow):
    binary = work / side / 'bin/nexo-worker'
    raw = work / 'report' / side
    assert digest(binary) == read(raw / 'binaries.json')['bin/nexo-worker']
    source = work / 'assets/sources' / (row['data'][0] if row['phase'] == 'ram' else row['data'])
    assert digest(source) == row['input_sha']
    assert row['operation'] == 'c' and row['level'] == 1
    shutil.copyfile(source, here / 'input')
    args = [row['mode'], '1', str(row['fmt']), '1', str(row['chunk']), str(row['repeat']),
            str(row['made']), '1' if flow else '0', 'nexo']
    trace = here / 'maps'
    child = subprocess.Popen(['strace', *TRACE, '-o', trace, binary, *args], env=ENV,
                             cwd=here, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    proc = None
    entry = None
    try:
        for _ in range(6000):
            try:
                child.wait(timeout=.006)
                break
            except subprocess.TimeoutExpired:
                pass
            if proc is None:
                if not trace.exists() or not trace.stat().st_size:
                    continue
                pid = trace.read_text().split()[0]
                assert pid.isdigit()
                proc = Path('/proc') / pid
            try:
                for status in (proc / 'task').glob('*/syscall'):
                    state = status.read_text().split()
                    if state and state[0] == '11' and int(state[2], 16) == SIZE:
                        entry = snapshot((proc / 'smaps').read_text(), int(state[1], 16))
                        break
            except (ProcessLookupError, FileNotFoundError):
                pass
            if entry is not None:
                break
        stdout, stderr = child.communicate(timeout=30)
        assert child.returncode == 0, stderr
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    assert entry, (side, key)
    # Con objetivo 0 se obtiene la captura íntegra. El control adicional de
    # flujo usa 1 para omitir el archivo. Descartar siempre el campo de reloj.
    response = list(map(int, stdout.split()))[1:]
    if flow:
        assert row['mode'] == 'flow'
        assert response == [1, row['used'], row['made'], row['fnv'], 0, 0, 0, 0]
        assert not (here / 'output').exists()
    else:
        assert response == read(raw / 'captures.json')[key][1:-1]
        assert digest(here / 'output') == row['output_sha']
    log = trace.read_text()
    result = classify(entry, log)
    return dict(side=side, key=key, args=args, response=response, binary=digest(binary),
                input_sha=row['input_sha'], output_sha=row['output_sha'],
                maps=entry, trace=log, rss=result)


def prologues(binfile):
    cmd = ['objdump', '-d', '-Mintel', '--no-show-raw-insn', binfile]
    output = subprocess.check_output(cmd, text=True)
    result = {}
    for section in output.split('\n\n'):
        found = re.match(r'^[0-9a-f]+ <(f[0-9]+_(?:Main|Run|Work|Encode|NewEncoder|'
                         r'Encoder_Advance|Writer_Seal|Part_Encoder)(?:\.(?:isra|constprop)\.0)?)>:', section)
        if found:
            frame = re.search(r'sub\s+rsp,(0x[0-9a-f]+)', section)
            assert frame
            result[found[1]] = dict(sub_rsp=int(frame[1], 16), instruction=frame[0])
    assert len(result) >= 6
    return result


def run(work, dest, flow):
    raw = work / 'report'
    cases = read(raw / 'selection.json')
    flags = read(raw / 'decision.json')['persistent_rss']
    assert len(flags) == 10 and all(r[1:] == ['main', 'A', 'main', 'B'] for r in flags)
    keys = sorted({r[0] for r in flags} | {'ram.c.gzip.Z128.-.nexo.1'})
    if flow:
        keys = [k for k in keys if cases[k]['mode'] == 'flow']
        assert len(keys) == 5
    repetitions = 1 if flow else N
    dest.mkdir(parents=True, exist_ok=False)
    index = dict(keys=keys, repeats=repetitions, selected=flags, report=digest(raw / 'SHA256SUMS'), trace=TRACE,
                 frames={s: prologues(work / s / 'bin/nexo-worker') for s in 'AB'})
    (dest / 'index.json').write_text(json.dumps(index, sort_keys=True, indent=2) + '\n')
    for i, key in enumerate(keys):
        for repetition in range(repetitions):
            for side in ('AB' if (i + repetition) % 2 == 0 else 'BA'):
                with tempfile.TemporaryDirectory() as d:
                    row = inspect(work, Path(d), side, key, cases[key], flow)
                path = dest / f'{key}.{side}.{repetition}.json.gz'
                path.write_bytes(gzip.compress((json.dumps(row, sort_keys=True) + '\n').encode(), mtime=0))
        print(key, flush=True)


def verify(dest, create):
    index = read(dest / 'index.json')
    stream = io.StringIO()
    table = csv.writer(stream, delimiter='\t', lineterminator='\n')
    table.writerow(['key', 'side', 'capture', 'worker_stack', 'startup_stack', 'program', 'other_anon', 'total'])
    flow = index['repeats'] == 1
    assert (len(index['keys']), index['repeats']) == ((5, 1) if flow else (11, N))
    for key in index['keys']:
        for side in 'AB':
            for i in range(index['repeats']):
                path = dest / f'{key}.{side}.{i}.json.gz'
                item = json.loads(gzip.decompress(path.read_bytes()))
                assert item['side'] == side and item['key'] == key
                assert item['response'][0] == 1 and item['args'][-2:] == ['1' if flow else '0', 'nexo']
                stat = classify(item['maps'], item['trace'])
                assert list(stat) == item['rss']
                table.writerow([key, side, i, *stat])
    path = dest / 'pages.tsv'
    if create:
        path.write_text(stream.getvalue())
    assert stream.getvalue() == path.read_text()
    print('10 avances completos de flujo sin archivo ni tiempos publicados' if flow else '66 capturas con estado Fast vivo y contenido completo verificado')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest', type=Path)
    p.add_argument('--work', type=Path, help='Generar en destino nuevo desde la serie cerrada de C')
    p.add_argument('--flow', action='store_true', help='Recorrer el flujo sin crear el archivo de captura')
    args = p.parse_args()
    dest = args.dest.resolve()
    if args.work:
        run(args.work.resolve(), dest, args.flow)
    verify(dest, bool(args.work))


if __name__ == '__main__':
    main()
