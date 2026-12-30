"""Validación de una observación completa. Sin lecturas del sistema operativo."""
import re

from design import JOBS,MARKS,FIELDS,WAIT,LIMIT,arguments,require,signature
from pathlib import Path

REPORT = ('cycles','cpu_start','wall_start','wall_end','cpu_end','warm','sum','in_len','in_cap',
          'warm_len','warm_cap','out_len','out_cap','guard')
TIMES = ('wall_in','wall_out','ack','cpu_in','cpu_out')


def integer(x,minimum=0):
    return type(x) is int and x>=minimum


def expected_dumps(meta,job):
    pair=meta['inputs']['jobs'][job]
    return {phase+'.'+name:pair[field] for phase in 'wf'
            for name,field in [('src','source'),('out','output')]}


def report(value):
    require(re.fullmatch(r'\d+( \d+){13}\n',value),'Informe de salida')
    return dict(zip(REPORT,map(int,value.split()),strict=True))


def usage(value):
    match=re.fullmatch(r'@usage (\d+) (\d+) (\d+) 0 0\n',value)
    require(match,'Uso de wait4 o error del motor')
    return dict(zip(('user_us','system_us','peak_KiB'),map(int,match.groups()),strict=True))


def skeleton(index,sample,series,meta):
    r,key,engine,n=sample
    path=Path(meta['folder'])
    return dict(index=index,round=r,job=key,engine=engine,cycles=n,series=series,
                exe=str(path/engine),binary=meta['products'][engine],args=arguments(key,n,path),
                phase='control' if r<2 else 'medición')


def verify(row,index,sample,series,meta,machine):
    fixed=skeleton(index,sample,series,meta)
    require(all(row[k]==v and type(row[k]) is type(v) for k,v in fixed.items()),'Orden o identidad')
    r,key,engine,n=sample
    j=JOBS[key]
    require(integer(row['start'],1) and integer(row['end'],1) and
            0<row['end']-row['start']<LIMIT,'Plazo')
    pid=row['pid']
    require(integer(pid,1) and integer(row['launcher'],1) and pid!=row['launcher'] and
            row['parent']==row['launcher'] and row['observed_exe']==row['exe'],'PID o ejecutable')
    require(row['clock_id']==((~pid<<3)|2) and integer(row['resolution'],1),'Reloj de proceso')
    require(row['coordinator']==[machine['coordinator']] and row['affinity']==[machine['cpu']],
            'Afinidad de los dos procesos')
    threads=row['threads']
    count=2 if engine=='N' else 1
    require(len(threads)==count and str(pid) in threads and all(
        k.isdecimal() and v==[machine['cpu']] for k,v in threads.items()),'Hilos')
    require(row['exit']==0 and row['usage']==usage(row['stderr']) and row['usage']['peak_KiB']>0,
            'Terminación')
    require(row['dumps']==expected_dumps(meta,key),'Huella de la entrada o de la salida')
    v=report(row['stdout'])
    require(row['observed']==v and v['cycles']==n and v['warm']==j.sums[0] and
            v['sum']==j.sums[n//j.n],'Sumas, ciclos o informe')
    require(v['in_len']==j.source and v['in_cap']>=j.source and v['warm_len']==v['out_len']==j.output
            and v['warm_cap']==v['out_cap']>=j.output and v['guard']==j.guard,'Longitudes o capacidades')
    if engine=='Q':
        cap=j.pixels*(j.b+1)+22 if j.write else j.raster
        require(v['out_cap']==cap and v['in_cap']==j.source,'Peticiones de la referencia C')
    elif engine=='N' or not j.owned:
        require(v['out_cap']==j.output+2*j.guard and v['in_cap']==j.source,'Capacidad exacta')
    require(row['protocol']==MARKS and set(row['signals'])==set(MARKS),'Secuencia de señales')
    points=row['signals']
    cpu=0
    wall=row['start']
    for mark in MARKS:
        p=points[mark]
        require(all(integer(p[field],1) for field in TIMES),('Lecturas ausentes',mark))
        require(wall<=p['wall_in']<=p['wall_out']<=p['ack']<=row['end'],'Orden del acuse')
        require(cpu<=p['cpu_in']<=p['cpu_out'],'CPU decreciente')
        require(p['signal']==mark+'\n' and p['reply']=='GO\n' and p['sent']==3,'Señal o acuse')
        if mark=='E' and r==0:
            require(p['ack']-p['wall_out']>=WAIT,'Espera insuficiente')
        if mark!='A':
            memory=p['KiB']
            require(set(memory)==set(FIELDS) and all(integer(memory[k]) for k in FIELDS) and
                    0<memory['Rss'] and memory['Anonymous']<=memory['Rss'],'Páginas')
        wall=p['ack']
        cpu=p['cpu_out']
    a,b=points['S'],points['F']
    require(0<a['cpu_out']<=v['cpu_start']<=v['cpu_end']<=b['cpu_in'],'CPU interior')
    require(v['wall_start']>0 and 0<v['wall_end']-v['wall_start']<=b['wall_in']-a['ack'],
            'Tiempo interior')
    return signature(row)
