"""Verifica los cortes de C y los informes de D, incluidas las sondas propias."""
import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal, localcontext
import gzip
import json
import math
import struct
from pathlib import Path
import re
import subprocess
import sys

from diagnostic import verify as diagnostic
from files import QOI, OK, PRIOR, DENIED, verify_image
from replay import MANIFEST, PRODUCT, TOOL, line, digest, require
from audit import pack

HERE = Path(__file__).resolve().parent
MIGRATION = HERE.parent
IMAGE = MIGRATION.parent
REPO = IMAGE.parent
SUBJECT = '36e2007e90407934beeb3dcda1c7c270a56808c2'
PUBLISHED = '9380c23c3d83ac889c299735e386776d939ee4e5'
API = dict(image='f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589',
           codecs='48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413')


def git(*cmd):
    return subprocess.check_output(['git', '--no-optional-locks', *cmd], cwd=REPO)


def published():
    folders = ['Nexo.Image/migration/'+p for p in ('evidence', 'results/compiler')]
    paths = git('ls-tree', '-r', '--name-only', PUBLISHED, '--', *folders).decode().splitlines()
    require(len(paths) == 13, 'Corte de evidencias')
    require(not git('diff', '--name-only', PUBLISHED, SUBJECT, '--', *folders), 'Evidencias de 9380c23')
    for k in folders:
        root = REPO/k
        require(not root.is_symlink() and not any(p.is_symlink() for p in root.rglob('*')), 'Enlaces')
        require(sorted(str(p.relative_to(REPO)) for p in root.rglob('*') if p.is_file()) ==
                sorted(p for p in paths if p.startswith(k+'/')), k)
        subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], cwd=root, check=True)
    # El dictamen se refiere al texto original, incluso tras una corrección del informe.
    initial = git('cat-file', 'blob', SUBJECT+':Nexo.Image/docs/comparacion-migracion.md')
    require(digest(initial) == '71099695bc4d175f95aa0c2222851c2c34868526b7228880a7c0ff21f3417e3d',
            'Documento en el corte de C')
    for path in git('ls-tree', '-r', '--name-only', SUBJECT, '--', 'Nexo.Image/migration').decode().splitlines():
        require((REPO/path).read_bytes() == git('cat-file', 'blob', f'{SUBJECT}:{path}'), path)
    for phase, expected in [('pilot', '3f934d623de9bc4b4b9c40610cc32a2ddcc7947b36e93d45fcd89f1a910e1c32'),
                            ('series', '6b2ef29644cbe2f0974f529e9210f96f4e75e710173c5823158710011004b986')]:
        stream = MIGRATION/'results/compiler'/phase/'rows.jsonl.gz'
        require(digest(gzip.decompress(stream.read_bytes())) == expected, phase)
    print('Instrumentos de 36e2007 y 13 archivos publicados por C, incluidos los índices.')


def save(root, folder):
    folder.mkdir(parents=True)
    additional = {}
    for side in 'LR':
        obj = json.loads((root/side/'review-files.json').read_bytes())
        raw = line(obj)
        require(b'/workspace/' not in raw and b'/home/' not in raw, 'Rutas privadas')
        additional[side] = obj
    (folder/'compiler.json.gz').write_bytes((root/'functional.json.gz').read_bytes())
    pack(folder/'files.json.gz', line(additional))
    (folder/'calls.json.gz').write_bytes((root/'calls.json.gz').read_bytes())
    entries = [f'{digest(path.read_bytes())}  {path.name}\n' for path in sorted(folder.glob('*.gz'))]
    (folder/'SHA256SUMS').write_text(''.join(entries))


def normalize(value):
    if type(value) is list:
        return [normalize(x) for x in value]
    if type(value) is dict:
        return {k: normalize(v) for k, v in value.items() if k != 'ms'}
    if type(value) is str:
        return re.sub(r'^2 [1-9]\d* 1184 4205 4205 0 0\n$', 'TestJob', value)
    return value


def signatures(text):
    table = {}
    def walk(items):
        for obj in items:
            k = obj['path']+'#'+obj['kind']
            require(k not in table, k)
            fields = ('kind', 'signature', 'params', 'returns', 'contract', 'derives', 'private_fields')
            table[k] = {field: obj[field] for field in fields if field in obj}
            walk(obj.get('members', []))
    lengths = []
    for module in json.loads(text)['modules']:
        previous = len(table)
        walk(module['items'])
        lengths.append(len(table)-previous)
    return table, lengths


