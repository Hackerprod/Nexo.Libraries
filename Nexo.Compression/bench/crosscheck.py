"""Segundo cruce por flujo comprimido único, fuera del intervalo del banco."""

import argparse
from collections import defaultdict
import csv
import hashlib
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time

from plan import Case, FORMATS, source_name
from run import ENV, check_state, link, parse_case, read, require, state_id, worker

HEAD = ('comprimido_sha256', 'casos', 'caso_representativo', 'formato', 'comprimido', 'original',
        'original_sha256', 'lectores', 'consumido', 'producido', 'prefijos')


def groups(rows):
    same = defaultdict(list)
    for key, row in sorted(rows.items()):
        digest = row['input_sha'] if row['operation'] == 'd' else row['output_sha']
        same[digest].append(key)
    for digest, keys in sorted(same.items()):
        # Se prefiere una lectura de la fuente ya preparada y de una sola
        # repetición. Para escritura se regenera si el archivo ya no existe.
        key = min(keys, key=lambda k: (rows[k]['operation'] == 'c', rows[k]['repeat'], k))
        yield digest, keys, key


def counts(row):
    factor = row['repeat'] if row['operation'] == 'd' else 1
    return row['fmt'], row['compressed']//factor, row['orig']//factor


def requests(rows, trials):
    # Los trabajadores de memoria suman un byte de cada resultado.
    # Para repetir ese cálculo bastan los prefijos alcanzados en el lote.
    needs = defaultdict(set)
    for key, samples in trials.items():
        row = rows[key]
        for sample in samples:
            if row['mode'] not in ('own', 'pre') or row['made'] == 0:
                require(sample['probe'] == 0, key, 'sonda fuera de memoria')
                continue
            times, pos = divmod(sample['calls'], row['made'])
            needs[row['output_sha']].add(pos)
            if times:
                needs[row['output_sha']].add(row['made'])
    return needs


def prefix_sums(data, lengths):
    view = memoryview(data)
    at = total = 0
    sums = {}
    for n in sorted(lengths):
        require(at <= n <= len(view), 'longitud de prefijo', n)
        total += sum(view[at:n])
        sums[n] = total
        at = n
    return sums


def serialize(sums):
    return ','.join(f'{n}={sums[n]}' for n in sorted(sums)) or '-'


def source_bytes(plain, row):
    data = row['data'][0] if row['phase'] == 'ram' else row['data']
    return plain['L'][:int(data[1:])] if data.startswith('m') else plain[data]


def check_probes(rows, trials, plain, needs, sums):
    for key, samples in trials.items():
        row = rows[key]
        if row['mode'] not in ('own', 'pre') or row['made'] == 0:
            continue
        digest = row['output_sha']
        if digest not in sums:
            require(row['operation'] == 'd', key, 'faltan prefijos del comprimido')
            sums[digest] = prefix_sums(source_bytes(plain, row), needs[digest])
        parts = sums[digest]
        for sample in samples:
            times, pos = divmod(sample['calls'], row['made'])
            value = parts[pos] + times * parts.get(row['made'], 0)
            require(value % 2**32 == sample['probe'], key, 'sonda por llamada')


def check_line(rows, plain, digest, keys, key, fields, lengths):
    row = rows[key]
    fmt, used, made = counts(row)
    require(all(counts(rows[k]) == (fmt, used, made) for k in keys), key, 'flujo compartido')
    source = source_bytes(plain, row)
    hash_out = hashlib.sha256()
    n = row['repeat'] if row['operation'] == 'c' else 1
    for _ in range(n):
        hash_out.update(source)
    readers = 'gzip' if n > 1 else 'go,rust'
    entries = fields[-1].split(',') if fields[-1] != '-' else []
    sums = dict(tuple(map(int, item.split('='))) for item in entries)
    require(set(sums) == set(lengths) and all(0 <= v <= n*255 for n, v in sums.items()),
            key, 'prefijos incompletos')
    expected = [digest, len(keys), key, FORMATS[fmt], used, made, hash_out.hexdigest(),
                readers, used, made, serialize(sums)]
    require(fields == list(map(str, expected)), key, 'lectura independiente', fields)
    return sums


