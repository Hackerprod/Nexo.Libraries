"""Estimaciones por ruta, diferencias emparejadas y consenso entre dos series."""
from collections import defaultdict
from statistics import median,quantiles

from design import JOBS,FIELDS,MARKS,require

CPU='cpu_ns_op'
INNER='inner_cpu_ns_op'
RAM=('W-P_KiB','F-S_KiB','peak_KiB')
PEAK=RAM[-1]


def metrics(row):
    points=row['signals']
    v=row['observed']
    job=JOBS[row['job']]
    n=row['cycles']
    def elapsed(a,b,clock):
        return points[b][clock+'_in']-points[a][clock+'_out']
    result=dict(cpu_ns=elapsed('S','F','cpu'),inner_cpu_ns=v['cpu_end']-v['cpu_start'],
                wall_ns=points['F']['wall_in']-points['S']['ack'],
                inner_wall_ns=v['wall_end']-v['wall_start'],
                empty_ns=elapsed('E','S','cpu'),empty_wall_ns=elapsed('E','S','wall'),
                load_cpu_ns=elapsed('B','P','cpu'),warm_cpu_ns=elapsed('P','W','cpu'),
                teardown_cpu_ns=elapsed('W','E','cpu'),process_wall_ns=row['end']-row['start'],
                startup_wall_ns=points['B']['wall_in']-row['start'],
                final_wall_ns=row['end']-points['F']['ack'],**row['usage'])
    for key in ('cpu','inner_cpu','wall','inner_wall'):
        ns=result[key+'_ns']
        result[key+'_ns_op']=ns/n
        for unit,work in [('MPix_s',job.pixels/1e6),('raster_MiB_s',job.raster/2**20),
                          ('file_MiB_s',job.file/2**20)]:
            result[key+'_'+unit]=work*n*1e9/ns if ns else 0
    for mark in MARKS[1:]:
        for field in FIELDS:
            result[f'{mark}_{field}_KiB']=points[mark]['KiB'][field]
    for a,b in ('BP','PW','ES','SF'):
        result[f'{b}-{a}_KiB']=points[b]['KiB']['Anonymous']-points[a]['KiB']['Anonymous']
    for key in ('in_cap','out_cap','warm_cap'):
        result[key]=v[key]
    return result


def stats(values):
    seq=list(values)
    require(len(seq)==6,'Seis observaciones por grupo')
    q1,m,q3=quantiles(seq,n=4,method='inclusive')
    return dict(values=seq,q1=q1,median=m,q3=q3,mad=median(abs(v-m) for v in seq))


def cpu_reasons(rows,data,wait,ratio):
    reasons=[]
    gross=data['cpu_ns']
    inner=data['inner_cpu_ns']
    if min(*gross['values'],*inner['values'])==0:
        reasons.append('duración nula')
    if any(r['resolution']*20>=min(a,b) for r,a,b in zip(rows,gross['values'],inner['values'],strict=True)):
        reasons.append('resolución')
    if any(empty*20>=cpu for empty,cpu in zip(data['empty_ns']['values'],gross['values'],strict=True)):
        reasons.append('vacío')
    if wait['empty_ns']*4>=wait['empty_wall_ns']:
        reasons.append('espera')
    if gross['mad']*20>gross['median']:
        reasons.append('MAD')
    if ratio is None or not 1.25<=ratio<=3:
        reasons.append('escala')
    return reasons


