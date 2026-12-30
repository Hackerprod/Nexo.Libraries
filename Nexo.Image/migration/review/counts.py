"""Contrasta el ensamblador original y cuenta reservas en una copia sin medir tiempos."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from origin import INITIAL, activate, check, digest, read, require, write
from replay import NAME, N0, RAW

# Reservas por operación. Las vías que reutilizan la salida no tienen ninguna.
ALLOC = {'A4': 1, 'Tr': 1, 'Tg': 1, 'Tb': 1, 'Tp': 1, 'Tq': 2, 'Th': 3, 'Tz': 1,
         'Fe': 1, 'Ff': 1, 'Fg': 1, 'Fh': 1}
GCC = ['gcc', '-std=gnu11', '-w', '-fno-strict-aliasing', '-ffp-contract=off', '-O3',
       '-DNDEBUG', '-DNX_AUDIT', '-DNX_STACK_BYTES=8388608', '-pthread']
TICK = 'nx_time_cpu_ticks()'


def copied(code, wanted, family, old):
    found = {}

    def edit(match):
        name, body = match[1], match[2]
        if family == 'T' and name == 'f187_Repeat':
            require(body.count('nx_put4(') == int(not old), name)
            found[name] = body.count('nx_put4(')
            anchor = 'zp1[l34]=l23;' if old else 'nx_put4(zj0,zj0_0,zj0_1,zj0_2,zj0_3);'
            require(body.count(anchor) == body.count(' return 0;') == 1, name)
            replacement = ' nx_u64 review_repeated = 0;\n'+body.replace(anchor, anchor+' review_repeated++;')
            observe = r' fprintf(stderr, "@repeat %llu\n", (unsigned long long)review_repeated);'
            return match[0].replace(body, replacement.replace(' return 0;', observe+'\n return 0;'))
        if name not in wanted:
            return match[0]
        count = body.count(TICK)
        require(count == 2*len(wanted[name]) and name not in found, name)
        found[name] = count
        begin = '((review_first=nx_allocs), (nx_i64)1)'
        end = '((void)fprintf(stderr, "@review %llu\\n", (unsigned long long)(nx_allocs-review_first)), (nx_i64)2)'
        fragments = body.split(TICK)
        result = fragments[0]
        for index, segment in enumerate(fragments[1:]):
            result += (end if index % 2 else begin)+segment
        return match[0].replace(body, '\n  nx_u64 review_first = 0;\n'+result)

    new = re.sub(r'^static [^;\n]+ (f\d+_\w+)\([^;\n]*\)\{\n(.*?)^\}', edit, code,
                 flags=re.MULTILINE | re.DOTALL)
    known = set(wanted) | ({'f187_Repeat'} if family == 'T' else set())
    require(found.keys() == known and '#define NX_COUNT() (nx_allocs++)' in new, 'Anclas')
    return new, found


def run_job(folder, out, plan, controls, key, n):
    options = next(x['args'] for x in plan if x['key'] == key and x['round'] == 1)
    args = options.copy()
    field = {'A': -2, 'T': 1, 'F': -2}[key[0]]
    args[field] = str(n)
    args = [v.replace('<bin>', str(folder/'bank')) for v in args]
    with TemporaryDirectory(dir=out) as temp:
        p = subprocess.run([out/key[0], *args], cwd=temp, input='GO\n'*7, capture_output=True,
                           text=True, timeout=20)
        counts = [int(value) for value in re.findall(r"^@review (\d+)$", p.stderr, re.MULTILINE)]
        markers = f'@repeat {320*720}\n'*(n+1) if key == 'Tg' else ''
        require(not p.returncode and len(counts) == (2 if key[0] == "A" else 1) and
                p.stderr == markers+"".join(f"@review {x}\n" for x in counts), (key, p.returncode, p.stderr))
        count = counts[-1]
        if key[0] == "A":
            require(count == n*counts[0], (key, counts))
        output = p.stdout.splitlines()
        require(len(output) == 8 and ''.join(output[:-1]) == 'ABPWESF', (key, output))
        numbers = list(map(int, output[-1].split()))
        require(numbers[1] == 1 and numbers[4] == 2, key)
        fields = dict(zip(['cycles', *RAW[key[0]].split()], [numbers[0], *numbers[5:]], strict=True))
        expected = controls[key][str(n)]
        require(fields == expected['report'], (key, fields))
        dumps = {p.name: digest(p) for p in Path(temp).iterdir()}
        require(dumps == ({} if key[0] == 'A' else expected['dumps']), (key, dumps))
    operations = n * (1024 if key in ('A0', 'A5') else 2 if key[0] == 'A' else 1)
    require(count == operations*ALLOC.get(key, 0), (key, count, operations))
    return dict(key=key, cycles=n, operations=operations, count=count, stderr=p.stderr, report=fields, dumps=dumps)


def observe(exe, role):
    data = subprocess.check_output(['objdump', '-d', '--no-show-raw-insn', exe], text=True)
    wanted = '_ExpandRow.' if role == 'A' else '_Main.'
    label = ''
    spans = {}
    for line in data.splitlines():
        header = re.match(r'^[0-9a-f]+ <(.*)>:', line)
        if header:
            label = header[1]
            block = {}
            continue
        if wanted not in label:
            continue
        match = re.match(r'^\s*([a-f0-9]+):\s+(\S+)(?:\s+(.*))?$', line)
        if not match:
            continue
        loc, opcode, args = match.groups()
        block[loc] = (opcode, args)
        if opcode != 'jne' or args.split()[0] not in block:
            continue
        first = args.split()[0]
        keys = list(block)
        window = [block[k] for k in keys[keys.index(first):]]
        stores = [s for op, s in window if op == 'movups' and s.startswith('%xmm')]
        loads = [s for op, s in window if op == 'movdqu' and not s.startswith('%xmm')]
        if len(stores) != 4 or len(loads) not in (1, 2):
            continue
        job = 'A6' if len(loads) == 1 else 'A7'
        require(job not in spans, job)
        spans[job] = dict(symbol=label, first=first, last=loc, count=len(window),
                          opcodes=Counter(op for op, _ in window), stores=stores, loads=loads)
    return spans


def main(folder, calendar):
    activate(folder)
    sources = check(folder)
    old = read(folder/'local.json')['revision'] == INITIAL
    bank = read(folder/'bank.json')
    plan = read(calendar)['plan']
    pilot, = folder.glob('pilots-*.json')
    controls = read(pilot)
    out = folder/'review-counts'
    out.mkdir(mode=0o700)
    report = dict(programs={}, rows=[], assembly={})
    for family in 'ATF':
        name = family+'.c'
        source = folder/'bank'/name
        require(digest(source) == bank['binaries'][name], 'C emitido')
        program, sites = copied(source.read_text(), bank['inspection'][family]['regions'], family, old)
        (out/name).write_text(program)
        subprocess.run([*GCC, name, '-o', family, '-lm', '-ldl'], cwd=out, check=True)
        report['programs'][family] = dict(original=digest(source), checked=digest(out/name),
                                          binary=digest(out/family), sites=sites)
    for key, n in zip(NAME, N0, strict=True):
        report['rows'].append(run_job(folder, out, plan, controls, key, n))
    for role, path in [('A', folder/'bank/A'), ('app', folder/'diag/app')]:
        loops = observe(path, role)
        require(set(loops) == ({'A7'} if old or role == 'app' else {'A6', 'A7'}), role)
        require(loops['A7']['count'] == (31 if old else 65 if role == 'A' else 67), role)
        if not old:
            require([loops['A7']['opcodes'][op] for op in ('pslld', 'paddd', 'por')] == [12, 8, 4], role)
        if 'A6' in loops:
            require(loops['A6']['count'] == 43, role)
        report['assembly'][role] = loops
    require(sources == check(folder), 'Estado final')
    write(folder/'review-counts.json', report)
    print('Reservas por trabajo, sumas y cuerpos de expansión verificados.')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
