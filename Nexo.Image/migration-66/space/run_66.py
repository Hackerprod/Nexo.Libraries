"""Ensayos §8 para Linux x86-64. Escribe sólo en una carpeta de trabajo nueva."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
from statistics import median
import struct
import subprocess
import time

import audit_66 as audit

SHAPES = [(4097,512),(4097,8192),(40000001,1)]
SIZES = {'bmp':[6293558,100696118,120000058], 'qoi':[33857,541356,645185]}
SMALL = '1 27 27 17\n2 28 28 34\n3 27 27 51\n4 28 28 68\nok\n'
CASES = ['small','decode','as','marker','limit','verify','write','own','flow','extreme','prior','control']


def require_debug():
    if not __debug__:
        raise SystemExit('Se requieren aserciones activas; no usar Python -O/-OO.')


def digest(path):
    h = sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def qoi(w,h,initial):
    n,r = divmod(w*h-int(initial),62)
    body = b'\x6a'*int(initial)+b'\xfd'*n+(bytes([191+r]) if r else b'')
    return struct.pack('>4sIIBB',b'qoif',w,h,4,0)+body+b'\0'*7+b'\1'


def inputs(out):
    require_debug()
    w,h = SHAPES[1]
    path = out/'large.qoi'
    path.write_bytes(qoi(w,h,True))
    assert path.stat().st_size == SIZES['qoi'][1]
    raw = out/'large.bmp'
    size = SIZES['bmp'][1]
    with raw.open('wb') as f:
        f.write(struct.pack('<2sIII IiiHHIIiiII',b'BM',size,0,54,40,w,-h,1,24,0,size-54,0,0,0,0))
        rows = [bytes((x*17+37*y+53*c+11)%256 for x in range(256) for c in (2,1,0))
                for y in range(256)]
        for y in range(h):
            row = rows[y%256]
            f.write(row*(w//256)+row[:3*(w%256)]+bytes(-3*w%4))
    assert raw.stat().st_size == size
    control = out/'control.qoi'
    control.write_bytes(qoi(4096,4096,False))
    assert digest(control)=='a21c9849fd78cb83b51048c3c1872a84e7b420366798df0daadfa7a6b742045f'
    return {p.name:digest(p) for p in [path,raw,control]}


def sample(parent,exe,cpu):
    require_debug()
    # Algunos kernels Linux no publican task/PID/children.
    matches = []
    for entry in Path('/proc').glob('[0-9]*'):
        try:
            if (entry/'exe').resolve()==exe and f'PPid:\t{parent}\n' in (entry/'status').read_text():
                matches.append(entry.name)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    pid, = matches
    proc = Path('/proc')/pid
    assert (proc/'exe').resolve() == exe and os.sched_getaffinity(int(pid))=={cpu}
    mem = (proc/'smaps_rollup').read_text()
    fields = ('Anonymous','Rss','Pss','Pss_Anon','Pss_File','Pss_Shmem',
              'Private_Clean','Private_Dirty','Shared_Clean','Shared_Dirty','Swap')
    values = {k.lower(): int(re.search(r'^'+k+r':\s+(\d+) kB$',mem,re.M)[1]) for k in fields}
    status = (proc/'status').read_text()
    values['vm_size'] = int(re.search(r'^VmSize:\s+(\d+) kB$',status,re.M)[1])
    a,r,s = values['anonymous'],values['rss'],values['swap']
    assert s==0
    return dict(pid=int(pid),**values,ns=time.monotonic_ns())


def one(out,cpu,exe,mode,*args):
    require_debug()
    flow = mode in ('pair','input')
    limit = 98304 if flow or mode=='control' else 49152
    cmd = [out/'launch',str(cpu),'90',str(limit),out/exe,mode,*map(str,args)]
    if not flow:
        cmd.append(out/'control.qoi')
    snap = {}
    start = time.monotonic_ns()
    with subprocess.Popen(cmd,cwd=out,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,text=True) as p:
        if flow:
            for phase in 'PMF':
                line = p.stdout.readline()
                if line!=phase+'\n':
                    raise ValueError((cmd,line,p.communicate(timeout=92)))
                snap[phase] = sample(p.pid,out/exe,cpu)
                p.stdin.write('GO\n')
                p.stdin.flush()
        stdout, stderr = p.communicate(timeout=92)
        elapsed = time.monotonic_ns()-start
        assert p.returncode == 0,(cmd,p.returncode,stdout,stderr)
    usage = re.search(r'^@usage (\d+) (\d+) (\d+) 0 0\n\Z',stderr,re.M)
    assert usage,(cmd,stdout,stderr)
    u,s,r = map(int,usage.groups())
    result = dict(exe=exe,mode=mode,args=list(args),limit=limit,ns=elapsed,user_us=u,system_us=s,
                  peak=r,samples=snap,stdout=stdout)
    if exe=='counter':
        result['trace'] = audit.counters(stderr,mode)
    else:
        assert stderr.startswith('@usage')
    if flow:
        kind,w,h = args[:3]
        n = w*h*(3 if kind=='bmp' else 4)
        if (w,h) in SHAPES:
            file_len = SIZES[kind][SHAPES.index((w,h))]
        else:
            file_len = 54+((w*3+3)//4*4)*h if kind=='bmp' else len(qoi(w,h,True))
        assert stdout==f'{h} {n} {file_len} 65536 65536 65536\n',result
    else:
        assert stdout.endswith(SMALL), result
    return result


def report(runs):
    require_debug()
    ans = {}
    for kind in ('bmp','qoi'):
        med = {}
        for w,h in SHAPES:
            series = [x for x in runs if x['mode']=='pair' and x['args']==[kind,w,h] and x['exe']=='space']
            assert len(series)==3
            raw = [x['samples'] for x in series]
            values = {p:median(x[p]['anonymous'] for x in raw) for p in 'PMF'}
            values['delta'] = median(x['M']['anonymous']-x['P']['anonymous'] for x in raw)
            values['peak'] = max(x['peak'] for x in series)
            values['ns'] = median(x['ns'] for x in series)
            med[str(h)] = values
        for key in ('M','delta'):
            assert abs(med['512'][key]-med['8192'][key]) <= 256,med
        ans[kind] = med
    return ans


def run(out,cpu):
    require_debug()
    os.environ['MALLOC_ARENA_MAX'] = '1'
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    meta = json.loads((out/'build.json').read_text())
    for name,d in meta.items():
        assert digest(out/name)==d
    profile = json.loads((out/'build-profile.json').read_text())
    result = dict(build=meta,compiler_override=profile['cc'],cpu=cpu,
                  stack=audit.stack(out),inputs=inputs(out))
    sizes = subprocess.check_output([out/'space','sizes'],text=True)
    assert sizes=='1272 1088 800\n'+'1616 1456\n'*4
    result['sizes'] = sizes
    result['interpreter'] = subprocess.check_output(['nexo','run','--no-hot','--','small'],cwd=audit.HERE,text=True)
    assert result['interpreter']==SMALL
    records = []
    def add(exe,mode,*args):
        row = one(out,cpu,exe,mode,*args)
        with (out/'partial.jsonl').open('a') as f:
            f.write(json.dumps(row)+'\n')
        records.append(row)
        print(len(records),exe,mode,*args,round(row['ns']/1e6,2),'ms',row['peak'],'KiB',flush=True)
        return row
    for mode in CASES:
        native = add('space',mode)
        trace = add('counter',mode)
        assert native['stdout']==trace['stdout']
    for kind in SIZES:
        add('counter','pair',kind,*SHAPES[0])
        add('space','input',kind,*SHAPES[1],'large.'+kind)
    for _ in range(3):
        for w,h in SHAPES:
            for kind in SIZES:
                add('space','pair',kind,w,h)
    result['runs'] = records
    result['summary'] = report(records)
    (out/'space.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
    print(result['summary'])


if __name__=='__main__':
    require_debug()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--cpu',type=int,default=min(os.sched_getaffinity(0)))
    p.add_argument('--use-build',action='store_true')
    p.add_argument('--cc',help='compilador C alternativo de diagnóstico')
    args = p.parse_args()
    folder = args.work.resolve()
    if not args.use_build:
        folder.mkdir(parents=True)
        audit.build(folder,args.cc)
    assert not (folder/'partial.jsonl').exists()
    run(folder,args.cpu)
