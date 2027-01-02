"""Pilotos o serie formal del contraste autorizado. Una pareja contigua por trabajo y ronda."""
import argparse
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import secrets
import select
import subprocess as sp
import sys
import tempfile
import time

from instrument import recheck
from jobs import ALL, JOBS, MARKS, WAIT, calendar, calibration, parse, plan, subset
from origin import (HERE, INITIAL, PRODUCT, TARGET, THREADS, digest, git, line, read,
                    require, signature, write)
from sample import MEMORY, equal, expected_dumps, identity, usage, validate

FILES = ('origin.py', 'jobs.py', 'instrument.py', 'controls.py', 'bank.py', 'sample.py')
CG = Path('/sys/fs/cgroup')
now = time.monotonic_ns


def optional(path):
    return path.read_text().strip() if path.is_file() else None


def machine(cpu, coordinator):
    require(__debug__ and sys.version_info[:3] == (3, 12, 14), 'Python 3.12.14 sin -O')
    available = sorted(os.sched_getaffinity(0))
    require(cpu in available and coordinator in available and cpu != coordinator, 'Afinidad')
    os.sched_setaffinity(0, {coordinator})
    os.environ.update({k: '1' for k in THREADS})
    env = {k: os.getenv(k) for k in (*THREADS, 'LD_PRELOAD')}
    require(not env['LD_PRELOAD'], 'Entorno del proceso')
    processors = [dict((k.strip(), v.strip()) for k, v in
                       (line.split(':', 1) for line in x.splitlines() if ':' in line))
                  for x in Path('/proc/cpuinfo').read_text().split('\n\n')]
    processor = next(p for p in processors if p.get('processor') == str(cpu))
    return dict(cpu=cpu, coordinator=coordinator, available=available, env=env, model=processor['model name'],
                flags=processor['flags'], boot=digest('/proc/sys/kernel/random/boot_id'),
                quota=optional(CG/'cpu.max'), ram=optional(CG/'memory.max'), platform=platform.platform(),
                governor=optional(Path(f'/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor')),
                page=os.sysconf('SC_PAGE_SIZE'), python=platform.python_version(),
                memory_pressure=optional(CG/'memory.pressure') is not None,
                system_pressure=optional(Path('/proc/pressure/memory')) is not None)


def counters(name):
    return {k: int(v) for k, v in (s.split() for s in (CG/name).read_text().splitlines())}


def monitor():
    mem = counters('memory.stat')
    pressure = dict(psi=optional(CG/'memory.pressure'), global_psi=optional(Path('/proc/pressure/memory')),
                    events=counters('memory.events'),
                    reclaim={k: v for k, v in mem.items() if k.startswith(('pgscan', 'workingset_refault'))})
    return dict(cpu=counters('cpu.stat'), pressure=pressure, memory=int((CG/'memory.current').read_text()))


def clock_for(pid):
    libc = ctypes.CDLL(None, use_errno=True)
    number = ctypes.c_int()
    code = libc.clock_getcpuclockid(pid, ctypes.byref(number))
    if code:
        raise OSError(code, os.strerror(code))
    return number.value, round(time.clock_getres(number.value)*1e9)


def memory(pid):
    data = Path(f'/proc/{pid}/smaps_rollup').read_text()
    values = {}
    for key in MEMORY:
        matches = re.findall(rf'^{key}:\s+(\d+) kB$', data, re.MULTILINE)
        require(len(matches) == 1, (pid, key))
        values[key] = int(matches[0])
    return values


def remaining(deadline):
    ns = deadline-now()
    if ns <= 0:
        raise TimeoutError('Plazo del hijo agotado')
    return ns/1e9


def receive(fd, deadline):
    # Una señal y su LF pueden llegar en lecturas distintas. El plazo no se
    # renueva y no se admite la siguiente señal adelantada en la misma lectura.
    result = bytearray()
    while b'\n' not in result:
        require(select.select([fd], [], [], remaining(deadline))[0], 'Señal ausente')
        data = os.read(fd, 64)
        require(data and len(data)+len(result) <= 64, 'Señal incompleta o extensa')
        result.extend(data)
    return result.decode('ascii')


def dumps(tmp, row, wanted, warm):
    for name, expected in wanted.items():
        if name.startswith('w') != warm:
            continue
        got = digest(tmp/name)
        row['dumps'][name] = got
        require(got == expected, (row['index'], name, got, expected))


