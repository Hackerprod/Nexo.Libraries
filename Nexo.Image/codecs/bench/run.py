"""Ensayos de contenido y serie por barreras. Sólo Linux, sin acceso de red."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import platform
import secrets
import select
import subprocess
import tempfile
import time

import build
from design import (FIELDS,HERE,JOBS,LIMIT,MARKS,WAIT,digest,line,read,require,schedule,
                    signature,write)
import record

now=time.monotonic_ns


def machine(cpu,coordinator):
    available=sorted(os.sched_getaffinity(0))
    require(cpu in available and coordinator in available and cpu!=coordinator,'CPU de control y trabajo distintas')
    os.sched_setaffinity(0,{coordinator})
    os.environ.update(MALLOC_ARENA_MAX='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',RAYON_NUM_THREADS='1')
    blocks=Path('/proc/cpuinfo').read_text().split('\n\n')
    processors=[dict((k.strip(),v.strip()) for k,v in (line.split(':',1) for line in block.splitlines() if ':' in line))
                for block in blocks]
    selected=next(p for p in processors if p.get('processor')==str(cpu))
    paths={'quota':'/sys/fs/cgroup/cpu.max','ram':'/sys/fs/cgroup/memory.max',
           'governor':f'/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor'}
    system={k:Path(p).read_text().strip() if Path(p).is_file() else None for k,p in paths.items()}
    env={k:os.getenv(k) for k in ['MALLOC_ARENA_MAX','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
                                  'RAYON_NUM_THREADS','LD_PRELOAD']}
    return dict(cpu=cpu,coordinator=coordinator,available=available,platform=platform.platform(),
                boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),page=os.sysconf('SC_PAGE_SIZE'),
                model=selected['model name'],flags=selected['flags'],env=env,**system)


def process_clock(pid):
    libc=ctypes.CDLL(None,use_errno=True)
    clock=ctypes.c_int()
    code=libc.clock_getcpuclockid(pid,ctypes.byref(clock))
    if code:
        raise OSError(code,os.strerror(code))
    return clock.value,round(time.clock_getres(clock.value)*1e9)


def memory(pid):
    fields={}
    for row in Path(f'/proc/{pid}/smaps_rollup').read_text().splitlines():
        parts=row.split()
        label=parts[0].rstrip(':')
        if label in FIELDS:
            require(len(parts)==3 and parts[-1]=='kB' and label not in fields,'smaps_rollup')
            fields[label]=int(parts[1])
    require(set(fields)==set(FIELDS),'Faltan muestras de RAM')
    return fields


def seconds(deadline):
    remaining=deadline-now()
    if remaining<=0:
        raise TimeoutError('Plazo de 20 segundos')
    return remaining/1e9


def receive(fd,deadline):
    require(select.select([fd],[],[],seconds(deadline))[0],'Falta una señal')
    return os.read(fd,128)


def dumps(tmp,row,meta,phase):
    for key,expected in record.expected_dumps(meta,row['job']).items():
        if key[0]==phase:
            actual=digest(tmp/key)
            row['dumps'][key]=actual
            require(actual==expected,(row['index'],key,actual,expected))


def exchange(proc,tmp,row,meta,deadline):
    pid=row['pid']
    for mark in MARKS:
        signal=receive(proc.stdout.fileno(),deadline)
        point=dict(wall_in=now(),signal=signal.decode('ascii'))
        row['signals'][mark]=point
        require(signal==mark.encode()+b'\n',(mark,signal))
        row['protocol']+=mark
        if mark=='A':
            clock,resolution=process_clock(pid)
            row.update(clock_id=clock,resolution=resolution)
        point['cpu_in']=time.clock_gettime_ns(clock)
        if mark=='A':
            path=Path(f'/proc/{pid}')
            parent=next(v for v in (path/'status').read_text().splitlines() if v.startswith('PPid:'))
            threads={entry.name:sorted(os.sched_getaffinity(int(entry.name))) for entry in (path/'task').iterdir()}
            exe=(path/'exe').resolve()
            row.update(observed_exe=str(exe),threads=threads,parent=int(parent.split()[-1]),
                       affinity=sorted(os.sched_getaffinity(pid)),coordinator=sorted(os.sched_getaffinity(0)))
            require(exe.samefile(row['exe']) and digest(path/'exe')==row['binary'],'Ejecutable efectivo')
        else:
            point['KiB']=memory(pid)
        if mark=='E':
            dumps(tmp,row,meta,'w')
        point['cpu_out']=time.clock_gettime_ns(clock)
        point['wall_out']=now()
        if mark=='E' and row['round']==0:
            time.sleep(WAIT/1e9)
        seconds(deadline)
        point['reply']='GO\n'
        point['ack']=now()
        point['sent']=proc.stdin.write(b'GO\n')
        require(point['sent']==3,'Acuse incompleto')


def measure(row,folder,tmp,meta,host):
    rd,wr=os.pipe()
    row.update(signals={},protocol='',dumps={},load=list(os.getloadavg()),utc=time.time_ns(),start=now())
    deadline=row['start']+LIMIT
    args=[folder/'launch',str(host['cpu']),'20',str(wr),row['exe'],*row['args']]
    with subprocess.Popen(args,pass_fds=(wr,),cwd=tmp,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,bufsize=0) as proc:
        os.close(wr)
        row['launcher']=proc.pid
        try:
            try:
                row['pid']=int(receive(rd,deadline))
            finally:
                os.close(rd)
            exchange(proc,tmp,row,meta,deadline)
            out,err=proc.communicate(timeout=seconds(deadline))
        except BaseException:
            out,err=proc.communicate(timeout=22)
            raise
        finally:
            row.update(end=now(),exit=proc.returncode)
            if 'out' in locals():
                row.update(stdout=out.decode(errors='replace'),stderr=err.decode(errors='replace'))
    seconds(deadline)
    require(proc.returncode==0,(row['stdout'],row['stderr']))
    row.update(observed=record.report(row['stdout']),usage=record.usage(row['stderr']))
    dumps(tmp,row,meta,'f')
    require({p.name for p in tmp.iterdir()}==set(row['dumps']),'Archivos de respuesta incorrectos')


def preflight(folder,meta):
    """Compara cada byte antes de la serie. Los tiempos de estas sondas no son mediciones."""
    checks={}
    for key,j in JOBS.items():
        for engine in j.engines:
            sample=(1,key,engine,j.n)
            row=record.skeleton(0,sample,'control',meta)
            with tempfile.TemporaryDirectory(dir=folder) as t:
                tmp=Path(t)
                cmd=[row['exe'],*row['args']]
                child=subprocess.run(cmd,cwd=tmp,input=b'GO\n'*len(MARKS),capture_output=True,timeout=20)
                prefix=''.join(c+'\n' for c in MARKS)
                require(child.returncode==0 and child.stdout.startswith(prefix.encode()) and not child.stderr,
                        (cmd,child.returncode,child.stderr))
                v=record.report(child.stdout[len(prefix):].decode())
                require((v['cycles'],v['warm'],v['sum'])==(j.n,j.sums[0],j.sums[1]),(key,engine,v))
                require(v['guard']==j.guard and v['out_len']==v['warm_len']==j.output,'Destino protegido')
                row['dumps']={}
                for phase in 'wf':
                    dumps(tmp,row,meta,phase)
                checks[key+engine]=dict(binary=row['binary'],dumps=row['dumps'],
                    report={k:v[k] for k in v if not k.startswith(('cpu_','wall_'))})
    require(len(checks)==25,'Faltan controles previos')
    return checks


def append(path,row):
    with path.open('ab') as f:
        f.write(line(row))
        f.flush()
        os.fsync(f.fileno())


def series(folder,out,cpu,coordinator,owner,resume=False,smoke=False):
    meta=build.recheck(folder)
    require(smoke or meta['commit'] is not None,'Falta SHA de instrumentos')
    host=machine(cpu,coordinator)
    plan=schedule()
    if smoke:
        plan=plan[:25]
    environment=dict(machine=host,build=meta,owner=owner,smoke=smoke)
    if resume:
        prior=read(out/'environment.json')
        require(all(prior[k]==value for k,value in environment.items()),'Cambió la identidad de la serie')
        environment=prior
        status=read(out/'status.json')
        require(not status['complete'] and status['series']==signature(environment),'Reanudación inválida')
        checks=read(out/'controls.json')
        require(signature(checks)==environment['controls'],'Controles alterados')
        raw=(out/'rows.jsonl').read_bytes().splitlines(keepends=True)
        require(len(raw)<=len(plan),'Demasiados registros')
        for index,data in enumerate(raw):
            row=json.loads(data)
            require(data==line(row),'Línea incompleta')
            record.verify(row,index,plan[index],status['series'],meta,host)
        count=len(raw)
    else:
        out.mkdir(parents=True)
        checks=preflight(folder,meta)
        environment.update(id=secrets.token_hex(16),controls=signature(checks))
        write(out/'environment.json',environment)
        write(out/'controls.json',checks)
        (out/'rows.jsonl').touch()
        status=dict(series=signature(environment),complete=False,start=now(),attempts=[])
        write(out/'status.json',status)
        count=0
    print('Serie',owner,status['series'],'pendientes',len(plan)-count,flush=True)
    for index in range(count,len(plan)):
        sample=plan[index]
        row=record.skeleton(index,sample,status['series'],meta)
        try:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                measure(row,folder,Path(tmp),meta,host)
            record.verify(row,index,sample,status['series'],meta,host)
            expected=checks[row['job']+row['engine']]['report']
            require(all(row['observed'][k]==v for k,v in expected.items() if k not in ('cycles','sum')),
                    'Cambió el destino frente al control')
            append(out/'rows.jsonl',row)
        except BaseException as error:
            status['attempts'].append(dict(index=index,sample=list(sample),row=row,error=repr(error)))
            write(out/'status.json',status)
            raise
        if (index+1)%25==0:
            print(index+1,'procesos completos',round((now()-status['start'])/1e9,3),'s',flush=True)
    status.update(complete=True,end=now(),total=len(plan),sha256=digest(out/'rows.jsonl'))
    write(out/'status.json',status)
    return status


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--cpu',type=int,required=True)
    p.add_argument('--coordinator',type=int,required=True)
    p.add_argument('--owner',choices=['C','D'],required=True)
    p.add_argument('--resume',action='store_true')
    p.add_argument('--smoke',action='store_true',help='Sólo una ronda de diagnóstico. No publicable.')
    a=p.parse_args()
    series(a.folder.resolve(),a.out.resolve(),a.cpu,a.coordinator,a.owner,a.resume,a.smoke)
