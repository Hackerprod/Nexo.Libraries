"""Construcción, control de bytes, medidas reanudables y exportación de resultados."""

import argparse
import fcntl
from dataclasses import asdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import zlib

from corpus import DIGESTS, LENGTHS, collisions, corpus
from plan import Case, FORMATS, PHASES, REFERENCE, ROUNDS, SEED, TARGET, WARM, order, plan, source_name

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'tests'))
from blockscan import inspect, summary
from native import ARCHIVES, CFLAGS, build_c, build_rust, command, sha
from readers import python_read
from streams import Bits
from wrappers import gzip_member

REVISION = '4badaa41d921902731fe644de9a8f8d27aefe680'
PROGRAMS = ('nexo-worker', 'go-worker', 'rust-worker', 'c-worker', 'launch')
COLUMNS = ('phase', 'round', 'order', 'key', 'ns', 'calls', 'read', 'made', 'fnv', 'opens',
           'copies', 'copied', 'probe', 'rss', 'idle', 'sink_ns', 'sink_calls', 'sink_rss', 'seal')
ENV = dict(os.environ, GOMAXPROCS='1', LC_ALL='C', TZ='UTC')


def require(ok, *detail):
    if not ok:
        raise RuntimeError(detail)


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def text(args):
    return subprocess.check_output(args, stderr=subprocess.STDOUT, text=True, timeout=45).strip()


def put(target, obj):
    temp = target.with_suffix('.part')
    temp.write_text(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + '\n')
    temp.replace(target)


def read(path):
    return json.loads(path.read_text())


def source_hashes():
    files = [ROOT / x for x in ('compression.n', 'engine.n', 'binary.n', 'nexo.toml')]
    files.extend((ROOT / 'engine').glob('*.n'))
    # El perfil y la presentación se ejecutan aparte. Al reanudar, exigir
    # las huellas de todos los módulos que preparan o cronometran los casos.
    files.extend(HERE / x for x in ('run.py', 'plan.py', 'corpus.py', 'launch.c', 'worker.c', 'worker.go'))
    for folder in (HERE / 'nexo', HERE / 'rust', ROOT / 'tests'):
        files.extend(p for p in folder.rglob('*') if p.suffix in ('.py', '.go', '.rs', '.c', '.n', '.in', '.toml', '.lock')
                     and 'target' not in p.parts and 'results' not in p.parts)
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(files)}


def compile_workers(work, archives):
    out = work / 'bin'
    out.mkdir(exist_ok=True)
    _, include, libraries = build_c(out, archives)
    command(['gcc', *CFLAGS, '-Wall', '-Wextra', *include, HERE / 'worker.c', *libraries, '-o', out / 'c-worker'])
    command(['gcc', *CFLAGS, '-Wall', '-Wextra', HERE / 'launch.c', '-o', out / 'launch'])
    command(['go', 'build', '-o', out / 'go-worker', HERE / 'worker.go'])
    build_rust(out, HERE / 'rust/Cargo.toml', 'rust-worker')
    command(['nexo', 'lock', '--check'], cwd=HERE / 'nexo')
    command(['nexo', 'build', '--no-hot', '-o', out / 'nexo-worker'], cwd=HERE / 'nexo')
    return {exe: sha(out / exe) for exe in PROGRAMS}


def fingerprint(work):
    return {name: sha(work/'bin'/name) for name in PROGRAMS}


