"""Reproduce los resúmenes y exige correspondencia exacta entre calendario, binarios y observaciones."""

import argparse
from collections import Counter
from copy import deepcopy
import csv
import gzip
from io import StringIO
import json
from pathlib import Path
import re

import analysis
from design import JOBS, METRICS, OUTPUT, PLAN, REVISION, THREADS, digest, manifest, require, schedule, sources
from diagnosis import BASE, FILES, ROUTES
import record


def read(path):
    return json.loads(path.read_text())


def read_rows(path):
    return [json.loads(line) for line in gzip.decompress((path/'records.jsonl.gz').read_bytes()).splitlines()]


def ids(rows):
    return {(x['pid'], x['utc_ns'], x['start_ns'], x['end_ns']) for x in rows}


def independent(left, right):
    require(not ids(left).intersection(ids(right)), 'Repetición de un proceso')
    # Independencia incluso tras alterar nombres, marcas del lanzador y fechas.
    def evidence(row):
        return record.fingerprint([row['signals'], row['stdout'], row['stderr']])
    require(not set(map(evidence, left)).intersection(map(evidence, right)), 'Reutilización de lecturas')


def validate(rows, environment, checks, status):
    entries = list(schedule())
    require(len(rows) == len(ids(rows)) == len(entries), 'Series incompletas o duplicadas')
    require(status['state'] == 'complete' and status['completed'] == len(rows), 'Estado incompleto')
    series = record.fingerprint(environment)
    end = status['start_ns']
    for index, (row, sample) in enumerate(zip(rows, entries, strict=True)):
        require(row['start_ns'] >= end, 'Procesos solapados o fuera de orden')
        record.verify(row, index, sample, series, environment['machine'], checks[''.join(sample[1:3])])
        end = row['end_ns']
    require(end <= status['end_ns'], 'Serie cerrada antes del último hijo')
    for failed in status['attempts']:
        i = failed['index']
        require(tuple(failed['sample']) == entries[i] and failed['error'], 'Intento sin identificar')
    require(Counter(r['engine'] for r in rows) == {'N': 196, 'R': 84, 'O': 126}, 'Motores')


def negative(rows, env, checks, status):
    def reject(action, *args):
        try:
            action(*args)
        except ValueError:
            return
        raise AssertionError('Mutación no rechazada')
    reject(validate, [rows[0], *rows], env, checks, status)
    reject(validate, rows[:-1], env, checks, status)
    for kind in ('duplicate', 'time', 'hash', 'ack'):
        row = deepcopy(rows[0])
        if kind == 'time':
            row['signals']['F']['cpu_in_ns'] = -1
        if kind == 'hash':
            row['dumps']['fs'] = '0'*64
        if kind == 'ack':
            row['signals']['B']['ack_ns'] = row['signals']['P']['ack_ns']+1
        if kind == 'duplicate':
            row = rows[1]
        reject(validate, [row, *rows[1:]], env, checks, status)
    replay = deepcopy(rows)
    for row in replay:
        row.update(series='D', utc_ns=row['utc_ns']+1)
    reject(independent, rows, replay)
    require(analysis.signs([65]*5+[-300], 64) == 1 and analysis.signs([64]*6, 64) == 0
            and analysis.signs([-65]*4+[65]*2, 64) == 0, 'Control de signos')
    for d, valid in [(7290, True), (7289, False), (8910, True), (8911, False)]:
        require(analysis.page_control('R', {'P-B_KiB': {'median': d}})['valid'] == valid, 'Control de páginas')


def hashes(obj):
    require(all(re.fullmatch('[0-9a-f]{64}', v) for v in obj.values()), 'Huella inválida')


def validate_checks(checks):
    require(set(checks) == {k+e for k, j in JOBS.items() for e in j.engines}, 'Controles de píxeles')
    for route, item in checks.items():
        key, engine = route
        stats = item['stats']
        job = JOBS[key]
        require(stats['values'] == job.b*job.pixels and len(stats['count']) == len(stats['max']) == job.b, route)
        limit = int(key in 'kuqz' or engine != 'N' and key in 'aph')
        require(stats['limit'] == limit and max(stats['max']) <= limit, route)
        require(set(item['sums']) == {str(job.n), str(2*job.n)}, route)
        require(set(item['storage']) == set(OUTPUT[4:]) and not item['storage']['reallocated'], route)
        require(set(item['steps']) == ({'step1', 'step2', 'step3', 'step4'} if key == 'h' else set()), route)
        for name, extra in item['steps'].items():
            require(max(extra['max']) <= int(name == 'step4' and engine == 'R'), name)
        wanted = {'s'} if key == 'i' else {'s', 'd', 'l'} if key in 'ph' else {'s', 'd'}
        require(set(item['sha256']) == {phase+x for phase in 'wf' for x in wanted}, route)
        hashes(item['sha256'])
        for name in wanted:
            if key != 'i':
                require(item['sha256']['w'+name] == item['sha256']['f'+name], route)
            if not any(stats['count']) and not any(checks[key+'N']['stats']['count']):
                require(item['sha256'] == checks[key+'N']['sha256'], route)


