"""Reconstrucción sin ejecutar los hijos, pruebas adversas y contraste independiente."""
import argparse
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess as sp

import analysis
import bank
from jobs import (ALL, CLOCKS, FIELDS, IMAGE, JOBS, MARKS, PAGE, calendar, calibration, formats,
                  plan, subset)
from origin import (BINARIES, FLAGS, HERE, QOI, THREADS, digest, git, line, read, require, signature,
                    tree, write)
from sample import equal, identity, validate

RAW = ('environment.json', 'controls.json', 'status.json')
UNITS = ('pilot', 'series')


def sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)


def check_builds(env):
    bank.compare_sources(env['builds'], env['contrast'], env['active'])
    data = {}
    oracle = read(IMAGE/'codecs/bench/oracle.json')
    for key, job in formats.JOBS.items():
        record = oracle['jobs'][key]
        data[job.path] = record['source']
        data['l.bin' if key == 'l' else job.base+('.bin' if job.write else '.raw')] = record['output']
    for side, build in env['builds'].items():
        equal(data, build['data'], 'Huellas de entrada')
        require(build['qoi'] == QOI and sha(build['source']), 'Metadatos de fuentes')
        tools = build['tools']
        compiler = tools['compiler']
        info = compiler['version']
        version = '0.9.0' if info['revision'] == INITIAL else '0.10.0'
        require(info == dict(version=version, revision=info['revision'], dirty=False) and
                compiler['binary'] == BINARIES[info['revision']], 'Revisión')
        require(tools['flags'] == [*FLAGS, '<raíz>=project'] and
                tools['host']['python']['version'].startswith('Python 3.12.14') and
                '14.2.0' in tools['host']['gcc']['version'], 'Herramientas')
        for name in ('std', 'rt'):
            require(len(compiler[name]) > 1 and all(sha(v) for v in compiler[name].values()), name)
        targets = {'launch', 'launch.c', 'Q', *(k+s for k in 'ATF' for s in ('', '.c', '.s'))}
        require(build['binaries'].keys() == targets and all(sha(h) for h in build['binaries'].values()),
                'Artefactos')
        for k, length in zip('ATF', (8, 5, 2), strict=True):
            regions = build['inspection'][k]['regions']
            require(len(regions) == length and all(sha(part['hash']) for segments in regions.values()
                                                   for part in segments), 'Bucles')
        for name, (before, after) in build['delta'].items():
            require(build['instrument'][name] == after and sha(before), name)
    return True


def read_rows(folder):
    path = folder/'rows.jsonl.gz'
    raw = gzip.decompress(path.read_bytes()) if path.exists() else (folder/'rows.jsonl').read_bytes()
    rows = list(map(json.loads, raw.splitlines()))
    require(b''.join(map(line, rows)) == raw, 'Registros incompletos o no canónicos')
    return rows, sha256(raw).hexdigest()


def verify_phase(folder, schedule, choice, owner, pilot):
    env, controls, status = [read(folder/k) for k in RAW]
    rows, content = read_rows(folder)
    require(status['complete'] is True and status['total'] == len(schedule) == len(rows) and
            status['series'] == signature(env) and status['sha256'] == content, 'Cierre de serie')
    require(env['owner'] == owner and env['pilot'] is pilot and env['controls'] == signature(controls)
            and env['calendar'] == signature(choice) and env['schedule'] == signature(schedule),
            'Serie o calendario')
    require(set(controls) == set(env['active']) and re.fullmatch('[0-9a-f]{32}', env['id']), 'Controles')
    equal(bank.runner(env['runner']['commit']), env['runner'], 'Instrumentos')
    check_builds(env)
    if choice:
        commit = env['published']
        require(git('rev-parse', '--verify', commit+'^{commit}') == commit, 'Publicación')
        blob = sp.check_output(['git', 'cat-file', 'blob',
               f"{commit}:Nexo.Image/migration-66/results/{env['contrast']}/calendar.json"], cwd=HERE)
        require(blob == line(choice), 'Calendario publicado')
    host = env['machine']
    require(host['cpu'] != host['coordinator'] and all(host[k] in host['available'] for k in
            ('cpu', 'coordinator')) and host['quota'] and host['ram'] and host['page'] > 0 and
            host['flags'] and host['model'] and host['boot'] and host['python'] == '3.12.14', 'Entorno')
    equal(host['env'], dict({k: '1' for k in THREADS}, LD_PRELOAD=None), 'Concurrencia')
    previous = status['start']
    failures = {}
    for attempt in status['attempts']:
        i = attempt['index']
        require(0 <= i < len(rows) and attempt['error'] and attempt['row']['series'] == status['series']
                and attempt['row']['index'] == i, 'Intento incompleto')
        failures.setdefault(i, []).append(attempt)
    for row, item in zip(rows, schedule, strict=True):
        for failure in failures.get(item['index'], []):
            require(previous <= failure['row'].get('start', previous) <= failure['end'], 'Orden de intentos')
            previous = failure['end']
        frozen = identity(item, status['series'], env['builds'])
        control = controls[item['key']][str(item['cycles'])]
        previous = validate(row, frozen, control, host, previous)
    require(previous <= status['end'], 'Cierre')
    return env, controls, rows, status


