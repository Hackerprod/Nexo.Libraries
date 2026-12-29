"""Estadística emparejada. Nunca se descuenta el vacío ni se restan picos entre fases."""

from collections import defaultdict
from statistics import median, quantiles

from design import JOBS, MARKS, METRICS, costs, require

RAM = ('W-P_KiB', 'F-S_KiB', 'peak_KiB')
CPU = 'cpu_ns_op'
ALL = (CPU, *RAM)


def metrics(row):
    signals = row['signals']
    def elapsed(a, b, mode):
        return signals[b][mode+'_in_ns']-signals[a][mode+'_out_ns']
    def anon(a):
        return signals[a]['KiB']['Anonymous']
    n = row['cycles']
    job = JOBS[row['job']]
    cpu, empty = elapsed('S', 'F', 'cpu'), elapsed('E', 'S', 'cpu')
    wall = row['observed']['inner_ns']
    values = dict(cpu_ns=cpu, empty_ns=empty, inner_ns=wall, batch_wall_ns=elapsed('S', 'F', 'wall'),
                  empty_wall_ns=elapsed('E', 'S', 'wall'), process_wall_ns=row['end_ns']-row['start_ns'],
                  cpu_ns_op=cpu/n, inner_ns_op=wall/n, cpu_MPix_s=n*job.pixels*1000/cpu if cpu else 0.,
                  inner_MPix_s=n*job.pixels*1000/wall, **row['usage'])
    for mark in MARKS[1:]:
        for field in METRICS:
            values[mark+'_'+field+'_KiB'] = signals[mark]['KiB'][field]
    for a, b in ('BP', 'PW', 'ES', 'SF'):
        values[b+'-'+a+'_KiB'] = anon(b)-anon(a)
    return values


def stats(seq):
    seq = list(seq)
    require(len(seq) == 6, 'Se requieren seis datos por escala')
    q1, m, q3 = quantiles(seq, n=4, method='inclusive')
    return dict(values=seq, median=m, q1=q1, q3=q3, mad=median(abs(x-m) for x in seq))


def reasons(rows, values, wait, ratio):
    cpu = []
    gross = values['cpu_ns']
    if min(gross['values']) == 0:
        cpu.append('cero')
    if any(x*20 >= y for x, y in zip(values['empty_ns']['values'], gross['values'], strict=True)):
        cpu.append('vacío')
    if any(row['resolution_ns']*20 >= y for row, y in zip(rows, gross['values'], strict=True)):
        cpu.append('resolución')
    if wait['empty_ns']*4 >= wait['empty_wall_ns']:
        cpu.append('espera')
    if gross['mad']*20 > gross['median']:
        cpu.append('MAD')
    if ratio is None or not 1.25 <= ratio <= 3:
        cpu.append('escala')
    return cpu


def page_control(engine, rows):
    size = 8294400 if engine == 'R' else 6011638
    delta = rows['P-B_KiB']['median']*1024
    return dict(bytes=size, median_bytes=delta, valid=abs(delta-size)*10 <= size,
                relative_error=abs(delta-size)/size)


def group_rows(rows):
    batches, wait = defaultdict(list), {}
    for row in rows:
        item = row['job']+row['engine']
        if row['round'] == 0:
            wait[item] = metrics(row)
        elif row['round'] >= 2:
            scale = row['cycles']//JOBS[row['job']].n
            batches[item+str(scale)].append(row)
    require(len(batches) == 58 and len(wait) == 29, 'Faltan grupos o controles')
    data = {}
    for key, group in batches.items():
        observed = [metrics(row) for row in group]
        data[key] = {k: stats(x[k] for x in observed) for k in observed[0]}
    pages = {e+s: page_control(e, data[('i' if e == 'R' else 'c')+e+s])
             for e in 'NRO' for s in '12'}
    output = {}
    for key, group in sorted(batches.items()):
        job, engine, scale = key
        values = data[key]
        base = data[key[:2]+'1']['cpu_ns']['median']
        ratio = data[key[:2]+'2']['cpu_ns']['median']/base if base else None
        controls = wait[key[:2]]
        cpu = reasons(group, values, controls, ratio)
        ram = [] if pages[engine+scale]['valid'] else ['páginas']
        if any(max(values[m+'_Swap_KiB']['values']) for m in MARKS[1:]):
            ram.append('swap')
        # El predominio de la base se indica si ocurre incluso en un solo hijo.
        dominant = any(x*2 >= y for x, y in zip(values['B_Rss_KiB']['values'],
                                                values['peak_KiB']['values'], strict=True))
        margin = max(64, *(abs(x) for x in values['S-E_KiB']['values']))
        output[key] = dict(rounds=[r['round'] for r in group], cycles=group[0]['cycles'], stats=values,
                           controls={k: controls[k] for k in ['empty_ns', 'empty_wall_ns']},
                           cpu_uncertain=cpu, ram_uncertain=ram, base_dominates=dominant,
                           margin_KiB=margin, ratio_2n_n=ratio, estimate=costs(job))
    return output, pages


def signs(values, margin):
    return 1 if sum(v > margin for v in values) >= 5 else -1 if sum(v < -margin for v in values) >= 5 else 0


def contrasts(groups):
    result = {}
    for key, job in JOBS.items():
        for ext in job.engines[1:]:
            for scale in '12':
                a, b = groups[key+'N'+scale], groups[key+ext+scale]
                require(a['rounds'] == b['rounds'], 'Bloques distintos')
                diffs = {}
                for metric in ALL:
                    left, right = a['stats'][metric], b['stats'][metric]
                    delta = stats(x-y for x, y in zip(left['values'], right['values'], strict=True))
                    is_cpu = metric == CPU
                    margin = 0 if is_cpu else a['margin_KiB']+b['margin_KiB']
                    reason = 'cpu_uncertain' if is_cpu else 'ram_uncertain'
                    uncertain = bool(a[reason] or b[reason])
                    if metric == 'peak_KiB' and (a['base_dominates'] or b['base_dominates']):
                        uncertain = True
                    sign = signs(delta['values'], margin)
                    ratio = left['median']/right['median'] if right['median'] and metric in (CPU, 'peak_KiB') else None
                    diffs[metric] = dict(**delta, margin=margin, uncertain=uncertain,
                                         sign=sign, accepted=sign if not uncertain else 0, ratio=ratio)
                result[key+ext+scale] = diffs
    require(len(result) == 30, 'Contrastes ausentes')
    return result


def consensus(*reports):
    pairs = {}
    for key, job in JOBS.items():
        for e in job.engines[1:]:
            out = pairs[key+e] = {}
            for metric in ALL:
                directions = {report['contrasts'][key+e+s][metric]['accepted']
                              for s in '12' for report in reports}
                out[metric] = directions.pop() if len(directions) == 1 else 0
    return pairs


def analyze(rows):
    groups, pages = group_rows(rows)
    report = dict(groups=groups, pages=pages, contrasts=contrasts(groups))
    report['both_scales'] = consensus(report)
    return report