def transfer_table(output):
    def bits(v):
        return int.from_bytes(struct.pack('<d', float(v)), 'little')
    digits = output['native'][0]
    require(output['interpreter'] == [digits, ''] == output['native'], 'Dos motores')
    values = [list(map(int, row.split())) for row in digits.splitlines()]
    require(len(values) == 256, 'Tabla de transferencia')
    measures = []
    for precision in (80, 120):
        differences = []
        with localcontext() as ctx:
            ctx.prec = precision
            for i, (ratio, linear) in enumerate(values):
                x = Decimal(i)/255
                ideal = (x/Decimal('12.92') if x <= Decimal('.04045')
                         else ((x+Decimal('.055'))/Decimal('1.055'))**Decimal('2.4'))
                a = i/255
                ordered = a/12.92 if a <= .04045 else math.pow((a+.055)/1.055, 2.4)
                require(ratio == bits(x) and linear == bits(ordered), ('F64', i))
                differences.append((abs(linear-bits(ideal)), abs(ordered-float(ideal))))
        measures.append(differences)
    require(measures[0] == measures[1], 'Estabilidad decimal')
    require(sum(bool(x) for x, _ in measures[0]) == 217 and max(measures[0])[0] == 7 and
            max(v for _, v in measures[0]) == 2**-51, 'Redondeo intermedio')
    require(digest(''.join(f'{x}\n' for x, _ in values).encode()) ==
            'ba292e6ac91c5bd8ee0a16f79561164d181f30e88ddd86cea0c2ff98503195c5', 'Cocientes')


def reports(side, a, b):
    for field in ('manifest', 'files', 'tools', 'code', 'history'):
        require(a[field] == b[field], (side, field))
    require(b['source'] == MANIFEST and b['commit'] == PRODUCT and
            b['revision'] == TOOL[side][0] and b['tools']['compiler']['binary'] == TOOL[side][1],
            'Identidad '+side)
    require(a['reports'].keys() == b['reports'].keys(), 'Informes')
    for name, reply in b['reports'].items():
        other = a['reports'][name]
        if name.endswith(('.test', '.examples')):
            reply, other = [normalize(json.loads(s)) for s in (reply, other)]
        require(other == reply, (side, name))
    require(a['clients'] == b['clients'] and len(b['clients']) == 15, 'Clientes')
    documents = [k for k in b['reports'] if k.endswith('.doc')]
    package = json.loads(b['reports']['packages.json'])
    require(len(documents) == 17 and len(package['locks']) == 15 and 'NX-E1311' in package['invalid_version'],
            'Proyectos')
    for name, fingerprint in API.items():
        table, lengths = signatures(b['reports'][name+'.doc'])
        require(digest(line(table)) == fingerprint, name)
        if name == 'image':
            previous = json.loads(git('cat-file', 'blob', f'{PRODUCT}:Nexo.Image/tests/transform/api-01.json'))
            require(len(table) == 200 and len(previous) == 97 and all(table[k] == v for k, v in previous.items()),
                    'Firmas del núcleo')
        else:
            require(lengths == [140, 22, 10], 'Firmas de formatos')
        costs = json.loads(b['reports'][name+'.costs'])['functions']
        fixed = [f for f in costs if 'no_alloc' in f['promises']]
        require((len(costs), len(fixed)) == ((198, 144) if name == 'image' else (144, 140)), name)
        require(all(f['allocates'] == 'never' and f['certainty'] == 'verified' and not f['allocations']
                    and all(u['allocates'] == 'never' for u in f['uses']) for f in fixed), name)
    for section in ('core/corpus.json', 'core/probes.json', 'core/precision.json',
                    'corpus/corpus.json', 'external/interop.json'):
        require(a['results'][section] == b['results'][section], section)
    require(a['results']['publication/report.json']['cases'] ==
            b['results']['publication/report.json']['cases'], 'Publicación')
    for k in ('core/storage.json', 'core/memory.json'):
        require([(v['mode'], v['status'], v['limit_KiB'], v['stdout']) for v in a['results'][k]] ==
                [(v['mode'], v['status'], v['limit_KiB'], v['stdout']) for v in b['results'][k]], k)
    first, second = [v['results']['space/space.json'] for v in (a, b)]
    memory(first)
    memory(second)
    require(first['stack'] == second['stack'] and first['inputs'] == second['inputs'], 'Pila')
    for x, y in zip(first['runs'], second['runs'], strict=True):
        for k in ('exe', 'mode', 'args', 'limit', 'stdout', 'trace'):
            require(x.get(k) == y.get(k), ('Espacio', k))
    if side == 'R':
        for name in ('core', 'storage', 'gate', 'cross'):
            failure = b['logs'][name+'.original']
            require(failure['exit'] == 1 and "assert git('rev-parse', 'HEAD') == COMPILER" in
                    failure['stderr'] and 'contracts.py' in failure['stderr'], name)
        failure = b['logs']['io.original']
        require(failure['exit'] == 1 and 'returncode==-signal.SIGPIPE' in failure['stderr'] and
                'Err(-9002)' in failure['stderr'], 'Rechazo original de E/S')
    transfer_table(b['probes']['alternatives']['bits'])
    interop = b['results']['external/interop.json']
    require(len(interop['files']) == 38 and len(interop['probes']) == 30, 'Interoperabilidad')
    for engine, expected in {'P': {'ok': 20, 'floor': 4}, 'R': {'ok': 24}, 'N': {'ok': 14},
                             'C': {'ok': 4}, 'G': {'ok': 12, 'unsupported-16': 8}}.items():
        counts = Counter(v[engine] for v in interop['files'].values() if engine in v)
        require(counts == expected, ('Lecturas', engine))
    result = b['results']['transport/report.json']
    require(result['simple']['file-0'] == ('Ok(())\n' if side == 'R' else 'Err(-9299)\n'), 'Cuatro descriptores')
    for source in ('file', 'console'):
        xs = result['probes']['read-interpreter-'+source]
        require(all(w == n == 0 and (cap >= 4096 if side == 'R' else cap == 0)
                    for w, n, cap in xs[-2:]), 'Fin de archivo')
    for occupied, expected in [('0', OK), ('1', PRIOR)]:
        require(result['flow']['limit-5-'+occupied] ==
                (expected if side == 'R' else 'Err(Failure.File(-9299))\n'), 'Cinco descriptores')
    publication = b['logs']['publication']
    require(publication['exit'] == 1 and '#88, destino previo sustituido con EIO en metadatos' in
            publication['stderr'], 'Motivo del diagnóstico')
    for example in ('move', 'flow'):
        for engine in ('native', 'interpreter'):
            tag = example+'-'+engine
            for mode in ('source', 'target'):
                key = tag+'-'+mode
                trace = b['traces']['publication/'+key+'.log']
                hit, = [s for s in trace.splitlines() if '(INJECTED)' in s]
                filename = 'keep' if mode == 'target' else 'new'
                require('EIO' in hit and '/'+filename+'"' in hit and
                        ('statx(' if engine == 'interpreter' else 'newfstatat(') in hit, key)
                # Al limitar strace sólo al destino, rename puede quedar fuera del filtro.
                if mode == 'source':
                    require(re.search(r'\brename(?:at2?)?\(', trace), key)
                case = b['results']['publication/report.json']['cases'][key]
                require(case['before']['keep'] == b'PRI'.hex() and case['after']['keep'] != b'PRI'.hex() and
                        key in b['results']['publication/report.json']['failures'], key)
    require(sum(t['name'].startswith('compile_fail ') for t in json.loads(
        b['reports']['image.test'])['tests']) == 23, 'Rechazos')
    require(b['files']['core/full.out'] == 'b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a',
            'Bytes procesados')
    print(side, 'informes, firmas, costes, clientes y memoria cotejados.')


