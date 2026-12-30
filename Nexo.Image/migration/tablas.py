"""Reconstruye las tablas de lectura a partir de las muestras, tras la auditoría completa."""
import argparse
from collections import Counter
from pathlib import Path

from analysis import CPU, RAM, SETS
from audit import verify
from origin import read, require

BEGIN = '<!-- TABLAS DESDE LAS MUESTRAS -->'
END = '<!-- FIN DE LAS TABLAS -->'


def number(v, places=2, delta=False):
    if v is None:
        return '—'
    n = round(v, places)
    sign = '+' if delta and n > 0 else ''
    return sign+f'{n:.{places}f}'.replace('.', ',')


def relative(info):
    value = info['quotient'].get('median')
    return number(100*(value-1) if value is not None else None, 2, True)


def overview(report, n, active, owner):
    tests, signs = report['groups'], report['signs']
    lines = [
        f'### Coste de CPU observado por {owner}',
        '',
        'Las dos columnas de tiempo dan la mediana de CPU exterior por operación a n. '
        'Los cambios porcentuales son la mediana de los cocientes de cada pareja menos uno, '
        'en cada escala. Un valor positivo significa mayor coste a la derecha. '
        'La señal exige que los dos relojes superen los controles de las dos mitades y del '
        'conjunto, en ambas escalas. El guion largo indica que falta evidencia.',
        '',
        '| Trabajo | n | Izquierda, ns/op | Derecha, ns/op | Cambio a n, % | Cambio a 2n, % | Señal |',
        '|---|---:|---:|---:|---:|---:|---|',
    ]
    label = {-1: 'menor', 0: '—', 1: 'mayor'}
    for key in active:
        first, twice = tests[key]['all']
        left, right = [number(first[s]['stats'][CPU[0]]['median']) for s in 'LR']
        one, two = [relative(entry['pairs'][CPU[0]]) for entry in (first, twice)]
        lines.append(f"| {key} | {n[key]['n']} | {left} | {right} | {one} | {two} | {label[signs[key][CPU[0]]]} |")
    lines += [
        '',
        f'### Memoria observada por {owner}',
        '',
        'Las dos primeras columnas numéricas dan las medianas del pico residente absoluto de '
        'cada hijo a n. Las otras cuatro son medianas de las diferencias entre los lados '
        'de cada pareja a n. Miden páginas anónimas en preparación, primer uso, control de '
        'deriva y lote. Todas las cifras están en KiB. La última columna indica qué magnitudes '
        'superan los controles y el margen combinado en ambas escalas y mitades. '
        'El pico incluye el arranque del proceso.',
        '',
        '| Trabajo | Pico izquierdo | Pico derecho | P−B | W−P | S−E | F−S | Señal |',
        '|---|---:|---:|---:|---:|---:|---:|---|',
    ]
    for key in active:
        entry = tests[key]['all'][0]
        peaks = [number(entry[s]['stats']['peak_KiB']['median'], 0) for s in 'LR']
        deltas = [number(entry['pairs'][metric]['difference']['median'], 0, True) for metric in RAM[:-1]]
        signal = ', '.join(f"{'pico' if m == 'peak_KiB' else m[:-4]} {label[signs[key][m]]}"
                           for m in RAM if signs[key][m])
        lines.append('| '+' | '.join([key, *peaks, *deltas, signal or '—'])+' |')
    lines += [
        '',
        '### Grupos con incertidumbre',
        '',
        'Cada trabajo aporta dos grupos por fila, uno por escala. Las causas pueden coincidir. '
        'Se cuenta un grupo cuando alguno de los lados o relojes activa el control. '
        'La base dominante afecta a la atribución del pico. La señal puede faltar también '
        'por insuficiente concordancia de signos.',
        '',
        '| Tramo | Grupos | Con objeción de CPU | Causas de CPU | RAM sin control de páginas o con intercambio | Base dominante |',
        '|---|---:|---:|---|---:|---:|',
    ]
    for half, text in zip(SETS, ('Primera mitad', 'Segunda mitad', 'Conjunto'), strict=True):
        entries = [e for key in active for e in tests[key][half]]
        causes = [set().union(*(entry['pairs'][m]['reasons'] for m in CPU)) for entry in entries]
        counts = Counter(k for row in causes for k in row)
        detail = ', '.join(f'{s} ({counts[s]})' for s in sorted(counts)) or '—'
        ncpu = sum(bool(row) for row in causes)
        nram = sum(bool(entry['L']['ram'] or entry['R']['ram']) for entry in entries)
        base = sum(entry['L']['base_dominates'] or entry['R']['base_dominates'] for entry in entries)
        lines.append(f'| {text} | {len(entries)} | {ncpu} | {detail} | {nram} | {base} |')
    return '\n'.join(lines)


def why(report):
    notes = {}
    for name, test in report['groups'].items():
        for half in SETS:
            for entry in test[half]:
                for metric, record in entry['pairs'].items():
                    for trigger in record['investigate']:
                        notes.setdefault(trigger, {}).setdefault(name, []).append(
                            (half, entry['scale'], metric, relative(record), record['difference']['median'],
                             record['margin'], record['reasons']))
    for reason, cases in notes.items():
        print(reason, sum(len(c) for c in cases.values()), *cases)
        for name, records in cases.items():
            for info in records:
                print(name, *info)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('document', type=Path)
    p.add_argument('--owner', choices=['C', 'D'], default='C')
    p.add_argument('--insert', action='store_true')
    p.add_argument('--why', action='store_true')
    args = p.parse_args()
    _, rows, report = verify(args.folder, args.owner)
    data = read(args.folder/'calendar.json')
    table = overview(report, data['calibration'], rows[0]['active'], args.owner)
    prior = args.document.read_text()
    require(prior.count(BEGIN) == prior.count(END) == 1 and prior.index(BEGIN) < prior.index(END),
            'Falta el bloque de tablas')
    updated = prior.split(BEGIN)[0]+BEGIN+'\n\n'+table+'\n\n'+END+prior.split(END)[1]
    if args.insert:
        args.document.write_text(updated)
    require(args.document.read_text() == updated, 'Cifra tabulada incorrecta')
    if args.why:
        why(report)


if __name__ == '__main__':
    main()
