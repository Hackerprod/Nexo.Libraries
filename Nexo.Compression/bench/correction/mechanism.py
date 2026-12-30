"""Tres operaciones completas por ruta. No utiliza el reloj de las series ordinarias."""
import argparse
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import baseline as b
import emission
from common import compiler, digest, dump, load, sha, text

sys.path.insert(0, str(b.HERE.parent / 'diagnostico'))
import counts

OPTIONS = [*counts.OPTIONS, '--separate-callers=16']
FIELDS = ['ir', 'dr', 'dw', 'frame_dr', 'frame_dw', 'xmm_dr', 'xmm_dw', 'movs_sites', 'movs_bytes',
          'direct_dr', 'direct_dw', 'indirect_dr', 'indirect_dw', 'vector_dr', 'vector_dw',
          'vector_ops', 'read_bytes', 'written_bytes', 'stos_bytes', 'other_dr', 'other_dw']
WIDTH = dict(BYTE=1, WORD=2, DWORD=4, QWORD=8, XMMWORD=16, YMMWORD=32, ZMMWORD=64)
COLS = ['product', 'compiler', 'family', 'task']


def profile(program, here, args, symbol, expected):
    output = here / 'instructions.cg'
    command = ['valgrind', *OPTIONS, '--toggle-collect=' + symbol, '--callgrind-out-file=' + str(output),
               str(program), *args]
    raw = subprocess.run(command, cwd=here, capture_output=True, text=True, check=True, timeout=90)
    assert raw.stdout.strip() == expected, raw.stdout
    data = re.sub('^pid: [0-9]+$', 'pid: 0', output.read_text(), flags=re.M)
    data = data.replace(str(program), '$program')
    assert str(here) not in data and 'ob=$program\n' in data
    return data


def assembly(program):
    data = text('objdump', '-d', '-Mintel', '--no-show-raw-insn', program)
    return data.replace(str(program), '$program') + '\n'


def parse_assembly(data):
    owner = {}
    ops = {}
    frames = {}
    name = None
    for line in data.splitlines():
        header = re.match(r'^[0-9a-f]+ <(.+)>:$', line)
        if header:
            name = header[1]
            frames[name] = 0
        record = re.match(r'^\s*([0-9a-f]+):\s*(.+)$', line)
        if not record:
            continue
        addr, op = int(record[1], 16), record[2]
        assert name and addr not in owner
        owner[addr], ops[addr] = name, op
        reserve = re.match(r'sub\s+rsp,(0x[0-9a-f]+)', op)
        if reserve and not frames[name]:
            frames[name] = int(reserve[1], 16)
    return owner, ops, frames


def family(context, obj, target):
    # Las funciones de libC sin nombre conservan la cadena para que el
    # contexto de Memset o del asignador siga siendo identificable.
    # nx_thread es el antecesor común por encima de Main. Solo interesa
    # el camino activo desde Work hasta el símbolo que aporta el evento.
    context = re.split(r"'f\d+_Main(?:'|$)", context, maxsplit=1)[0]
    if re.search(r'_(?:Encoder|Decoder)_Advance|_Pump|_Raw_|_Writer_|_Reader_', context):
        return 'avance'
    if re.search(r'(?:nx_(?:get_more|free|realloc|slab)|malloc|calloc|realloc|free)', context):
        return 'asignador'
    if 'memset' in context or target == 'memset':
        return 'relleno'
    if 'memcpy' in context or 'memmove' in context or target in ('memcpy', 'memmove'):
        return 'copia'
    if obj == '$program' and re.search(r'^f\d+_(?:Work|TryNew|Init|New|TryFill|FillList)', context):
        return 'construcción'
    if obj == '$program':
        return 'resto del programa'
    return 'sistema'