def memory(data):
    require(len(data['runs']) == 46 and data['sizes'].split() ==
            ['1272', '1088', '800', *(['1616', '1456']*4)], 'Estados de formatos')
    groups = {}
    for child in data['runs']:
        mode = child['mode']
        require(child['limit'] == (98304 if mode in ('input', 'pair', 'control') else 49152), 'Límite virtual')
        if mode not in ('input', 'pair'):
            continue
        points = child['samples']
        require(set(points) == set('PMF') and len({v['pid'] for v in points.values()}) == 1 and
                points['P']['ns'] < points['M']['ns'] < points['F']['ns'], 'Fases de flujo')
        require(all(v['rss'] >= v['anonymous'] > 0 and v['swap'] == 0 for v in points.values()),
                'Páginas de flujo')
        require(child['stdout'].split()[-3:] == ['65536']*3, 'Bloques')
        if mode == 'pair' and child['exe'] == 'space':
            groups.setdefault(tuple(child['args']), []).append(child)
    require(len(groups) == 6, 'Combinaciones de alturas y formatos')
    for codec in ('bmp', 'qoi'):
        for height in (1, 512, 8192):
            width = 40000001 if height == 1 else 4097
            rows = groups[(codec, width, height)]
            require(len(rows) == 3, 'Tres repeticiones')
            values = [row['samples'] for row in rows]
            medians = {stage: sorted(v[stage]['anonymous'] for v in values)[1] for stage in 'PMF'}
            medians['delta'] = sorted(v['M']['anonymous']-v['P']['anonymous'] for v in values)[1]
            medians['ns'] = sorted(row['ns'] for row in rows)[1]
            medians['peak'] = max(row['peak'] for row in rows)
            require(medians == data['summary'][codec][str(height)], (codec, height))
        narrow, tall = [data['summary'][codec][h] for h in ('512', '8192')]
        require(all(abs(tall[k]-narrow[k]) <= 256 for k in ('M', 'delta')), 'Memoria adicional por altura')


