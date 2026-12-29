"""Estadística robusta y presentación de las series verificadas."""

from collections import defaultdict
import csv
from io import StringIO
from statistics import median

from components import JOBS
from corpus import LENGTHS
from pilot import CASES as PILOT
from plan import FORMATS, PHASES, ROUNDS, WARM
from run import HERE, require, sha

MIB = 1 << 20
HEAD = ('caso', 'motor', 'original', 'comprimido', 'cociente', 'us', 'mad_us', 'MiB_s', 'mad_MiB_s',
        'rss_KiB', 'mad_rss', 'rss_min', 'rss_max', 'control_KiB', 'mad_control', 'sumidero_us',
        'mad_sumidero', 'sumidero_KiB', 'llamadas_min', 'llamadas_max', 'aperturas', 'copias',
        'bytes_copiados', 'mejora_ambas')
TITLES = {
    'memoria': 'Memoria completa', 'conocido': 'Destino preasignado', 'flujo64': 'Flujo de 64 KiB',
    'flujo4': 'Flujo de 4 KiB', 'archivos': 'Archivos', 'mensajes': 'Mensajes', 'ram': 'Memoria incremental',
}
NAMES = {'reader': 'Inicializar lector', 'fast': 'Inicializar Fast', 'store': 'Inicializar Store',
         'copy': 'Copia contigua', 'adler': 'Adler-32', 'crc': 'CRC-32',
         'fixed': 'Lectura de códigos fijos', 'search': 'Búsqueda y coste de tokens'}


def stats(values):
    values = list(values)
    mid = median(values)
    return mid, median(abs(n-mid) for n in values)


def measured(values):
    require(len(values) == ROUNDS, 'rondas')
    return values[WARM:]


def rate(size, ns):
    return size * 1_000_000_000 / (MIB*ns)


def series(rows, trials):
    output = {}
    for key, row in rows.items():
        runs = measured(trials[key])
        latency = [r['ns']/r['calls'] for r in runs]
        ns, delta = stats(latency)
        speed, dev = stats(rate(row['orig'], t) for t in latency)
        peaks = [r['rss'] for r in runs]
        rss, spread = stats(peaks)
        idle, noise = stats(r['idle'] for r in runs)
        sink = sink_mad = sink_rss = None
        if runs[0]['sink_calls']:
            sink, sink_mad = stats(r['sink_ns']/r['sink_calls']/1000 for r in runs)
            sink_rss = median(r['sink_rss'] for r in runs)
        calls = [r['calls'] for r in runs]
        ratio = row['compressed']/row['orig'] if row['orig'] else None
        output[key] = dict(row, key=key, us=ns/1000, mad=delta/1000, speed=speed, dev=dev,
                           rss=rss, spread=spread, low=min(peaks), high=max(peaks), idle=idle, noise=noise,
                           sink=sink, sink_mad=sink_mad, sink_rss=sink_rss, ratio=ratio,
                           minimum=min(calls), maximum=max(calls), dominates='')
    return output


def ranking(data):
    groups = defaultdict(list)
    for row in data.values():
        if row['phase'] == 'ram' or row['engine'] == 'gnu':
            continue
        tag = (row['phase'], row['operation'], FORMATS[row['fmt']], row['data'], row['variant'])
        groups[tag].append(row)
    best = {}
    for tag, rows in groups.items():
        fast = min(rows, key=lambda r: (r['us'], r['label']))
        small = min(rows, key=lambda r: (r['compressed'], r['us'], r['label']))
        same = ', '.join(sorted(r['label'] for r in rows if r['compressed'] == small['compressed']))
        best[tag] = fast, small, same
        for row in rows:
            if row['operation'] == 'c' and row['engine'] == 'nexo':
                others = [r for r in rows if r['engine'] != row['engine']]
                row['nearest'] = min(others, key=lambda r: (abs(r['compressed']-row['compressed']),
                                                            r['us'], r['label']))
            row['dominates'] = ', '.join(sorted(r['label'] for r in rows
                                         if r['us'] < row['us'] and r['compressed'] < row['compressed']))
    return best


def measurements(data):
    yield HEAD
    for k, r in sorted(data.items()):
        yield (k, r['label'], r['orig'], r['compressed'], r['ratio'], r['us'], r['mad'],
               r['speed'], r['dev'], r['rss'], r['spread'], r['low'], r['high'],
               r['idle'], r['noise'], r['sink'], r['sink_mad'], r['sink_rss'],
               r['minimum'], r['maximum'], r['opens'], r['copies'], r['copied'], r['dominates'])


