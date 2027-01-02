"""Auditoría de una serie y, opcionalmente, contraste con la otra. Sin red ni recompilación."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

import analysis
import build
import diagnosis
from design import HERE,JOBS,QOI,VERSION,calendar,digest,line,read,require,schedule,signature
import record

FILES=('environment.json','controls.json','status.json','rows.jsonl.gz','analysis.json.gz')


def hex_digest(value):
    return isinstance(value,str) and bool(re.fullmatch('[a-f0-9]{64}',value))


def instruments(meta):
    diagnosis.validate(meta['paths'])
    require(meta['paths']['flags']==diagnosis.FLAGS and hex_digest(meta['paths']['source'])
            and hex_digest(meta['paths']['binary']),'Diagnóstico incompleto')
    require(meta['sources']==build.sources() and meta['calendar']==calendar(),'Fuentes y calendario')
    expected=read(HERE/'oracle.json')
    require(expected==meta['inputs'],'Datos de §9')
    data={}
    for key,j in JOBS.items():
        pair=expected['jobs'][key]
        data[j.path]=pair['source']
        target='l.bin' if key=='l' else j.base+('.bin' if j.write else '.raw')
        data[target]=pair['output']
        require(pair['checks']==list(j.sums),'Sumas del modelo')
    require(data==meta['data'],'Huellas de datos')
    require(meta['packages']==build.dependencies() and meta['flags']==build.FLAGS,'Herramientas y opciones')
    revision=meta['commit']['revision']
    require(build.check_commit(revision,meta['sources'])==meta['commit'],'Producto o instrumentos fuera de revisión')
    tools=meta['tools']
    require(tools['compiler']['info']==tools['nexo']['version']==dict(version='0.9.0',revision=VERSION,dirty=False),
            'Identidad de Nexo')
    require(tools['gcc_version']=='14.2.0' and tools['rustc']['version'].startswith('rustc 1.99.1 ') and
            tools['python']['version'].startswith('3.12.14 ') and tools['qoi']['sha256']==QOI,'Versiones externas')
    for key in ('nexo','python','gcc','rustc','cargo','linker','qoi'):
        require(hex_digest(tools[key]['sha256']) and Path(tools[key]['path']).is_absolute(),('Herramienta',key))
    for key in ('std','runtime'):
        inventory=tools['compiler'][key]
        require(inventory['count']>0 and hex_digest(inventory['sha256']),'Árbol de Nexo')
    require(set(meta['products'])==set(build.ARTIFACTS) and all(hex_digest(v) for v in meta['products'].values()),
            'Binarios ausentes')
    for key in ('Rgb8','Rgba8'):
        block=meta['audit'][key]
        require(hex_digest(block['interval_hash']) and f'Once_{key}' in block['once'] and block['branches']>=1,
                'Inspección del bucle')


def check_environment(env,controls):
    host=env['machine']
    require(env['owner'] in ('C','D') and not env['smoke'] and signature(controls)==env['controls'],
            'Serie de control o referencias inválidas')
    require(host['cpu']!=host['coordinator'] and all(host[k] in host['available'] for k in ('cpu','coordinator')),
            'CPU declaradas')
    require(host['page']>0 and all(host[k] for k in ('model','platform','boot','flags')),'Equipo incompleto')
    require(all(v==('1' if k!='LD_PRELOAD' else None) for k,v in host['env'].items()),'Variables de entorno')
    require(set(controls)=={name+e for name,j in JOBS.items() for e in j.engines},'Faltan controles')
    meta=env['build']
    for pair,control in controls.items():
        key,e=pair
        j=JOBS[key]
        expected=record.expected_dumps(meta,key)
        require(control['binary']==meta['products'][e] and control['dumps']==expected,'Control de contenido')
        values=control['report']
        require(set(values)==set(record.REPORT)-{'cpu_start','cpu_end','wall_start','wall_end'} and
                (values['cycles'],values['warm'],values['sum'])==(j.n,j.sums[0],j.sums[1]),'Control de sumas')


def validate(rows,env,controls,status):
    check_environment(env,controls)
    require(status['complete'] is True and status['series']==signature(env),'Identidad o serie incompleta')
    plan=schedule()
    require(len(rows)==status['total']==len(plan)==350,'Recuento de hijos')
    prior=status['start']
    for index,(row,sample) in enumerate(zip(rows,plan,strict=True)):
        require(row['start']>=prior,'Solapamiento de procesos')
        record.verify(row,index,sample,status['series'],env['build'],env['machine'])
        fixed=controls[row['job']+row['engine']]['report']
        require(all(row['observed'][k]==v for k,v in fixed.items() if k not in ('cycles','sum')),'Cambió el destino')
        prior=row['end']
    require(prior<=status['end'],'Cierre de la serie')
    for attempt in status['attempts']:
        i=attempt['index']
        require(0<=i<len(plan) and list(plan[i])==attempt['sample'] and attempt['error'] and
                attempt['row']['series']==status['series'],'Intento sin identificar')
    require(Counter(x['engine'] for x in rows)=={'N':168,'R':126,'Q':56},'Motores')


def independent(left,right):
    env1,a=left
    env2,b=right
    require({env1['owner'],env2['owner']}=={'C','D'} and env1['id']!=env2['id'],'Se requieren dos series')
    for field in ('commit','sources','inputs','packages','calendar','flags'):
        require(env1['build'][field]==env2['build'][field],('Comparabilidad',field))
    require(env1['build']['products']['N']==env2['build']['products']['N'],'Ejecutable Nexo distinto')
    require(env1['machine']['model']==env2['machine']['model'],'Modelo de CPU')
    def identities(env,rows):
        return {(env['machine']['boot'],x['pid'],x['start'],x['utc']) for x in rows}
    require(identities(env1,a).isdisjoint(identities(env2,b)),'Registros reutilizados')
    if env1['machine']['boot']==env2['machine']['boot']:
        require(a[-1]['end']<b[0]['start'] or b[-1]['end']<a[0]['start'],'Series solapadas')


def reject(reason,action,*args):
    try:
        action(*args)
    except ValueError:
        return
    raise AssertionError('Mutación aceptada '+reason)


def same_report(actual,expected):
    require(line(actual)==line(expected),'Análisis distinto del regenerado')


def negative(rows,env,controls,status,report):
    """Controles de identidad, orden, relojes, contenido y clasificación."""
    report0=rows[0]
    validate(rows,env,controls,status)
    for name,changed in [('falta',rows[:-1]),('alta',[*rows,report0]),
                         ('doble',[rows[1],*rows[1:]]),('permuta',[rows[1],report0,*rows[2:]])]:
        reject(name,validate,changed,env,controls,status)
    for key in ('plazo','reloj','espera','acuse','suma','huella','afinidad','señal','retroceso',
                'cpu_interior','reloj_cero','pared_interior','binario','ciclos','pid','guardas'):
        row=deepcopy(report0)
        s=row['signals']
        v=row['observed']
        if key=='plazo':
            row['end']=row['start']+20_000_000_001
        elif key=='reloj':
            row['clock_id']-=8
        elif key=='espera':
            s['E']['ack']=s['E']['wall_out']+1
        elif key=='acuse':
            s['P']['ack']=s['P']['wall_in']-1
        elif key=='suma':
            v['sum']+=1
        elif key=='huella':
            row['dumps']['w.src']='0'*64
        elif key=='afinidad':
            row['affinity']=row['coordinator']
        elif key=='señal':
            del s['P']
        elif key=='retroceso':
            s['W']['cpu_in']=s['P']['cpu_out']-1
        elif key=='cpu_interior':
            v['cpu_end']=s['F']['cpu_in']+1
        elif key=='reloj_cero':
            v['cpu_start']=0
        elif key=='pared_interior':
            v['wall_end']=v['wall_start']+s['F']['wall_in']-s['S']['ack']+1
        elif key=='binario':
            row['binary']='1'*64
        elif key=='ciclos':
            v['cycles']+=1
        elif key=='pid':
            row['pid']+=1
        elif key=='guardas':
            v['guard']+=1
        row['stdout']=' '.join(str(v[name]) for name in record.REPORT)+'\n'
        reject(key,validate,[row,*rows[1:]],env,controls,status)
    other=deepcopy(env)
    other.update(owner='D' if env['owner']=='C' else 'C',id='id alternativo')
    reject('reutilización',independent,(env,rows),(other,rows))
    false=deepcopy(report)
    false['pages']['N1']['valid']=not false['pages']['N1']['valid']
    reject('páginas falsas',same_report,false,report)
    altered=deepcopy(rows)
    for row in altered:
        if row['job']=='f' and row['engine']=='N':
            row['signals']['P']['KiB']['Anonymous']=row['signals']['B']['KiB']['Anonymous']
    # La lectura es posible, aunque el control ya no permite atribuir la diferencia de RAM.
    validate(altered,env,controls,status)
    result=analysis.analyze(altered)
    require(not result['pages']['N1']['valid'] and result['groups']['aN1']['ram_uncertain'] and
            result['pairs']['aR1']['W-P_KiB']['uncertain'],'Falso control de incertidumbre de RAM')
    altered=deepcopy(rows)
    case=next(row for row in altered if row['round']>=2)
    case['observed']['cpu_end']=case['observed']['cpu_start']
    case['stdout']=' '.join(str(case['observed'][k]) for k in record.REPORT)+'\n'
    validate(altered,env,controls,status)
    key=case['job']+case['engine']+str(case['cycles']//JOBS[case['job']].n)
    require('duración nula' in analysis.analyze(altered)['groups'][key]['cpu_uncertain'],'CPU nula')


def index(folder):
    return ''.join(f'{digest(folder/name)}  {name}\n' for name in sorted(FILES)).encode()


def verify(folder,publish=None):
    # En la publicación se parte de archivos brutos de la ejecución.
    if publish is None:
        require(not any(p.is_symlink() for p in folder.iterdir()) and
                {p.name for p in folder.iterdir()}==set(FILES)|{'SHA256SUMS'},'Estructura de la serie')
        require((folder/'SHA256SUMS').read_bytes()==index(folder),'Índice de huellas')
        raw=gzip.decompress((folder/'rows.jsonl.gz').read_bytes())
    else:
        raw=(folder/'rows.jsonl').read_bytes()
    env=read(folder/'environment.json')
    status=read(folder/'status.json')
    controls=read(folder/'controls.json')
    require(status['sha256']==sha256(raw).hexdigest(),'Huella del registro bruto')
    rows=[json.loads(r) for r in raw.splitlines()]
    require(b''.join(line(row) for row in rows)==raw,'Registro no canónico')
    instruments(env['build'])
    validate(rows,env,controls,status)
    report=analysis.analyze(rows)
    negative(rows,env,controls,status,report)
    if publish is not None:
        publish.mkdir(parents=True)
        for name in FILES[:3]:
            (publish/name).write_bytes((folder/name).read_bytes())
        for key,data in [('rows.jsonl.gz',raw),('analysis.json.gz',line(report))]:
            (publish/key).write_bytes(gzip.compress(data,compresslevel=9,mtime=0))
        (publish/'SHA256SUMS').write_bytes(index(publish))
    else:
        require(gzip.decompress((folder/'analysis.json.gz').read_bytes())==line(report),
                'Resumen alterado o clasificación distinta')
    print(env['owner'],env['build']['commit']['revision'],len(rows),'procesos,',
          len(report['groups']),'grupos y',len(report['pairs']),'contrastes. Mutaciones verificadas.')
    return (env,rows),report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument('--publish',type=Path)
    modes.add_argument('--replica',type=Path)
    args=p.parse_args()
    series,report=verify(args.folder,args.publish)
    if args.replica:
        other,rep=verify(args.replica)
        independent(series,other)
        print(json.dumps(analysis.consensus(report,rep),ensure_ascii=False,indent=2))
