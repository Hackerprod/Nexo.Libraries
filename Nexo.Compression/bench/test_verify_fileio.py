"""Alterar una copia privada, volver a encadenar las series y exigir rechazo por aserción."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path
import shutil
import tempfile

import verify_fileio as audit
from admission import guards
v = audit.v


def write(path, record):
    path.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2) + '\n')




def memory_cases(source, owner):
    # Casos aislados en copias reencadenadas. El resto de las 97 claves se conserva.
    key = 'archivos.d.zlib.P.dynamic.nexo.-'
    large = 'ram.c.gzip.Z128.-.nexo.1'
    small = large.replace('128.', '8.')
    rejected = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copyfile(source / 'system.json', folder / 'system.json')
        for product in 'OKVWG':
            path = Path('preparation') / product / 'report/B/io.json'
            (folder / path).parent.mkdir(parents=True)
            shutil.copyfile(source / path, folder / path)
        for flavor in [*audit.MEASURES, 'igualdad', 'escala', 'descuento']:
            head = v.seal(v.digest(folder / 'system.json'), 'main')
            with (folder / 'main.jsonl').open('w') as stream:
                for line in (source / 'main.jsonl').read_text().splitlines():
                    item = json.loads(line)
                    del item['seal']
                    task = item['key']
                    if task in (key, large, small):
                        for record in item['samples']:
                            record.update(rss=2048, idle=1024, empty=384)
                            if task == key:
                                record.update(calls=1, ns=250_000_000)
                                if record['variant'] == 'K':
                                    # Ocho subidas de una página elevan la mediana dos KiB.
                                    if flavor in audit.MEASURES and record['round'] >= 10:
                                        record[flavor] += 4
                                    elif flavor == 'igualdad' and record['round'] >= 11:
                                        record['rss'] += 4
                                    elif flavor == 'descuento':
                                        record.update(rss=2052, idle=1028)
                            if task == large and flavor == 'escala':
                                record['empty'] += 4
                            record['control'][-1] = record['idle']
                    head = v.seal(head, item)
                    print(json.dumps(dict(item, seal=head), sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')), file=stream)
            parsed = audit.parse(folder, owner, 0, sorted(audit.selection()))
            marks = audit.flags_and_tables(parsed, 'main')[0]
            reasons = [tag for tag in marks['rss'] if tag[0] == key]
            enabled = audit.repeat_keys(marks)
            write(folder / 'alerts.json', marks)
            write(folder / 'replica.json', enabled)
            audit.verify_reasons(folder, marks, 'main')
            wrong = deepcopy(marks)
            if flavor in audit.MEASURES:
                assert reasons == [[key, 'K', 'O', flavor]] and key in enabled
                wrong['rss'].remove(reasons[0])
            elif flavor == 'igualdad':
                assert not reasons and key not in enabled
                wrong['rss'].append([key, 'K', 'O', 'rss'])
            elif flavor == 'escala':
                assert large in enabled and small in enabled
                assert [tag for tag in marks['scale'] if tag[0] == large] == [
                    [large, product, small, 'empty'] for product in 'OKVW']
                enabled.remove(small)
            else:
                assert reasons == [[key, 'K', 'O', 'rss'], [key, 'K', 'O', 'idle']]
                assert 2052 - 1028 == 2048 - 1024
                wrong['rss'].remove([key, 'K', 'O', 'rss'])
            write(folder / 'alerts.json', wrong)
            write(folder / 'replica.json', enabled if flavor == 'escala' else audit.repeat_keys(wrong))
            try:
                audit.verify_reasons(folder, marks, 'main')
            except AssertionError:
                rejected.append(flavor)
            else:
                raise AssertionError('Se aceptó una decisión alterada de memoria ' + flavor)
    assert len(rejected) == 6
    print('Alteraciones reencadenadas de memoria rechazadas', rejected)



def negative(source, owner):
    audit.audit(source, owner)
    memory_cases(source, owner)
    rejected = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'changed'
        shutil.copytree(source, root)
        sums = root / 'SHA256SUMS'

        def require(label, *names):
            assert names and all((source / k).read_bytes() != (root / k).read_bytes() for k in names), label
            sums.write_text(v.sums(root))
            assert sums.read_text() == v.sums(root)
            try:
                audit.audit(root, owner, full=False)
            except AssertionError:
                rejected.append(label)
                print('rechazo', label)
            else:
                raise AssertionError(f'Alteración admitida {label}')
            for k in names:
                shutil.copyfile(source / k, root / k)
            shutil.copyfile(source / 'SHA256SUMS', sums)

        def rechain(series, change=None):
            name = series + '.jsonl'
            items = [json.loads(line) for line in (source / name).read_text().splitlines()]
            if change:
                change(items)
            previous = v.seal(v.digest(root / 'system.json'), series)
            with (root / name).open('w') as target:
                for item in items:
                    item.pop('seal', None)
                    previous = v.seal(previous, item)
                    print(json.dumps(dict(item, seal=previous), sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False), file=target)
            return name

        def field(label, name, route, transform):
            data = v.read(root / name)
            item = data
            for k in route[:-1]:
                item = item[k]
            item[route[-1]] = transform(item[route[-1]])
            write(root / name, data)
            changed = [name]
            if name == 'system.json':
                changed.append(rechain('main'))
                if (source / 'repeat.jsonl').stat().st_size:
                    changed.append(rechain('repeat'))
            require(label, *changed)

        for name in ('origin', 'correction', 'candidates', 'bank', 'preparation', 'seed', 'warm',
                     'rounds', 'target', 'samples', 'threshold', 'rss'):
            field('identidad ' + name, 'system.json', [name],
                  lambda x: x + 1 if type(x) is int else ['otro'] if type(x) is list else '0' * len(x))
        field('entorno', 'system.json', ['machine', 'memory_max'], lambda _: '0')
        task = 'archivos.d.zlib.P.dynamic.nexo.-'
        for name in ['input_sha', 'output_sha', 'limits', 'opens', 'copies']:
            field('referencia ' + name, 'selection.json', [task, name],
                  lambda x: x + 1 if type(x) is int else [0] * 5 if type(x) is list else '0' * 64)

        def corrupt(field_name, value, prefix='', variant=None):
            def mutate(items):
                row = next(sample for group in items for sample in group['samples']
                           if group['key'].startswith(prefix) and (not variant or sample['variant'] == variant))
                row[field_name] = value
            return rechain('main', mutate)

        for key, value in [('ns', 249999999), ('calls', 0), ('empty', 0), ('idle', 0), ('rss', 0), ('control', []),
                           ('round', True), ('position', False), ('used', -1), ('made', -1)]:
            require('muestra ' + key, corrupt(key, value))
        for key, value in [('copies', 1), ('copied', 1024), ('opens', 19), ('file', '0' * 64),
                           ('fnv', -1), ('probe', 1)]:
            require('escritor ' + key, corrupt(key, value, task, 'W'))
        require('vistas', corrupt('copies', 1, task, 'V'))
        for key, value in [('children', []), ('control', [1]), ('stdout', ''), ('file', '0' * 64)]:
            require('ejemplo ' + key, corrupt(key, value, 'ejemplo.', 'G'))

        def reverse(items):
            group = items[0]
            group['order'].reverse()
            group['samples'].reverse()
            for i, row in enumerate(group['samples']):
                row['position'] = i

        def exchange(items):
            group = next(k for k in items if k['key'].startswith('ejemplo.'))
            for row in group['samples']:
                variant = row['variant']
                row['variant'] = {'G': 'W', 'W': 'G'}.get(variant, variant)
            group['order'] = [s['variant'] for s in group['samples']]

        for label, change in [('orden', reverse), ('identidad W/G', exchange), ('grupo omitido', lambda s: s.pop()),
                              ('grupo duplicado', lambda s: s.append(deepcopy(s[0]))),
                              ('variante omitida', lambda s: s[0]['samples'].pop())]:
            require(label, rechain('main', change))
        if (source / 'repeat.jsonl').stat().st_size:
            require('réplica omitida', rechain('repeat', lambda s: s.pop()))
        altered = v.read(root / 'replica.json')
        write(root / 'replica.json', altered + ['no.existe'])
        require('claves de réplica', 'replica.json')
        field('aviso inventado', 'alerts.json', ['time'], lambda tags: tags + [[task, 'G', 'K']])
        field('dictamen', 'decision.json', ['time_failures'], lambda tags: tags + [[task, 'G', 'K']])
        area = 'preparation/'
        for label, name, path in [
                ('fuente', 'W/report/B/sources.json', ['bench/nexo/main.n']),
                ('bloqueo', 'G/report/B/sources.json', ['examples/consumer/nexo.lock']),
                ('binario', 'G/report/B/binaries.json', ['bin/nexo-worker']),
                ('captura', 'V/report/B/captures.json', [task, 6]),
                ('aperturas', 'W/report/B/io.json', [task, 'opens']),
                ('reserva', 'G/report/B/delivery.json', ['example', 'counts', 1, 1]),
                ('centinela', 'G/report/B/files.json', ['dst-exists', 'output']),
                ('diagnóstico original', 'O/report/B/files.json', ['delete-failed', 'stderr']),
                ('cierre', 'W/report/B/files.json', ['native-after-close-1', 'rc']),
                ('ejecutable de sonda', 'probes/report/cli.json', ['rename', 'exe'])]:
            field(label, area + name, path, lambda x: -1 if type(x) is int else 'adulterado')
        archive = area + 'probes/report/cases.json.gz'
        for label in ('ejecución', 'marcador', 'código', 'ruta primaria', 'enlace', 'residuo'):
            records = json.loads(gzip.decompress((source / archive).read_bytes()))
            if label == 'ejecución':
                records.pop('native-G-free')
            elif label == 'marcador':
                data = records['interp-G-late-EIO-5']
                data['trace'] = [s.replace('(INJECTED)', '') for s in data['trace']]
            elif label == 'código':
                data = records['native-detail-read-close1-deleteEIO']
                data['stdout'] = data['stdout'].replace('Extract=-9299', 'Extract=-9202')
            elif label == 'ruta primaria':
                data = records['native-G-read-close0-deleteEIO']
                data['stderr'] = data['stderr'].replace(': data', ': out.part')
            elif label == 'enlace':
                data = records['native-G-dangling-out.part']
                data['after']['out'][2] += 1
            else:
                records['interp-G-rename-close0-deleteEACCES']['after']['out.part'] = None
            (root / archive).write_bytes(guards.compressed(records))
            try:
                guards.verify((root / archive).parent)
            except AssertionError:
                pass
            else:
                raise AssertionError('Se aceptó el diagnóstico alterado ' + label)
            require('control de publicación ' + label, archive)
        index = v.read(root / 'profiles/index.json')
        index['perfil inventado'] = {}
        write(root / 'profiles/index.json', index)
        require('perfiles', 'profiles/index.json')
        for name in ('summary.tsv', 'positions.tsv', 'ratios.tsv', 'memory.tsv', 'growth.tsv'):
            with (root / name).open('a') as file:
                file.write('0\n')
            require('tabla ' + name, name)
        assert v.files(source) == v.files(root)
    assert len(set(rejected)) == len(rejected)
    print(len(rejected), 'alteraciones rechazadas')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--owner', choices=audit.SEEDS, required=True)
    args = parser.parse_args()
    negative(args.folder.resolve(strict=True), args.owner)