def diagnosis(report, meta, checks):
    require(report['base'] == BASE and report['revision'] == meta['revision'], 'Referencia de diagnóstico')
    require(report['N'] == meta['sha256']['N'] and set(report['base_sources']) == set(FILES), 'Binarios')
    require(report['adapter'] == meta['sources']['bench/transform/nexo/main.n'], 'Adaptador')
    require(set(report['routes']) == set(ROUTES), 'Control de optimizaciones incompleto')
    for key, entries in report['routes'].items():
        wanted = checks[key+'N']
        n = JOBS[key].n
        require([r['engine'] for r in entries] == ['baseline', 'N', 'N', 'baseline']*3, key)
        for row in entries:
            require(row['sha256'] == wanted['sha256'] and row['result']['inner_ns'] > 0, key)
            require(row['result'] == dict(cycles=n, inner_ns=row['result']['inner_ns'], warm=wanted['warm'],
                                          sum=wanted['sums'][str(n)], **wanted['storage']), key)
            require(row['usage']['peak_KiB'] > 0, key)


def copies(report):
    # Las cifras individuales se conservan sin redondeo. CSV facilita su lectura sin Python.
    results = {}
    for field, table in [('groups', report['groups']), ('contrasts', report['contrasts'])]:
        text = StringIO()
        writer = csv.writer(text, lineterminator='\n')
        writer.writerow(['id', 'engine', 'scale', 'metric', *[f'x{i}' for i in range(1, 7)],
                         'median', 'q1', 'q3', 'mad', 'cpu_uncertain', 'ram_uncertain', 'base_dominates',
                         'margin_KiB', 'uncertain', 'sign', 'accepted', 'ratio'])
        for route, item in sorted(table.items()):
            for name, v in sorted(item.get('stats', item).items()):
                writer.writerow([*route, name, *v['values'], v['median'], v['q1'], v['q3'], v['mad'],
                                 '|'.join(item.get('cpu_uncertain', [])), '|'.join(item.get('ram_uncertain', [])),
                                 item.get('base_dominates', ''), item.get('margin_KiB', v.get('margin', '')),
                                 v.get('uncertain', ''), v.get('sign', ''), v.get('accepted', ''), v.get('ratio', '')])
        results[field+'.csv'] = text.getvalue().encode()
    results['summary.json.gz'] = gzip.compress(json.dumps(report, sort_keys=True, ensure_ascii=False,
                                                         separators=(',', ':')).encode(), mtime=0)
    return results


def checksum(folder):
    return ''.join(f'{digest(p)}  {p.name}\n' for p in sorted(folder.iterdir()) if p.name != 'SHA256SUMS')


def verify(folder, publish=False):
    env, checks, status, meta = [read(folder/name) for name in ('environment.json', 'check.json', 'status.json', 'build.json')]
    require(not env['quick'] and env['owner'] in ('C', 'D'), 'Serie provisional')
    require(env['build'] == digest(folder/'build.json') and env['revision'] == meta['revision'], 'Compilación')
    require(re.fullmatch('[a-f0-9]{40}', env['revision']) and meta['nexo'] == REVISION, 'Revisión')
    require(meta['sources'] == sources() and meta['sha256']['manifest.csv'] == PLAN, 'Fuentes o calendario')
    hashes(meta['sha256'])
    require(set(meta['sha256']) == {'N', 'R', 'O', 'launch', 'nexo.c', 'launch.c', 'manifest.csv', 'check.json'},
            'Faltan binarios')
    require(meta['sha256']['check.json'] == digest(folder/'check.json'), 'Regenerar controles')
    require((folder/'manifest.csv').read_bytes() == manifest(), 'Calendario')
    machine = env['machine']
    require(machine['coordinator'] != machine['cpu'] and env['limit_ns'] == record.LIMIT, 'Afinidad o límite')
    require(all(machine['env'][k] == v for k, v in THREADS.items()), 'Variables de hilos')
    validate_checks(checks)
    rows = read_rows(folder)
    validate(rows, env, checks, status)
    negative(rows, env, checks, status)
    report = analysis.analyze(rows)
    generated = copies(report)
    names = {'environment.json', 'manifest.csv', 'build.json', 'check.json', 'status.json', 'records.jsonl.gz',
             'SHA256SUMS', *generated}
    if (folder/'diagnosis.json').exists():
        names.add('diagnosis.json')
        diagnosis(read(folder/'diagnosis.json'), meta, checks)
    if publish:
        for name, data in generated.items():
            (folder/name).write_bytes(data)
        (folder/'SHA256SUMS').write_text(checksum(folder))
    require(set(p.name for p in folder.iterdir()) == names, 'Inventario incompleto')
    for name, data in generated.items():
        stored = (folder/name).read_bytes()
        if name.endswith('.gz'):
            stored, data = gzip.decompress(stored), gzip.decompress(data)
        require(stored == data, f'Resumen diferente en {name}')
    require((folder/'SHA256SUMS').read_text() == checksum(folder), 'SHA256SUMS')
    print(env['owner'], '406 hijos, 58 grupos, 30 contrastes, mutaciones rechazadas.',
          round((status['end_ns']-status['start_ns'])/1e9, 2), 's.')
    return env, rows, report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--publish', action='store_true', help='Escribe los resúmenes regenerables e índice local')
    p.add_argument('--replica', type=Path, help='Segunda serie para verificar independencia y signos')
    args = p.parse_args()
    env, rows, report = verify(args.folder, args.publish)
    if args.replica:
        other, replica, second = verify(args.replica)
        require(env['owner'] != other['owner'] and env['uuid'] != other['uuid']
                and env['revision'] == other['revision'], 'Identificadores de réplica')
        independent(rows, replica)
        print(json.dumps(analysis.consensus(report, second), indent=2))
