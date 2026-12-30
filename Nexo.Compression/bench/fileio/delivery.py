"""Registros de aperturas, bytes, reservas y dirección enviada al sistema operativo."""
import argparse
import gzip
from pathlib import Path
import re
import zlib

import clients as c
from common import ROOT, compiler, digest, dump, load, sha, text, tree
import emitted
import stage


def frames(code):
    # Ajustes explícitos, sin asimilarlos al tamaño de una cadena de llamadas.
    functions = {}
    names = ('Main|Run|Work|Own|Encode|Decode|NewEncoder|NewDecoder|'
             'Part_Encoder|Part_Decoder|Pump_Encoder|Pump_Decoder|Encoder_Advance|Decoder_Advance|'
             'Writer_Seal|Stream|Extract|Publish|RequireFree|Save|Writer_Write|Writer_Finish')
    for section in code.split('\n\n'):
        symbol = re.match(r'^[0-9a-f]+ <(f[0-9]+_(?:' + names + r')(?:\.[a-z0-9.]+)?)>:', section)
        if not symbol:
            continue
        sub = [int(n, 16) for n in re.findall(r'\bsub\s+rsp,(0x[0-9a-f]+)', section)]
        calls = sorted(set(re.findall(r'call\s+[0-9a-f]+ <(f[0-9]+_[^>]+)>', section)))
        functions[symbol[1]] = dict(sub_rsp=sub, direct_calls=calls, sha=sha(section.encode()))
    assert functions and any('_Main' in name for name in functions)
    return functions


def assembly(binary, report, role):
    text_dump = text('objdump', '-d', '-Mintel', '--no-show-raw-insn', binary)
    lookup = frames(text_dump)
    blocks = [part for part in text_dump.split('\n\n') if any('<' + name + '>:' in part for name in lookup)]
    assert len(blocks) == len(lookup)
    source = '\n\n'.join(blocks)
    assert '/workspace/' not in source and frames(source) == lookup
    path = report / (role + '.asm.gz')
    path.write_bytes(gzip.compress(source.encode(), mtime=0))
    return lookup


def probes(side, product, role, report):
    path = side / 'bin' / ('consumer.c' if role == 'example' else 'nexo-worker.c')
    source = path.read_text()
    binary = path.with_suffix('')
    section = list(map(int, text('size', binary).splitlines()[1].split()[:3]))
    flags = ['-DEXAMPLE'] if role == 'example' else []
    bodies, pointers = {}, []
    if product in 'OKV':
        bodies = emitted.bodies(source, ['Save'])
        symbol, = re.findall(r'^static [^\n;{}]*? (f\d+_Save)\(', bodies['Save'])
        flags.append('-DSAVE=' + symbol)
        function = 'AppendBytes'
    else:
        flags.append('-DSINGLE_OPEN')
        for macro, pattern in [('OPEN_WRITE', r'(f\d+_OpenWrite)\(nx_str\*'),
                               ('WRITER_WRITE', r'(f\d+_Writer_Write)\(nx_t_Writer_\d+\*'),
                               ('WRITER_FINISH', r'(f\d+_Writer_Finish)\(nx_t_Writer_\d+ ')]:
            name, = re.findall(r'^static [^\n;{}]*? ' + pattern + r'.*\)\{$', source, re.MULTILINE)
            flags.append(f'-D{macro}={name}')
        names = ['Stream'] if role == 'example' else ['Part_Encoder', 'Part_Decoder']
        bodies = emitted.bodies(source, names)
        function = 'Writer_Write'
    # El local que describe la vista se pasa directamente a la función pública.
    # El cuerpo completo conserva la procedencia del búfer para su inspección.
    if product in 'VWG':
        for name, value in bodies.items():
            matches = re.findall(r'^ (l\d+)\.p=([^;]+)\.p;\1\.n=l\d+;\n '
                                 r'nx_caller=UINT64_C\(\d+\);l\d+=f\d+_' + function +
                                 r'\([^;]*,\1\);$', value, re.MULTILINE)
            (target, source_var), = matches
            if product == 'V':
                assert source_var == ('(*l1)' if role == 'example' else '(*l0)')
            elif role == 'worker':
                assert source_var == '(*l4)'
            else:
                assert re.search(r'nx_u8s ' + source_var + r';', value)
            pointers.append([name, source_var, target, function])
    folder = side / 'probe' / role
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / 'output'
    output.unlink(missing_ok=True)
    text('gcc', '-O2', '-std=gnu11', '-DNX_AUDIT', '-I', path.parent, f'-DFILE_SOURCE="{path.name}"',
         *flags, c.HERE / 'write_view.c', '-o', 'audit', '-lm', '-pthread', cwd=folder)
    lines = text('./audit', cwd=folder).splitlines()
    fixed = {}
    if product in 'WG':
        for line in [lines.pop(0), lines.pop()]:
            method, allocs = line.split()
            fixed[method] = int(allocs)
        assert fixed.keys() == {'open', 'finish'}
    counts = [list(map(int, line.split())) for line in lines]
    bodies_file = report / (role + '.c.gz')
    bodies_file.write_bytes(gzip.compress(('\n'.join(bodies.values()) + '\n').encode(), mtime=0))
    result = dict(binary=digest(binary), frames=assembly(binary, report, role), emitted=digest(path), sections=section, aliases=pointers,
                  body=digest(bodies_file), audit=digest(folder / 'audit'), output=digest(output),
                  counts=counts, fixed=fixed)
    validate_probe(result, product, role)
    return result


