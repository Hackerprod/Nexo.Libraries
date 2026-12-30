"""Análisis por pareja, mitad, orden y escala. No mezcla ejecuciones de C y D."""
from collections import defaultdict
from statistics import median, quantiles

from jobs import JOBS, MARKS, PAGE
from origin import require

CPU = ('cpu_ns_op', 'inner_cpu_ns_op')
RAM = ('P-B_KiB', 'W-P_KiB', 'S-E_KiB', 'F-S_KiB', 'peak_KiB')
OUTCOMES = (*CPU, *RAM)
SETS = ('first', 'second', 'all')


def ratio(a, b):
    return a/b if b else None


def metrics(row):
    j = JOBS[row['key']]
    n = row['operations']
    v = row['observed']
    points = row['signals']
    def span(a, b, field='cpu'):
        return points[b][field+'_in'] - points[a][field+'_out']
    result = dict(cpu_ns=span('S', 'F'), inner_cpu_ns=v['cpu_end']-v['cpu_start'],
                  wall_ns=points['F']['wall_in']-points['S']['ack'],
                  inner_wall_ns=v['wall_end']-v['wall_start'], empty_ns=span('E', 'S'),
                  empty_wall_ns=span('E', 'S', 'wall'), startup_ns=points['B']['wall_in']-row['start'],
                  startup_cpu_ns=points['B']['cpu_in'], preparation_ns=span('B', 'P', 'wall'),
                  preparation_cpu_ns=span('B', 'P'), warm_ns=span('P', 'W', 'wall'),
                  warm_cpu_ns=span('P', 'W'), restore_ns=span('W', 'E', 'wall'),
                  restore_cpu_ns=span('W', 'E'), validation_ns=row['end']-points['F']['ack'],
                  process_ns=row['end']-row['start'], **row['usage'])
    for field in ('cpu', 'inner_cpu', 'wall', 'inner_wall'):
        ns = result[field+'_ns']
        result[field+'_ns_op'] = ns/n
        for unit, work in [('MPix_s', j.pixels/1e6), ('raster_MiB_s', j.raster/2**20),
                           ('file_MiB_s', j.file/2**20)]:
            if work:
                result[field+'_'+unit] = ratio(work*n*1e9, ns)
    for mark in MARKS[1:]:
        for field, value in points[mark]['KiB'].items():
            result[f'{mark}_{field}_KiB'] = value
    for a, b in ('BP', 'PW', 'ES', 'SF'):
        result[f'{b}-{a}_KiB'] = points[b]['KiB']['Anonymous']-points[a]['KiB']['Anonymous']
    for name in ('nr_throttled', 'throttled_usec'):
        result[name] = row['after']['cpu'][name]-row['before']['cpu'][name]
    return result


def stats(seq, *, interval=False):
    values = list(seq)
    require(len(values) in (3, 6, 12), len(values))
    if any(x is None for x in values):
        return dict(undefined=sum(x is None for x in values))
    q1, med, q3 = quantiles(values, n=4, method='inclusive')
    mad = median(abs(v-med) for v in values)
    result = dict(q1=q1, median=med, q3=q3, mad=mad, relative_mad=ratio(mad, abs(med)))
    if interval and len(values) == 12:
        ordered = sorted(values)
        result['interval'] = [ordered[2], ordered[9]]
    return result


def signs(values, margin):
    threshold = 5*len(values)//6
    if sum(x > margin for x in values) >= threshold:
        return 1
    if sum(x < -margin for x in values) >= threshold:
        return -1
    return 0


def unanimous(seq):
    choices = set(seq)
    return next(iter(choices)) if len(choices) == 1 else 0


def split(rows):
    waits = {}
    batches = defaultdict(list)
    for row in rows:
        name = row['key']
        side = row['side']
        r = row['round']
        if r == 0:
            waits[name, side] = metrics(row)
        if r >= 2:
            item = dict(metrics=metrics(row), order=row['order'], index=row['index'],
                        round=r, resolution=row['resolution'])
            for half in ('first' if r < 14 else 'second', 'all'):
                batches[half, name, side, row['scale']].append(item)
    return waits, batches