def winners(best):
    yield ('fase', 'operacion', 'formato', 'datos', 'variante', 'mas_rapido', 'us', 'mad_us', 'MiB_s',
           'comprimido', 'rss_KiB', 'menor_tamano', 'min_bytes', 'mas_rapido_entre_minimos', 'us_min', 'rss_min_KiB')
    for tag, (fast, small, same) in sorted(best.items()):
        compression = tag[1] == 'c'
        yield (*tag, fast['label'], fast['us'], fast['mad'], fast['speed'], fast['compressed'], fast['rss'],
               same if compression else '', small['compressed'] if compression else None,
               small['label'] if compression else '', small['us'] if compression else None,
               small['rss'] if compression else None)


def neighbors(data):
    yield ('caso', 'bytes', 'us', 'MiB_s', 'rss_KiB', 'otra_opcion', 'otros_bytes', 'delta_bytes',
           'otros_us', 'otros_MiB_s', 'otro_rss_KiB')
    for k, r in sorted(data.items()):
        if 'nearest' in r:
            near = r['nearest']
            yield (k, r['compressed'], r['us'], r['speed'], r['rss'], near['label'], near['compressed'],
                   near['compressed']-r['compressed'], near['us'], near['speed'], near['rss'])


def growth(data):
    yield ('datos', 'operacion', 'motor', 'rss_8_KiB', 'mad_8', 'control_8', 'rss_128_KiB', 'mad_128',
           'control_128', 'delta_rss', 'delta_control', 'min_128_menos_max_8')
    for key, small in sorted(data.items()):
        if small['phase'] != 'ram' or small['repeat'] != 8:
            continue
        name = small['data'][0]
        large = data[key.replace(f'.{name}8.', f'.{name}128.')]
        yield (name, small['operation'], small['label'], small['rss'], small['spread'], small['idle'],
               large['rss'], large['spread'], large['idle'], large['rss'] - small['rss'],
               large['idle'] - small['idle'], large['low'] - small['high'])


def isolated(profile, plain):
    yield ('componente', 'datos', 'bytes', 'us', 'mad_us', 'MiB_s', 'mad_MiB_s')
    for name, data in JOBS:
        times = measured(profile[name, data])
        size = len(plain[data])
        latency, mad = stats(t/1000 for t in times)
        speed = stats(rate(size, t) for t in times) if size else (None, None)
        yield (name, data if size else '-', size, latency, mad, *speed)


def pilots(pilot):
    yield ('caso', 'antes_us', 'antes_mad_us', 'despues_us', 'despues_mad_us', 'antes_dividido_despues')
    for k in PILOT:
        before = stats(t/1000 for t in measured(pilot[k, 'antes']))
        after = stats(t/1000 for t in measured(pilot[k, 'despues']))
        yield (k, *before, *after, before[0]/after[0])


def tsv(rows):
    out = StringIO()
    writer = csv.writer(out, delimiter='\t', lineterminator='\n')
    for row in rows:
        fields = [f'{x:.6f}' if isinstance(x, float) else x for x in row]
        if fields[-1] is None or fields[-1] == '':
            fields[-1] = '-'
        writer.writerow(fields)
    return out.getvalue()


def show(value, places=1):
    if value is None:
        return '—'
    return f'{value:,.{places}f}'.translate(str.maketrans('.,', ',.'))


def unit(value):
    return show(value, 0)


def pair(mid, mad):
    places = 3 if mid < 10 else 2 if mid < 100 else 1
    return f'{show(mid, places)} ± {show(mad, places)}'


def table(lines, headings, values):
    lines.append('| ' + ' | '.join(headings) + ' |')
    lines.append('| ' + ' | '.join('---' for _ in headings) + ' |')
    for row in values:
        require(len(row) == len(headings), 'tabla', row)
        lines.append('| ' + ' | '.join(map(str, row)) + ' |')
    lines.append('')


