"""Contar accesos de memoria sin medir tiempo ni recompilar los trabajadores."""
import argparse
from collections import Counter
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

HERE = Path(__file__).resolve().parent
CORES = ['D-create', 'D-empty', 'S-create', 'S-empty', 'F-create', 'F-empty']
OPTIONS = [
    '--tool=callgrind', '--dump-instr=yes', '--cache-sim=yes',
    '--I1=32768,8,64', '--D1=32768,8,64', '--LL=8388608,16,64',
    '--compress-strings=no', '--compress-pos=no',
]
COLUMNS = ('side', 'variant', 'test', 'symbol', 'frame', 'ir', 'dr', 'dw', 'frame_dr', 'frame_dw',
           'xmm_dr', 'xmm_dw', 'movs_sites', 'movs_bytes')


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output(*args, path=None):
    return subprocess.check_output(args, cwd=path, text=True).strip()


def write_gz(path, text):
    path.write_bytes(gzip.compress(text.encode(), mtime=0))


def read_gz(path):
    return gzip.decompress(path.read_bytes()).decode()


def listing(program, name):
    table = output('nm', '-S', program)
    candidates = re.findall(r'\b(f[0-9]+_' + name + r')$', table, flags=re.M)
    assert len(candidates) == 1
    symbol = candidates[0]
    data = output('objdump', '-d', '-Mintel', '--no-show-raw-insn', '--disassemble=' + symbol, program)
    body = data.split('<' + symbol + '>:\n', 1)[1].split('\n\n')[0] + '\n'
    # Callgrind puede atribuir al mismo símbolo un bloque .cold separado por GCC.
    cold = symbol + '.cold'
    if any(row.endswith(' ' + cold) for row in table.splitlines()):
        more = output('objdump', '-d', '-Mintel', '--no-show-raw-insn', '--disassemble=' + cold, program)
        body += more.split('<' + cold + '>:\n', 1)[1].split('\n\n')[0] + '\n'
    assert re.search(r'mov\s+rbp,rsp', body)
    return symbol, body


def crunch(data, body, symbol):
    # Las líneas que siguen a calls= incluyen el coste del invocado. Contar
    # solo las propias del símbolo, no volver a contar a sus descendientes.
    instructions = {int(m[1], 16): m[2].strip()
                    for m in re.finditer(r'^[ \t]*([0-9a-f]+):[ \t]*(.+)$', body, flags=re.M)}
    frame = int(re.search(r'sub\s+rsp,(0x[0-9a-f]+)', body)[1], 16)
    assert 'positions: instr line\n' in data and 'events: Ir Dr Dw ' in data
    hits, copies = Counter(), Counter()
    owner = in_function = inclusive = False
    for line in data.splitlines():
        if line.startswith('ob='):
            owner = line == 'ob=$program'
        if line.startswith('fn='):
            in_function = line in ('fn=' + symbol, 'fn=' + symbol + '.cold')
        if line.startswith('calls='):
            inclusive = True
        if not line.startswith('0x'):
            continue
        if inclusive:
            inclusive = False
            continue
        row = line.split()
        if len(row) < 3 or not (owner and in_function):
            continue
        addr = int(row[0], 16)
        code = instructions[addr]
        ir, dr, dw = (list(map(int, row[2:])) + [0, 0])[:3]
        hits.update(ir=ir, dr=dr, dw=dw)
        if 'PTR [rbp-' in code:
            hits.update(frame_dr=dr, frame_dw=dw)
            if 'XMMWORD PTR' in code:
                hits.update(xmm_dr=dr, xmm_dw=dw)
        if code.startswith('rep movs '):
            assert dr == dw and 'QWORD PTR' in code
            copies[addr] += 8 * dw
    assert hits['ir'] and hits['frame_dw']
    return dict(symbol=symbol, frame=frame, movs_sites=len(copies), movs_bytes=sum(copies.values()),
                **{k: hits[k] for k in COLUMNS[5:12]}), dict(sorted(copies.items()))


def analyze(report, key, variant, program, symbol, args, here, expected):
    result = here / 'observed.cg'
    command = ['valgrind', *OPTIONS, '--toggle-collect=' + symbol, '--callgrind-out-file=' + str(result),
               str(program), *args]
    proc = subprocess.run(command, cwd=here, capture_output=True, text=True, check=True, timeout=90)
    assert proc.stdout.strip() == expected
    profile = re.sub('^pid: [0-9]+$', 'pid: 0', result.read_text(), flags=re.M)
    profile = profile.replace(str(program), '$program')
    assert str(here) not in profile and 'ob=$program\n' in profile
    write_gz(report / (key + '.cg.gz'), profile)
    stats, copies = crunch(profile, read_gz(report / (variant + '.asm.gz')), symbol)
    return dict(stats=stats, copies=copies, args=args, output=expected, binary=sha(program))