def own_events(data):
    assert 'positions: instr line\n' in data and 'events: Ir Dr Dw ' in data
    own = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    links = Counter()
    ignored = False
    edges = Counter()
    obj = fn = child = dst = None
    for line in data.splitlines():
        if line.startswith('ob='):
            obj = line[3:]
        elif line.startswith('fn='):
            fn = line[3:]
        elif line.startswith('cob='):
            child = line[4:]
        elif line.startswith('cfn='):
            dst = line[4:]
        elif line.startswith('calls='):
            assert not ignored and obj and fn and dst
            links[obj, fn, dst] += int(line[6:].split()[0])
            ignored = True
        elif line.startswith('0x'):
            if ignored:
                # El siguiente registro es inclusivo. Cada hijo aporta sus
                # eventos propios una sola vez en su propio contexto.
                if obj == '$program' and child and child.endswith('/libc.so.6'):
                    edges[child, dst.split("'")[0], int(line.split()[0], 16)] += 1
                ignored = False
                continue
            fields = line.split()
            ir, dr, dw = (list(map(int, fields[2:])) + [0, 0, 0])[:3]
            if ir or dr or dw:
                site = own[obj, fn][int(fields[0], 16)]
                site[0] += ir
                site[1] += dr
                site[2] += dw
    assert not ignored
    total = list(map(int, re.search(r'^totals: (.*)', data, flags=re.M)[1].split()[:3]))
    rows = {}
    for key, events in own.items():
        rows[key] = [(addr, *values) for addr, values in events.items()]
    assert total == [sum(r[i] for items in rows.values() for r in items) for i in (1, 2, 3)]
    return rows, links, edges


def count(data, asm, work):
    owner, ops, frames = asm
    raw, links, edges = own_events(data)
    targets = {}
    external = []
    # glibc elige una implementación al resolver el primer salto por la PLT.
    # Callgrind puede conservar solo su dirección. Asociar esa dirección con
    # la entrada de la PLT en las llamadas posteriores del mismo ejecutable.
    for (obj, callee, addr) in sorted(edges):
        op = ops[addr]
        match = re.search(r'<(memset|memmove|memcpy)@plt>', op)
        if match:
            assert targets.setdefault((obj, callee), match[1]) == match[1]
            external.append([obj, callee, hex(addr), match[1]])
    result = {}
    calls = []
    for (obj, ctx, child), n in sorted(links.items()):
        calls.append([obj, ctx, child, n])
    work_ops = Counter()
    copy_ops = {}
    for (obj, ctx), costs in sorted(raw.items()):
        totals = Counter()
        bodies = set()
        copies = {}
        by_op = []
        for addr, ir, dr, dw in costs:
            totals.update(ir=ir, dr=dr, dw=dw)
            if obj != '$program':
                continue
            code = ops[addr]
            bodies.add(owner[addr])
            direct = bool(re.search(r'PTR \[(rbp|rsp)(?:[-+\]]|$)', code))
            if 'PTR [rbp-' in code:
                totals.update(frame_dr=dr, frame_dw=dw)
                if 'XMMWORD PTR' in code:
                    totals.update(xmm_dr=dr, xmm_dw=dw)
            size = re.search(r'\b(\w+) PTR', code)
            if size and (dr or dw):
                n = WIDTH[size[1]]
                if direct:
                    totals.update(direct_dr=dr, direct_dw=dw)
                else:
                    totals.update(indirect_dr=dr, indirect_dw=dw)
                vector = n >= 16
                if vector:
                    totals.update(vector_dr=dr, vector_dw=dw)
                if code.startswith('rep stos '):
                    # Escrituras de inicialización. Se muestran aparte para no
                    # atribuirlas a traslados de campos de los estados.
                    totals.update(stos_bytes=n * dw)
                else:
                    totals.update(read_bytes=n * dr, written_bytes=n * dw)
                if code.startswith('rep movs '):
                    assert dr == dw
                    copies[hex(addr)] = n * dw
                by_op.append([hex(addr), ir, dr, dw, n, int(direct)])
            elif dr or dw:
                totals.update(other_dr=dr, other_dw=dw)
            if re.search(r'\b[xyz]mm\d+\b', code):
                totals.update(vector_ops=ir)
        totals.update(movs_sites=len(copies), movs_bytes=sum(copies.values()))
        grp = family(ctx, obj, targets.get((obj, ctx.split("'")[0])))
        if obj == '$program' and (work in bodies or work + '.cold' in bodies):
            assert bodies <= {work, work + '.cold'}, bodies
            work_ops.update(totals)
            assert not copy_ops.keys() & copies.keys()
            copy_ops.update(copies)
        result[obj, ctx] = dict(group=grp, frames={k: frames[k] for k in sorted(bodies)},
                                stats={k: totals[k] for k in FIELDS}, copies=copies, sites=by_op)
    assert work_ops['ir'] > 0 and frames[work] > 0
    groups = defaultdict(Counter)
    for item in result.values():
        groups[item['group']].update(item['stats'])
    record = dict(functions=[dict(obj=obj, context=ctx, **v) for (obj, ctx), v in result.items()],
                  calls=calls, external=external, work=dict(symbol=work, frame=frames[work], **{k: work_ops[k] for k in FIELDS}),
                  groups={k: dict(v) for k, v in groups.items()})
    return record


