"""Alteraciones reencadenadas sobre una copia desechable del corte de construcción."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path
import re
import shutil
import tempfile

import verify_correction as a

v = a.v


def write(path, item):
    path.write_text(json.dumps(item, sort_keys=True, indent=2, ensure_ascii=False) + '\n')


def alter(folder, owner):
    a.audit(folder, owner)
    exact = folder
    rejected = []
    with tempfile.TemporaryDirectory() as temp:
        copy = Path(temp) / 'copy'
        shutil.copytree(exact, copy)
        manifest = copy / 'SHA256SUMS'

        def reject(test, *files):
            assert all(v.digest(exact / k) != v.digest(copy / k) for k in files), test
            manifest.write_text(v.sums(copy))
            assert manifest.read_text() == v.sums(copy)
            try:
                a.audit(copy, owner, full=False)
            except AssertionError:
                rejected.append(test)
            else:
                raise AssertionError('Alteración admitida ' + test)
            for k in files:
                shutil.copyfile(exact / k, copy / k)
            shutil.copyfile(exact / 'SHA256SUMS', manifest)

        def rewrite(series, change=None):
            key = series + '.jsonl'
            seal = v.seal(v.digest(copy / 'system.json'), series)
            records = [json.loads(line) for line in (exact / key).read_text().splitlines()]
            if change:
                change(records)
            with (copy / key).open('w') as out:
                for row in records:
                    del row['seal']
                    seal = v.seal(seal, row)
                    print(json.dumps(dict(row, seal=seal), separators=(',', ':'), sort_keys=True), file=out)
            return key

        def field(test, path, fields, transform):
            record = v.read(copy / path)
            current = record
            for key in fields[:-1]:
                current = current[key]
            current[fields[-1]] = transform(current[fields[-1]])
            write(copy / path, record)
            changed = [path]
            if path == 'system.json':
                changed.extend([rewrite('main'), rewrite('repeat')])
            reject(test, *changed)

        for key in ['origin', 'correction', 'bank', 'preparation', 'target', 'seed', 'rounds', 'warm']:
            field(key, 'system.json', [key], lambda old: old + 1 if type(old) is int else '0' * 40)
        for key in ['input_sha', 'output_sha', 'limits']:
            field(key, 'selection.json', ['inicio.D-P', key], lambda x: '0' * 64 if isinstance(x, str) else [0] * 5)
        for key, value in [('steps', -1), ('fnv', -1), ('probe', -1), ('round', 8),
                           ('ns', 249999999), ('calls', 0), ('rss', 0), ('idle', 0), ('empty', 0),
                           ('position', 2), ('control', [])]:
            def change(items):
                items[0]['samples'][0][key] = value
            reject(key, rewrite('main', change))

        def reverse(items):
            items[0]['order'].reverse()
            items[0]['samples'].reverse()
            for i, item in enumerate(items[0]['samples']):
                item['position'] = i

        def exchange(items):
            for group in items:
                for i, row in enumerate(group['samples']):
                    label, version, compiler = row['variant']
                    row['variant'] = group['order'][i] = label + ('K' if version == 'O' else 'O') + compiler

        def remove_family(items):
            for group in items:
                group['order'] = [v for v in group['order'] if v[0] == 'L']
                group['samples'] = [row for row in group['samples'] if row['variant'][0] == 'L']

        for title, op in [('orden', reverse), ('cambio O/K', exchange), ('quitar R', remove_family),
                          ('duplicar', lambda groups: groups[0]['samples'].append(deepcopy(groups[0]['samples'][0]))),
                          ('omitir', lambda groups: groups[0]['samples'].pop())]:
            reject(title, rewrite('main', op))
        quiet = set(a.selection()) - {row[0] for row in v.read(copy / 'alerts.json')['time']}
        omit = sorted(quiet or a.selection())[0]
        reject('réplica obligatoria', rewrite('repeat', lambda records: records.__setitem__(
            slice(None), [g for g in records if g['key'] != omit])))
        prefix = 'preparation/K/report/'
        for label, name, key, transform in [
            ('fuente', 'A/sources.json', ['engine.n'], lambda x: '0' * 64),
            ('binario', 'B/init-build.json', ['classic/worker'], lambda x: '0' * 64),
            ('liberación', 'B/extra.json', ['cases', 1, 'freed'], lambda x: x - 1),
            ('lock', 'A/locks.json', [3, 'status'], lambda x: 0),
            ('privacidad', 'B/privacy/engine.reader.InitReader.json', ['rc'], lambda x: 0),
            ('apertura', 'A/io.json', ['archivos.d.zlib.P.dynamic.nexo.-', 'opens'], lambda x: x - 1),
            ('inyección', 'B/files.json', ['renaming', 'inject'], lambda x: []),
            ('centinela', 'B/files.json', ['part-exists', 'part'], lambda x: None),
            ('error primario', 'B/files.json', ['delete-failed', 'stderr'], lambda x: 'error al borrar'),
        ]:
            field(label, prefix + name, key, transform)
        name = prefix + 'A/traces/extra.json.gz'
        traces = json.loads(gzip.decompress((copy / name).read_bytes()))
        key = next(k for k in traces if k.startswith('extra-D0!'))
        traces[key], n = re.subn(r'munmap\(0x[0-9a-f]+, 69632\)', 'munmap(0x1, 69632)', traces[key], count=1)
        assert n == 1
        (copy / name).write_bytes(gzip.compress(json.dumps(traces, sort_keys=True).encode(), mtime=0))
        metadata = prefix + 'A/extra.json'
        row = v.read(copy / metadata)
        row['traces'][key] = v.sha(traces[key].encode())
        write(copy / metadata, row)
        reject('dirección y huella de la traza', name, metadata)
        field('fallo histórico', 'preparation/history/migration.json', ['verdict', 'blocks'], lambda x: [])
        field('perfil', 'profiles/index.json', ['inicio.D-create.LOA', 'stats', 'calls'], lambda x: x + 1)
        field('exceso inventado', 'alerts.json', ['time'], lambda x: x + [['inventado']])
        field('dictamen', 'decision.json', ['time_gate'], lambda x: 'sin verificación')
        change = 'ratios.tsv'
        content = (copy / change).read_text()
        assert '\tRKA\tLOA\t' in content
        (copy / change).write_text(content.replace('\tRKA\tLOA\t', '\tRKA\tLKA\t', 1))
        reject('clásico de referencia', change)
        for page in ['summary.tsv', 'ratios.tsv', 'memory.tsv', 'positions.tsv']:
            (copy / page).write_text((copy / page).read_text() + 'extra\n')
            reject(page, page)
        a.audit(copy, owner)
    return rejected


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--owner', choices=a.SEEDS, required=True)
    args = p.parse_args()
    refused = alter(args.folder.resolve(), args.owner)
    print(len(refused), 'alteraciones rechazadas y copia restaurada')
    print(', '.join(refused))