def exchange(proc, row, exe, tmp, wanted, deadline):
    pid = row['pid']
    for mark in MARKS:
        signal = receive(proc.stdout.fileno(), deadline)
        point = row['signals'][mark] = dict(signal=signal, wall_in=now())
        require(signal == mark+'\n', (mark, signal))
        row['protocol'] += mark
        if mark == 'A':
            clock, resolution = clock_for(pid)
            row.update(clock_id=clock, resolution=resolution)
        point['cpu_in'] = time.clock_gettime_ns(clock)
        if mark == 'A':
            root = Path(f'/proc/{pid}')
            parent = next(x for x in (root/'status').read_text().splitlines() if x.startswith('PPid:'))
            threads = {t.name: sorted(os.sched_getaffinity(int(t.name))) for t in (root/'task').iterdir()}
            seen = (root/'exe').resolve()
            require(seen == exe and seen.samefile(exe), 'Ruta real del hijo')
            row.update(parent=int(parent.split()[-1]), threads=threads, observed_sha256=digest(root/'exe'),
                       observed_exe=f"<{row['side']}>/"+seen.relative_to(exe.parents[1]).as_posix(),
                       coordinator=sorted(os.sched_getaffinity(0)), affinity=sorted(os.sched_getaffinity(pid)))
        else:
            point['KiB'] = memory(pid)
        if mark == 'E':
            dumps(tmp, row, wanted, True)
        point['cpu_out'] = time.clock_gettime_ns(clock)
        point['wall_out'] = now()
        if mark == 'E' and row['round'] == 0:
            select.select([], [], [], WAIT/1e9)
        remaining(deadline)
        point['reply'] = 'GO\n'
        point['ack'] = now()
        point['sent'] = proc.stdin.write(b'GO\n')
        require(point['sent'] == 3, 'Acuse incompleto')


def measure(row, folder, tmp, control, host):
    bank = folder/'bank'
    exe = bank/row['key'][0]
    wanted = expected_dumps(row['key'], row['round'], control)
    rd, wr = os.pipe()
    cmd = [bank/'launch', str(host['cpu']), str(row['seconds']), str(wr), exe,
           *(s.replace('<bin>', str(bank)) for s in row['args'])]
    row.update(signals={}, protocol='', dumps={}, load=list(os.getloadavg()), before=monitor(),
               utc=time.time_ns(), start=now())
    deadline = row['start']+row['seconds']*10**9
    with sp.Popen(cmd, pass_fds=(wr,), cwd=tmp, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE,
                  bufsize=0, start_new_session=True) as proc:
        os.close(wr)
        row['launcher'] = proc.pid
        try:
            try:
                row['pid_wire'] = receive(rd, deadline)
                row['pid'] = int(row['pid_wire'])
            finally:
                os.close(rd)
            exchange(proc, row, exe, tmp, wanted, deadline)
            out, err = proc.communicate(timeout=remaining(deadline))
        except BaseException:
            try:
                os.killpg(proc.pid, 9)
            except ProcessLookupError:
                pass
            out, err = proc.communicate(timeout=3)
            raise
        finally:
            row.update(end=now(), after=monitor(), exit=proc.returncode)
            if 'out' in locals():
                row.update(stdout=out.decode(errors='replace'), stderr=err.decode(errors='replace'))
    require(row['end'] <= deadline and proc.returncode == 0, (row['stdout'], row['stderr']))
    row.update(observed=parse(row['key'], row['stdout']), usage=usage(row['stderr']))
    dumps(tmp, row, wanted, False)
    require(set(row['dumps']) == {f.name for f in tmp.iterdir()}, 'Volcados inesperados')


def runner(commit):
    require(git('rev-parse', '--verify', commit+'^{commit}') == commit, 'SHA de instrumentos')
    result = {}
    for name in FILES:
        path = HERE/name
        data = sp.check_output(['git', 'cat-file', 'blob', f'{commit}:Nexo.Image/migration-66/{name}'], cwd=HERE)
        result[name] = sha256(data).hexdigest()
        require(data == path.read_bytes(), ('Instrumento distinto del publicado', name))
    return dict(commit=commit, files=result)


def compare_sources(builds, contrast, active):
    a, b = builds['L'], builds['R']
    require(a['data'] == b['data'] and a['binaries']['launch'] == b['binaries']['launch'] and
            a['tools']['host'] == b['tools']['host'], 'Datos y herramientas comunes')
    revisions = [v['tools']['compiler']['version']['revision'] for v in (a, b)]
    if contrast == 'compiler':
        require(revisions == [INITIAL, TARGET] and a['commit'] == b['commit'] == PRODUCT and
                a['source'] == b['source'] and a['instrument'] == b['instrument'] and
                a['delta'] == b['delta'] and active == ALL, 'Mismas fuentes y datos')
    else:
        require(revisions == [TARGET, TARGET] and a['tools'] == b['tools'], 'Compilador fijo')
        if contrast == 'dependency':
            require(active == [k for k in ALL if k.startswith('F')] and
                    all(a['binaries'][k] == b['binaries'][k] for k in 'AT'), 'Dependencia')
        if contrast == 'gray':
            require({'Tc', 'Tq', 'Tu', 'Tk'} <= set(active), 'Rutas de gris')


