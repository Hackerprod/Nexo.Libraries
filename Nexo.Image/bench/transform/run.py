"""Una serie por ejecutor. El lanzador comunica el PID del motor por un conducto dedicado."""

import argparse
import ctypes
import gzip
import json
import os
from pathlib import Path
import platform
import re
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import build
from design import MARKS, METRICS, THREADS, digest, require, schedule
import record

now = time.monotonic_ns


def process_clock(pid):
    libc = ctypes.CDLL(None, use_errno=True)
    clock = ctypes.c_int()
    code = libc.clock_getcpuclockid(pid, ctypes.byref(clock))
    if code:
        raise OSError(code, os.strerror(code))
    resolution = round(time.clock_getres(clock.value)*10**9)
    return clock.value, resolution


def memory(pid):
    data = Path(f'/proc/{pid}/smaps_rollup').read_text()
    result = {}
    for key in METRICS:
        matches = re.findall(rf'^{key}:\s+(\d+) kB$', data, re.MULTILINE)
        require(len(matches) == 1, (pid, key))
        result[key] = int(matches[0])
    return result


def left(deadline):
    ns = deadline-now()
    if ns <= 0:
        raise TimeoutError('Plazo de 20 s agotado')
    return ns/10**9


def read_fd(fd, deadline):
    if not select.select([fd], [], [], left(deadline))[0]:
        raise TimeoutError('Señal ausente')
    return os.read(fd, 80)


def compare_dumps(row, tmp, expected, phase):
    for name, target in expected['sha256'].items():
        if name[0] == phase:
            value = row['dumps'][name] = digest(tmp/name)
            require(value == target, (row['index'], name, value, target))


def exchange(proc, row, tmp, expected, machine, deadline):
    pid = row['pid']
    for mark in MARKS:
        signal = read_fd(proc.stdout.fileno(), deadline)
        require(signal == mark.encode()+b'\n', (mark, signal))
        point = row['signals'][mark] = {'wall_in_ns': now()}
        if mark == 'A':
            require(Path(f'/proc/{pid}/exe').samefile(row['exe']), 'El PID no coincide con el ejecutable')
            row['affinity'] = sorted(os.sched_getaffinity(pid))
            tids = sorted(int(p.name) for p in Path(f'/proc/{pid}/task').iterdir())
            row['threads'] = len(tids)
            row['thread_affinity'] = [sorted(os.sched_getaffinity(t)) for t in tids]
            require(row['affinity'] == [machine['cpu']] and row['thread_affinity'] == [row['affinity']]*len(tids), 'Afinidad o hilos')
            clock, res = process_clock(pid)
            row.update(clock_id=clock, resolution_ns=res)
        else:
            point['cpu_in_ns'] = time.clock_gettime_ns(clock)
            point['KiB'] = memory(pid)
            if mark == 'E':
                compare_dumps(row, tmp, expected, 'w')
            point['cpu_out_ns'] = time.clock_gettime_ns(clock)
        point['wall_out_ns'] = now()
        if row['round'] == 0 and mark == 'E':
            time.sleep(record.WAIT/10**9)
        left(deadline)
        point['ack_ns'] = now()
        require(proc.stdin.write(b'GO\n') == 3, 'Acuse incompleto')


def measure(row, folder, tmp, machine, expected):
    read, write = os.pipe()
    row.update(load=os.getloadavg(), signals={}, dumps={}, utc_ns=time.time_ns(), start_ns=now())
    deadline = row['start_ns']+record.LIMIT
    row['exe'] = str(folder/row['engine'])
    args = [folder/'launch', str(machine['cpu']), '20', str(write), row['exe'], *row['args'][1:]]
    with subprocess.Popen(args, cwd=tmp, pass_fds=(write,), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as proc:
        os.close(write)
        row['launcher_pid'] = proc.pid
        try:
            try:
                row['pid'] = int(read_fd(read, deadline))
            finally:
                os.close(read)
            exchange(proc, row, tmp, expected, machine, deadline)
            out, err = proc.communicate(timeout=left(deadline))
        except BaseException:
            # El cierre de stdin libera al motor detenido en una barrera.
            out, err = proc.communicate(timeout=22)
            raise
        finally:
            row.update(exit=proc.returncode, end_ns=now())
            if 'out' in locals():
                row.update(stdout=out.decode(errors='replace'), stderr=err.decode(errors='replace'))
    left(deadline)
    require(proc.returncode == 0, row['stderr'])
    row['usage'] = record.usage(row['stderr'])
    row['observed'] = record.output(row['stdout'])
    compare_dumps(row, tmp, expected, 'f')
    require({p.name for p in tmp.iterdir()} == set(expected['sha256']), 'Volcado inesperado')


def machine(cpu, coordinator):
    available = sorted(os.sched_getaffinity(0))
    require(cpu in available and coordinator in available and cpu != coordinator, 'Afinidad solicitada')
    os.sched_setaffinity(0, {coordinator})
    require(os.sched_getaffinity(0) == {coordinator}, 'Afinidad de la supervisión')
    info = Path('/proc/cpuinfo').read_text().split('\n\n')
    fields = dict((k.strip(), v.strip()) for k, v in
                  (s.split(':', 1) for s in info[cpu].splitlines() if ':' in s))
    require(int(fields['processor']) == cpu, 'Orden de cpuinfo')
    extra = {}
    for key, name in [('quota', '/sys/fs/cgroup/cpu.max'), ('memory', '/sys/fs/cgroup/memory.max'),
                      ('governor', f'/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor')]:
        extra[key] = Path(name).read_text().strip() if Path(name).exists() else None
    env = {k: os.getenv(k) for k in (*THREADS, 'MALLOC_ARENA_MAX', 'LD_PRELOAD', 'OPENCV_CPU_DISABLE')}
    return dict(platform=platform.platform(), cpu=cpu, coordinator=coordinator, available=available,
                page_bytes=os.sysconf('SC_PAGE_SIZE'), model=fields['model name'], flags=fields['flags'],
                boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), env=env, **extra)