def pack(path, content):
    with path.open('wb') as file:
        with gzip.GzipFile(filename='', mode='wb', fileobj=file, mtime=0) as output:
            output.write(content)


def record(folder, target, unit):
    result = target/unit
    result.mkdir()
    for name in RAW:
        (result/name).write_bytes((folder/name).read_bytes())
    rows, _ = read_rows(folder)
    pack(result/'rows.jsonl.gz', b''.join(map(line, rows)))


def index(folder):
    files = sorted(p for p in folder.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
    return ''.join(f'{digest(p)}  {p.relative_to(folder)}\n' for p in files)


def check_files(folder, pilot):
    names = {'calendar.json', 'SHA256SUMS'}
    for unit in UNITS[:1 if pilot else 2]:
        names |= {unit+'/'+k for k in (*RAW, 'rows.jsonl.gz')}
    if not pilot:
        names.add('analysis.json.gz')
    require(not folder.is_symlink() and not any(p.is_symlink() for p in folder.rglob('*')), 'Enlaces')
    require({str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file()} == names, 'Archivos')
    require((folder/'SHA256SUMS').read_text() == index(folder), 'Índice distinto')


def reject(label, action, *args):
    try:
        action(*args)
    except (ValueError, KeyError, TypeError, IndexError):
        return
    raise ValueError('Se aceptó la mutación '+label)


def negative(bundle, calendar_data, report):
    env, controls, rows, status = bundle
    item = calendar_data['plan'][0]
    fixed = identity(item, status['series'], env['builds'])
    reference = controls[item['key']][str(item['cycles'])]
    def check(row):
        validate(row, fixed, reference, env['machine'], status['start'])
    original = rows[0]
    edits = {
        'índice': ('index', 1), 'ejecutable': ('binary', '0'*64),
        'serie': ('series', '0'*64), 'padre': ('parent', 1),
        'PID': ('pid', original['pid']+1), 'reloj': ('clock_id', -1),
        'observación': ('observed_exe', 'otro'), 'protocolo': ('protocol', MARKS[::-1]),
        'señal': ('signals.E.signal', 'S\n'), 'acuse': ('signals.A.reply', ''),
        'tamaño del acuse': ('signals.S.sent', 1), 'espera': ('signals.E.ack', original['signals']['E']['wall_out']),
        'reloj interior': ('observed.cpu_end', original['signals']['F']['cpu_in']+1),
        'pared interior': ('observed.wall_start', original['signals']['S']['ack']-1),
        'resolución': ('resolution', 0), 'intercambio negativo': ('signals.F.KiB.Swap', -1),
        'plazo real': ('end', original['start']+(original['seconds']+1)*10**9),
        'plazo declarado': ('seconds', 99), 'suma': ('observed.sum', original['observed']['sum']+1),
        'capacidad': ('observed.out_cap', original['observed']['out_cap']+1),
        'CPU decreciente': ('signals.P.cpu_out', 0), 'redirección': ('args', []),
        'fin del proceso': ('exit', 1), 'volcado': ('dumps', {}),
    }
    for name, (key, value) in edits.items():
        check(original)
        row = deepcopy(original)
        parts = key.split('.')
        target = row
        for k in parts[:-1]:
            target = target[k]
        target[parts[-1]] = value
        if key.startswith('observed.'):
            fields = ('cycles', *CLOCKS, *FIELDS[row['key'][0]])
            row['stdout'] = ' '.join(str(row['observed'][f]) for f in fields)+'\n'
        reject(name, check, row)
        check(original)
    def order(records):
        equal([r['index'] for r in records], list(range(len(rows))), 'Orden')
    for damaged in [rows[:-1], [rows[1], *rows[1:]], [rows[1], rows[0], *rows[2:]]]:
        order(rows)
        reject('orden', order, damaged)
        order(rows)
    for location, field in [(('tools', 'compiler', 'version'), 'revision'), (('data',), 'a.bin')]:
        mixed = deepcopy(env)
        base = mixed['builds']['R']
        for part in location:
            base = base[part]
        base[field] = '0'*64
        reject('versión o dato', check_builds, mixed)
        check_builds(env)
    bad = deepcopy(calendar_data)
    bad['plan'][0]['cycles'] += 1
    reject('calendario', equal, calendar_data, bad, 'Calibración')
    bad = deepcopy(report)
    bad['groups'][item['key']]['all'][0]['L']['stats']['cpu_ns']['median'] += 1
    reject('tabla', equal, report, bad, 'Informe')
    reject('réplica', independent, bundle, bundle)
    # Una lectura válida puede repetirse. La duración nula queda en la serie.
    sample = next(r for r in rows if r['round'] == 2)
    key = sample['key']
    rows2 = rows.copy()
    x = rows2[sample['index']] = deepcopy(sample)
    x['observed']['cpu_end'] = x['observed']['cpu_start']
    fields = ('cycles', *CLOCKS, *FIELDS[key[0]])
    x['stdout'] = ' '.join(str(x['observed'][f]) for f in fields)+'\n'
    frozen = identity(calendar_data['plan'][x['index']], status['series'], env['builds'])
    validate(x, frozen, controls[key][str(x['cycles'])], env['machine'], status['start'])
    _, checks = analysis.groups(rows2)
    require('duración nula' in checks['all', key, x['side'], x['scale']]['cpu'], 'Nulo')
    rows2 = rows.copy()
    page = PAGE[key[0]][0]
    for row in rows:
        if row['round'] < 2 or row['key'] != page or row['side'] != 'L':
            continue
        x = rows2[row['index']] = deepcopy(row)
        x['signals']['P']['KiB'] = x['signals']['B']['KiB'].copy()
        x['signals']['S']['KiB'] = dict(x['signals']['E']['KiB'], Anonymous=0)
    _, checks = analysis.groups(rows2)
    require(all('páginas' in checks['all', key, 'L', s]['ram'] and
                checks['all', page, 'L', s]['margin'] > 64 for s in (1, 2)), 'Páginas o deriva')


def independent(first, second):
    left, right = first[0], second[0]
    require({left['owner'], right['owner']} == {'C', 'D'} and left['id'] != right['id'], 'Ejecutores')
    for field in ('contrast', 'active', 'calendar', 'schedule'):
        equal(left[field], right[field], field)
    for side in 'LR':
        for key in ('source', 'tools', 'instrument', 'data', 'delta'):
            equal(left['builds'][side][key], right['builds'][side][key], key)
    equal(first[1], second[1], 'Controles de los ejecutores')
    def signatures(rows):
        return {(r['pid'], r['utc'], r['start'], r['signals']['S']['cpu_out']) for r in rows}
    require(not signatures(first[2]) & signatures(second[2]), 'Observaciones reutilizadas')


def verify(folder, owner, *, publish=None, pilot=False, calendar_path=None):
    if publish:
        publish.mkdir(parents=True)
    else:
        check_files(folder, pilot)
    active = subset(read(folder/'pilot/environment.json')['active'])
    initial = verify_phase(folder/'pilot', plan(active), None, owner, True)
    derived = calendar(active, calibration(initial[2], active))
    if publish:
        data = read(calendar_path) if calendar_path else derived
        write(publish/'calendar.json', data)
        record(folder/'pilot', publish, 'pilot')
    else:
        data = read(folder/'calendar.json')
    equal(calendar(active, data['calibration']), data, 'Calendario reproducido')
    if owner == 'C':
        equal(derived, data, 'Calibración de C')
    elif not publish or calendar_path:
        require(data['selected'] == active, 'Controles de D')
    print('Pilotos', len(initial[2]), 'calendario', data['sha256'])
    report = series = None
    if not pilot:
        series = verify_phase(folder/'series', data['plan'], data, owner, False)
        for key in ('owner', 'contrast', 'active', 'builds', 'machine', 'runner'):
            equal(initial[0][key], series[0][key], ('Cambió tras calibrar', key))
        require(initial[3]['end'] <= series[3]['start'], 'Solapamiento con los pilotos')
        report = analysis.summarize(series[2], active)
        negative(series, data, report)
        if publish:
            pack(publish/'analysis.json.gz', line(report))
            record(folder/'series', publish, 'series')
        else:
            require(gzip.decompress((folder/'analysis.json.gz').read_bytes()) == line(report),
                    'Informe tabulado')
        print('Serie', len(series[2]), 'hijos,', len(active)*6, 'grupos de pares, controles adversos válidos')
    if publish:
        (publish/'SHA256SUMS').write_text(index(publish))
        check_files(publish, pilot)
    return initial, series, report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--owner', choices=['C', 'D'], default='C')
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--publish', type=Path)
    p.add_argument('--calendar', type=Path)
    p.add_argument('--replica', type=Path)
    a = p.parse_args()
    result = verify(a.folder, a.owner, publish=a.publish, pilot=a.pilot, calendar_path=a.calendar)
    if a.replica:
        replica = verify(a.replica, 'D')
        for unit in (0, 1):
            independent(result[unit], replica[unit])
        print(json.dumps(analysis.combine(result[2]['signs'], replica[2]['signs']), indent=2))