def groups(rows):
    waits, batches = split(rows)
    values = {}
    for k, seq in batches.items():
        require(len(seq) == (12 if k[0] == 'all' else 6) and
                sum(item['order'] for item in seq)*2 == len(seq), 'Grupos incompletos')
        values[k] = {name: stats(r['metrics'][name] for r in seq) for name in seq[0]['metrics']}
    checks = {}
    for (half, name, side, scale), obs in batches.items():
        group = values[half, name, side, scale]
        raw = [item['metrics'] for item in obs]
        base = values[half, name, side, 1]['cpu_ns']['median']
        twice = values[half, name, side, 2]['cpu_ns']['median']
        scale_ratio = ratio(twice, base)
        wait = waits[name, side]
        reasons = []
        if any(min(x['cpu_ns'], x['inner_cpu_ns']) == 0 for x in raw):
            reasons.append('duración nula')
        if any(r['resolution']*20 >= min(x['cpu_ns'], x['inner_cpu_ns'])
               for r, x in zip(obs, raw, strict=True)):
            reasons.append('resolución')
        if any(x['empty_ns']*20 >= x['cpu_ns'] for x in raw):
            reasons.append('vacío')
        if wait['empty_ns']*4 >= wait['empty_wall_ns']:
            reasons.append('espera')
        if group['cpu_ns']['mad']*20 > group['cpu_ns']['median']:
            reasons.append('MAD')
        if scale_ratio is None or not 1.25 <= scale_ratio <= 3:
            reasons.append('escala')
        if base < 20000000:
            reasons.append('duración a n')
        ram = []
        page, size = PAGE[name[0]]
        control = values[half, page, side, scale]
        measured = control['P-B_KiB']['median']*1024
        def swapped(key):
            return any(x['metrics'][mark+'_Swap_KiB'] for x in batches[half, key, side, scale]
                       for mark in MARKS[1:])
        if abs(size-measured)*10 > size or swapped(page):
            ram.append('páginas')
        if swapped(name):
            ram.append('intercambio')
        checks[half, name, side, scale] = dict(
            cpu=reasons, ram=ram, ratio_2n_n=scale_ratio, wait_ns=wait['empty_wall_ns'],
            wait_cpu_ns=wait['empty_ns'], page_expected=size, page_observed=measured,
            base_dominates=any(x['B_Rss_KiB']*2 >= x['peak_KiB'] for x in raw),
            margin=max(64, *(abs(x['S-E_KiB']) for x in raw)), stats=group)
    return batches, checks


def pairs(left, right, a, b):
    require([(x['round'], x['order']) for x in left] ==
            [(x['round'], x['order']) for x in right], 'Parejas')
    result = {}
    for name in OUTCOMES:
        x = [r['metrics'][name] for r in left]
        y = [r['metrics'][name] for r in right]
        differences = [v-u for u, v in zip(x, y, strict=True)]
        quotients = [ratio(v, u) for u, v in zip(x, y, strict=True)]
        margin = 0 if name in CPU else a['margin'] + b['margin']
        by_order = [stats(d for r, d in zip(left, differences, strict=True) if r['order'] == order)
                    for order in (0, 1)]
        invert = by_order[0]['median']*by_order[1]['median'] < 0
        gate = 'cpu' if name in CPU else 'ram'
        reasons = sorted(set(a[gate]+b[gate]))
        if name == 'peak_KiB' and (a['base_dominates'] or b['base_dominates']):
            reasons.append('base')
        if invert:
            reasons.append('orden')
        measure = stats(differences, interval=True)
        relative = stats(quotients)
        comparison = ratio(median(y), median(x))
        triggers = []
        if name in CPU:
            if (relative.get('median') or 0) > 1.05 or measure['median'] > .05*median(x):
                triggers.append('CPU +5 %')
            if (comparison or 0) > 2:
                triggers.append('CPU ×2')
        else:
            if measure['median'] > margin:
                triggers.append('RAM fuera del margen')
            if name == 'peak_KiB' and (comparison or 0) > 1.25:
                triggers.append('pico +25 %')
        trend = signs(differences, margin)
        if trend == 1:
            triggers.append('signo adverso')
        result[name] = dict(deltas=differences, ratios=quotients, difference=measure, quotient=relative,
                            ratio=comparison, orders=by_order, sign=trend, margin=margin, reasons=reasons,
                            investigate=triggers, accepted=trend if not reasons else 0)
    return result


def summarize(rows, active):
    batches, checks = groups(rows)
    tests = {}
    consensus = {}
    for key in active:
        report = {}
        for half in SETS:
            entries = []
            for n in (1, 2):
                lx, rx = ((half, key, side, n) for side in 'LR')
                left, right = batches[lx], batches[rx]
                pair = pairs(left, right, checks[lx], checks[rx])
                entries.append(dict(scale=n, rounds=[r['round'] for r in left],
                                    order=[r['order'] for r in left], L=checks[lx], R=checks[rx], pairs=pair))
            if any(e['pairs'][CPU[0]]['difference']['median']*
                   e['pairs'][CPU[1]]['difference']['median'] < 0 for e in entries):
                for e in entries:
                    for metric in CPU:
                        e['pairs'][metric]['reasons'].append('relojes')
                        e['pairs'][metric]['accepted'] = 0
            report[half] = entries
        tests[key] = report
        consensus[key] = {name: unanimous(e['pairs'][name]['accepted'] for h in SETS for e in report[h])
                          for name in OUTCOMES}
        # Una inversión por orden en cualquiera de los dos relojes desautoriza
        # inferir un efecto de CPU con el otro reloj.
        cpu = unanimous(consensus[key][k] for k in CPU)
        for k in CPU:
            consensus[key][k] = cpu
    return dict(groups=tests, signs=consensus)


def combine(c, d):
    require(c.keys() == d.keys(), 'Trabajos distintos')
    return {k: {metric: unanimous((c[k][metric], d[k][metric])) for metric in OUTCOMES} for k in c}
