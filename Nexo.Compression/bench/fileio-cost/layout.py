"""Cotejar instrucciones, direcciones, posiciones de fuente, perfiles y controles del trabajador."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import gzip
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

sys.path.insert(0, str(Path.cwd() / 'bench'))
import verify_fileio as bank
import emitted

v = bank.v
PROGRAMS = 'OKVW'
HOT = ('Main', 'Work', 'Run', 'Part_Encoder', 'Encoder_Advance', 'Writer_Seal')
TASKS = ('memoria.c.raw.P.-.nexo.1', 'archivos.c.zlib.L.-.nexo.1', 'archivos.d.zlib.P.dynamic.nexo.-')
REF = re.compile(r'(nx_fail(?:_index|_cast_i|_str)?\(|nx_caller=)UINT64_C\((\d+)\)')


def tool(*args):
    return subprocess.check_output(args, text=True, env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'})


def sections(binary):
    result = {}
    data = binary.read_bytes()
    for line in tool('readelf', '-SW', binary).splitlines():
        info = re.search(r'\]\s+(\.(?:text|rodata|data|eh_frame))\s+\S+\s+(\S+)\s+(\S+)\s+(\S+)', line)
        if info:
            address, pos, size = [int(x, 16) for x in info.groups()[1:]]
            stream = data[pos:pos + size]
            assert len(stream) == size
            result[info[1]] = address, stream
    assert len(result) == 4
    return result


def disassemble(binary):
    records, focus = {}, {}
    names = {}
    for line in tool('nm', '-S', '-n', '--defined-only', binary).splitlines():
        parts = line.split()
        if len(parts) == 4:
            address, size, kind, name = parts
            norm = re.sub(r'^f\d+_', '', name).split('.')[0]
            if norm in HOT and '.cold' not in name:
                assert norm not in names, (name, norm)
                names[norm] = name, int(address, 16), int(size, 16)
    assert set(names) == set(HOT)
    active = ''
    for line in tool('objdump', '-d', '-Mintel', '--no-show-raw-insn', '--section=.text', binary).splitlines():
        if header := re.fullmatch(r'[0-9a-f]+ <([^>]+)>:', line):
            active = re.sub(r'^f\d+_', '', header[1])
        if op := re.match(r'^\s*([0-9a-f]+):\s+(.+)$', line):
            pc = int(op[1], 16)
            assert pc not in records
            records[pc] = active, op[2].split('#')[0].split('<')[0].strip(), op[2]
    for norm, (name, start, size) in names.items():
        ops = [(pc, row) for pc, row in records.items() if start <= pc < start + size]
        assert ops[0][0] == start and all(row[0] == re.sub(r'^f\d+_', '', name) for pc, row in ops)
        calls = Counter()
        for pc, row in ops:
            if row[1].startswith('call'):
                match = re.search(r'<([^>]+)>', row[2])
                target = re.sub(r'^f\d+_', '', match[1]) if match else 'indirect'
                calls[target] += 1
        stripped = [row[1].split()[0] for _, row in ops if not re.search(r'\bnop\b', row[1])]
        focus[norm] = (start, size, [row[1].split()[0] for _, row in ops], calls, stripped)
    return records, focus


def sites(binary, root, hashes):
    code = binary.with_suffix('.c').read_text()
    assert 'nx_files[at >> 48]' in code and '(at >> 20 & 0xFFFFFFF)' in code and '(at & 0xFFFFF)' in code
    names = json.loads('[' + re.search(r'nx_files\[\]=\{([^}]+)\}', code)[1] + ']')
    sources = {}
    for i, path in enumerate(names):
        if isinstance(path, str) and path.startswith('../../'):
            name = path.removeprefix('../../')
            assert v.digest(root / name) == hashes[name]
            sources[i] = name, (root / name).read_text().splitlines()
    refs = defaultdict(set)
    for name, number in REF.findall(code):
        refs[int(number)].add(name.rstrip('=()'))
    raw = emitted.bodies(code, ['Writer_Seal', 'Encoder_Advance', 'Part_Encoder', 'Work', 'Run', 'Main'])
    bodies = {}
    for name, text in raw.items():
        canonical = re.sub(r'\bf\d+_', 'f_', text)
        canonical = REF.sub(lambda m: m[1] + 'UINT64_C(@location)', canonical)
        bodies[name] = [v.sha(text.encode()), v.sha(canonical.encode())]
    return sources, refs, bodies


def locations(objects, assembly, origins):
    raw = [objects[p]['.text'] for p in 'OK']
    assert raw[0][0] == raw[1][0]
    start = raw[0][0]
    left, right = (assembly[p][0] for p in 'OK')
    assert left.keys() == right.keys()
    data = {p: bytearray(objects[p]['.text'][1]) for p in 'OK'}
    rows = []
    total = sum(x != y for x, y in zip(data['O'], data['K'], strict=True))
    for pc, (symbol, old, _) in left.items():
        name, new, _ = right[pc]
        if old == new:
            continue
        assert name == symbol
        operands = [re.fullmatch(r'movabs (\w+),0x([a-f0-9]+)', item) for item in (old, new)]
        assert all(operands) and operands[0][1] == operands[1][1]
        numbers = [int(op[2], 16) for op in operands]
        assert numbers[0] >> 48 == numbers[1] >> 48 and (numbers[0] & 0xfffff) == (numbers[1] & 0xfffff)
        refs, lines, indices = [], [], []
        for p, operand in zip('OK', numbers, strict=True):
            sites, labels, _ = origins[p]
            file, source = sites[operand >> 48]
            row = (operand >> 20) & 0xfffffff
            assert 0 < row <= len(source)
            refs.append((file, sorted(labels[operand])))
            assert refs[-1][1]
            lines.append(source[row - 1])
            indices.append(row)
            i = pc - start + 2
            assert data[p][i:i + 8] == operand.to_bytes(8, 'little')
            data[p][i:i + 8] = bytes(8)
        assert refs[0] == refs[1] and lines[0] == lines[1] and indices[0] != indices[1]
        rows.append([hex(pc), symbol, operands[0][1], *map(hex, numbers),
                     refs[0][0], *indices, numbers[0] & 0xfffff, ','.join(refs[0][1]), v.sha(lines[0].encode())])
    assert data['O'] == data['K']
    assert all(objects['O'][s] == objects['K'][s] for s in ('.rodata', '.data', '.eh_frame'))
    text = v.csv_table('address symbol destination immediate_O immediate_K file line_O line_K column references line_sha256', rows)
    return text, dict(text_bytes=len(data['O']), instructions=len(left), changed_bytes=total,
                      coordinates=len(rows), normalized_text=v.sha(data['O']))


def summarize(objects, assembly, origins):
    entries = []
    for name in HOT:
        base, size, prior, before, plain = assembly['O'][1][name]
        for branch in PROGRAMS:
            start, n, ops, calls, cleaned = assembly[branch][1][name]
            address, code = objects[branch]['.text']
            block = code[start - address:start - address + n]
            assert len(block) == n
            additions = Counter(ops) - Counter(prior)
            omissions = Counter(prior) - Counter(ops)
            baseline = origins['O'][2][name][1]
            raw, canonical = origins[branch][2][name]
            def show(counter):
                return ','.join(k + '*' + str(n) for k, n in sorted(counter.items())) or '-'
            entries.append([name, branch, hex(start), start - base, start % 64, start % 4096, n, len(ops),
                            int(ops == prior), int(calls == before), show(additions), show(omissions), show(calls),
                            v.sha(block), raw, canonical, int(baseline == canonical), len(cleaned), int(plain == cleaned)])
    return v.csv_table('symbol variant address shift_O offset64 offset4096 bytes instructions same_opcodes_O '
                       'same_call_counts_O added_opcodes removed_opcodes static_calls machine_sha c_sha c_normalized_sha '
                       'same_normalized_c_O instructions_without_nop same_after_nop_O', entries)


def profile(root):
    data = v.read(root / 'profiles/index.json')
    entries = []
    for key in TASKS:
        for branch in PROGRAMS:
            tag = key + '.' + branch
            if tag not in data:
                continue
            assert data[tag]['stats']['calls'] > 0
            calls = data[tag]['stats']['calls']
            raw = gzip.decompress((root / 'profiles' / (tag + '.txt.gz')).read_bytes())
            assert v.sha(raw) == data[tag]['sha256']
            for line in raw.decode().splitlines():
                match = re.match(r'\s*(\d+\.\d+)\s+\S+\s+(\S+)\s+(\d+)\s+.*?\s+f\d+_(\S+)$', line)
                if match:
                    symbol = match[4]
                    count = int(match[3])
                    entries.append([key, branch, symbol, calls, count, str(Fraction(count, calls)), match[1], match[2]])
    return v.csv_table('key variant symbol operations calls count_per_operation percent sampled_seconds', entries)


def controls(root):
    entries = []
    for path in ('main', 'repeat'):
        groups = defaultdict(list)
        with (root / (path + '.jsonl')).open() as current:
            for line in current:
                item = json.loads(line)
                if item['key'] in TASKS and item['round'] >= 2:
                    groups[item['key']].append({s['variant']: s for s in item['samples']})
        for key, records in groups.items():
            assert len(records) == 16
            for candidate, baseline in bank.contrast(key):
                for sample in ('all', 'first', 'last', 'first8', 'last8'):
                    selected = [row for r, row in enumerate(records)
                                if sample == 'all' or (sample == 'first8' and r < 8) or (sample == 'last8' and r >= 8)
                                or (sample == 'first' and row[candidate]['position'] < row[baseline]['position'])
                                or (sample == 'last' and row[candidate]['position'] > row[baseline]['position'])]
                    assert len(selected) == (16 if sample == 'all' else 8)
                    terms = [bank.latency(row[candidate]) / bank.latency(row[baseline]) for row in selected]
                    low, high = (sorted(terms)[3], sorted(terms)[12]) if sample == 'all' else (None, None)
                    row = [path, key, candidate, baseline, sample, len(terms), median(terms), low, high,
                           sum(x > Fraction(11, 10) for x in terms)]
                    for field in ('rss', 'idle', 'empty'):
                        a, b = [[x[p][field] for x in selected] for p in (candidate, baseline)]
                        row.extend([median(a), median(b), median(a) - median(b),
                                    median(i - j for i, j in zip(a, b, strict=True))])
                    entries.append(row)
    return v.csv_table('series key variant prior slice n median q04 q13 over_1_10 ' +
                       ' '.join(f'{k}_{name}' for k in ('rss', 'idle', 'empty')
                                for name in ('variant', 'prior', 'difference', 'paired')), entries)


def gather(work, root, target, owner, write):
    identity = bank.identity(root, owner, full=False)
    assert (root / 'SHA256SUMS').read_text() == v.sums(root)
    objects, assembly, origins = {}, {}, {}
    records = {}
    for product in PROGRAMS:
        prep = root / 'preparation' / product / 'report/B'
        folder = work / product / 'B'
        package = folder / 'Nexo.Compression'
        sources = v.read(prep / 'sources.json')
        assert bank.c.tree(package) == sources == bank.c.inventory(product)
        approved = v.read(prep / 'binaries.json')
        binary = folder / 'bin/nexo-worker'
        assert approved['bin/nexo-worker'] == v.digest(binary)
        assert approved['bin/nexo-worker.c'] == v.digest(binary.with_suffix('.c'))
        objects[product] = sections(binary)
        assembly[product] = disassemble(binary)
        origins[product] = sites(binary, package, sources)
        records[product] = dict(executable=approved['bin/nexo-worker'], generated=approved['bin/nexo-worker.c'],
                                count=len(assembly[product][0]), sections={
                                    name: dict(address=hex(start), bytes=len(raw), sha256=v.sha(raw))
                                    for name, (start, raw) in objects[product].items()})
    coords, summary = locations(objects, assembly, origins)
    meta = dict(bank=identity['bank'], owner=owner, manifest=v.digest(root / 'SHA256SUMS'),
                analyzer=v.digest(Path(__file__)), programs=records, O_K=summary)
    outputs = {'coordinates.tsv': coords, 'routines.tsv': summarize(objects, assembly, origins),
               'instrumented.tsv': profile(root), 'controls.tsv': controls(root),
               'identity.json': json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + '\n'}
    if write:
        target.mkdir()
        for name, text in outputs.items():
            (target / name).write_text(text)
        (target / 'SHA256SUMS').write_text(v.sums(target))
    assert {x.name for x in target.iterdir()} == set(outputs) | {'SHA256SUMS'}
    for name, text in outputs.items():
        assert (target / name).read_text() == text
    assert (target / 'SHA256SUMS').read_text() == v.sums(target)
    print(summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--owner', choices=['C', 'D'], required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    gather(args.work, args.report, args.target, args.owner, args.write)
