"""Empaqueta informes y pruebas funcionales. Las rutas de la máquina no se publican."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

from audit import pack
from codepaths import inspect
from origin import (BINARIES, HERE, INITIAL, MANIFEST, PRODUCT, REPO, TARGET, TREES,
                    digest, inventory, line, read, require, signature)
from reports import FORMATS, PROJECTS
from probes import EFFECTS, OUTPUT, effects
from sample import equal


def read_json(path):
    return json.loads(path.read_bytes())


def clean(folder, data):
    local = read(folder/'local.json')
    replacements = {str(folder): '<lado>', str(REPO): '<repositorio>', str(sys.executable): 'python',
                    str(HERE): 'migration', local['root']: '<nexo>', local['binary']: 'nexo'}
    for n, path in enumerate(os.getenv('LD_LIBRARY_PATH', '').split(':')):
        if path and path.startswith('/'):
            replacements[path] = f'<bibliotecas-{n}>'
    for key in ('QOI_H', 'PHOTO'):
        if key in os.environ:
            replacements[os.environ[key]] = '<'+key+'>'
    text = line(data).decode()
    for name in sorted(replacements, key=len, reverse=True):
        text = text.replace(name, replacements[name])
    require(not any(t in text for t in ('/workspace/', '/home/')), 'Ruta privada en el informe')
    return json.loads(text)


def collect(folder):
    local = read(folder/'local.json')
    tests = {p.name: p.read_text() for p in (folder/'reports').iterdir() if p.is_file()}
    logs = {p.stem: read(p) for p in (folder/'logs').glob('*.json')}
    probes = {p.stem: read(p) for p in (folder/'probes').glob('*.json')}
    costs = {p.parent.name: p.read_text() for p in (folder/'probes').glob('*/costs.json')}
    files = ['core/storage.json', 'core/memory.json', 'core/limits.json',
             'core/corpus.json', 'core/probes.json', 'core/precision.json',
             'corpus/corpus.json', 'external/interop.json', 'space/space.json', 'transport/report.json']
    if read(folder/'sources.json')['commit'] == PRODUCT:
        files.append('publication/report.json')
    outputs = {name: read_json(folder/name) for name in files}
    traces = {p.relative_to(folder).as_posix(): p.read_text()
              for name in ('transport', 'publication') for p in (folder/name).glob('*.log')}
    first = folder/'transport-before-stat/size0.log'
    if first.is_file():
        traces['before/size0.log'] = first.read_text()
    for f in (folder/'publication-before-cleanup').glob('flow-*-source.log'):
        traces['before/'+f.name] = f.read_text()
    calls = [json.loads(r) for r in (folder/'builds.jsonl').read_bytes().splitlines()]
    inputs = [f for section in ('core', 'core/short', 'corpus')
              for f in (folder/section).iterdir() if f.suffix in {'.bin', '.csv', '.jsonl', '.out'}]
    inputs += [folder/'io/fifo.qoi', folder/'io/expected.bin', folder/'io/photo.bmp']
    hashes = {p.relative_to(folder).as_posix(): digest(p) for p in inputs}
    sources = read(folder/'sources.json')
    require(inventory(folder/'source') == sources['files'], 'Exportación')
    return clean(folder, dict(revision=local['revision'], commit=sources['commit'], source=sources['sha256'],
                              manifest=sources, reports=tests, code=inspect(folder), probes=probes, probe_costs=costs,
                              logs=logs, traces=traces, files=hashes,
                              tools=read(folder/'tools.json'), builds=calls, clients=read(folder/'clients.json'),
                              results=outputs, history=read(folder/'history.json') if (folder/'history.json').is_file() else None))


def compare_cases(data):
    def no_clock(v):
        if isinstance(v, list):
            return [no_clock(row) for row in v]
        if isinstance(v, dict):
            return {k: no_clock(x) for k, x in v.items() if k != 'ms'}
        if isinstance(v, str):
            return re.sub(r'^2 [1-9][0-9]* 1184 4205 4205 0 0(\n?)$', r'2 <ns> 1184 4205 4205 0 0\1', v)
        return v

    result = {}
    for name in ('image', *(k.replace('/', '-') for k in FORMATS)):
        for suffix in ('.test', '.examples'):
            key = name+suffix
            raw = json.loads(data[key])
            require(raw['failed'] == 0 and not raw['errors'] and raw['passed'] == len(raw['tests']), key)
            if name == 'image':
                require(raw['passed'] == (79 if suffix == '.test' else 13), key)
                if suffix == '.test':
                    require(sum(t['name'].startswith('compile_fail ') for t in raw['tests']) == 23, key)
                    job, = [t for t in raw['tests'] if t['name'] == 'TestJob']
                    require(re.fullmatch(r'2 [1-9][0-9]* 1184 4205 4205 0 0\n', job['stdout']), key)
            result[key] = no_clock(raw)
    return result


def one(data):
    rev = data['revision']
    old = rev == INITIAL
    info = data['tools']['compiler']
    inventory_record = data['manifest']
    require(inventory_record['commit'] == data['commit'] and
            signature(inventory_record['files']) == inventory_record['sha256'] == data['source'],
            'Huellas de producto')
    if data['commit'] == PRODUCT:
        require(inventory_record['trees'] == TREES and len(inventory_record['files']) == 613,
                'Identidad histórica de los tres árboles')
    require(info['binary'] == BINARIES[rev] and info['version'] ==
            dict(version='0.9.0', revision=rev, dirty=False), 'Compilador')
    require(all(x['sha256'] == BINARIES[rev] and x['revision'] == rev for x in data['builds']), 'Construcciones')
    results = data['results']
    for name in ('corpus', 'probes', 'precision'):
        expected = read_json(HERE.parent/'tests/transform/results'/(name+'.json'))
        equal(results['core/'+name+'.json'], expected, 'Transformaciones '+name)
    for name, path in [('corpus/corpus.json', 'codecs/tests/corpus.json'),
                       ('external/interop.json', 'codecs/tests/external/interop.json')]:
        equal(results[name], read_json(HERE.parent/path), path)
    storage, transform = results['core/storage.json'], results['core/memory.json']
    require(len(storage) == 13 and len(transform) == 7, 'Espacio del núcleo')
    require([(x['mode'], x['status']) for x in [*storage, *transform] if x['status']] ==
            [('clone_limit', 101), ('control', 101)], 'Testigos de memoria')
    ring = [(x['height'], int(x['stdout'].split()[1])) for x in transform if x['mode'] == 'ring']
    require(ring == [(h, 14343) for h in (64, 256, 1024)], 'Anillo')
    space = results['space/space.json']
    require(len(space['runs']) == 46 and space['sizes'] == '1272 1088 800\n'+'1616 1456\n'*4,
            'Tamaños de estados')
    require(all(sample['swap'] == 0 for row in space['runs'] for sample in row['samples'].values()),
            'Intercambio durante el flujo')
    for summary in space['summary'].values():
        for key in ('M', 'delta'):
            require(abs(summary['512'][key]-summary['8192'][key]) <= 256, 'Memoria de flujo')
    logs = data['logs']
    for group in ('core', 'gate', 'cross', 'external', 'space', 'transport', 'corpus', 'bounds', 'policy'):
        require(logs[group]['verified'] and logs[group]['exit'] == 0, group)
    if old or data['commit'] != PRODUCT:
        require(logs['io']['verified'] and logs['io']['exit'] == 0, 'E/S')
    if data['commit'] == PRODUCT:
        problem = logs['publication']
        require(problem['verified'] and problem['exit'] == 1 and '#88' in problem['stderr'],
                'Se perdió el fallo de publicación de ambas revisiones')
        publication = results['publication/report.json']
        expected = {f'{app}-{engine}-{path}' for app in ('move', 'flow')
                    for engine in ('native', 'interpreter') for path in ('source', 'target')}
        require(set(publication['failures']) == expected and len(publication['cases']) == 20, '#88')
        for tag in expected:
            case = publication['cases'][tag]
            require(case['before']['keep'] == '505249' and
                    case['after']['keep'] != case['before']['keep'] and
                    case['stdout'].startswith('Ok('), tag)
    if data['commit'] == PRODUCT and not old:
        for name in ('core', 'storage', 'gate', 'cross', 'io'):
            rejected = logs[name+'.original']
            require(rejected['verified'] and rejected['exit'] == 1 and
                    'AssertionError' in rejected['stderr'], name)
    require(len(data['clients']) == 15 and len(data['probes']) >= 5, 'Pruebas adicionales')
    require(data['probes']['fields']['native'][0] == '54\n' and
            data['probes']['aligned']['native'][0] == '800\n', 'Campos o alineación')
    for case in ('map', 'match', 'or'):
        raw = json.loads(data['probe_costs'][case])
        conversion = effects(raw, 'Convert', 'maybe' if case == 'or' else 'never')
        require(set(conversion['promises']) == set(EFFECTS.split(', ')) and
                conversion['uses'] == [dict(types='U8', allocates='never')], case)
        if case == 'or':
            require(sorted(error['code'] for error in raw['errors']) ==
                    ['NX-E0412', 'NX-E0413', 'NX-E0415'], 'OrErr')
        else:
            probe = data['probes']['alternatives'][case]
            require(not raw['errors'] and probe['native'] == probe['interpreter'] == [OUTPUT, ''], case)
    flow = results['transport/report.json']['flow']
    require(flow['limit-5-0'] == ('Err(Failure.File(-9299))\n' if old else 'Ok(36)\n') and
            flow['second'] == 'Ok(36)\n' and flow['finish0'] == 'Err(Failure.File(-9299))\n',
            'Publicación')
    return compare_cases(data['reports'])


def verify(data):
    a, b = data['L'], data['R']
    if a['revision'] == INITIAL:
        require(a['commit'] == b['commit'] == PRODUCT and a['source'] == b['source'] == MANIFEST and
                b['revision'] == TARGET and a['history'] and a['logs']['history']['verified'] and
                a['logs']['archives']['verified'], 'Histórico')
    equal(one(a), one(b), 'Pruebas y ejemplos documentales')
    if a['commit'] == b['commit'] == PRODUCT:
        equal(a['results']['publication/report.json']['cases'],
              b['results']['publication/report.json']['cases'], 'Publicación con fallos simulados')
    equal(a['files'], b['files'], 'Insumos o salidas con contenido distinto')
    for part in ('limits', 'memory', 'storage'):
        def answers(side):
            raw = side['results']['core/'+part+'.json']
            return [{k: value for k, value in row.items() if k not in ('user_us', 'system_us', 'rss_KiB')}
                    for row in (raw if isinstance(raw, list) else [raw])]
        equal(answers(a), answers(b), 'Contenido, cuotas y estado de '+part)
    for mode in ('native', 'interpreter'):
        for key in ('bound', 'map', 'match', 'table', 'bits'):
            equal(a['probes']['alternatives'][key][mode], b['probes']['alternatives'][key][mode], key)
    for name in PROJECTS:
        key = (name.replace('/', '-') or 'image')+'.doc'
        equal(a['reports'][key], b['reports'][key], name)
    for key in a['clients']:
        equal(a['clients'][key]['cases'], b['clients'][key]['cases'], key)
    for name in ('official', 'visibility', 'alternatives', 'fields', 'aligned'):
        require(a['probes'][name] and b['probes'][name], name)
    for name in ('aligned', 'fields'):
        equal(a['probes'][name]['source'], b['probes'][name]['source'], name)
    equal(a['results']['space/space.json']['inputs'], b['results']['space/space.json']['inputs'],
          'Entradas de flujo')
    print('Ambos lados del contraste funcional verificados', signature(data))
    if a['commit'] == b['commit'] == PRODUCT:
        print('Incumplimiento comprobado de #88 en ambas revisiones, ocho fallos por lado.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('--save', nargs=2, type=Path)
    a = p.parse_args()
    if a.save:
        report = {k: collect(f.resolve()) for k, f in zip('LR', a.save, strict=True)}
        verify(report)
        pack(a.archive, line(report))
    raw = gzip.decompress(a.archive.read_bytes())
    report = json.loads(raw)
    require(raw == line(report), 'Archivo canónico')
    verify(report)
