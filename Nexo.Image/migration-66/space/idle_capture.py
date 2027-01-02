"""Captura procesos Nexo mínimos en espera, sin Image ni códecs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

FIELDS = ('Size','Rss','Pss','Anonymous','Private_Clean','Private_Dirty',
          'Shared_Clean','Shared_Dirty','Swap')
HEADER = re.compile(r'^[0-9a-f]+-[0-9a-f]+\s+\S+\s+\S+\s+\S+\s+\d+(?:\s+(.*))?$')


def summarize(text, exe):
    groups = {}
    current = None
    for line in text.splitlines():
        match = HEADER.match(line)
        if match:
            name = (match.group(1) or '').strip()
            if name == str(exe):
                current = '[exe]'
            elif name in ('[heap]','[stack]','[vdso]'):
                current = name
            elif name.startswith('/'):
                current = Path(name).name
            else:
                current = '[anon]'
            groups.setdefault(current, {field: 0 for field in FIELDS})
            continue
        if current is None:
            continue
        for field in FIELDS:
            if line.startswith(field + ':'):
                groups[current][field] += int(line.split()[1])
                break
    return groups


def sample(pid, exe, raw):
    proc = Path('/proc')/str(pid)
    rollup = (proc/'smaps_rollup').read_text()
    status = (proc/'status').read_text()
    maps = (proc/'smaps').read_text()
    raw.write_text(maps)
    fields = ('Rss','Pss','Pss_Anon','Pss_File','Pss_Shmem','Anonymous',
              'Private_Clean','Private_Dirty','Shared_Clean','Shared_Dirty','Swap')
    values = {name: int(re.search(r'^'+name+r':\s+(\d+) kB$',rollup,re.M)[1]) for name in fields}
    status_fields = ('VmPeak','VmHWM','VmSize','VmRSS','VmData','VmStk','VmExe','VmLib','VmPTE','VmSwap')
    values['status'] = {name: int(re.search(r'^'+name+r':\s+(\d+) kB$',status,re.M)[1])
                        for name in status_fields if re.search(r'^'+name+r':\s+(\d+) kB$',status,re.M)}
    values['maps'] = summarize(maps, exe)
    values['pid'] = pid
    return values


def one(label, exe, cpu, output, repeat):
    exe = exe.resolve()
    if (Path('/proc/self').exists() and os.sched_getaffinity(0).isdisjoint({cpu})):
        raise ValueError(('cpu unavailable', cpu))
    cmd = ['taskset','-c',str(cpu),str(exe)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, bufsize=1)
    if proc.stdout.readline() != 'READY\n':
        raise ValueError(('no READY', label, proc.poll()))
    if os.sched_getaffinity(proc.pid) != {cpu} or Path(f'/proc/{proc.pid}/exe').resolve() != exe:
        raise ValueError(('identity or affinity', label, proc.pid, os.sched_getaffinity(proc.pid)))
    samples = []
    for phase in ('READY','WAITING'):
        raw = output/f'{label}-{repeat}-{phase.lower()}.smaps'
        values = sample(proc.pid, exe, raw)
        values['raw_smaps'] = raw.name
        values['phase'] = phase
        samples.append(values)
        if phase == 'READY':
            proc.stdin.write('GO\n'); proc.stdin.flush()
            if proc.stdout.readline() != 'WAITING\n':
                raise ValueError(('no WAITING', label, proc.poll()))
    proc.stdin.write('GO\n'); proc.stdin.flush()
    stdout, stderr = proc.communicate(timeout=10)
    if proc.returncode != 0:
        raise ValueError(('exit', label, proc.returncode, stdout, stderr))
    return dict(label=label,repeat=repeat,argv=['taskset','-c',str(cpu),f'<BIN:{label}>'],
                executable_sha256=__import__('hashlib').sha256(exe.read_bytes()).hexdigest(),
                cpu=cpu,returncode=proc.returncode,stdout='READY\nWAITING\n'+stdout,
                stderr=stderr,samples=samples)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('images',nargs='+',help='label=path executable pairs')
    p.add_argument('--cpu',type=int,default=0)
    p.add_argument('--repetitions',type=int,default=3)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=False)
    runs=[]
    for item in a.images:
        label,path=item.split('=',1)
        for repeat in range(1,a.repetitions+1):
            runs.append(one(label,Path(path),a.cpu,a.output,repeat))
    (a.output/'idle-capture.json').write_text(json.dumps(runs,ensure_ascii=False,indent=1)+'\n')
    print(json.dumps(runs,ensure_ascii=False,indent=1))

if __name__=='__main__':
    main()