def groups(rows):
    batches=defaultdict(list)
    waits={}
    for row in rows:
        key=row['job']+row['engine']
        if row['round']==0:
            waits[key]=metrics(row)
        elif row['round']>=2:
            s=row['cycles']//JOBS[row['job']].n
            batches[key+str(s)].append(row)
    require(len(batches)==50 and len(waits)==25,'Grupos incompletos')
    info={}
    for key,observations in batches.items():
        data=[metrics(r) for r in observations]
        info[key]={k:stats(x[k] for x in data) for k in data[0]}
    pages={}
    for engine in 'NRQ':
        for scale in '12':
            route=info['f'+engine+scale]
            delta=route['P-B_KiB']['median']*1024
            size=JOBS['f'].raster
            good=abs(size-delta)*10<=size and not swapped(route)
            pages[engine+scale]=dict(expected=size,observed=delta,valid=good,error=abs(delta-size)/size)
    result={}
    for key,observations in sorted(batches.items()):
        name,engine,scale=key
        j=JOBS[name]
        values=info[key]
        base=info[key[:2]+'1']['cpu_ns']['median']
        ratio=info[key[:2]+'2']['cpu_ns']['median']/base if base else None
        wait=waits[key[:2]]
        cpu=cpu_reasons(observations,values,wait,ratio)
        ram=[] if pages[engine+scale]['valid'] else ['páginas']
        if swapped(values):
            ram.append('intercambio')
        dominant=any(x*2>=y for x,y in zip(values['B_Rss_KiB']['values'],values[PEAK]['values'],strict=True))
        margin=max(64,*(abs(x) for x in values['S-E_KiB']['values']))
        result[key]=dict(rounds=[r['round'] for r in observations],cycles=observations[0]['cycles'],stats=values,
                         shape=[j.w,j.h,j.b],file=j.file,raster=j.raster,raster_per_file=j.raster/j.file,
                         guard=j.guard,mode='propia' if j.owned else 'prestada',
                         wait={k:wait[k] for k in ('empty_ns','empty_wall_ns')},
                         cpu_uncertain=cpu,ram_uncertain=ram,base_dominates=dominant,
                         margin_KiB=margin,ratio_2n_n=ratio)
    return result,pages


def swapped(values):
    return any(max(values[m+'_Swap_KiB']['values'])>0 for m in MARKS[1:])


def sign(seq,margin):
    if sum(x>margin for x in seq)>=5:
        return 1
    if sum(x< -margin for x in seq)>=5:
        return -1
    return 0


def paired(data):
    contrasts={}
    for key,job in JOBS.items():
        for engine in job.engines[1:]:
            contrary=False
            for scale in '12':
                a,b=data[key+'N'+scale],data[key+engine+scale]
                require(a['rounds']==b['rounds'],'Rondas de los pares')
                diff={}
                for field in (CPU,INNER,*RAM):
                    left,right=(x['stats'][field] for x in (a,b))
                    delta=stats(x-y for x,y in zip(left['values'],right['values'],strict=True))
                    cpu=field in (CPU,INNER)
                    margin=0 if cpu else a['margin_KiB']+b['margin_KiB']
                    reasons='cpu_uncertain' if cpu else 'ram_uncertain'
                    valid=not a[reasons] and not b[reasons]
                    if field==PEAK and (a['base_dominates'] or b['base_dominates']):
                        valid=False
                    ratio=left['median']/right['median'] if (cpu or field==PEAK) and right['median'] else None
                    trend=sign(delta['values'],margin)
                    diff[field]=dict(**delta,margin=margin,sign=trend,ratio=ratio,uncertain=not valid,
                                     accepted=trend if valid else 0)
                contrary |= diff[CPU]['median']*diff[INNER]['median']<0
                contrasts[key+engine+scale]=diff
            for scale in '12':
                diff=contrasts[key+engine+scale]
                diff['contrary']=contrary
                if contrary:
                    for metric in (CPU,INNER):
                        diff[metric].update(uncertain=True,accepted=0)
                diff['investigate_cpu']=(diff[CPU]['ratio'] or 0)>2
                diff['investigate_peak']=(diff[PEAK]['ratio'] or 0)>1.25 and not diff[PEAK]['uncertain']
    require(len(contrasts)==26,'Contrastes incompletos')
    return contrasts


def consensus(*reports):
    require(len(reports) in (1,2),'Número de series')
    result={}
    for name,j in JOBS.items():
        for ext in j.engines[1:]:
            key=name+ext
            values={}
            for metric in (CPU,INNER,*RAM):
                decisions=[r['pairs'][key+scale][metric]['accepted'] for r in reports for scale in '12']
                values[metric]=decisions[0] if len(set(decisions))==1 else 0
            result[key]=values
    return result


def analyze(rows):
    data,pages=groups(rows)
    result=dict(groups=data,pages=pages,pairs=paired(data))
    result['two_scales']=consensus(result)
    return result
