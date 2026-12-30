"""Identidad, barreras, relojes y respuesta de un hijo. No consulta el reloj actual."""
from math import isfinite
import re

from jobs import JOBS, MARKS, WAIT, parse, semantic
from origin import line, require

MEMORY = ('Rss', 'Anonymous', 'Swap')


def number(x, lower=0):
    require(type(x) is int and x >= lower, ('Entero', x, lower))
    return x


def equal(a, b, label):
    require(line(a) == line(b), label)


def identity(row, series, meta):
    tag = row['side']
    family = row['key'][0]
    return dict(**row, series=series, exe=f'<{tag}>/bank/{family}',
                binary=meta[tag]['binaries'][family], launcher_binary=meta[tag]['binaries']['launch'])


def expected_dumps(key, r, control):
    return {} if key[0] == 'A' and r != 0 else control['dumps']


def usage(stderr):
    match = re.fullmatch(r'@context (\d+) (\d+)\n@usage (\d+) (\d+) (\d+) 0 0\n', stderr)
    require(match, ('wait4', stderr))
    fields = ('voluntary', 'involuntary', 'user_us', 'system_us', 'peak_KiB')
    return dict(zip(fields, map(int, match.groups()), strict=True))


def validate(row, frozen, control, machine, previous):
    equal({k: row[k] for k in frozen}, frozen, 'Identificador, orden o parámetros')
    key, r = frozen['key'], frozen['round']
    pid = number(row['pid'], 1)
    parent = number(row['launcher'], 1)
    require(row['parent'] == parent != pid and row['pid_wire'] == str(pid)+'\n', 'Padre o PID')
    require(row['observed_exe'] == row['exe'] and row['observed_sha256'] == row['binary'],
            'Ejecutable activo')
    require(row['clock_id'] == ((~pid << 3) | 2), 'Reloj del proceso')
    number(row['resolution'], 1)
    require(row['coordinator'] == [machine['coordinator']] and row['affinity'] == [machine['cpu']],
            'Afinidad')
    threads = row['threads']
    require(str(pid) in threads and len(threads) == 2 and
            all(k.isdecimal() and v == row['affinity'] for k, v in threads.items()), 'Hilos')
    require(len(row['load']) == 3 and all(type(z) in (int, float) and isfinite(z) and z >= 0
                                         for z in row['load']), 'Carga')
    for tag in ('before', 'after'):
        cgroup = row[tag]
        require('nr_throttled' in cgroup['cpu'] and 'throttled_usec' in cgroup['cpu'] and
                'usage_usec' in cgroup['cpu'] and cgroup['pressure'] and cgroup['memory'] > 0,
                'Grupo de control')
    for field in ('nr_throttled', 'throttled_usec', 'usage_usec'):
        number(row['after']['cpu'][field], number(row['before']['cpu'][field]))
    number(row['utc'], 1)
    wall = start = number(row['start'], previous)
    end = number(row['end'], start+1)
    require(end-start <= frozen['seconds']*10**9, 'Plazo')
    require(row['exit'] == 0 and row['usage']['peak_KiB'] > 0, 'Terminación')
    equal(row['usage'], usage(row['stderr']), 'Uso de recursos')
    v = parse(key, row['stdout'])
    equal(v, row['observed'], 'Informe crudo')
    equal(semantic(key, v), control['report'], 'Capacidad, suma, longitudes o ciclos')
    equal(row['dumps'], expected_dumps(key, r, control), 'Contenido de los respaldos')
    p = row['signals']
    require(row['protocol'] == MARKS and set(p) == set(MARKS), 'Secuencia')
    cpu = 0
    for mark in MARKS:
        point = p[mark]
        require(point['signal'] == mark+'\n' and point['reply'] == 'GO\n' and
                point['sent'] == 3, 'Señal o acuse')
        wall = number(point['wall_in'], wall)
        wall = number(point['wall_out'], wall)
        delay = WAIT if r == 0 and mark == 'E' else 0
        wall = number(point['ack'], wall+delay)
        cpu = number(point['cpu_in'], max(1, cpu))
        cpu = number(point['cpu_out'], cpu)
        if mark != 'A':
            ram = point['KiB']
            require(set(ram) == set(MEMORY), 'Medidas de memoria')
            rss, anon, _ = [number(ram[k]) for k in MEMORY]
            require(rss > 0 and rss >= anon, 'RAM incoherente')
        else:
            require('KiB' not in point, 'Señal inicial')
    require(wall <= end, 'Acuse posterior al fin')
    require(cpu <= 1000*(row['usage']['user_us']+row['usage']['system_us']+2), 'CPU posterior a wait4')
    require(0 < p['S']['cpu_out'] <= v['cpu_start'] <= v['cpu_end'] <= p['F']['cpu_in'], 'CPU interior')
    require(p['S']['ack'] <= v['wall_start'] < v['wall_end'] <= p['F']['wall_in'], 'Tiempo interior')
    return end
