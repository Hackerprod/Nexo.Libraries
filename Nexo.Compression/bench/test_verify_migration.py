"""Alteraciones deliberadas de la comparación, solo sobre una copia privada."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile

import verify_migration as v


def write(path, item):
    path.write_text(json.dumps(item, indent=2, sort_keys=True, ensure_ascii=False) + '\n')


def change(path, key, transform):
    obj = v.read(path)
    cursor = obj
    for field in key[:-1]:
        cursor = cursor[field]
    cursor[key[-1]] = transform(cursor[key[-1]])
    write(path, obj)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--owner', choices=v.SEEDS, required=True)
    args = p.parse_args()
    exact = args.folder.resolve()
    v.audit(exact, args.owner)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / 'altered'
        shutil.copytree(exact, folder)
        manifest = folder / 'SHA256SUMS'
        rejected = []

        def test(name, path, action):
            action(path)
            assert v.digest(path) != v.digest(exact / path.relative_to(folder)), name
            manifest.write_text(v.sums(folder))
            assert manifest.read_text() == v.sums(folder)
            try:
                v.audit(folder, args.owner, full=False)
            except AssertionError:
                rejected.append(name)
            else:
                raise AssertionError('Alteración aceptada, ' + name)
            shutil.copyfile(exact / path.relative_to(folder), path)
            shutil.copyfile(exact / 'SHA256SUMS', manifest)

        for label, filename, path in [
            ('revisión', 'system.json', ['product']),
            ('banco', 'system.json', ['bank']),
            ('fuente', 'A/sources.json', ['engine.n']),
            ('binario', 'B/binaries.json', ['bin/consumer']),
            ('entrada', 'selection.json', ['inicio.D-P', 'input_sha']),
            ('salida', 'selection.json', ['inicio.D-P', 'output_sha']),
            ('límite', 'selection.json', ['conocido.c.raw.R.-.nexo.0', 'limits', 0]),
            ('duración mínima', 'system.json', ['target']),
            ('semilla', 'system.json', ['seed']),
            ('control negativo', 'system.json', ['inputs', 'B', 'captures']),
        ]:
            test(label, folder / filename, lambda target: change(target, path, lambda x: x + 1
                                                                 if type(x) is int else '0' * 64))
        original = [json.loads(line) for line in (exact / 'main.jsonl').read_text().splitlines()]
        for label, prefix, field, value in [
            ('paso', 'inicio.', 'steps', -1),
            ('huella', 'flujo', 'fnv', -1),
            ('acumulador', 'memoria.', 'probe', -1),
            ('ronda', 'flujo', 'round', 9),
            ('tiempo', 'memoria.', 'ns', 249999999),
            ('operaciones', 'inicio.', 'calls', 0),
            ('RSS', 'conocido.', 'rss', 0),
            ('control', 'conocido.', 'idle', 0),
            ('aperturas', 'archivos.', 'opens', 0),
            ('orden', 'inicio.', None, None),
            ('ausente', 'inicio.', None, None),
            ('duplicado', 'ejemplo.', None, None),
            ('hijo', 'ejemplo.', 'children', [[1, 1]]),
        ]:
            def corrupt(path):
                # Volver a encadenar incluso el registro alterado. La objeción debe
                # proceder de la reconstrucción del caso, el orden o el resultado.
                head = v.seal(v.digest(folder / 'system.json'), 'main')
                changed = False
                with path.open('w') as file:
                    for before in original:
                        item = deepcopy(before)
                        item.pop('seal')
                        if not changed and item['key'].startswith(prefix):
                            changed = True
                            if label == 'orden':
                                item['pairs'].reverse()
                            elif label == 'ausente':
                                item['pairs'].pop()
                            elif label == 'duplicado':
                                item['pairs'].append(deepcopy(item['pairs'][0]))
                            else:
                                item['pairs'][0][field] = value
                        head = v.seal(head, item)
                        print(json.dumps(dict(item, seal=head), separators=(',', ':'), sort_keys=True),
                              file=file)
                assert changed
            test(label, folder / 'main.jsonl', corrupt)
        test('réplica', folder / 'alerts.json',
             lambda path: change(path, ['time'], lambda rows: rows + [['inventada']]))
        for name in ('summary.tsv', 'ratios.tsv', 'growth.tsv'):
            test(name, folder / name, lambda path: path.write_text(path.read_text() + 'extra\n'))
        v.audit(folder, args.owner)
        print(len(rejected), 'alteraciones rechazadas y copia restaurada')
        print(', '.join(rejected))


if __name__ == '__main__':
    main()
