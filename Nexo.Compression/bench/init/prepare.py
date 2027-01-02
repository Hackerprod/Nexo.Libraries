"""Prepara los tres trabajadores sin cronometrar. Requiere el historial de Git."""
from io import BytesIO
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import zlib

from audit import compile_auditors, examine

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
from corpus import corpus

BASE = '142e0be56c4ead06e9ec0c28fc455f3c37dfa58b'
PRODUCT = '1147d95239b5227ffa0959d5795058f60c9c80f6'
COMPILER = 'bc58b9b20bae1bdea09893579591d61b54f5f867'
STATES = ('D', 'S', 'F')
TASKS = ('create', 'empty', 'P')
ROUTES = ('base', 'classic', 'checked')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fnv(data):
    h = 2166136261
    for b in data:
        h = (h ^ b) * 16777619 & 0xffffffff
    return h


def dump(file, data):
    file.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + '\n')


def text(*args, cwd=ROOT):
    return subprocess.check_output(args, timeout=180, cwd=cwd, text=True).strip()


def digest(path):
    return sha(Path(path).read_bytes())


def unpack(where, revision):
    payload = subprocess.check_output(['git', 'archive', revision, '--', ROOT.name],
                                      cwd=ROOT.parent, timeout=60)
    with tarfile.open(fileobj=BytesIO(payload)) as tar:
        tar.extractall(where, filter='data')
    return where / ROOT.name


def build(folder):
    root = unpack(folder, BASE if folder.name == 'base' else PRODUCT)
    client = root / 'bench/nexo'
    source = (HERE / 'worker.n.in').read_text()
    if folder.name == 'checked':
        assert source.count('compression.New') == 2
        source = source.replace('compression.New', 'compression.TryNew')
    (client / 'main.n').write_text(source)
    text('nexo', 'fmt', 'main.n', '--check', cwd=client)
    text('nexo', 'lock', '--check', cwd=client)
    for args, out in (([], 'worker'), (['--emit-c'], 'worker.c')):
        text('nexo', 'build', '--no-hot', *args, '-o', folder / out, cwd=client)
    compile_auditors(folder, folder.name == 'checked')
    return {name: digest(folder / name) for name in ('worker', 'worker.c', 'names.h', 'audit', 'sanitize',
                                                     f'{ROOT.name}/bench/nexo/main.n')}


def inputs():
    plain = {'P': corpus()['P'], 'empty': b''}
    data = {}
    for state in STATES:
        data[state, 'create'] = b''
        for task, original in plain.items():
            sample = (HERE / 'samples' / f'{task}.zlib').read_bytes()
            assert zlib.compress(original, level=6) == sample
            assert zlib.decompress(sample) == original
            data[state, task] = sample if state == 'D' else original
    return data, plain


def check_output(folder, state, task, src, original):
    (folder / 'input').write_bytes(src)
    values = text('./worker', state, task, '0', '0', '0', cwd=folder)
    elapsed, calls, used, made, steps, h, probe = map(int, values.split())
    data = (folder / 'output').read_bytes()
    assert elapsed == 0 and calls == 1 and used == len(src) and made == len(data)
    assert h == (1 if task == 'create' else fnv(data)) and probe == (h + steps) & 0xffffffff
    if task == 'create':
        assert not data and not steps
    else:
        stream = src if state == 'D' else data
        assert steps > 0 and (state != 'D' or data == original)
        obj = zlib.decompressobj()
        assert obj.decompress(stream) + obj.flush() == original
        assert obj.eof and not obj.unused_data and not obj.unconsumed_tail
        assert int.from_bytes(stream[-4:], 'big') == zlib.adler32(original)
        if task == 'P' and state != 'D':
            history = json.loads((ROOT / 'bench/results/cases.json').read_text())
            key = 'flujo4.c.zlib.P.-.nexo.' + ('0' if state == 'S' else '1')
            assert history[key]['output_sha'] == sha(data)
    # El verificador también puede reconstruir FNV y comprobar cada byte
    # de las salidas comprimidas sin tener que compilar.
    if state != 'D' and task != 'create':
        path = folder.parent / 'results' / f'{state}-{task}.zlib'
        if folder.name == 'base':
            path.write_bytes(data)
        else:
            assert path.read_bytes() == data
    return dict(used=used, made=made, steps=steps, fnv=h, raw=len(original),
                input_sha=sha(src), output_sha=sha(data))


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    work = parser.parse_args().work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    assert not any(work.iterdir()) and not work.is_relative_to(ROOT)
    compiler = text('nexo', 'version', '--verbose')
    assert COMPILER in compiler and 'cambios sin guardar: no' in compiler
    assert zlib.ZLIB_RUNTIME_VERSION == '1.3.2'
    results = work / 'results'
    results.mkdir()
    (work / 'inputs').mkdir()
    inputs_by_case, plain = inputs()
    for (state, task), data in inputs_by_case.items():
        (work / 'inputs' / f'{state}-{task}').write_bytes(data)
    text('gcc', '-O2', '-std=gnu11', ROOT / 'bench/launch.c', '-o', work / 'launch')
    files = ['compression.n', 'binary.n', 'engine.n', 'nexo.toml', 'bench/nexo/nexo.lock',
             'bench/nexo/nexo.toml', 'examples/consumer/nexo.lock', 'tests/stream/nexo.lock']
    files += [str(f.relative_to(ROOT)) for f in sorted((ROOT / 'engine').glob('*.n'))]
    tools = ['bench/launch.c', 'bench/corpus.py', 'bench/results/cases.json']
    tools += ['bench/init/' + name for name in ('worker.n.in', 'prepare.py', 'audit.c', 'audit.py',
                                                'samples/P.zlib', 'samples/empty.zlib')]
    info = dict(base=BASE, product=PRODUCT, compiler=compiler, nexo_sha=digest(shutil.which('nexo')),
                python=platform.python_version(), zlib=zlib.ZLIB_RUNTIME_VERSION, libc=platform.libc_ver(),
                gcc=text('gcc', '--version').splitlines()[0], strace=text('strace', '--version').splitlines()[0],
                worker_flags='nexo build --no-hot', launch_flags='gcc -O2 -std=gnu11',
                launch_sha=digest(work / 'launch'), workers={}, sources={f: digest(ROOT / f) for f in files + tools})
    cases = {}
    with (results / 'capacity.tsv').open('w') as table:
        print('route\tstate\ttask\twidth\tallocs\tsteps\tused\tmade\tfnv\tinline', file=table)
        for route in ROUTES:
            folder = work / route
            print('Preparando', route, flush=True)
            info['workers'][route] = build(folder)
            package = folder / ROOT.name
            if route == 'base':
                info['base_sources'] = {f: digest(package / f) for f in files}
            else:
                assert all(digest(package / f) == info['sources'][f] for f in files)
            for (state, task), src in inputs_by_case.items():
                case = check_output(folder, state, task, src, plain.get(task, b''))
                assert cases.setdefault(f'{state}-{task}', case) == case
                examine(folder, state, task, case, table)
    dump(results / 'cases.json', cases)
    dump(results / 'build.json', info)
    print('27 controles de bytes y de reservas, 36 inspecciones por ejecutable de auditoría')


if __name__ == '__main__':
    main()
