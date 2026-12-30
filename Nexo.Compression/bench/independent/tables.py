"""Segunda lectura de los dos relojes, sin invocar el planificador ni los verificadores de C."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from fractions import Fraction as Q
from hashlib import sha256
import io
import json
from math import comb
from pathlib import Path
import random
import re


LIMIT = Q(11, 10)
FRAMES = ('main', 'repeat')
KINDS = ['rss', 'idle', 'empty']
ROUNDS = range(2, 18)
P = ['RKA LKA', 'RKB LKB', 'RKA LOA', 'RKB LOB', 'LKA LOA', 'LKB LOB',
     'RKA ROA', 'RKB ROB', 'LKB LKA', 'RKB RKA',
     'ROA LOA', 'ROB LOB', 'LOB LOA', 'ROB ROA']
COLUMNS = 'r2 r3 r4 r5 r6 r7 r8 r9 r10 r11 r12 r13 r14 r15 r16 r17'.split()


def unique(items):
    dd = {}
    for k, v in items:
        assert k not in dd, k
        dd[k] = v
    return dd


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def stamp(value):
    return sha256(value).hexdigest()


def plain(path):
    return stamp(path.read_bytes())


def middle(items):
    xs = sorted(items)
    h, odd = divmod(len(xs), 2)
    assert h or odd
    return Q(xs[h]) if odd else (Q(xs[h - 1]) + Q(xs[h])) / 2


def numbers(values):
    m = middle(values)
    return [m, middle(abs(x - m) for x in values), min(values), max(values)]


def category(values, active=True):
    lo, hi = sorted(values)[3::9]
    if not active:
        return 'solo_RSS'
    if middle(values) > LIMIT:
        return 'alerta'
    if lo <= 1 <= hi:
        return 'incluye_1'
    return 'mayor' if lo > 1 else 'menor'


def show(x):
    if x is None:
        return '-'
    return f'{float(x):.8f}' if isinstance(x, Q) else str(x)


def decode(path):
    with path.open('r', newline='') as stream:
        records = csv.DictReader(stream, delimiter='\t')
        header = records.fieldnames
        assert len(header) == len(set(header))
        for row in records:
            assert None not in row and None not in row.values()
            yield row


def fields(row, names, values):
    for name, value in zip(names, values, strict=True):
        assert row[name] == show(value), (row['key'], name, row[name], show(value))


def actual(path, keys):
    table = {}
    for row in decode(path):
        tag = tuple(row[x] for x in keys.split())
        assert tag not in table, tag
        table[tag] = row
    return table


def accept_int(x):
    assert type(x) is int and x >= 0, repr(x)


def validate(sample, spec, io_info, round_number, key, variant, position, corrected):
    # La igualdad de JSON sobre int, float y bool no basta para asegurar cardinalidades.
    noninteger = {'key', 'control'}
    noninteger.update({'variant'} if corrected else {'side', 'family'})
    expected = set('round calls ns used made rss idle empty'.split()) | noninteger
    mode = spec['mode']
    if corrected:
        expected.add('position')
    if mode == 'example':
        noninteger.update(('children', 'stdout', 'file'))
        expected.update(('children', 'stdout', 'file'))
    else:
        expected.update(('fnv', 'probe'))
        if mode == 'init':
            expected.add('steps')
        else:
            expected.update(('opens', 'copies', 'copied'))
            if mode == 'file':
                noninteger.add('file')
                expected.add('file')
    assert set(sample) == expected, (key, expected ^ set(sample))
    for field in expected - noninteger:
        accept_int(sample[field])
    assert (sample['round'], sample['key']) == (round_number, key)
    if corrected:
        assert (sample['variant'], sample['position']) == (variant, position)
    else:
        assert sample['family'] + '/' + sample['side'] == variant
    assert 0 < sample['calls'] <= sample['ns'] and sample['ns'] >= 250000000
    assert min(sample[field] for field in KINDS) > 0
    assert (sample['used'], sample['made']) == (spec['used'], spec['made'])
    ctl = sample['control']
    assert type(ctl) is list and len(ctl) == {'example':4, 'init':8}.get(mode, 10)
    for item in ctl:
        accept_int(item)
    assert ctl[-1] == sample['idle']
    if mode in ('file', 'example'):
        assert sample['file'] == spec['output_sha']
    if mode == 'example':
        assert ctl[:2] == [spec['used'], spec['made']] and ctl[2] > 0
        assert sample['stdout'] == io_info[key]['stdout']
        assert type(sample['children']) is list and len(sample['children']) == sample['calls']
        for item in sample['children']:
            assert type(item) is list and len(item) == 2
            for value in item:
                accept_int(value)
            assert min(item) > 0
        ns, peaks = zip(*sample['children'], strict=True)
        assert sum(ns) == sample['ns'] and max(peaks) == sample['rss'] and sum(ns[:-1]) < 250000000
        return
    assert spec['fnv'] == sample['fnv'] < 2**32 and sample['probe'] < 2**32
    if mode == 'init':
        assert sample['steps'] == spec['steps']
        assert ctl[:-1] == [0, 0, spec['used'], 0 if key.endswith('-create') else 4096, 0, 0, 0]
        assert sample['probe'] == (sample['steps'] + sample['fnv']) * sample['calls'] % 2**32
    else:
        for field in ('copies', 'copied', 'opens'):
            assert sample[field] == spec[field]
        chunk = spec['chunk']
        expected_input = 0 if mode == 'file' else spec['used'] // spec['repeat']
        expected_room = {'pre': spec['made'] + 1, 'flow': chunk, 'file': chunk, 'own': 0, 'sink': 0}[mode]
        assert ctl[:-1] == [0,0,expected_input,expected_room,0,0,0,0,chunk if mode == 'file' else 0]
        if mode == 'file':
            assert spec['opens'] == io_info[key]['opens']
        if mode in ('file', 'flow', 'sink'):
            assert sample['probe'] == 0


def sequence(key, n, r, t, corrected):
    reverse = (r + n + t) % 2
    if corrected:
        # Reflejar la primera mitad cambiando la familia conserva producto y compilador.
        left = ['LOA LOB LKB LKA', 'LKA LKB LOB LOA', 'LOB LOA LKA LKB', 'LKB LKA LOA LOB'][(n+r//2)%4].split()
        order = left + ['R' + item[1:] for item in reversed(left)]
        return order[::-1] if reverse else order
    if key.startswith('inicio.'):
        x, y = ('checked', 'classic') if reverse else ('classic', 'checked')
        return [x+'/A', x+'/B', y+'/B', y+'/A']
    return ['main/'+s for s in ('BA' if reverse else 'AB')]


def pairs(key, corrected):
    if corrected:
        for rule in sorted(P):
            test, ref = rule.split()
            yield [key, test, ref], test, ref
    elif key.startswith('inicio.'):
        for test, ref in (('classic/B','classic/A'), ('checked/B','checked/A'), ('checked/A','classic/A'), ('checked/B','classic/B')):
            yield [key, *ref.split('/'), *test.split('/')], test, ref
    else:
        yield [key, 'main','A','main','B'], 'main/B', 'main/A'


def exclusions(sample, check):
    rejected = []
    check(sample)

    def amend(name, data):
        try:
            check(data)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError(name)

    for field in ('round','calls','ns','used','made','rss','idle','empty'):
        amend(field+'-float', dict(sample, **{field:float(sample[field])}))
    for name, replacement in [('null',None), ('empty',[]), ('short',sample['control'][:-1]),
                              ('float',list(map(float,sample['control']))), ('extra',sample['control']+[0])]:
        amend('control-'+name, dict(sample, control=replacement))
    amend('new-field', dict(sample, unknown=0))
    amend('short-clock', dict(sample, ns=249999999))
    if 'position' in sample:
        amend('position-float', dict(sample, position=float(sample['position'])))
    if 'children' in sample:
        children = deepcopy(sample['children'])
        children[0][1] = float(children[0][1])
        amend('child-float', dict(sample, children=children))
    return rejected


def parse(folder, owner, corrected, specs, keys, label, io_info, positions, negatives):
    index = {key:i for i,key in enumerate(sorted(specs))}
    t = FRAMES.index(label)
    seed = int('1951'+owner+('407' if corrected else '307'), 16)
    path = folder/(label+'.jsonl')
    rows = defaultdict(list)
    if not keys:
        assert not path.exists()
        return rows, 0, None
    prev = stamp(plain(folder/'system.json').encode()+encode(label))
    batches = 0
    with path.open('rb') as f:
        for r in range(18):
            schedule = sorted(keys)
            random.Random(seed + r + 1000*t).shuffle(schedule)
            for u, key in enumerate(schedule):
                raw = f.readline()
                entry = json.loads(raw, object_pairs_hook=unique)
                assert raw == encode(entry) + b'\n'
                order = sequence(key,index[key],r,t,corrected)
                observed = entry.pop('seal')
                prev = stamp(prev.encode()+encode(entry))
                assert observed == prev
                data = entry.pop('samples' if corrected else 'pairs')
                head = dict(index=r*len(schedule)+u, round=r, key=key)
                if corrected:
                    head['order'] = order
                    fields(positions.pop((label,str(r),str(head['index']),key)), ['p'+str(i) for i in range(8)], order)
                assert encode(head) == encode(entry)
                assert type(data) is list
                for pos, (sample, variant) in enumerate(zip(data, order, strict=True)):
                    def check(s):
                        validate(s, specs[key], io_info, r, key, variant, pos, corrected)
                    mode = specs[key]['mode']
                    if mode not in negatives:
                        negatives[mode] = exclusions(sample,check)
                    check(sample)
                    batches += 1
                    if r >= 2:
                        rows[key,variant].append(dict(sample, pos=pos))
        assert not f.read()
    assert batches == 18*len(rows)
    return rows,batches,prev


def summarize(row, values, spec, corrected):
    n, size = spec['orig'],spec['compressed']
    duration = [Q(x['ns'], x['calls']) for x in values]
    assert [x['round'] for x in values] == list(ROUNDS)
    rates = [Q(n*1000000000, 1048576)/v for v in duration] if n else []
    fraction = Q(size,n) if n and (corrected or size) else None
    fields(row, 'bytes compressed fraction calls'.split(), (n,size,fraction,sum(x['calls'] for x in values)))
    fields(row, 'ns_op mad min max'.split(), numbers(duration))
    fields(row, 'MiB_s mad_MiB_s min_MiB_s max_MiB_s'.split(), numbers(rates) if n else [None]*4)
    for field in KINDS:
        fields(row, [field+'_kib','mad_'+field,'min_'+field,'max_'+field], numbers([v[field] for v in values]))
    if corrected:
        fields(row, COLUMNS, list(map(str,duration)))
    return duration


def ratio_info(row, top, ref, ratios, state, corrected, delta):
    q = sorted(ratios)
    a = [ratio for ratio, x, y in zip(ratios,top,ref,strict=True) if (x['pos'] < y['pos']) == corrected]
    b = [ratio for ratio, x, y in zip(ratios,top,ref,strict=True) if (x['pos'] > y['pos']) == corrected]
    assert len(a) == len(b) == 8
    first, second = middle(a), middle(b)
    drift = middle(ratios[8:])/middle(ratios[:8])
    split = int(min(first,second) <= 1 <= max(first,second))
    fields(row, 'median mad min max q04 q13'.split(), [*numbers(ratios), q[3], q[12]])
    fields(row, 'first8 last8 drift reaches_1_10 order_disagrees'.split(),
           [middle(ratios[:8]), middle(ratios[8:]), drift, int(q[12] >= LIMIT),split])
    if corrected:
        fields(row, 'variant_first reference_first includes_1 alert exact_median scope'.split(),
               [first,second,int(q[3] <= 1 <= q[12]), int(state=='alerta'), str(middle(ratios)),
                'K' if row['variant'][1] == 'K' else 'control_O'])
        fields(row, COLUMNS, list(map(str,ratios)))
    else:
        fields(row, ['AB','BA','delta_rss_kib','state'], [first,second,delta,state])
        fields(row, COLUMNS, ratios)
    return int(split), drift


def series(rows, specs, label, corrected, tables, target):
    summary, comparison, memory, growth = tables
    rates = {}
    flags = {'rss':[], 'time':[]}
    if corrected:
        flags['lower_above_one'] = []
    for (key, variant), values in rows.items():
        mark = (label,key,*variant.split('/'))
        rates[key,variant] = summarize(summary.pop(mark),values,specs[key],corrected)
    for key in sorted({k for k,v in rows}):
        for tag, test, ref in pairs(key,corrected):
            mark = (label,*tag)
            top, base = rows[key,test], rows[key,ref]
            ratios = [x/y for x,y in zip(rates[key,test],rates[key,ref],strict=True)]
            state = category(ratios, not key.startswith('ram.'))
            lo, hi = sorted(ratios)[3::9]
            if state == 'alerta':
                flags['time'].append(tag)
            if corrected and lo > 1:
                flags['lower_above_one'].append(tag)
            deltas = []
            for metric in KINDS:
                x, y = ([i[metric] for i in vs] for vs in (top,base))
                deltas.append(middle(x)-middle(y))
                paired = [a-b for a,b in zip(x,y,strict=True)]
                if corrected:
                    rec = memory.pop((*mark,metric))
                    fields(rec,'current prior difference paired mad min max'.split(),
                           [middle(x),middle(y),deltas[-1],*numbers(paired)])
                    fields(rec,COLUMNS,paired)
            if deltas[0] > 0:
                flags['rss'].append(tag)
            split, drift = ratio_info(comparison.pop(mark), top,base,ratios,state,corrected,deltas[0])
            assert (key,test,ref) not in target
            target[key,test,ref] = dict(state=state, median=middle(ratios), lower=lo, upper=hi, split=split, drift=drift,
                                         rss=deltas[0], idle=deltas[1], empty=deltas[2])
        if key.startswith('ram.') and '128.' in key:
            small = key.replace('128.','8.')
            for s in 'AB':
                x,y = (rows[k,'main/'+s] for k in (key,small))
                high,low = (middle(v['rss'] for v in dataset) for dataset in (x,y))
                paired = [v['rss']-w['rss'] for v,w in zip(x,y,strict=True)]
                fields(growth.pop((label,key,s)), 'small large delta median_paired mad min max control_small control_large'.split(),
                       [low,high,high-low,*numbers(paired),middle(v['idle'] for v in y),middle(v['idle'] for v in x)])
                if high > low:
                    flags['rss'].append([key,'growth',s,small,s])
    return flags


def observations(folder, owner, corrected):
    specs = read(folder/'selection.json')
    assert len(specs) == (9 if corrected else 106)
    io_info = {} if corrected else read(folder/'A/io.json')
    stable = 'series key '
    pk = stable + ('variant' if corrected else 'family side')
    pr = stable + ('variant reference' if corrected else 'base_family base_side family side')
    tables = [actual(folder/'summary.tsv',pk), actual(folder/'ratios.tsv',pr),
              actual(folder/'memory.tsv',pr+' metric') if corrected else {},
              {} if corrected else actual(folder/'growth.tsv',stable+'side')]
    positions = actual(folder/'positions.tsv','series round index key') if corrected else {}
    summary = dict(owner=owner, manifest=plain(folder/'SHA256SUMS'), plan=plain(folder/'selection.json'), series={})
    sets, marks = [],[]
    keys = set(specs)
    for t,label in enumerate(FRAMES):
        negative = {}
        rows,lots,hash_end = parse(folder,owner,corrected,specs,keys,label,io_info,positions,negative)
        result = {}
        flags = series(rows,specs,label,corrected,tables,result)
        assert encode(flags) == encode(read(folder/('again.json' if t else 'alerts.json')))
        if not t:
            assert lots == (1296 if corrected else 4140)
            if not corrected:
                keys = {x[0] for x in flags['rss'] + flags['time']}
                for key in sorted(keys):
                    if key.startswith('ram.'):
                        keys.add(key.replace('128.','8.') if '128.' in key else key.replace('8.','128.'))
        print(owner,label,lots,len(result),{k:len(v) for k,v in flags.items()})
        summary['series'][label] = dict(lots=lots, groups=lots//18, chain=hash_end, negatives=negative,
            comparisons=len(result), alerts={k:len(v) for k,v in flags.items()},
            intervals={
                scope:dict(classification=dict(Counter(v['state'] for v in selected)),
                           order_split=sum(v['split'] for v in selected),
                           includes_one=sum(v['lower']<=1<=v['upper'] for v in selected),
                           reaches_limit=sum(v['upper']>=LIMIT for v in selected),
                           lower_above_one=sum(v['lower']>1 for v in selected),
                           increases={metric:sum(v[metric]>0 for v in selected) for metric in KINDS})
                for scope in (['O','K'] if corrected else ['O','RAM'])
                for selected in [[v for k,v in result.items() if (k[1][1] if corrected else
                    'RAM' if k[0].startswith('ram.') else 'O') == scope]]})
        sets.append(result)
        marks.append(flags)
    assert not any(tables) and not positions
    common = {kind:[x for x in marks[0][kind] if x in marks[1][kind]] for kind in marks[0]}
    decision = read(folder/'decision.json')
    expected = dict(owner=owner, persistent_rss=common['rss'])
    if corrected:
        expected.update(blocks=[x for x in common['time'] if x[1][1]=='K'],
                        original_control=[x for x in common['time'] if x[1][1]=='O'],
                        classical_review=[x for x in common['lower_above_one'] if x[1].startswith('LK')],
                        persistent_lower=common['lower_above_one'],comparisons=126,lots=[1296,1296],
                        limits_per_series=90,controls_per_series=36,
                        single_series=[[t,*x] for t in range(2) for x in marks[t]['time'] if x not in common['time']])
        expected['time_gate'] = 'FAIL' if expected['blocks'] else 'REVIEW' if expected['classical_review'] else 'PASS'
    else:
        expected.update(blocks=common['time'], samples=4140, repeats=len(keys),
                        repeated=summary['series']['repeat']['lots'],
                        first_time=len(marks[0]['time']),first_rss=len(marks[0]['rss']))
    for k,v in expected.items():
        assert encode(decision[k]) == encode(v), k
    summary['decision'] = expected
    return sets,summary


def output(datasets):
    buf = io.StringIO()
    write = csv.writer(buf, delimiter='\t', lineterminator='\n').writerow
    columns = ['state','median','lower','upper','split','drift',*KINDS]
    labels = ['C.main','C.repeat','D.main','D.repeat']
    write(['key','test','reference',*(s+'.'+t for s in labels for t in columns),
           'C_repeated','D_repeated','D_over_C_main'])
    for key in sorted(datasets[0]):
        assert key in datasets[2]
        out = list(key)
        for dataset in datasets:
            if key in dataset:
                out.extend(show(dataset[key][field]) for field in columns)
            else:
                out.extend('-' for _ in columns)
        for a,b in ((0,1),(2,3)):
            out.append(int(all(key in datasets[i] and datasets[i][key]['state']=='alerta' for i in (a,b))))
        out.append(show(datasets[2][key]['median']/datasets[0][key]['median']))
        write(out)
    return buf.getvalue()


def threshold_control():
    epsilon = Q(1,10**20)
    at = [LIMIT]*16
    slight = [LIMIT+epsilon]*16
    assert show(middle(at)) == show(middle(slight))
    assert category(at) == 'mayor' and category(slight) == 'alerta'
    assert category([LIMIT-epsilon]*16) == 'mayor' and category(slight,False) == 'solo_RSS'
    assert category([Q(1,2)]*3+[1]*10+[Q(3,2)]*3)=='incluye_1'
    assert category([Q(1,2)]*13+[Q(2,1)]*3)=='menor'
    def power(p):
        return sum(comb(16,k)*p**k*(1-p)**(16-k) for k in range(13,17))
    return dict(coverage=str(1-2*power(Q(1,2))),power_80=str(power(Q(4,5))),power_90=str(power(Q(9,10))),
                limit=str(LIMIT),epsilon=str(epsilon))


def run(args):
    meta = {'scope':args.scope, 'interval':threshold_control()}
    series_c,meta['C'] = observations(args.report_c,'C',args.scope=='K')
    series_d,meta['D'] = observations(args.report_d,'D',args.scope=='K')
    assert meta['C']['plan'] == meta['D']['plan']
    assert set(series_c[0]) == set(series_d[0])
    assert all(meta['C']['series'][k]['chain'] != meta['D']['series'][k]['chain'] for k in FRAMES
               if meta['C']['series'][k]['lots'] or meta['D']['series'][k]['lots'])
    results = {'pairs.tsv':output([*series_c,*series_d]),
               'readback.json':json.dumps(meta,ensure_ascii=False,indent=2,sort_keys=True)+'\n'}
    if args.write:
        args.output.mkdir(parents=True,exist_ok=False)
        for name,data in results.items():
            (args.output/name).write_text(data)
    for name,data in results.items():
        assert (args.output/name).read_bytes() == data.encode()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Se necesitan aserciones')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scope',choices=['O','K'])
    for option in ('report_c','report_d','output'):
        p.add_argument(option,type=Path)
    p.add_argument('--write',action='store_true')
    run(p.parse_args())