def validate_probe(row, product, role):
    data = b''.join(bytes(i % 251 for i in range(n)) for n in c.SIZES)
    assert row['output'] == sha(data)
    assert len(row['counts']) == len(c.SIZES)
    legacy = product in 'OK'
    single = product in 'WG'
    expected = load(c.b.ORIGIN / 'B/emitted.json')[role]['save']['counts']
    assert bool(row['aliases']) == (not legacy)
    if single:
        assert row['fixed'].keys() == {'open', 'finish'} and all(v >= 0 for v in row['fixed'].values())
    else:
        assert row['fixed'] == {}
    for length, observed, oracle in zip(c.SIZES, row['counts'], expected, strict=True):
        assert length == oracle[0]
        direct = length > 0 and (not legacy or length == 65536)
        extra = 0 if single else oracle[1] - int(product == 'V' and 0 < length < 65536)
        assert observed == [length, extra, int(length > 0), int(direct)], (product, role, observed, extra)


def delivery(side, product, key, row):
    current = side / 'current'
    output = current / 'output'
    output.unlink(missing_ok=True)
    assert not (current / 'output.part').exists()
    example = row['mode'] == 'example'
    if example:
        args = ['gzip' if row['fmt'] == 2 else 'zlib', 'input', 'output']
        program, part = 'consumer', 'output.part'
    else:
        args = ['file', int(row['operation'] == 'c'), row['fmt'], row['level'], row['chunk'], 1,
                row['made'], 0, 'nexo']
        program, part = 'nexo-worker', 'output'
    logfile = current / 'record.trace'
    n, actions, stdout = stage.trace(current, side / 'bin' / program, args, part, logfile)
    assert digest(output) == row['output_sha'] and not (current / 'output.part').exists()
    writes = [int(x[1:]) for x in actions if x[0] == 'w']
    reads = [int(x[1:]) for x in actions if x[0] == 'r']
    assert (sum(reads), sum(writes), n) == (row['used'], row['made'], row['opens']), (actions, n, key)
    assert n == (2 if product in 'WG' else 2 + len(writes))
    assert row['copies'] == sum(x < 65536 and product in 'OK' for x in writes)
    assert row['copied'] == sum(x for x in writes if x < 65536 and product in 'OK')
    if example:
        assert stdout == f"bytes={row['made']} crc32={zlib.crc32(output.read_bytes())}\n"
    else:
        assert list(map(int, stdout.split()))[1:] == [1, *(row[k] for k in
               ('used', 'made', 'fnv', 'opens', 'copies', 'copied')), 0]
    logs = []
    for line in logfile.read_text().splitlines():
        if not any(f'<{current / name}>' in line for name in ('input', part)) and 'rename(' not in line:
            continue
        line = re.sub(r'^\d+\s+', '', line.replace(str(current), '.'))
        assert '/workspace/' not in line
        logs.append(line)
    assert sum(s.startswith('openat(') for s in logs) == n
    assert sum(s.startswith('close(') and re.search('= 0$', s) is not None for s in logs) == n
    if example:
        assert logs[-1].startswith('rename("output.part", "output")') and logs[-1].endswith('= 0')
    output.unlink()
    return dict(actions=actions, opens=n, stdout=stdout if example else None), logs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('product', choices=list(c.PRODUCTS))
    args = p.parse_args()
    work, product = c.b.owned(args.work), args.product
    side, report = work / product / 'B', work / product / 'report/B'
    assert compiler('B') == load(report / 'compiler.json')
    assert tree(side / ROOT.name) == c.inventory(product)
    result = {role: probes(side, product, role, report) for role in c.CLIENTS}
    dump(report / 'delivery.json', result)
    print(product, {role: result[role]['counts'] for role in result})


if __name__ == '__main__':
    main()