def spec(task):
    row = load(b.ORIGIN / 'A/init.json')[task]
    probe = (row['fnv'] + row['steps']) * 3 % 2**32
    expected = ' '.join(map(str, [0, 3, row['used'], row['made'], row['steps'], row['fnv'], probe]))
    return [*task.split('-'), '-2', str(row['made']), str(row['fnv'])], expected


def inspect(work, name, dest):
    dest.mkdir(parents=True, exist_ok=False)
    info = compiler(name)
    emission.get(work, name)
    versions = {x: text(x, '--version').splitlines()[0] for x in ('objdump', 'valgrind', 'nm', 'size')}
    assert versions['valgrind'] == 'valgrind-3.24.0'
    dump(dest / 'options.json', dict(versions=versions, options=OPTIONS))
    for product in ['O', 'K']:
        side = work / product / name
        raw = work / product / 'report' / name
        assert load(raw / 'compiler.json') == info
        init = load(raw / 'init.json')
        assert init == load(b.ORIGIN / name / 'init.json')
        builds = load(raw / 'init-build.json')
        for label, area in b.FAMILIES.items():
            program = side / area / 'worker'
            key = product + name + label
            assert digest(program) == builds[area + '/worker']
            assert digest(program.with_suffix('.c')) == builds[area + '/worker.c']
            symbol, body = counts.listing(program, 'Work')
            listing = assembly(program)
            parsed = parse_assembly(listing)
            counts.write_gz(dest / (key + '.asm.gz'), listing)
            counts.write_gz(dest / (key + '.nm.gz'), text('nm', '-S', program))
            sizes = list(map(int, text('size', program).splitlines()[1].split()[:3]))
            dump(dest / (key + '.json'), dict(binary=digest(program), emitted=digest(program.with_suffix('.c')),
                                               sizes=sizes, symbol=symbol, work=sha(body.encode())))
            with tempfile.TemporaryDirectory() as tmp:
                here = Path(tmp)
                for task in counts.CORES:
                    source = side / 'inputs' / task
                    assert digest(source) == init[task]['input_sha']
                    shutil.copyfile(source, here / 'input')
                    args, output = spec(task)
                    data = profile(program, here, args, symbol, output)
                    path = dest / (key + '.' + task)
                    counts.write_gz(Path(str(path) + '.cg.gz'), data)
                    record = count(data, parsed, symbol)
                    dump(Path(str(path) + '.json'), dict(args=args, output=output, **record))
                    print(key, task, record['work']['movs_bytes'], record['groups']['construcción'], flush=True)


def tab(lines):
    out = io.StringIO()
    csv.writer(out, delimiter='\t', lineterminator='\n').writerows(lines)
    return out.getvalue()