def append(path, row):
    with path.open('ab') as f:
        f.write(line(row))
        f.flush()
        os.fsync(f.fileno())


def archive_rows(path):
    raw = path.read_bytes().splitlines(keepends=True)
    rows = list(map(json.loads, raw))
    require(raw == list(map(line, rows)), 'Filas incompletas')
    return rows


def resume_state(prior, env, status, controls, saved_controls, rows_path, schedule_length):
    equal({k: prior[k] for k in env}, env, 'Cambio de identidad')
    require(not status['complete'] and status['series'] == signature(prior), 'Reanudación inválida')
    equal(controls, saved_controls, 'Controles alterados')
    rows = archive_rows(rows_path)
    require(len(rows) <= schedule_length, 'Demasiados registros')
    return prior, rows


def execute(a):
    folders = dict(L=a.left.resolve(), R=a.right.resolve())
    out = a.out.resolve()
    require(len(set(folders.values())) == 2, 'Hacen falta dos construcciones separadas')
    host = machine(a.cpu, a.coordinator)
    meta = {side: recheck(folder) for side, folder in folders.items()}
    choice = read(a.calendar) if a.calendar else None
    active = subset(choice['selected'] if choice else a.active)
    compare_sources(meta, a.contrast, active)
    if choice:
        equal(calendar(active, choice['calibration']), choice, 'Calendario alterado')
        require(a.published and git('rev-parse', '--verify', a.published+'^{commit}') == a.published,
                'Publicación del calendario')
        data = sp.check_output(['git', 'cat-file', 'blob',
            f'{a.published}:Nexo.Image/migration-66/results/{a.contrast}/calendar.json'], cwd=HERE)
        require(data == line(choice), 'Calendario distinto del publicado')
    schedule = plan(active, choice['calibration'] if choice else None)
    filename = ('controls-'+signature(choice) if choice else 'pilots-'+signature(active))+'.json'
    controls = read(folders['L']/filename)
    equal(controls, read(folders['R']/filename), 'Salidas distintas entre lados')
    env = dict(controls=signature(controls), owner=a.owner, contrast=a.contrast, runner=runner(a.commit),
               machine=host, builds=meta, active=active, pilot=choice is None,
               published=a.published, calendar=signature(choice), schedule=signature(schedule))
    if a.resume:
        prior = read(out/'environment.json')
        status = read(out/'status.json')
        prior, rows = resume_state(prior, env, status, controls, read(out/'controls.json'),
                                   out/'rows.jsonl', len(schedule))
        env = prior
    else:
        out.mkdir(parents=True)
        env['id'] = secrets.token_hex(16)
        write(out/'environment.json', env)
        write(out/'controls.json', controls)
        (out/'rows.jsonl').touch()
        status = dict(series=signature(env), attempts=[], start=now(), complete=False)
        write(out/'status.json', status)
        rows = []
    previous = status['start']
    for index, item in enumerate(schedule):
        fixed = identity(item, status['series'], meta)
        control = controls[item['key']][str(item['cycles'])]
        if index < len(rows):
            previous = validate(rows[index], fixed, control, host, previous)
            continue
        row = fixed.copy()
        folder = folders[item['side']]
        try:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                measure(row, folder, Path(tmp), control, host)
            previous = validate(row, fixed, control, host, previous)
            append(out/'rows.jsonl', row)
            rows.append(row)
        except BaseException as error:
            message = repr(error)
            for side, path in folders.items():
                message = message.replace(str(path), f'<{side}>')
            status['attempts'].append(dict(index=index, row=row, error=message, end=now()))
            write(out/'status.json', status)
            raise
        if (index+1) % (10 if choice is None else 70) == 0:
            print(index+1, '/', len(schedule), round((now()-status['start'])/1e9, 3), 's', flush=True)
    status.update(complete=True, total=len(rows), end=now(), sha256=digest(out/'rows.jsonl'))
    if not choice:
        candidate = calendar(active, calibration(rows, active))
        write(out/'calibrated.json', candidate)
        print('Calendario derivado de los pilotos', candidate['sha256'])
    write(out/'status.json', status)
    for side, folder in folders.items():
        equal(recheck(folder), meta[side], 'Cambio durante la serie')
    print('Serie', status['series'], status['total'], status['sha256'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('left', 'right', 'out'):
        p.add_argument(name, type=Path)
    p.add_argument('--contrast', choices=['compiler', 'dependency', 'gray', 'common', 'flow'], required=True)
    p.add_argument('--owner', choices='CD', required=True)
    p.add_argument('--cpu', type=int, required=True)
    p.add_argument('--coordinator', type=int, required=True)
    p.add_argument('--commit', required=True)
    p.add_argument('--active', nargs='+', default=ALL)
    p.add_argument('--calendar', type=Path)
    p.add_argument('--published')
    p.add_argument('--resume', action='store_true')
    execute(p.parse_args())