def raw_compression(lines, data, best):
    lines += ['## Escritura raw en memoria completa', '',
              'El tamaño se expresa en bytes. La última columna enumera los motores con menor mediana '
              'de tiempo y menos bytes que la fila. La comparación usa ambas desigualdades estrictas.', '']
    values = []
    efficient, near = [], []
    for name in 'ZRLP':
        fastest, smallest, labels = best['memoria', 'c', 'raw', name, '-']
        for level in (1, 0):
            r = data[f'memoria.c.raw.{name}.-.nexo.{level}']
            values.append((name, r['label'], unit(r['compressed']), show(100*r['ratio'], 2) + ' %',
                           pair(r['us'], r['mad']), show(r['speed']), unit(r['rss']), unit(r['idle']),
                           r['dominates'] or '—'))
        fast = data[f'memoria.c.raw.{name}.-.nexo.1']
        other = fast['nearest']
        near.append((name, unit(fast['compressed']), show(fast['speed']), unit(fast['rss']),
                     other['label'], unit(other['compressed']), unit(other['compressed']-fast['compressed']),
                     show(other['speed']), unit(other['rss'])))
        efficient.append((name, fastest['label'], show(fastest['speed']), unit(fastest['compressed']),
                          unit(fastest['rss']), labels, unit(smallest['compressed']),
                          show(smallest['speed']), unit(smallest['rss'])))
    table(lines, ['Caso', 'Estrategia', 'Bytes', 'Tamaño', 'µs', 'MiB/s', 'RSS', 'Control', 'Mejoran ambas'], values)
    lines += ['En los empates de tamaño se da la velocidad y el RSS del más rápido entre los mínimos.', '']
    table(lines, ['Caso', 'Más rápido', 'MiB/s', 'Bytes', 'RSS', 'Más pequeño', 'Bytes', 'MiB/s', 'RSS'], efficient)

    lines += ['### Salidas de tamaño más cercano a Fast', '',
              'Se elige la opción externa con menor diferencia absoluta de bytes. El desempate favorece '
              'el menor tiempo. El cambio de tamaño resta los bytes de Fast a los de esa opción. '
              '[cercanos.tsv](cercanos.tsv) aplica la misma regla a todas las tareas comparables.', '']
    table(lines, ['Caso', 'Fast bytes', 'MiB/s', 'RSS', 'Opción externa', 'Bytes', 'Cambio', 'MiB/s', 'RSS'], near)


def raw_read(lines, data, best):
    lines += ['## Lectura raw en memoria completa', '',
              'Cada fila comparte una huella de entrada entre cinco lectores. En R, las variantes fija y '
              'dinámica contienen solo literales para forzar el tipo de bloque.', '']
    values = []
    for name in 'ZRLP':
        for variant in ('stored', 'fixed', 'dynamic', 'store', 'fast'):
            r = data[f'memoria.d.raw.{name}.{variant}.nexo.-']
            fastest = best['memoria', 'd', 'raw', name, variant][0]
            values.append((name, variant, unit(r['compressed']), pair(r['us'], r['mad']), show(r['speed']),
                           unit(r['rss']), unit(r['idle']), fastest['label'], show(fastest['speed'])))
    table(lines, ['Caso', 'Variante', 'Bytes', 'Nexo µs', 'MiB/s', 'RSS', 'Control', 'Más rápido', 'MiB/s'], values)


def boundaries(lines, data):
    lines += ['## Mensajes raw y cadenas de búsqueda', '',
              'Los mensajes son prefijos de L. C contiene 128 KiB con prefijos ABC y continuaciones distintas. '
              'La lectura recibe el mismo flujo zlib de nivel 6 sin envoltura. Todas las latencias están en µs.', '']
    values = []
    for name in [f'm{n}' for n in LENGTHS] + ['C']:
        fast, store = (data[f'mensajes.c.raw.{name}.-.nexo.{i}'] for i in (1, 0))
        dec = data[f'mensajes.d.raw.{name}.z6.nexo.-']
        values.append((name, unit(fast['orig']), unit(fast['compressed']), pair(fast['us'], fast['mad']),
                       unit(store['compressed']), pair(store['us'], store['mad']), pair(dec['us'], dec['mad'])))
    table(lines, ['Caso', 'Original', 'Fast bytes', 'Fast µs', 'Store bytes', 'Store µs', 'Leer µs'], values)