def machine(work, cpu):
    fields = dict(line.split(':', 1) for line in Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines()
                  if ':' in line)
    fields = {name.strip(): val.strip() for name, val in fields.items()}
    cg = Path('/sys/fs/cgroup')
    version = text(['nexo', '--version'])
    ref = os.getenv('NEXO_REF')
    if ref:
        require(text(['git', '-C', ref, 'rev-parse', 'HEAD']) == REVISION, ref)
    require(version == 'nexo 0.9.0', version)
    go = text(['go', 'version'])
    require('go1.27.5' in go, go)
    product = text(['git', '-C', ROOT, 'log', '-1', '--format=%H', '--',
                    'engine.n', 'engine', 'compression.n', 'binary.n', 'nexo.toml'])
    return dict(recorded=stamp(), product=product, platform=platform.platform(), kernel=platform.release(),
                commands=['nexo build --no-hot', 'go build', 'cargo build --offline --locked --release',
                          'gcc ' + ' '.join(CFLAGS), 'ar rcs', 'gzip -nc', 'gzip -dc'],
                go_env=text(['go', 'env', 'GOAMD64', 'GOOS', 'GOARCH', 'GOFLAGS']).splitlines(),
                libc=list(platform.libc_ver()), gzip_sha=sha(shutil.which('gzip')),
                link='zlib y libdeflate estáticas, versiones comprobadas al abrir el trabajador C',
                cpu_binding=sorted(os.sched_getaffinity(0)), gomaxprocs=ENV['GOMAXPROCS'],
                os=platform.freedesktop_os_release().get('PRETTY_NAME'), machine=platform.machine(),
                cpu=fields['model name'], flags=fields['flags'], affinity=cpu,
                cpu_max=(cg/'cpu.max').read_text().strip(), memory_max=(cg/'memory.max').read_text().strip(),
                system_ram=Path('/proc/meminfo').read_text().splitlines()[0], nexo=version, nexo_ref=REVISION,
                nexo_sha=sha(shutil.which('nexo')), gcc=text(['gcc', '--version']).splitlines()[0],
                rust=text(['rustc', '--version']), cargo=text(['cargo', '--version']), go=go,
                gzip=text(['gzip', '--version']).splitlines()[0], python=platform.python_version(),
                zlib_python=zlib.ZLIB_RUNTIME_VERSION, libs=ARCHIVES, cflags=CFLAGS, workers=fingerprint(work),
                sources=source_hashes(), seed=SEED, rounds=ROUNDS, warm=WARM, target=TARGET,
                initial_rss_kib=int(text([work/'bin/launch', work/'bin/launch', 'empty'])))


def worker(work, case, target, expected):
    exe = 'c' if case.engine in ('libdeflate', 'zlib') else case.engine
    launch = work / 'bin/launch'
    if exe == 'gnu':
        args = [launch, 'gnu', int(case.operation == 'c'), target, expected]
    else:
        args = [launch, work / f'bin/{exe}-worker', case.mode, int(case.operation == 'c'),
                case.fmt, case.level, case.chunk, case.repeat, expected, target, case.engine]
    cmd = list(map(str, args))
    process = subprocess.run(cmd, cwd=work/'current', env=ENV, capture_output=True, text=True, timeout=150)
    if process.returncode or process.stderr:
        raise RuntimeError(case.key, cmd, process.returncode, process.stderr[:2000])
    numbers = list(map(int, process.stdout.split()))
    require(len(numbers) == 10, case.key, process.stdout)
    return numbers


def link(source, dest):
    if dest.exists() and source.samefile(dest):
        return
    dest.unlink(missing_ok=True)
    os.link(source, dest)


def literal_block(data, kind):
    # El ruido R suele quedar almacenado incluso con Z_FIXED. Obligar el
    # tipo del bloque usando únicamente literales de un árbol completo.
    bits = Bits()
    if kind == 1:
        bits.fixed()
    else:
        bits.dynamic([8] * 255 + [9, 9], [1])
    for byte in data:
        bits.symbol(byte)
    return bits.finish()


def wrap(fmt, raw, plain):
    if fmt == 0:
        return raw
    if fmt == 1:
        return bytes.fromhex('7801') + raw + struct.pack('>I', zlib.adler32(plain))
    return gzip_member(raw, plain)


def initial(work):
    sources = work/'sources'
    current = work/'current'
    payloads = corpus()
    result = {}
    for name, plain in payloads.items():
        src = sources/name
        src.write_bytes(plain)
        link(src, current/'input')
        variants = {}
        for engine, level in [('zlib', 11), ('zlib', 6), ('libdeflate', 1), ('libdeflate', 6),
                              ('nexo', 1), ('nexo', 0)]:
            case = Case('memoria', 'own', 0, name, 'c', '-', engine, level)
            worker(work, case, 0, 0)
            data = (current/'output').read_bytes()
            assert python_read(1, data) == (len(data), plain)
            variants[case.label] = data
        require([len(data) for data in list(variants.values())[:4]] == REFERENCE[name], name)
        result[name] = {k: len(data) for k, data in variants.items()}
        for kind, (variant, label) in enumerate((('stored', 'Store'), ('fixed', 'zlib-1-fijo'),
                                                  ('dynamic', 'zlib-6'), ('fast', 'Fast'), ('store', 'Store'))):
            raw = variants[label]
            origin = label
            if kind == 0:
                raw = zlib.compress(plain, level=0, wbits=-15)
                origin = 'python-zlib-0'
            if kind in (1, 2) and {b[0] for b in inspect(raw)} != {kind}:
                raw = literal_block(plain, kind)
                origin = 'literales'
            blocks = inspect(raw, own=kind >= 3)
            if kind < 3:
                require({b[0] for b in blocks} == {kind}, name, kind)
            require(sum(b[1] for b in blocks) == len(plain), name)
            result[name][variant] = dict(origin=origin, **summary(blocks))
            for fmt, key in enumerate(FORMATS):
                encoded = wrap(fmt, raw, plain)
                require(python_read(2*fmt+1, encoded) == (len(encoded), plain), key, variant)
                (sources/f'{name}.{key}.{variant}').write_bytes(encoded)
        half = len(plain) // 2
        multi = b''.join(zlib.compress(data, level=6, wbits=31) for data in (plain[:half], plain[half:]))
        require(python_read(5, multi) == (len(multi), plain), 'multi')
        (sources/f'{name}.gzip.multi').write_bytes(multi)
        if name in 'ZR':
            (sources/f'{name}.gzip.member').write_bytes(zlib.compress(plain, level=6, wbits=31))
        print('Fuente', name, result[name], flush=True)
    for name, plain in [('C', collisions())] + [(f'm{n}', payloads['L'][:n]) for n in LENGTHS]:
        (sources/name).write_bytes(plain)
        (sources/f'{name}.raw.z6').write_bytes(zlib.compress(plain, level=6, wbits=-15))
    put(work/'corpus.json', result)