def encoded(work, test, digest, row):
    c = parse_case(row)
    if c.operation == 'd':
        return work/'sources'/source_name(c)
    cache = work/'sink'/digest
    if cache.exists():
        return cache
    link(work/'sources'/source_name(c), test/'current/input')
    result = worker(test, c, 0, row['made'])
    require(result[2:4] == [row['used'], row['made']], c.key, 'regeneración')
    path = test/'current/encoded'
    (test/'current/output').replace(path)
    return path


def gzip_stream(source, size):
    # GNU gzip verifica CRC e ISIZE. Leer como máximo 64 KiB a la vez,
    # con tope de bytes y de reloj también para las repeticiones largas.
    out = hashlib.sha256()
    end = time.monotonic()+90
    made = 0
    with subprocess.Popen(['gzip', '-dc'], stdin=source, stdout=subprocess.PIPE, env=ENV) as process:
        try:
            while True:
                remaining = end-time.monotonic()
                require(remaining > 0 and select.select([process.stdout], [], [], remaining)[0], 'tiempo gzip')
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                made += len(chunk)
                require(made <= size, 'expansión de gzip')
                out.update(chunk)
            require(process.wait(timeout=max(0.1, end-time.monotonic())) == 0, 'gzip -dc')
        except BaseException:
            if process.poll() is None:
                process.kill()
            raise
    return out.hexdigest(), source.tell(), made


def verify_one(work, test, rows, plain, digest, keys, key, lengths):
    row = rows[key]
    path = encoded(work, test, digest, row)
    fmt, used, made = counts(row)
    with path.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == digest and path.stat().st_size == used,
                key, 'huella del comprimido')
    if row['phase'] == 'ram' and row['operation'] == 'c':
        with path.open('rb', buffering=0) as source:
            checksum, consumed, produced = gzip_stream(source, made)
        names = 'gzip'
    else:
        link(path, test/'current/input')
        data = None
        for engine in ('go', 'rust'):
            case = Case('cruce', 'own', fmt, '-', 'd', '-', engine, 0)
            result = worker(test, case, 0, made)
            consumed, produced = result[2:4]
            actual = (test/'current/output').read_bytes()
            require((consumed, produced, len(actual)) == (used, made, made) and
                    (data is None or data == actual), key, engine, 'resultado')
            data = actual
        checksum = hashlib.sha256(data).hexdigest()
        names = 'go,rust'
    sums = {}
    if lengths:
        with path.open('rb') as src:
            sums = prefix_sums(src.read(max(lengths)), lengths)
    line = [digest, len(keys), key, FORMATS[fmt], used, made, checksum, names, consumed, produced, serialize(sums)]
    check_line(rows, plain, digest, keys, key, list(map(str, line)), lengths)
    return line, sums


def main():
    from components import inputs
    from verify import validate_trials
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('--cpu', type=int, help='CPU opcional para este cruce sin cronómetro')
    args = parser.parse_args()
    work = args.work.resolve()
    cpu = read(work/'system.json')['affinity']
    os.sched_setaffinity(0, {cpu})
    rows = read(work/'cases.json')
    check_state(work, rows, cpu)
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    plain = inputs()
    trials, _ = validate_trials(work, rows, state_id(work), False)
    needs = requests(rows, trials)
    sums = {}
    with tempfile.TemporaryDirectory(dir=work) as temp:
        test = Path(temp)
        (test/'bin').symlink_to(work/'bin', target_is_directory=True)
        (test/'current').mkdir()
        output = test/'cross.tsv'
        with output.open('w') as f:
            table = csv.writer(f, delimiter='\t', lineterminator='\n')
            table.writerow(HEAD)
            for i, spec in enumerate(groups(rows), 1):
                digest = spec[0]
                line, sums[digest] = verify_one(work, test, rows, plain, *spec, needs[digest])
                table.writerow(line)
                if i % 50 == 0:
                    print(i, 'flujos verificados', flush=True)
        check_probes(rows, trials, plain, needs, sums)
        output.replace(work/'cross.tsv')
        print(i, 'flujos para', len(rows), 'configuraciones')


if __name__ == '__main__':
    main()
