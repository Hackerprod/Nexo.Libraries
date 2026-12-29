"""Verificación independiente de las muestras guardadas y las tablas publicadas."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import tempfile

import components
import crosscheck
import repeat_ram
from corpus import DIGESTS
from pilot import CASES as PILOT
from plan import PHASES, REFERENCE, ROUNDS, SEED, TARGET, WARM, plan, source_name
from run import (ARCHIVES, CFLAGS, COLUMNS, HERE, PROGRAMS, REVISION, ROOT, parse_case, read, require,
                 schedule, seal, sha, sink_key, source_hashes, state_id)

PILOT_FIELDS = ('round', 'order', 'key', 'version', 'ns', 'calls', 'read', 'made', 'fnv', 'rss', 'idle')
SHA = re.compile('[a-f0-9]{64}')
RAW = ('system.json', 'corpus.json', 'cases.json', 'samples/events.jsonl', 'samples/identity.json', 'samples/replica.tsv',
       *(f'samples/{phase}.tsv' for phase in PHASES),
       'cross.tsv', 'profile/profile.json', 'profile/capacity.tsv', 'profile/components.tsv', 'pilot.json', 'pilot.tsv')


def records(path, columns, partial=False):
    content = path.read_bytes()
    if partial and not content.endswith(b'\n'):
        content = content[:content.rindex(b'\n')+1]
    require(content.endswith(b'\n'), path, 'registro incompleto')
    table = csv.reader(content.decode().splitlines(), delimiter='\t', quoting=csv.QUOTE_NONE)
    require(next(table) == list(columns), path, 'columnas')
    rows = []
    for i, values in enumerate(table):
        require(len(values) == len(columns), path, i, 'registro incompleto')
        rows.append(values)
    return rows


def numbers(values):
    result = [int(s) for s in values]
    require(all(n >= 0 and str(n) == s for n, s in zip(result, values)), 'entero', values)
    return result


def machine(data):
    require(data['sources'] == source_hashes(), 'Las fuentes difieren de las ensayadas')
    require(data['nexo'] == 'nexo 0.9.0' and data['nexo_ref'] == REVISION and
            re.fullmatch('[0-9a-f]{40}', data['product']), 'revisión de Nexo o del paquete')
    require(data['cpu_binding'] == [data['affinity']] and data['gomaxprocs'] == '1' and
            data['initial_rss_kib'] > 0 and data['cpu'] and data['flags'], 'máquina')
    require((data['seed'], data['target'], data['rounds'], data['warm']) == (SEED, TARGET, ROUNDS, WARM)
            and ROUNDS-WARM >= 7 and TARGET >= 100_000_000, 'protocolo')
    require(data['libs'] == {k: list(v) for k, v in ARCHIVES.items()} and data['cflags'] == CFLAGS and
            'go1.27.5' in data['go'], 'compiladores')
    require(set(data['workers']) == set(PROGRAMS) and all(SHA.fullmatch(v) for v in
            [*data['workers'].values(), data['nexo_sha'], data['gzip_sha']]), 'ejecutables')


def repeated_hash(data, n):
    digest = hashlib.sha256()
    for _ in range(n):
        digest.update(data)
    return digest.hexdigest()


def same(mapping, key, value):
    require(mapping.setdefault(key, value) == value, 'diferencia entre consumidores', key)


def validate_case_table(rows, corpus, plain):
    cases = list(plan())
    require(len(rows) == len(cases) == 2180 and set(rows) == {c.key for c in cases}, 'plan')
    require(set(corpus) == set(DIGESTS), 'corpus')
    for data, sizes in REFERENCE.items():
        names = ('zlib-1-fijo', 'zlib-6', 'libdeflate-1', 'libdeflate-6')
        require([corpus[data][k] for k in names] == sizes, data, 'tamaños raw')
        for engine, level in (('zlib', 11), ('zlib', 6), ('libdeflate', 1), ('libdeflate', 6),
                              ('nexo', 0), ('nexo', 1)):
            row = rows[f'memoria.c.raw.{data}.-.{engine}.{level}']
            require(row['made'] == corpus[data][row['label']], data, row['label'])
        fast = rows[f'memoria.c.raw.{data}.-.nexo.1']
        if data == 'R':
            require(fast['blocks']['types'][0] > 0, data, 'bloques almacenados')
        else:
            limit = 60 if data == 'L' else 5
            require(100 * fast['made'] < limit * len(plain[data]) and fast['blocks']['pairs'] > 0,
                    data, 'eficacia de Fast')
    inputs, outputs, hashes, blocks = {}, {}, {}, {}
    for c in cases:
        row = rows[c.key]
        require(parse_case(row) == c and row['label'] == c.label, c.key, 'configuración')
        data = c.data[0] if c.phase == 'ram' else c.data
        original = plain['L'][:int(data[1:])] if data.startswith('m') else plain[data]
        n = len(original) * c.repeat
        encode = c.operation == 'c'
        length, digest = (row['used'], row['input_sha']) if encode else (row['made'], row['output_sha'])
        size, encoded = (row['made'], row['output_sha']) if encode else (row['used'], row['input_sha'])
        tag = (data, 1 if encode else c.repeat)
        if tag not in hashes:
            hashes[tag] = repeated_hash(original, tag[1])
        require(length == n == row['orig'] and digest == hashes[tag], c.key, 'original')
        require(size == row['compressed'] and size > 0 and SHA.fullmatch(encoded), c.key, 'comprimido')
        require(0 <= row['fnv'] < 2**32 and row['used'] % c.repeat == 0, c.key, 'contadores')
        same(inputs, source_name(c), (row['input_sha'], row['used']//c.repeat))
        if c.mode != 'file':
            require(row['opens'] == row['copies'] == row['copied'] == 0, c.key, 'archivos')
            same(outputs, row['output_sha'], (row['made'], row['fnv']))
        else:
            full_bytes = row['made'] - row['copied']
            require(row['fnv'] == 2166136261 and row['opens'] >= 2 and full_bytes >= 0 and
                    0 <= row['copies'] <= row['opens']-2, c.key, 'archivo')
            if c.engine == 'nexo':
                require(full_bytes == (row['opens']-2-row['copies']) * c.chunk and
                        row['copied'] <= row['copies'] * (c.chunk-1), c.key, 'copia')
            else:
                require(row['opens'] == 2 and row['copies'] == row['copied'] == 0, c.key, 'aperturas')
        if encode and c.engine == 'nexo':
            count = max(1, (n+32767)//32768)
            overhead = (0, 6, 18)[c.fmt]
            require(size <= n + 6*count + overhead, c.key, 'EncodedBound')
            if c.level == 0:
                require(size == n + 5*count + overhead, c.key, 'Store')
        if c.phase == 'ram':
            require(row['blocks'] == {}, c.key, 'serie incremental')
            continue
        b = row['blocks']
        same(blocks, encoded, (size, b))
        require(b['bytes'] == n and 0 <= b['pairs'] <= n//3 and 0 <= b['max_distance'] <= 32768 and
                len(b['types']) == 3 and min(b['types']) >= 0 and sum(b['types']) > 0, c.key, 'bloques')
        if encode and c.engine == 'nexo':
            require(sum(b['types']) == count and b['types'][2] == 0 and (c.level or b['types'][1] == 0),
                    c.key, 'tipos de bloque del escritor')
        if c.phase in ('conocido', 'flujo64', 'flujo4', 'archivos') and c.engine != 'gnu':
            ref = rows[c.key.replace(c.phase + '.', 'memoria.', 1)]
            require(ref['output_sha'] == row['output_sha'], c.key, 'cambio de bytes según el destino')
        if not encode and c.data in corpus and c.variant != 'multi':
            spec = dict(corpus[c.data][c.variant])
            origin = spec.pop('origin')
            require(origin and spec == b, c.key, 'inspección previa')
            if c.variant in ('stored', 'fixed', 'dynamic'):
                kind = ('stored', 'fixed', 'dynamic').index(c.variant)
                require(b['types'][kind] == sum(b['types']), c.key, 'variante')
            else:
                key = c.key.split('.')[2]
                own = rows[f'memoria.c.{key}.{data}.-.nexo.{int(c.variant == "fast")}']
                require(own['output_sha'] == encoded, c.key, 'salida propia')


def validate_trials(base, rows, identity, partial, replica=False):
    trials = defaultdict(list)
    sinks = {}
    for phase in (('replica',) if replica else PHASES):
        path = base/'samples'/f'{phase}.tsv'
        if partial and not path.exists():
            continue
        expected = list(repeat_ram.order()) if replica else schedule(rows, phase)
        values = records(path, COLUMNS, partial)
        require(len(values) == len(expected) or partial and len(values) < len(expected), path, 'recuento')
        for i, fields in enumerate(values):
            require(tuple(fields[:4]) == expected[i], path, i, 'orden de medida')
            require(fields[-1] == seal(identity, fields[:-1]), path, i, 'huella de medida')
            _, r, _, key = fields[:4]
            row = rows[key]
            data = numbers(fields[4:-1])
            ns, calls, used, made, fnv, opens, copies, copied, probe, rss, idle, sn, sc, sr = data
            require(ns >= TARGET and calls > 0 and rss > 0 and idle > 0 and probe < 2**32, key, r, 'medida')
            require(data[2:8] == [row[k] for k in ('used', 'made', 'fnv', 'opens', 'copies', 'copied')],
                    key, r, 'resultado')
            if phase in ('flujo64', 'flujo4'):
                require(sn >= TARGET and sc > 0 and sr > 0, key, r, 'sumidero')
                same(sinks, sink_key(row, r), (sn, sc, sr, made, fnv))
            else:
                require(sn == sc == sr == 0, key, r, 'control inesperado')
            trials[key].append(dict(zip(COLUMNS[4:-1], data)))
        if partial:
            print(phase, len(values), '/', len(expected))
    return trials, len(sinks)


def validate_events(path, rows):
    starts, ends = {}, set()
    for line in path.read_text().splitlines():
        event = json.loads(line)
        phase, offset = event['phase'], event['offset']
        require(phase in PHASES and phase not in ends and 'error' not in event, event)
        if 'start' in event:
            require(phase in starts or offset == 0, event)
            require(offset >= starts.get(phase, (0,))[0], event)
            starts[phase] = offset, datetime.fromisoformat(event['start'])
        else:
            require(phase in starts and datetime.fromisoformat(event['end']) >= starts[phase][1] and
                    offset == len(schedule(rows, phase)), event)
            ends.add(phase)
    require(ends == set(PHASES), 'fases incompletas')


def validate_profile(path, rows, metadata, plain, identity):
    meta = read(path/'profile.json')
    code = (HERE/'profile.n.in').read_text().replace('// @compression', (ROOT/'compression.n').read_text().strip())
    require(meta['root'] == hashlib.sha256(code.encode()).hexdigest() and
            meta['template'] == sha(HERE/'profile.n.in') and meta['script'] == sha(HERE/'components.py') and
            SHA.fullmatch(meta['binary']), 'fuentes del perfil')
    require(meta['identity'] == identity and meta['cpu'] == metadata['affinity'] and
            (meta['seed'], meta['rounds'], meta['target']) == (SEED, ROUNDS, TARGET), 'perfil distinto')
    capacity = records(path/'capacity.tsv', components.CONTROL)
    controls = list(components.controls())
    require(len(controls) == len(capacity), 'pruebas de capacidad')
    for fields, expected in zip(capacity, controls):
        name, data = fields[:2]
        repeat, *values = numbers(fields[2:])
        require((name, data, repeat) == expected, 'control', fields)
        components.verify_control(rows, name, data, repeat, values)
    samples = records(path/'components.tsv', components.SAMPLES)
    jobs = [(r, i, *job) for r in range(ROUNDS) for i, job in enumerate(components.schedule(r))]
    require(len(samples) == len(jobs), 'muestras del perfil')
    times, results = defaultdict(list), {}
    for fields, job in zip(samples, jobs):
        name, data = fields[2:4]
        require((*numbers(fields[:2]), name, data) == job, 'orden del perfil', fields)
        counters = numbers(fields[4:])
        components.verify_sample(rows, plain, name, data, counters)
        if name != 'copy':
            same(results, (name, data), counters[2])
        times[name, data].append(counters[0]/counters[1])
    return times, capacity


def validate_pilot(path, rows, metadata):
    meta = read(path/'pilot.json')
    require((meta['cpu'], meta['seed']) == (metadata['affinity'], SEED), 'piloto')
    before, after = (meta['variants'][k] for k in ('antes', 'despues'))
    require(re.fullmatch('[0-9a-f]{40}', before['revision']) and before['source'].keys() == after['source'].keys()
            and all(SHA.fullmatch(v) for v in before['source'].values()), 'versión previa')
    require(before['main'] == after['main'] == metadata['sources']['bench/nexo/main.n'] and
            after['source'] == {k: v for k, v in metadata['sources'].items()
                                if '/' not in k or k.startswith('engine/')}, 'fuentes del piloto')
    require(after['binary'] == metadata['workers']['nexo-worker'] and SHA.fullmatch(before['binary']),
            'binario del piloto')
    samples = records(path/'pilot.tsv', PILOT_FIELDS)
    times = defaultdict(list)
    i = 0
    for r in range(ROUNDS):
        jobs = [(k, v) for k in PILOT for v in ('antes', 'despues')]
        random.Random(SEED+r).shuffle(jobs)
        for order, (k, v) in enumerate(jobs):
            fields = samples[i]
            require(fields[:4] == [str(r), str(order), k, v], 'orden piloto', i)
            ns, calls, used, made, fnv, rss, idle = numbers(fields[4:])
            require(ns >= TARGET and min(calls, rss, idle) > 0 and
                    [used, made, fnv] == [rows[k][s] for s in ('used', 'made', 'fnv')], k, 'piloto')
            times[k, v].append(ns/calls)
            i += 1
    require(i == len(samples), 'muestras adicionales en el piloto')
    return times


def inspect(base, partial=False):
    metadata, corpus, rows = [read(base/name) for name in ('system.json', 'corpus.json', 'cases.json')]
    machine(metadata)
    plain = components.inputs()
    validate_case_table(rows, corpus, plain)
    identity = state_id(base)
    require(read(base/'samples/identity.json') == identity, 'mezcla de series')
    trials, sinks = validate_trials(base, rows, identity, partial)
    measured = sum(map(len, trials.values()))
    print(len(rows), 'casos,', measured, 'muestras y', sinks, 'controles de sumidero')
    if partial:
        return
    require(measured == len(rows) * ROUNDS, 'muestras incompletas')
    validate_events(base/'samples/events.jsonl', rows)
    replica, _ = validate_trials(base, rows, identity, False, replica=True)
    streams = records(base/'cross.tsv', crosscheck.HEAD)
    expected = list(crosscheck.groups(rows))
    require(len(streams) == len(expected), 'cruces independientes')
    needs = crosscheck.requests(rows, trials)
    sums = {}
    for spec, line in zip(expected, streams):
        digest = spec[0]
        sums[digest] = crosscheck.check_line(rows, plain, *spec, line, needs[digest])
    crosscheck.check_probes(rows, trials, plain, needs, sums)
    print(len(streams), 'flujos comprobados con otros motores')
    pilot = validate_pilot(base, rows, metadata)
    profile, capacity = validate_profile(base/'profile', rows, metadata, plain, identity)
    print('Piloto, capacidades y perfil correctos')
    from report import tables
    return tables(rows, trials, metadata, plain, profile, capacity, pilot, replica)


def manifest(path, files):
    return ''.join(f'{sha(path/name)}  {name}\n' for name in sorted(files))


def publish(base, pilot, out):
    require(not out.exists(), 'El destino debe ser nuevo', out)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        path = Path(temp)/'results'
        for name in RAW:
            (path/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2((pilot if name.startswith('pilot.') else base)/name, path/name)
        derived = inspect(path)
        for name, content in derived.items():
            (path/name).parent.mkdir(exist_ok=True, parents=True)
            (path/name).write_text(content)
        (path/'SHA256SUMS').write_text(manifest(path, [*RAW, *derived]))
        path.rename(out)
    print('Guardado en', out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('base', nargs='?', type=Path, default=HERE/'results')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--progress', action='store_true', help='Comprobar un prefijo durante la medida')
    mode.add_argument('--against', type=Path, help='Comparar la preparación con otra regenerada')
    mode.add_argument('--publish', type=Path, help='Publicar los crudos y calcular las tablas')
    parser.add_argument('--pilot', type=Path, help='Directorio de los datos del piloto')
    args = parser.parse_args()
    base = args.base.resolve()
    if args.progress:
        inspect(base, partial=True)
    elif args.against:
        for name in ('cases.json', 'corpus.json'):
            require(sha(args.against/name) == sha(base/name), 'Diferencia al regenerar', name)
        print('Regeneración idéntica del corpus, bloques, recuentos y huellas')
    elif args.publish:
        require(args.pilot, 'Indicar los datos del piloto mediante --pilot')
        publish(base, args.pilot, args.publish.resolve())
    else:
        expected = inspect(base)
        for name, content in expected.items():
            require((base/name).read_bytes() == content.encode(), 'Tabla desactualizada', name)
        require((base/'SHA256SUMS').read_text() == manifest(base, [*RAW, *expected]), 'SHA256SUMS')
        print(len(expected), 'tablas e informes recalculados, huellas correctas')


if __name__ == '__main__':
    main()