def check_repeat(case, source, plain, path):
    # Recorrer los archivos por tramos de 1 MiB. No se crea una lista
    # de tamaño proporcional a la repetición de la entrada.
    if case.operation == 'c':
        reader = gzip.open(path, 'rb')
    else:
        require(python_read(5, source.read_bytes()) == (source.stat().st_size, plain), case.key)
        reader = path.open('rb')
    with reader:
        for _ in range(case.repeat):
            require(reader.read(len(plain)) == plain, case.key)
        require(reader.read(1) == b'', case.key)


def prepare_case(work, case, known, block_cache):
    source = work/'sources'/source_name(case)
    current = work/'current'
    target = current/'output'
    plain = (work/'sources'/(case.data[0] if case.phase == 'ram' else case.data)).read_bytes()
    link(source, current/'input')
    target.unlink(missing_ok=True)
    expected = len(plain)
    if case.mode == 'pre' and case.operation == 'c':
        expected = known[case.key.replace('conocido.', 'memoria.')]['made']
    output = worker(work, case, 0, expected)
    _, calls, used, made, fnv, opens, copies, copied, _, _ = output
    require(calls == 1 and used == source.stat().st_size * case.repeat and made == target.stat().st_size,
            case.key, output, source.stat().st_size, target.stat().st_size)
    original = len(plain) * case.repeat
    input_hash = sha(source)
    with target.open('rb') as f:
        output_hash = hashlib.file_digest(f, 'sha256').hexdigest()
    if case.phase == 'ram':
        check_repeat(case, source, plain, target)
        info = {}
    else:
        if case.operation == 'c':
            encoded = target.read_bytes()
        else:
            encoded = source.read_bytes()
            require(target.read_bytes() == plain, case.key)
        require(python_read(2*case.fmt + 1, encoded) == (len(encoded), plain), case.key)
        digest = output_hash if case.operation == 'c' else input_hash
        if digest not in block_cache:
            blocks = inspect(encoded, case.fmt, own=case.engine == 'nexo' and case.operation == 'c')
            block_cache[digest] = summary(blocks)
        info = block_cache[digest]
        require(info['bytes'] == len(plain), case.key, info)
        if case.engine == 'nexo' and case.operation == 'c':
            limit = len(plain) + 6 * max(1, (len(plain)+32767)//32768) + (0, 6, 18)[case.fmt]
            require(made <= limit and (case.level or info['types'][0] == sum(info['types'])), case.key)
            if case.data in DIGESTS:
                same = 'fast' if case.level else 'store'
                require(output_hash == sha(work/'sources'/f'{case.data}.{FORMATS[case.fmt]}.{same}'), case.key)
        if case.mode == 'flow':
            cache = work/'sink'/output_hash
            if not cache.exists():
                os.link(target, cache)
    if case.operation == 'd':
        require(made == original, case.key)
    if case.mode == 'pre':
        require(made == expected, case.key, expected, made)
    target.unlink()
    return dict(**asdict(case), label=case.label, orig=original,
                compressed=made if case.operation == 'c' else used, used=used, made=made, fnv=fnv,
                input_sha=input_hash, output_sha=output_hash, blocks=info,
                opens=opens if case.mode == 'file' else 0,
                copies=copies if case.mode == 'file' else 0, copied=copied if case.mode == 'file' else 0)


def prepare(work, phases):
    index = work/'cases.json'
    rows = read(index) if index.exists() else {}
    if not (work/'corpus.json').exists():
        initial(work)
    cache = {}
    for row in rows.values():
        if row['blocks']:
            cache[row['output_sha'] if row['operation'] == 'c' else row['input_sha']] = row['blocks']
    for i, case in enumerate(plan()):
        if case.phase not in phases or case.key in rows:
            continue
        rows[case.key] = prepare_case(work, case, rows, cache)
        if len(rows) % 50 == 0 or case.phase == 'ram':
            put(index, rows)
            print(stamp(), 'Preparado', len(rows), case.key, flush=True)
    put(index, rows)
    print(stamp(), len(rows), 'casos verificados', flush=True)


def parse_case(row):
    return Case(**{name: row[name] for name in Case.__dataclass_fields__})


def state_id(work):
    # No se deben combinar tiempos de dos juegos de compilación, plan o corpus.
    return {name: sha(work/name) for name in ('system.json', 'cases.json', 'corpus.json')}


def check_state(work, rows, cpu):
    actual = json.loads(json.dumps(machine(work, cpu)))
    expected = read(work/'system.json')
    for field in actual.keys() - {'initial_rss_kib', 'recorded'}:
        require(actual[field] == expected[field], 'Entorno incompatible', field)
    require(expected['initial_rss_kib'] > 0 and actual['initial_rss_kib'] > 0, 'Control vacío')
    cases = {case.key: case for case in plan()}
    require(set(rows) == set(cases), 'Faltan casos preparados')
    fingerprints = {}
    for key, case in cases.items():
        row = rows[key]
        require(parse_case(row) == case, key, 'Plan incompatible')
        files = [(work/'sources'/source_name(case), row['input_sha'])]
        if case.mode == 'flow' and case.phase != 'ram':
            files.append((work/'sink'/row['output_sha'], row['output_sha']))
        for path, digest in files:
            if path not in fingerprints:
                fingerprints[path] = sha(path)
            require(fingerprints[path] == digest, key, path.name, 'Contenido incompatible')
    marker = work/'samples'/'identity.json'
    if not marker.exists():
        require(not list(marker.parent.glob('*.tsv')), 'No hay identificación de la serie')
        put(marker, state_id(work))
    require(read(marker) == state_id(work), 'La serie tiene otras fuentes')


def seal(identity, fields):
    return hashlib.sha256((json.dumps(identity, sort_keys=True) + '\t' +
                           '\t'.join(map(str, fields))).encode()).hexdigest()


def start_point(path, sequence, identity):
    if not path.exists():
        path.write_text('\t'.join(COLUMNS) + '\n')
    text = path.read_bytes()
    if not text.endswith(b'\n'):
        # El último registro se repite tras una interrupción durante la escritura.
        text = text[:text.rindex(b'\n') + 1]
        with path.open('r+b') as f:
            f.truncate(len(text))
    lines = text.decode().splitlines()
    require(lines[0].split('\t') == list(COLUMNS), path.name)
    completed = []
    for idx, line in enumerate(lines[1:]):
        fields = line.split('\t')
        require(len(fields) == len(COLUMNS), idx, 'registro incompleto')
        require(fields[-1] == seal(identity, fields[:-1]), path.name, idx, 'huella de muestra')
        item = dict(zip(COLUMNS, fields))
        require(idx < len(sequence) and tuple(fields[:4]) == sequence[idx], path.name, idx, 'orden')
        require(int(item['ns']) >= TARGET and int(item['calls']) > 0 and int(item['rss']) > 0,
                path.name, idx, 'medida')
        completed.append(item)
    return completed


def schedule(rows, phase):
    return [(phase, str(r), str(i), key) for r in range(ROUNDS)
            for i, key in enumerate(order(rows, phase, r))]


def sink_key(row, r):
    return (row['engine'], row['chunk'], row['output_sha'], str(r))


def trial(work, row, r, cache, target=TARGET):
    case = parse_case(row)
    current = work/'current'
    link(work/'sources'/source_name(case), current/'input')
    idle = worker(work, case, -1, row['made'])
    require(idle[-1] > 0, 'Control de memoria', case.key)
    if case.engine != 'gnu':
        resident = 0 if case.mode == 'file' else row['used'] // case.repeat
        room = (row['made'] + 1 if case.mode == 'pre' else
                case.chunk if case.mode in ('file', 'flow') else 0)
        part = case.chunk if case.mode == 'file' else 0
        require(idle[:-1] == [0, 0, resident, room, 0, 0, 0, 0, part], case.key, 'búferes', idle)
    stats = worker(work, case, target, row['made'])
    ns, calls, used, made, fnv, opens, copies, copied, probe, peak = stats
    require(ns >= target and calls > 0 and peak > 0, case.key, stats)
    require((used, made, fnv, opens, copies, copied) ==
            tuple(row[k] for k in ('used', 'made', 'fnv', 'opens', 'copies', 'copied')), case.key, stats)
    if case.mode == 'file':
        require(sha(current/'output') == row['output_sha'], case.key, 'archivo')
    sink = (0, 0, 0)
    if case.mode == 'flow' and case.phase != 'ram':
        ident = sink_key(row, r)
        if ident not in cache:
            # Una medida por contenido, motor, tamaño de tramo y ronda.
            link(work/'sink'/row['output_sha'], current/'input')
            spec = Case('sumidero', 'sink', 0, '-', 'd', '-', case.engine, 0, case.chunk)
            ref = worker(work, spec, target, made)
            require(ref[0] >= target and ref[1] > 0 and ref[-1] > 0 and ref[2:5] == [made, made, fnv],
                    case.key, 'sumidero', ref)
            cache[ident] = ref[0], ref[1], ref[-1]
        sink = cache[ident]
    return [*stats, idle[-1], *sink]


def measure(work, phases, cpu):
    rows = read(work/'cases.json')
    check_state(work, rows, cpu)
    identity = state_id(work)
    events = work/'samples'/'events.jsonl'
    for phase in phases:
        sequence = schedule(rows, phase)
        path = work/'samples'/f'{phase}.tsv'
        done = start_point(path, sequence, identity)
        if len(done) == len(sequence):
            continue
        cache = {sink_key(rows[item['key']], item['round']): tuple(int(item[k]) for k in
                 ('sink_ns', 'sink_calls', 'sink_rss')) for item in done if int(item['sink_ns'])}
        with events.open('a') as log:
            log.write(json.dumps(dict(start=stamp(), phase=phase, offset=len(done))) + '\n')
        print(stamp(), phase, len(done), '/', len(sequence), flush=True)
        with path.open('a', buffering=1) as f:
            for idx in range(len(done), len(sequence)):
                prefix = sequence[idx]
                key = prefix[3]
                try:
                    values = trial(work, rows[key], prefix[1], cache)
                except Exception as exc:
                    with events.open('a') as log:
                        log.write(json.dumps(dict(error=stamp(), phase=phase, offset=idx, key=key,
                                                  message=str(exc)[:1000])) + '\n')
                    raise
                fields = (*prefix, *values)
                fields = (*fields, seal(identity, fields))
                require(len(fields) == len(COLUMNS), fields)
                f.write('\t'.join(map(str, fields)) + '\n')
                if (idx + 1) % 50 == 0 or idx + 1 == len(sequence):
                    os.fsync(f.fileno())
                    print(stamp(), phase, idx + 1, '/', len(sequence), key, flush=True)
        with events.open('a') as log:
            log.write(json.dumps(dict(end=stamp(), phase=phase, offset=len(sequence))) + '\n')


def main():
    if not __debug__:
        raise SystemExit('Se requieren las aserciones de Python.')
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('--archives', type=Path)
    parser.add_argument('--build', action='store_true')
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--measure', action='store_true')
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--phases', nargs='+', choices=PHASES, default=PHASES)
    args = parser.parse_args()
    work = args.work.resolve()
    require(ROOT not in work.parents and work != ROOT, 'Use una carpeta de trabajo externa')
    for folder in ('bin', 'sources', 'current', 'sink', 'samples'):
        (work/folder).mkdir(exist_ok=True, parents=True)
    guard = (work/'owner.lock').open('a')
    fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    os.sched_setaffinity(0, {args.cpu})
    if args.build:
        require(args.archives is not None and not (work/'system.json').exists(), 'Directorio nuevo y archivos necesarios')
        compile_workers(work, args.archives)
        put(work/'system.json', machine(work, args.cpu))
    metadata = read(work/'system.json')
    require(metadata['workers'] == fingerprint(work) and metadata['affinity'] == args.cpu, 'Entorno distinto')
    require(metadata['sources'] == source_hashes(), 'Las fuentes cambiaron desde la compilación')
    if args.prepare:
        prepare(work, args.phases)
    if args.measure:
        measure(work, args.phases, args.cpu)


if __name__ == '__main__':
    main()