def save(path, data):
    pending = path.with_suffix('.new')
    build.write(pending, data)
    pending.replace(path)


def execute(folder, out, cpu, coordinator, owner, resume, quick):
    os.environ.update(THREADS)
    meta = build.verify_build(folder, dev=quick)
    host = machine(cpu, coordinator)
    expected = json.loads((folder/'check.json').read_text())
    jobs = list(schedule())[:58 if quick else 406]
    paths = ['build.json', 'check.json', 'manifest.csv']
    spec = dict(owner=owner, quick=quick, machine=host, build=digest(folder/'build.json'),
                revision=meta['revision'], limit_ns=record.LIMIT)
    if resume:
        prior = json.loads((out/'environment.json').read_text())
        require(prior == dict(spec, uuid=prior['uuid']), 'Cambió el entorno de la serie')
        spec = prior
        for name in paths:
            require(digest(out/name) == digest(folder/name), name)
        status = json.loads((out/'status.json').read_text())
        require(status['state'] == 'incomplete', 'La serie ya se cerró')
    else:
        out.mkdir(parents=True)
        spec['uuid'] = str(uuid4())
        for name in paths:
            shutil.copy2(folder/name, out/name)
        save(out/'environment.json', spec)
        status = dict(state='incomplete', start_ns=now(), completed=0, utc_ns=time.time_ns(), attempts=[])
        save(out/'status.json', status)
    art = out/'records.jsonl'
    series = record.fingerprint(spec)
    rows = [json.loads(s) for s in art.read_text().splitlines()] if art.exists() else []
    for i, row in enumerate(rows):
        record.verify(row, i, jobs[i], series, host, expected[''.join(jobs[i][1:3])])
    require(len(rows) >= status['completed'], 'Desaparecieron registros')
    status['completed'] = len(rows)
    start = now()
    with art.open('a') as sink:
        for i in range(len(rows), len(jobs)):
            sample = jobs[i]
            row = record.blank(i, sample, series)
            route = expected[row['job']+row['engine']]
            try:
                with TemporaryDirectory(dir=folder) as path:
                    measure(row, folder, Path(path), host, route)
                record.verify(row, i, sample, series, host, route)
            except BaseException as exc:
                status['attempts'].append(dict(index=i, sample=sample, error=repr(exc), row=row))
                save(out/'status.json', status)
                print('Serie incompleta', i, sample, repr(exc), flush=True)
                raise
            sink.write(json.dumps(row, separators=(',', ':'))+'\n')
            sink.flush()
            status['completed'] = i+1
            save(out/'status.json', status)
            if (i+1)%29 == 0:
                print(f'{i+1}/{len(jobs)} en {(now()-start)/1e9:.2f} s', flush=True)
    (out/'records.jsonl.gz').write_bytes(gzip.compress(art.read_bytes(), mtime=0))
    status.update(state='complete', end_ns=now())
    save(out/'status.json', status)
    art.unlink()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--cpu', type=int, required=True)
    p.add_argument('--coordinator', type=int, required=True)
    p.add_argument('--owner', choices=['C', 'D'], required=True)
    p.add_argument('--resume', action='store_true')
    p.add_argument('--quick', action='store_true', help='Sólo descartes en desarrollo')
    args = p.parse_args()
    require(sys.version_info[:3] == (3, 12, 14) and __debug__, 'Python 3.12.14 sin -O')
    execute(args.folder.resolve(), args.out.resolve(), args.cpu, args.coordinator,
            args.owner, args.resume, args.quick)