def effects(data):
    """Cuenta los cambios leyendo las respuestas de las herramientas, sin reference.json."""
    inputs = [data[s]['reports'] for s in 'LR']
    differences, paths, changed = Counter(), Counter(), Counter()
    affected = set()
    for name in sorted(key.removesuffix('.costs') for key in inputs[0] if key.endswith('.costs')):
        def functions(side, suffix):
            response = json.loads(inputs[side][name+'.'+suffix])
            require(not response['errors'], name)
            entries = response['functions']
            table = {item['name']: item for item in entries}
            require(len(entries) == len(table), name)
            return table
        before, after = [functions(s, 'costs') for s in range(2)]
        require(list(before) == list(after), 'Funciones '+name)
        for k, a in before.items():
            b = after[k]
            if a == b:
                continue
            require(name not in ('image', 'codecs'), 'Coste de producto')
            fields = {f for f in a if a[f] != b[f]}
            require(a.keys() == b.keys() and fields in ({'keeps'}, {'allocations'}), k)
            field, = fields
            differences[field] += 1
            if field == 'keeps':
                require(set(a[field]) == set(b[field]) | {'no_block'} and 'no_block' not in b[field], k)
                continue
            for u, v in zip(a[field], b[field], strict=True):
                if u == v:
                    continue
                left, right = u['calls'], v['calls']
                require(dict(u, calls=right, message=v['message']) == v, k)
                if left[-2:] == ['SaveBytes', 'Open']:
                    require(right == left[:-1], k)
                    paths[right[-2]] += 1
                else:
                    require(name == 'codecs-tests-io' and k == 'Main' and
                            left[-2:] == ['Path.ReadBytes', 'LoadBytes'] and
                            right == [*left[:-2], 'WriteBytes', 'SaveBytes'], k)
                    paths['Parts'] += 1
        before, after = [functions(s, 'trust') for s in range(2)]
        require(set(before) <= set(after), 'Primitivas '+name)
        for k, new in after.items():
            old = before.get(k)
            if old == new:
                continue
            require(name not in ('image', 'codecs'), 'Confianza de producto')
            affected.add(name)
            if k == 'std.fs.RawFinish':
                changed['nuevo' if old is None else 'cierre'] += 1
                require(new['symbol'] == 'file_finish' and 'edit RawFile' in new['signature'] and
                        new['effects'] == ['alloc', 'io', 'block'], k)
                if old:
                    require('view RawFile' in old['signature'], k)
            else:
                require(old['effects'] == ['io'] and dict(old, effects=['io', 'block']) == new, k)
                changed[k] += 1
    require(differences == {'keeps': 23, 'allocations': 10}, differences)
    require(paths == {'WriteBytes': 17, 'AppendBytes': 4, 'Path.WriteBytes': 1, 'Path.AppendBytes': 2,
                      'Parts': 1}, paths)
    require(len(affected) == 10 and changed == {
        'nuevo': 6, 'cierre': 2, 'std.console.RawWrite': 5, 'std.console.RawFlush': 3,
        'std.console.RawWriteBytes': 1, 'std.prelude.RawWriteError': 1}, changed)
    for reports in inputs:
        format_functions = [f for key, value in reports.items() if key.endswith('.costs') and
                            key.startswith(('codecs', 'examples-flow')) for f in json.loads(value)['functions']]
        unknown = [f for f in format_functions if f['certainty'] == 'unknown']
        require(len(format_functions) == 259 and len(unknown) == 7 and
                Counter(use['allocates'] for f in unknown for use in f['uses']) == {'never': 45, 'maybe': 7},
                'Instancias de formatos')
    print('Verificados 33 cambios de costes y 18 de confianza, todos en clientes.')


