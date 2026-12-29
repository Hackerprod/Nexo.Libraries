"""Contrato de una observación. Se vuelve a aplicar al leer los datos publicados."""

from hashlib import sha256
import json
import re

from design import JOBS, MARKS, METRICS, OUTPUT, require

LIMIT = 20_000_000_000
WAIT = 20_000_000


def fingerprint(info):
    return sha256(json.dumps(info, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def output(stdout):
    words = stdout.split()
    require(len(words) == len(OUTPUT) and all(x.isdigit() for x in words), stdout)
    return dict(zip(OUTPUT, map(int, words), strict=True))


def usage(stderr):
    match = re.fullmatch(r'@usage (\d+) (\d+) (\d+) 0 0\n', stderr)
    require(match, f'wait4 inválido {stderr!r}')
    return dict(zip(('user_us', 'system_us', 'peak_KiB'), map(int, match.groups()), strict=True))


def blank(index, sample, series):
    r, key, engine, n = sample
    return dict(index=index, round=r, job=key, engine=engine, cycles=n, series=series,
                excluded='descarte de calendario' if r < 2 else None,
                seed_order=9200+list(JOBS).index(key), seed_jobs=9300+r, args=[engine, key, str(n), 'measure'])


def integer(x, lo=0):
    require(type(x) is int and x >= lo, f'Entero fuera de rango {x}')
    return x


def verify(row, index, sample, series, machine, expected):
    for name, value in blank(index, sample, series).items():
        require(row[name] == value, (index, name, value, row[name]))
    require(row['affinity'] == [machine['cpu']] and row['thread_affinity'] == [row['affinity']]*integer(row['threads'], 1), 'Afinidad o hilos')
    require(row['exe'].endswith('/'+row['engine']), 'Ejecutable observado')
    pid = integer(row['pid'], 1)
    require(integer(row['launcher_pid'], 1) != pid and row['clock_id'] == ((~pid << 3) | 2), 'PID/reloj')
    integer(row['resolution_ns'], 1)
    integer(row['utc_ns'], 1)
    require(len(row['load']) == 3 and all(0 <= x < 1e9 for x in row['load']), 'Carga')
    signals = row['signals']
    require(''.join(signals) == MARKS, 'Falta señal o se alteró el orden')
    last, cpu = integer(row['start_ns'], 1), 0
    for name in MARKS:
        signal = signals[name]
        for field in ('wall_in_ns', 'wall_out_ns', 'ack_ns'):
            value = integer(signal[field])
            require(last <= value, (name, field, last, value))
            last = value
        if name == 'E' and row['round'] == 0:
            require(last-signal['wall_out_ns'] >= WAIT, 'Falta la pausa de control')
        if name == 'A':
            continue
        for field in ('cpu_in_ns', 'cpu_out_ns'):
            value = integer(signal[field])
            require(cpu <= value, (name, field, cpu, value))
            cpu = value
        values = signal['KiB']
        require(set(values) == set(METRICS), 'Lectura incompleta')
        for value in values.values():
            integer(value)
        require(values['Rss'] >= values['Anonymous'], 'Rss menor que Anonymous')
    end = integer(row['end_ns'])
    require(last <= end and end-row['start_ns'] <= LIMIT and row['exit'] == 0, 'Fin o límite')
    result = output(row['stdout'])
    whole = usage(row['stderr'])
    require(row['usage'] == whole and whole['peak_KiB'] > 0, 'wait4')
    require(cpu <= 1000*(whole['user_us']+whole['system_us']+2), 'CPU posterior a wait4')
    require(0 < result['inner_ns'] <= signals['F']['wall_in_ns']-signals['S']['ack_ns'], 'Reloj interno')
    require(row['dumps'] == expected['sha256'], 'Huellas de respaldos')
    target = dict(cycles=row['cycles'], inner_ns=result['inner_ns'], warm=expected['warm'],
                  sum=expected['sums'][str(row['cycles'])], **expected['storage'])
    require(row['observed'] == result == target, (row['observed'], result, target))