def transfer(lines, data):
    lines += ['## Destinos y flujos gzip', '',
              'Velocidad de Nexo en MiB/s. Cada tiempo de flujo incluye la validación FNV-1a. '
              'El tiempo de esa validación sobre bytes ya disponibles figura aparte, en µs. '
              'La lectura multi recorre dos miembros.', '']
    values = []
    for name in 'ZRLP':
        for operation, variant, level, label in (('c', '-', 1, 'Fast'), ('d', 'dynamic', '-', 'Lectura dinámica'),
                                                 ('d', 'multi', '-', 'Lectura multi')):
            suffix = f'.{operation}.gzip.{name}.{variant}.nexo.{level}'
            own, pre, large, small = (data[p+suffix] for p in PHASES[:4])
            values.append((name, label, unit(own['compressed']), show(own['speed']), show(pre['speed']),
                           show(large['speed']), show(large['sink']), show(small['speed']), show(small['sink'])))
    table(lines, ['Caso', 'Operación', 'Bytes', 'Completo', 'Destino', '64 KiB', 'FNV µs', '4 KiB', 'FNV µs'], values)
    lines += ['## Archivos gzip', '',
              'Tiempo desde la apertura hasta el cierre, con caché del sistema. Las aperturas y las copias '
              'de prefijos pertenecen al trabajador Nexo. La escritura usa Fast en Nexo y el nivel 6 en GNU gzip. '
              'La referencia de GNU gzip incluye crear el proceso.', '']
    values = []
    for name in 'ZRLP':
        for op, variant, label in (('c', '-', 'Escritura'), ('d', 'dynamic', 'Lectura dinámica'),
                                    ('d', 'multi', 'Lectura multi')):
            start = f'archivos.{op}.gzip.{name}.{variant}.'
            nexo = data[start + ('nexo.1' if op == 'c' else 'nexo.-')]
            gnu = data[start + ('gnu.6' if op == 'c' else 'gnu.-')]
            values.append((name, label, unit(nexo['compressed']), pair(nexo['us'], nexo['mad']),
                           show(nexo['speed']), nexo['opens'],
                           nexo['copies'], unit(nexo['copied']), unit(gnu['compressed']),
                           pair(gnu['us'], gnu['mad']), show(gnu['speed'])))
    table(lines, ['Caso', 'Operación', 'Nexo bytes', 'Nexo µs', 'MiB/s', 'Aperturas', 'Copias', 'Bytes copiados',
                  'GNU bytes', 'GNU µs', 'MiB/s'], values)


def memory(lines, data, capacity, replica):
    lines += ['## Memoria incremental con gzip', '',
              'El control toca los búferes de la aplicación en un proceso independiente. '
              'La última columna toma el mínimo de 128 MiB menos el máximo de 8 MiB. Un valor positivo '
              'indica que las siete medidas mayores de entrada también tuvieron un RSS superior a todas '
              'las medidas menores. Los máximos de proceso incluyen el entorno de ejecución.', '']
    values = []
    for name, op, label, small, sd, sc, large, ld, lc, change, _, gap in list(growth(data))[1:]:
        values.append((name, 'Escribir' if op == 'c' else 'Leer', label, f'{unit(small)} ± {unit(sd)}',
                       unit(sc), f'{unit(large)} ± {unit(ld)}', unit(lc), unit(change), unit(gap)))
    table(lines, ['Caso', 'Operación', 'Motor', 'RSS 8', 'Control 8', 'RSS 128', 'Control 128',
                  'Cambio', 'Separación'], values)
    lines += ['### Réplica de la lectura zlib sobre Z', '',
              'El par se repitió aparte después de observar una subida de mediana con intervalos '
              'solapados. Los controles y las muestras de ambos tamaños se conservan en '
              '[replica.tsv](samples/replica.tsv). La serie inicial conserva su resultado.', '']
    repeats = []
    for title, sample in (('Principal', data), ('Réplica', replica)):
        a, b = (sample[f'ram.d.gzip.Z{n}.member.zlib.-'] for n in (8, 128))
        repeats.append((title, unit(a['rss']), unit(a['spread']), unit(b['rss']), unit(b['spread']),
                        unit(b['rss']-a['rss'])))
    table(lines, ['Serie', 'RSS 8', 'MAD 8', 'RSS 128', 'MAD 128', 'Cambio'], repeats)
    lines += ['### Control de los búferes residentes', '',
              'Al leer la variante externa almacenada de R en raw, la entrada es igual en ambas fases. '
              'El control con destino añade un MiB útil más el byte de comprobación del fin. '
              'Las columnas muestran las medianas de control en KiB.', '']
    values = []
    for engine in ('nexo', 'zlib', 'libdeflate', 'go', 'rust'):
        suffix = f'.d.raw.R.stored.{engine}.-'
        own = data['memoria' + suffix]['idle']
        pre = data['conocido' + suffix]['idle']
        values.append((engine, unit(own), unit(pre), unit(pre-own)))
    table(lines, ['Motor', 'Entrada residente', 'Entrada y destino', 'Diferencia'], values)
    lines += ['### Capacidad del estado Nexo', '',
              'En la prueba separada se cotejó la capacidad de todas las listas tras cada llamada, '
              'incluido el cierre. Los elementos U8, U32 e I64 ocuparon 1, 4 y 8 bytes. El tamaño del '
              'estado en línea incluye los descriptores de lista. La columna de listas incluye '
              'únicamente los elementos reservados.', '']
    values = []
    for name in ('reader', 'fast', 'store'):
        controls = [r for r in capacity if r[0] == name]
        first = controls[0]
        values.append((name, first[8], unit(int(first[3])), unit(int(first[4])),
                       unit(sum(int(r[5]) for r in controls))))
    table(lines, ['Estado', 'En línea, bytes', 'Listas al inicio', 'Listas al final', 'Llamadas verificadas'], values)