def publication(data):
    for engine in ('native', 'interpreter'):
        rows = data['engines'][engine]
        require(len(rows['open']) == len(rows['flow']) == 16, 'Aperturas y conversiones')
        for name, case in rows['open'].items():
            mode, prior, append, write = name.split('-')
            expected = (b'PRI' if prior == append == '1' else b'') + (b'NEW' if write == '1' else b'')
            require(mode in ('String', 'Path') and case['after'] == {'dest': expected.hex()} and
                    'O_EXCL' not in case['trace'] and 'O_CREAT' in case['trace'] and
                    case['retained'] == ([['dest', 'dest']] if prior == '1' else []) and
                    case['stdout'] == 'Ok(())\n', 'Modo de creación')
        flow = rows['flow']
        require(flow['prior']['before'] == flow['prior']['after'] == {'tmp': b'PRI'.hex()}, 'Temporal ocupado')
        for k in ('move-source', 'move-target', 'prior-eio', 'clean', 'unreachable', 'restored'):
            row = flow[k]
            require(row['stdout'] == OK and digest(bytes.fromhex(row['after']['dst'])) == QOI, k)
            verify_image(bytes.fromhex(row['after']['dst']))
        require(flow['prior-eio']['retained'] == [['tmp', 'dst']], 'Truncamiento del temporal')
        for k in ('prior-order', 'both-eio'):
            row = flow[k]
            require('tmp' in row['before'] and 'tmp' not in row['after'] and 'unlink' in row['trace'] and
                    row['trace'].count('(INJECTED)') == 1 and row['stdout'] ==
                    (PRIOR if k == 'both-eio' else 'Err(Failure.Order)\n'), k)
        require('O_WRONLY' not in flow['prior-order']['trace'], 'Borrado sin apertura')
        for occupied in ('0', '1'):
            key = 'truncated-'+occupied
            require('Kind.Truncated' in flow[key]['stdout'] and 'Field.Padding' in flow[key]['stdout'] and
                    flow[key+'-denied']['stdout'] == DENIED and
                    len(bytes.fromhex(flow[key+'-denied']['after']['tmp'])) == 28, 'Primera causa')
        for key, needle in [('prior-eio', 'tmp'), ('move-source', 'tmp'), ('move-target', 'dst')]:
            case = flow[key]
            hit, = [s for s in case['trace'].splitlines() if '(INJECTED)' in s]
            require('/'+needle+'"' in hit and 'EIO' in hit and
                    ('statx(' if engine == 'interpreter' else 'newfstatat(') in hit, 'Consulta '+key)
            require(('O_WRONLY' in case['trace'].split(hit)[0]) == key.startswith('move-'), 'Fase '+key)


def extras(data):
    require(set(data) == {'L', 'R'}, 'Revisiones')
    for side in 'LR':
        publication(data[side])
    for name in ('prior-order', 'truncated-0-denied', 'move-source'):
        target = deepcopy(data['R'])
        case = target['engines']['native']['flow'][name]
        if name == 'prior-order':
            case['trace'] = case['trace'].replace('unlink', 'omitido')
        elif name == 'truncated-0-denied':
            case['stdout'] = 'Err(Failure.Data(...))\n'
        else:
            case['trace'] = target['engines']['native']['flow']['prior-eio']['trace']
        try:
            publication(target)
        except ValueError:
            publication(data['R'])
        else:
            raise ValueError('Alteración aceptada en '+name)
    print('64 aperturas, 64 conversiones y tres controles negativos.')


def verify(folder):
    require({p.name for p in folder.iterdir()} == {'SHA256SUMS', 'compiler.json.gz', 'files.json.gz', 'calls.json.gz'}
            and not any(p.is_symlink() for p in folder.iterdir()), 'Archivos de D')
    index = ''.join(f'{digest(p.read_bytes())}  {p.name}\n' for p in sorted(folder.glob('*.gz')))
    require((folder/'SHA256SUMS').read_text() == index, 'Índice de D')
    for path, commit in [(folder/'calls.json.gz', '1e4c71ebaef1b3a85bda903196bee328844f893e'),
                         (HERE/'observations.json.gz', '5e96937c7be297e83bd783bff2f59aefcb6bda2f')]:
        name = ('evidence/' if path.parent != HERE else '') + path.name
        require(path.read_bytes() == git('cat-file', 'blob', commit+':Nexo.Image/migration/review/'+name), name)
    left, right, extra = [json.loads(gzip.decompress(path.read_bytes())) for path in
                          (MIGRATION/'evidence/compiler.json.gz', folder/'compiler.json.gz', folder/'files.json.gz')]
    for s in 'LR':
        reports(s, left[s], right[s])
    effects(right)
    extras(extra)
    diagnostic(HERE/'observations.json.gz')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path, nargs='?')
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    published()
    if args.save:
        save(args.save.resolve(), args.evidence.resolve())
    if args.evidence:
        verify(args.evidence.resolve())
