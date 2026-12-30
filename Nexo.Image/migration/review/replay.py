"""Reconstruye las dos series del paso 1 sin importar los lectores o el análisis de C."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from itertools import product
import json
from math import isclose
from pathlib import Path
from random import Random
from statistics import median
import sys

NAME = [f'A{i}' for i in range(9)] + ['T'+k for k in 'rgbcapikuqthxz'] + ['F'+k for k in 'abcdefghijkl']
N0 = [1024, 16, 128, 16, 1, 1024, 2, 128, 2, 4, 8, 4, 16, 8, 4, 4, 4, 2, 2, 8, 2, 4, 2,
      4, 4, 4, 4, 2, 2, 4, 4, 1, 1, 2, 2]
CALENDAR = '003df461fb08791304f0b6ee6a6727fcda0e314e06ed903ccc962cc0bca30a70'
ORDER = '1a71fa289fac0c6b307c52463b6392ba8f9844c334d6f73172e528cc59443523'
CAL_COMMIT = 'c981a27814374a4445a78b56dc9867bf4c3997f3'
BANK_COMMIT = '59263b02ace5c9f675be210d8232ce7c62881845'
PRODUCT = '4b106d596b30fe6e8f5576d7a9dccdbd8a33837d'
MANIFEST = '76a27941d7d7233332a9aab8f740518f59ed400d77a58cac3681bc82aef4109c'
TOOL = dict(L=('bc58b9b20bae1bdea09893579591d61b54f5f867',
               'ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910'),
            R=('07ac8865adada732f82f264d90a5fce9d33709a0',
               '186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d'))
CPU = ('cpu_ns_op', 'inner_cpu_ns_op')
RAM = ('P-B_KiB', 'W-P_KiB', 'S-E_KiB', 'F-S_KiB', 'peak_KiB')
PARTS = ('first', 'second', 'all')
PAGE = {'A': ('A3', 16599626), 'T': ('Tc', 6011638), 'F': ('Ff', 3145728)}
RAW = {'A': 'sum src_len src_cap out_len out_cap',
       'T': 'warm sum src_len src_cap layer_len layer_cap out_len out_cap first second values reallocated',
       'F': 'warm sum in_len in_cap warm_len warm_cap out_len out_cap guard'}
C = Path(__file__).resolve().parents[1]/'results/compiler'


def digest(blob):
    return sha256(blob).hexdigest()


def line(v):
    return (json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(',', ':'), sort_keys=True)+'\n').encode()


def require(test, detail):
    if not test:
        raise ValueError(detail)


def ratio(a, b):
    return a/b if b else None


def stats(v, interval=False):
    if None in v:
        return dict(undefined=v.count(None))
    items = sorted(v)
    def quantile(q):
        idx, rem = divmod(q*(len(items)-1), 4)
        return (items[idx]*(4-rem)+items[idx+1]*rem)/4
    center = quantile(2)
    mad = median([abs(x-center) for x in items])
    out = dict(median=center, q1=quantile(1), q3=quantile(3), mad=mad, relative_mad=ratio(mad, abs(center)))
    if interval and len(items) == 12:
        out['interval'] = [items[2], items[9]]
    return out


def same(a, b, at):
    if type(a) in (float, int) and type(b) in (float, int):
        require(isclose(a, b, rel_tol=1e-13, abs_tol=1e-13), (at, a, b))
    elif type(a) is dict:
        require(type(b) is dict and a.keys() == b.keys(), (at, a.keys(), b.keys()))
        for k in a:
            same(a[k], b[k], at+'/'+str(k))
    elif type(a) is list:
        require(type(b) is list and len(a) == len(b), at)
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            same(x, y, at+'/'+str(i))
    else:
        require(type(a) is type(b) and a == b, (at, a, b))


def pairs():
    choices = {}
    for i in range(35):
        selection = [(1, 0), (2, 1)]
        for seed in (73000+i, 73100+i):
            block = list(product((1, 2), range(2)))*3
            Random(seed).shuffle(block)
            selection.extend(block)
        choices[i] = selection
    out = []
    for r in range(26):
        order = list(range(35))
        Random(74000+r).shuffle(order)
        out.extend((r, i, *choices[i][r]) for i in order)
    require(digest(''.join('%d,%d,%d,%d\n' % item for item in out).encode()) == ORDER, 'Orden')
    return out


def metric(row):
    signals, clocks = row['signals'], row['observed']
    def diff(x, y, clock='cpu'):
        return signals[y][clock+'_in']-signals[x][clock+'_out']
    outside = diff('S', 'F')
    inner = clocks['cpu_end']-clocks['cpu_start']
    ops = row['operations']
    result = dict(cpu_ns=outside, inner_cpu_ns=inner, cpu_ns_op=outside/ops, inner_cpu_ns_op=inner/ops,
                  empty_ns=diff('E', 'S'), empty_wall_ns=diff('E', 'S', 'wall'),
                  wall_ns=signals['F']['wall_in']-signals['S']['ack'],
                  inner_wall_ns=clocks['wall_end']-clocks['wall_start'],
                  peak_KiB=row['usage']['peak_KiB'], B_Rss_KiB=signals['B']['KiB']['Rss'])
    result.update(row['usage'])
    result['startup_ns'] = signals['B']['wall_in']-row['start']
    result['startup_cpu_ns'] = signals['B']['cpu_in']
    for source, target, field in (('B', 'P', 'preparation'), ('P', 'W', 'warm'), ('W', 'E', 'restore')):
        result[field+'_ns'] = diff(source, target, 'wall')
        result[field+'_cpu_ns'] = diff(source, target)
    result.update(validation_ns=row['end']-signals['F']['ack'], process_ns=row['end']-row['start'])
    for field in ('nr_throttled', 'throttled_usec'):
        result[field] = row['after']['cpu'][field]-row['before']['cpu'][field]
    for mark in 'BPWESF':
        for kind, amount in signals[mark]['KiB'].items():
            result[f'{mark}_{kind}_KiB'] = amount
    for x, y in ('BP', 'PW', 'ES', 'SF'):
        result[f'{y}-{x}_KiB'] = signals[y]['KiB']['Anonymous']-signals[x]['KiB']['Anonymous']
    result['swap'] = max(signals[p]['KiB']['Swap'] for p in 'BPWESF')
    for field in ('resolution', 'order', 'round'):
        result[field] = row[field]
    return result


def check_row(row, fixed, env, env_hash, control, start):
    require({k: row[k] for k in fixed} == fixed, 'Orden o parámetros')
    side = row['side']
    family = row['key'][0]
    meta = env['builds'][side]
    require(row['series'] == env_hash and row['exe'] == row['observed_exe'] ==
            f'<{side}>/bank/{family}' and row['binary'] == row['observed_sha256'] ==
            meta['binaries'][family] and row['launcher_binary'] == meta['binaries']['launch'], 'Programa')
    pid = row['pid']
    require(row['parent'] == row['launcher'] != pid and row['pid_wire'] == f'{pid}\n'
            and row['clock_id'] == -8*pid-6 and pid > 0, 'Proceso')
    host = env['machine']
    require(len(row['threads']) == 2 and str(pid) in row['threads'] and
            all(v == [host['cpu']] == row['affinity'] for v in row['threads'].values()) and
            row['coordinator'] == [host['coordinator']] and row['affinity'] != row['coordinator'], 'Afinidad')
    require(row['start'] >= start and row['exit'] == 0 and row['resolution'] > 0 and
            0 < row['end']-row['start'] <= row['seconds']*10**9, 'Plazo')
    require(row['protocol'] == 'ABPWESF' and set(row['signals']) == set('ABPWESF'), 'Protocolo')
    wall, cpu = row['start'], 1
    for mark in 'ABPWESF':
        signal = row['signals'][mark]
        delay = 20000000 if mark == 'E' and row['round'] == 0 else 0
        require(wall <= signal['wall_in'] <= signal['wall_out'] <= signal['ack']-delay and
                cpu <= signal['cpu_in'] <= signal['cpu_out'] and signal['signal'] == mark+'\n' and
                signal['reply'] == 'GO\n' and signal['sent'] == 3, 'Reloj o acuse')
        if mark != 'A':
            ram = signal['KiB']
            require(ram['Rss'] >= ram['Anonymous'] >= 0 and ram['Swap'] >= 0, 'Páginas')
        wall, cpu = signal['ack'], signal['cpu_out']
    usage = row['usage']
    require(row['stderr'] == '@context {voluntary} {involuntary}\n@usage {user_us} {system_us} {peak_KiB} 0 0\n'.format(**usage)
            and wall <= row['end'] and cpu <= 1000*(usage['user_us']+usage['system_us']+2), 'wait4')
    p, obs = row['signals'], row['observed']
    require(p['S']['cpu_out'] <= obs['cpu_start'] <= obs['cpu_end'] <= p['F']['cpu_in'] and
            p['S']['ack'] <= obs['wall_start'] < obs['wall_end'] <= p['F']['wall_in'], 'Intervalo')
    order = ('cycles cpu_start wall_start wall_end cpu_end '+RAW[family]).split()
    require(' '.join(str(obs[k]) for k in order)+'\n' == row['stdout'], 'Salida del hijo')
    require({k: obs[k] for k in ['cycles', *RAW[family].split()]} == control['report'], 'Suma o capacidad')
    expected = {} if family == 'A' and row['round'] != 0 else control['dumps']
    require(row['dumps'] == expected, 'Volcados')


def phase(path, owner, calendar, pilot):
    unit = path/('pilot' if pilot else 'series')
    env, status, controls = [json.loads((unit/(name+'.json')).read_bytes())
                             for name in ('environment', 'status', 'controls')]
    raw = gzip.decompress((unit/'rows.jsonl.gz').read_bytes())
    rows = list(map(json.loads, raw.splitlines()))
    require(status['complete'] is True and status['total'] == len(rows) == (70 if pilot else 1820)
            and status['sha256'] == digest(raw) and status['series'] == digest(line(env)), 'Registros')
    require(env['pilot'] is pilot and env['owner'] == owner and env['contrast'] == 'compiler' and
            env['runner']['commit'] == BANK_COMMIT and env['active'] == NAME and
            env['published'] == (None if pilot else CAL_COMMIT) and env['controls'] == digest(line(controls)) and
            env['calendar'] == digest(b'null\n' if pilot else line(calendar)), 'Identidad de la serie')
    for side in 'LR':
        build = env['builds'][side]
        compiler = build['tools']['compiler']
        require(build['source'] == MANIFEST and build['commit'] == PRODUCT and
                compiler['version'] == dict(version='0.9.0', revision=TOOL[side][0], dirty=False) and
                compiler['binary'] == TOOL[side][1], 'Revisión o fuentes')
    for field in ('instrument', 'data', 'delta'):
        require(env['builds']['L'][field] == env['builds']['R'][field], field)
    schedule = [(-1, i, 1, 0) for i in range(35)] if pilot else pairs()
    previous = status['start']
    env_hash = digest(line(env))
    for j, (r, i, scale, order) in enumerate(schedule):
        key = NAME[i]
        n = N0[i] if pilot else scale*calendar['calibration'][key]['n']
        for s, side in enumerate('RL' if order else 'LR'):
            index = 2*j+s
            row = rows[index]
            ops = (1024 if key in ('A0', 'A5') else 2) if key[0] == 'A' else 1
            fixed = dict(index=index, round=r, j=i, key=key, scale=scale, order=order, cycles=n,
                         operations=n*ops, discard=r < 2, side=side, seconds=10 if key[0] == 'A' else 20)
            if not pilot:
                planned = calendar['plan'][index]
                require({k: planned[k] for k in fixed} == fixed, 'Identificador del calendario')
                fixed = planned
            check_row(row, fixed, env, env_hash, controls[key][str(n)], previous)
            previous = row['end']
    require(previous <= status['end'], 'Fin de la serie')
    if pilot:
        own = {}
        for key, n0, a, b in zip(NAME, N0, rows[::2], rows[1::2], strict=True):
            t = min(metric(a)['cpu_ns'], metric(b)['cpu_ns'])
            require(t > 0, 'Piloto')
            factor = min(8192//n0, max(1, 1+79999999//t))
            own[key] = dict(factor=factor, minimum_ns=t, n=n0*factor, n0=n0)
        if owner == 'C':
            require(calendar['calibration'] == own, 'Calibración de C')
        print(owner, 'pilotos con n hipotético distinto',
              [k for k in NAME if own[k]['n'] != calendar['calibration'][k]['n']])
    return env, rows, status


def check_sides(rows, calendar, report):
    samples = defaultdict(list)
    waits = {}
    for row in rows:
        k, side, scale = row['key'], row['side'], row['scale']
        if row['round'] == 0:
            waits[k, side] = metric(row)
        if row['discard']:
            continue
        value = metric(row)
        job = calendar['jobs'][k]
        for clock in ('cpu', 'inner_cpu', 'wall', 'inner_wall'):
            value[clock+'_ns_op'] = value[clock+'_ns']/row['operations']
            for label, unit, size in (('MPix_s', 'pixels', 10**6), ('raster_MiB_s', 'raster', 2**20),
                                       ('file_MiB_s', 'file', 2**20)):
                if job[unit]:
                    amount = job[unit]/size*row['operations']*10**9
                    value[clock+'_'+label] = ratio(amount, value[clock+'_ns'])
        for part in ('all', 'first' if row['round'] < 14 else 'second'):
            samples[k, side, part, scale].append(value)
    checks = {}
    for (key, side, part, scale), values in samples.items():
        entry = report['groups'][key][part][scale-1][side]
        check = checks[key, side, part, scale] = {}
        require(set(values[0])-{'resolution', 'order', 'round', 'swap'} == set(entry['stats']), 'Magnitudes')
        for field in values[0]:
            if field not in ('resolution', 'order', 'round', 'swap'):
                same(stats([v[field] for v in values]), entry['stats'][field], key+'/'+field)
        short, long = [median(v['cpu_ns'] for v in samples[key, side, part, s]) for s in (1, 2)]
        wait = waits[key, side]
        durations = [v['cpu_ns'] for v in values]
        dev = median(abs(x-median(durations)) for x in durations)
        features = {
            'duración nula': any(min(v['cpu_ns'], v['inner_cpu_ns']) == 0 for v in values),
            'resolución': any(min(v['cpu_ns'], v['inner_cpu_ns']) <= 20*v['resolution'] for v in values),
            'vacío': any(20*v['empty_ns'] >= v['cpu_ns'] for v in values),
            'espera': 4*wait['empty_ns'] >= wait['empty_wall_ns'],
            'MAD': 20*dev > median(durations),
            'escala': not short or not 1.25 <= long/short <= 3,
            'duración a n': short < 20_000_000}
        page, size = PAGE[key[0]]
        control = samples[page, side, part, scale]
        pages = 1024*median(v['P-B_KiB'] for v in control)
        memory = {'páginas': abs(pages-size)*10 > size or any(v['swap'] for v in control),
                  'intercambio': any(v['swap'] for v in values)}
        check.update(cpu=[f for f in features if features[f]], ram=[f for f in memory if memory[f]],
                     margin=max(64, *(abs(v['S-E_KiB']) for v in values)), page_observed=pages,
                     page_expected=size, ratio_2n_n=ratio(long, short), wait_ns=wait['empty_wall_ns'],
                     wait_cpu_ns=wait['empty_ns'], base_dominates=any(2*v['B_Rss_KiB'] >= v['peak_KiB'] for v in values))
        same(check, {k: v for k, v in entry.items() if k != 'stats'}, key+'/controles')
    return samples, checks


def check_pairs(rows, calendar, report):
    samples, checks = check_sides(rows, calendar, report)
    total = Counter()
    signals = {}
    for key in NAME:
        signs = defaultdict(list)
        for part in PARTS:
            computed = []
            for scale in (1, 2):
                left, right = [samples[key, s, part, scale] for s in 'LR']
                a, b = [checks[key, s, part, scale] for s in 'LR']
                order = [v['order'] for v in left]
                rounds = [v['round'] for v in left]
                require([v['round'] for v in right] == rounds and len(order) == (12 if part == 'all' else 6)
                        and 2*sum(order) == len(order), 'Parejas')
                results = {}
                for field in (*CPU, *RAM):
                    cpu = field in CPU
                    x = [v[field] for v in left]
                    y = [v[field] for v in right]
                    deltas = [v-u for u, v in zip(x, y, strict=True)]
                    ratios = [ratio(v, u) for u, v in zip(x, y, strict=True)]
                    distributions = [stats([d for o, d in zip(order, deltas, strict=True) if o == i]) for i in (0, 1)]
                    reasons = sorted(set(a['cpu' if cpu else 'ram']+b['cpu' if cpu else 'ram']))
                    if field == 'peak_KiB' and (a['base_dominates'] or b['base_dominates']):
                        reasons.append('base')
                    if distributions[0]['median']*distributions[1]['median'] < 0:
                        reasons.append('orden')
                    margin = 0 if cpu else a['margin']+b['margin']
                    sign = sum(s for s in (-1, 1) if 6*sum(d*s > margin for d in deltas) >= 5*len(deltas))
                    difference = stats(deltas, interval=True)
                    quotient = stats(ratios)
                    comparison = ratio(median(y), median(x))
                    alerts = []
                    if cpu and ((quotient.get('median') or 0) > 1.05 or median(deltas) > .05*median(x)):
                        alerts.append('CPU +5 %')
                    if cpu and (comparison or 0) > 2:
                        alerts.append('CPU ×2')
                    if not cpu and median(deltas) > margin:
                        alerts.append('RAM fuera del margen')
                    if field == 'peak_KiB' and (comparison or 0) > 1.25:
                        alerts.append('pico +25 %')
                    if sign == 1:
                        alerts.append('signo adverso')
                    total.update(alerts)
                    results[field] = dict(deltas=deltas, ratios=ratios, difference=difference, quotient=quotient,
                                          ratio=comparison, orders=distributions, sign=sign, margin=margin,
                                          reasons=reasons, investigate=alerts, accepted=0 if reasons else sign)
                computed.append(dict(scale=scale, order=order, rounds=rounds, pairs=results))
            if any(e['pairs'][CPU[0]]['difference']['median']*e['pairs'][CPU[1]]['difference']['median'] < 0
                   for e in computed):
                for e in computed:
                    for clock in CPU:
                        e['pairs'][clock]['reasons'].append('relojes')
                        e['pairs'][clock]['accepted'] = 0
            for want, got in zip(computed, report['groups'][key][part], strict=True):
                same(want, {k: got[k] for k in want}, key+'/'+part)
                for name, values in want['pairs'].items():
                    signs[name].append(values['accepted'])
        agreement = {name: seq[0] if len(set(seq)) == 1 else 0 for name, seq in signs.items()}
        if agreement[CPU[0]] != agreement[CPU[1]]:
            agreement.update({clock: 0 for clock in CPU})
        signals[key] = agreement
    same(signals, report['signs'], 'Signos finales')
    return total


def replay(path, owner):
    raw = (path/'calendar.json').read_bytes()
    require(digest(raw) == CALENDAR, 'Calendario fijado por C')
    calendar = json.loads(raw)
    require(calendar['selected'] == NAME and calendar['order'] == ORDER and
            digest(b''.join(map(line, calendar['plan']))) == calendar['sha256'], 'Identidad del plan')
    a, pilots, pilot_status = phase(path, owner, calendar, True)
    b, rows, status = phase(path, owner, calendar, False)
    require(pilot_status['end'] < status['start'] and a['id'] != b['id'], 'Secuencia')
    for field in ('builds', 'machine', 'runner'):
        require(a[field] == b[field], field)
    if owner == 'D':
        for unit, env, series in [('pilot', a, pilots), ('series', b, rows)]:
            other = json.loads((C/unit/'environment.json').read_bytes())
            require(other['id'] != env['id'] and other['controls'] == env['controls'] and
                    other['builds'] == env['builds'], 'Identidad frente a C')
            prior = [json.loads(l) for l in gzip.decompress((C/unit/'rows.jsonl.gz').read_bytes()).splitlines()]
            stamps = {(x['utc'], x['start']) for x in prior}
            require(not any((x['utc'], x['start']) in stamps for x in series), 'Reutilización')
    report = json.loads(gzip.decompress((path/'analysis.json.gz').read_bytes()))
    alerts = check_pairs(rows, calendar, report)
    print(owner, 'avisos', dict(alerts), 'registros', status['sha256'])
    print(owner, 'tiempo exterior de la serie', (status['end']-status['start'])/1e9, 's')


if __name__ == '__main__':
    replay(Path(sys.argv[1]), sys.argv[2])