def profiles(lines, profile, plain, pilot):
    lines += ['## Perfil separado', '',
              'Cada fila aísla una operación sobre entradas ya residentes. La búsqueda incluye la selección '
              'de parejas, sus costes y la producción de tokens. Los tiempos de este perfil se miden en '
              'otro proceso y pueden solaparse con otros costes de una operación completa.', '']
    values = [(NAMES[name], data, unit(size) if size else '—', pair(us, mad), show(speed))
              for name, data, size, us, mad, speed, _ in list(isolated(profile, plain))[1:]]
    table(lines, ['Operación', 'Caso', 'Bytes', 'µs', 'MiB/s'], values)
    lines += ['## Piloto de optimización', '',
              'El factor divide la mediana anterior entre la posterior. Un valor menor que uno indica que '
              'el tiempo mediano aumentó. La serie principal conserva los tiempos de su propia ejecución.', '']
    values = [(f'`{key}`', pair(old, om), pair(new, nm), show(factor, 2))
              for key, old, om, new, nm, factor in list(pilots(pilot))[1:]]
    table(lines, ['Caso', 'Antes µs', 'Después µs', 'Factor'], values)


def summary(data, best, metadata, plain, profile, capacity, pilot, replica):
    lines = ['# Resultados de Nexo.Compression', '',
             f'Código `{metadata["product"]}`. {metadata["cpu"]}, CPU lógica {metadata["affinity"]}, '
             f'{metadata["os"]} y núcleo {metadata["kernel"]}. '
             'Consultar el [protocolo y la interpretación](../README.md) antes de extrapolar las cifras.', '',
             f'Hay {unit(len(data))} configuraciones y {unit(ROUNDS*len(data))} muestras. '
             f'Las primeras {WARM} rondas calientan cada caso. De las {ROUNDS-WARM} restantes se publican '
             'mediana y desviación absoluta mediana (±). Cada lote suma al menos 100 ms. '
             'El rendimiento cuenta bytes sin comprimir en ambos sentidos. RSS y control se expresan en KiB.', '',
             'Todas las filas están en [medidas.tsv](medidas.tsv). '
             '[mejores.tsv](mejores.tsv) agrupa las comparaciones por tarea, formato, caso y variante. '
             'Las [huellas y bloques](cases.json), los [datos de ejecución](system.json) y las '
             '[muestras](samples) permiten auditar cada cálculo.', '']
    table(lines, ['Fase', 'Configuraciones', 'Muestras'],
          [(TITLES[p], n, unit(ROUNDS*n)) for p in PHASES
           for n in [sum(r['phase'] == p for r in data.values())]])
    raw_compression(lines, data, best)
    raw_read(lines, data, best)
    boundaries(lines, data)
    transfer(lines, data)
    memory(lines, data, capacity, replica)
    profiles(lines, profile, plain, pilot)
    return '\n'.join(lines)


def tables(rows, trials, metadata, plain, profile, capacity, pilot, replica):
    data = series(rows, trials)
    extra = series({k: rows[k] for k in replica}, replica)
    best = ranking(data)
    scripts = ('pilot.py', 'resume.py', 'crosscheck.py', 'repeat_ram.py', 'components.py', 'profile.n.in', 'verify.py', 'report.py')
    return {
        'medidas.tsv': tsv(measurements(data)), 'mejores.tsv': tsv(winners(best)),
        'replica.tsv': tsv(measurements(extra)),
        'cercanos.tsv': tsv(neighbors(data)), 'crecimiento.tsv': tsv(growth(data)), 'perfil.tsv': tsv(isolated(profile, plain)),
        'piloto.tsv': tsv(pilots(pilot)),
        'herramientas.tsv': tsv([('archivo', 'sha256')] + [(p, sha(HERE/p)) for p in scripts]),
        'README.md': summary(data, best, metadata, plain, profile, capacity, pilot, extra),
    }