def verify(work, write=False):
    dest = work / 'mechanism'
    table = [COLS + ['symbol', 'frame'] + FIELDS]
    groups = [COLS + ['scope', *FIELDS]]
    functions = [COLS + ['scope', 'object', 'context', 'frames', *FIELDS]]
    decisions = [COLS + ['movs', 'explicit_read', 'explicit_write', 'vector_write', 'direct_write', 'ir', 'dr', 'dw']]
    historical = b.HERE.parent / 'diagnostico/results-c/counts/counts.tsv'
    history = {(r['side'], r['variant'], r['test']): r for r in csv.DictReader(historical.open(), delimiter='\t')}
    measures = {}
    for name in 'AB':
        folder = dest / name
        emission.compare(work, name, write)
        assert load(folder / 'options.json')['options'] == OPTIONS
        for product in ['O', 'K']:
            raw = work / product / 'report' / name
            builds = load(raw / 'init-build.json')
            for label, area in b.FAMILIES.items():
                key = product + name + label
                info = load(folder / (key + '.json'))
                assert info['binary'] == builds[area + '/worker'] and info['emitted'] == builds[area + '/worker.c']
                parsed = parse_assembly(counts.read_gz(folder / (key + '.asm.gz')))
                symbols = counts.read_gz(folder / (key + '.nm.gz'))
                symbol, = re.findall(r'\b(f[0-9]+_Work)$', symbols, flags=re.M)
                assert symbol == info['symbol']
                for task in counts.CORES:
                    head = [product, name, label, task]
                    stem = key + '.' + task
                    data = counts.read_gz(folder / (stem + '.cg.gz'))
                    args, output = spec(task)
                    assert 'cmd:  $program ' + ' '.join(args) + '\n' in data
                    record = count(data, parsed, symbol)
                    if write:
                        dump(folder / (stem + '.json'), dict(args=args, output=output, **record))
                    assert dict(args=args, output=output, **record) == load(folder / (stem + '.json'))
                    fill = dict(D=32768 + 1084 * 8, S=65542, F=753670)
                    assert record['groups']['relleno']['dw'] == 3 * fill[task[0]], (stem, record['groups']['relleno'])
                    core = record['work']
                    table.append(head + [symbol, core['frame'], *(core[f] for f in FIELDS)])
                    if product == 'O':
                        for f in counts.COLUMNS[3:]:
                            assert str(core[f]) == history[name, area, task][f], (head, f, core[f])
                    for k, v in record['groups'].items():
                        groups.append(head + [k, *(v[f] for f in FIELDS)])
                    for f in record['functions']:
                        frame = ','.join(f'{k}={v}' for k, v in f['frames'].items())
                        functions.append(head + [f['group'], f['obj'], f['context'], frame, *(f['stats'][k] for k in FIELDS)])
                    assert 'copia' not in record['groups']
                    totals = record['groups']['construcción']
                    measures[product, name, label, task] = totals
                    decisions.append(head + [totals[k] for k in ['movs_bytes', 'read_bytes', 'written_bytes',
                                                                  'vector_dw', 'direct_dw', 'ir', 'dr', 'dw']])
    for name in 'AB':
        for task in counts.CORES:
            old, new = (measures[p, name, 'R', task] for p in 'OK')
            if task[0] in 'DS':
                assert new['written_bytes'] < old['written_bytes'], (name, task, old, new)
                assert new['read_bytes'] < old['read_bytes'], (name, task, old, new)
    for path, rows in [('work', table), ('groups', groups), ('functions', functions), ('construction', decisions)]:
        out = dest / (path + '.tsv')
        if write:
            out.write_text(tab(rows))
        assert out.read_text() == tab(rows), path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('action', choices=['A', 'B', 'tables', 'verify'])
    args = parser.parse_args()
    base = b.owned(args.work)
    if args.action in ('A', 'B'):
        inspect(base, args.action, base / 'mechanism' / args.action)
    else:
        verify(base, args.action == 'tables')