def minimal(side, raw, dest, root, records):
    compiler = Path(os.environ['NEXO_EXE_' + side])
    ident = read(raw / side / 'compiler.json')
    assert sha(compiler) == ident['sha256']
    assert json.loads(output(compiler, 'version', '--json')) == ident['cli']
    original = (HERE / 'pass.n.in').read_text()
    old = 'let state = Make(n)?;\n    return Ok(move state);'
    assert original.count(old) == 1
    variants = {'pass': original, 'direct': original.replace(old, 'return Make(n);')}
    for name, text in variants.items():
        tag = side + '.' + name
        program = root / name
        source = program.with_suffix('.n')
        c_file = program.with_suffix('.c')
        source.write_text(text)
        for opts in [['check', source.name], ['fmt', source.name, '--check'],
                     ['build', '--no-hot', '--emit-c', source.name, '-o', c_file.name],
                     ['build', '--no-hot', source.name, '-o', program.name]]:
            output(compiler, *opts, path=root)
        interpreter = output(compiler, 'run', '--no-hot', source.name, '--', 'x', 'y', path=root)
        native = output(program, 'x', 'y', path=root)
        assert interpreter == '4 2' and native == '2 2'
        symbol, body = listing(program, 'Main')
        write_gz(dest / (tag + '.asm.gz'), body)
        c_body = re.search(r'^static inline [^\n]+_Pass\([^\n]+\{\n.*?^\}', c_file.read_text(), re.M | re.S)
        assert c_body
        observation = analyze(dest, tag, tag, program, symbol, ['x', 'y'], root, native)
        records[tag] = dict(observation, source=sha(source), emitted=sha(c_file), interpreter=interpreter,
                            pass_body=c_body[0])
    a, b = (records[side + '.' + x]['stats'] for x in ('pass', 'direct'))
    assert a['movs_sites'] - b['movs_sites'] == 3 and a['movs_bytes'] - b['movs_bytes'] == 1224


def run(work, dest):
    dest.mkdir(parents=True, exist_ok=False)
    raw = work / 'report'
    identity = read(raw / 'system.json')
    assert identity['bank'] == 'a82de5757f9f34ff0c2bda4d2373d3a22c5645d4'
    metadata = dict(owner=identity['owner'], report=sha(raw / 'SHA256SUMS'), options=OPTIONS,
                    versions={x: output(x, '--version').splitlines()[0] for x in ('objdump', 'valgrind')})
    assert metadata['versions']['valgrind'] == 'valgrind-3.24.0'
    records = {}
    for side in ('A', 'B'):
        init = read(raw / side / 'init.json')
        manifest = raw / side / 'init-build.json'
        assert sha(manifest) == identity['inputs'][side]['init-build']
        builds = read(manifest)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for family in ('classic', 'checked'):
                tag = side + '.' + family
                program = work / side / family / 'worker'
                assert sha(program) == builds[family + '/worker']
                assert sha(program.with_suffix('.c')) == builds[family + '/worker.c']
                symbol, body = listing(program, 'Work')
                write_gz(dest / (tag + '.asm.gz'), body)
                for task in CORES:
                    spec = init[task]
                    src = work / side / 'inputs' / task
                    assert sha(src) == spec['input_sha']
                    shutil.copyfile(src, root / 'input')
                    params = [*task.split('-'), '-2', str(spec['made']), str(spec['fnv'])]
                    probe = (spec['fnv'] + spec['steps']) * 3 % 2**32
                    expected = ' '.join(map(str, [0, 3, spec['used'], spec['made'], spec['steps'], spec['fnv'], probe]))
                    key = tag + '.' + task
                    records[key] = analyze(dest, key, tag, program, symbol, params, root, expected)
            minimal(side, raw, dest, root, records)
    (dest / 'records.json').write_text(json.dumps(dict(metadata, records=records), sort_keys=True, indent=2) + '\n')


def verify(dest, create):
    data = read(dest / 'records.json')
    records = data['records']
    assert len(records) == 2 * (2 * len(CORES) + 2)
    stream = io.StringIO()
    table = csv.DictWriter(stream, fieldnames=COLUMNS, delimiter='\t', lineterminator='\n')
    table.writeheader()
    for key, item in sorted(records.items()):
        side, variant, *rest = key.split('.')
        case = rest[0] if rest else 'minimal'
        profile = read_gz(dest / (key + '.cg.gz'))
        body = read_gz(dest / (side + '.' + variant + '.asm.gz'))
        stats, copies = crunch(profile, body, item['stats']['symbol'])
        assert stats == item['stats'] and {str(k): v for k, v in copies.items()} == item['copies']
        table.writerow(dict(side=side, variant=variant, test=case, **stats))
    for side in ('A', 'B'):
        a, b = (records[side + '.' + x]['stats'] for x in ('pass', 'direct'))
        assert a['movs_sites'] - b['movs_sites'] == 3 and a['movs_bytes'] - b['movs_bytes'] == 1224
    target = dest / 'counts.tsv'
    if create:
        target.write_text(stream.getvalue())
    assert target.read_text() == stream.getvalue()
    print('24 controles de trabajadores sin reloj y cuatro ejecuciones del mínimo')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--work', type=Path, help='Generar en destino nuevo a partir de la comparación de C')
    args = parser.parse_args()
    if args.work:
        run(args.work.resolve(), args.dest.resolve())
    verify(args.dest.resolve(), bool(args.work))


if __name__ == '__main__':
    main()
