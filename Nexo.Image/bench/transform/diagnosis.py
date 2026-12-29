"""Control separado de las mejoras de C. Seis pares alternos, con el mismo adaptador y oráculo."""

import argparse
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from build import FLAGS, command, verify_build, write
from design import HERE, JOBS, ROOT, THREADS, digest, require
from record import output, usage

BASE = '04076a2f8702f7ecdd0e63fd2e3c9bab77e3662f'
FILES = ('color.n', 'filters.n', 'geometry.n', 'image.n', 'mapping.n', 'nexo.toml',
         'planning.n', 'rational.n', 'rows.n', 'sampling.n')
ROUTES = 'gbkuq'


def baseline(path, folder, export):
    for name in FILES:
        if export:
            shutil.copy2(export/name, path/name)
        else:
            raw = subprocess.check_output(['git', 'show', f'{BASE}:Nexo.Image/{name}'], cwd=ROOT)
            (path/name).write_bytes(raw)
    adapter = path/'bench/transform/nexo'
    adapter.mkdir(parents=True)
    for name in ('main.n', 'nexo.toml'):
        shutil.copy2(HERE/'nexo'/name, adapter/name)
    command('nexo', 'lock', cwd=adapter)
    command('nexo', 'build', *FLAGS, '-o', folder/'baseline', cwd=adapter)
    return {name: digest(path/name) for name in FILES}


def one(folder, cpu, key, engine, expected):
    with TemporaryDirectory(dir=folder) as d:
        tmp = Path(d)
        cmd = [folder/'launch', str(cpu), '20']
        read, write_fd = os.pipe()
        n = JOBS[key].n
        try:
            p = subprocess.run([*cmd, str(write_fd), folder/engine, key, str(n), 'check'],
                               pass_fds=(write_fd,), cwd=tmp, capture_output=True, check=True, timeout=22, text=True)
        finally:
            os.close(write_fd)
            os.close(read)
        result = output(p.stdout)
        require(result == dict(cycles=n, inner_ns=result['inner_ns'], sum=expected['sums'][str(n)],
                               warm=expected['warm'], **expected['storage']), (key, result))
        hashes = {p.name: digest(p) for p in tmp.iterdir()}
        require(hashes == expected['sha256'], (key, engine, hashes))
        return dict(engine=engine, result=result, sha256=hashes, usage=usage(p.stderr))


def diagnose(folder, cpu, export, dev):
    meta = verify_build(folder, dev=dev)
    with TemporaryDirectory(dir=folder) as d:
        files = baseline(Path(d), folder, export)
    checks = json.loads((folder/'check.json').read_text())
    report = dict(base=BASE, revision=meta['revision'], cpu=cpu, base_sources=files, routes={},
                  baseline=digest(folder/'baseline'), N=digest(folder/'N'), adapter=digest(HERE/'nexo/main.n'))
    for key in ROUTES:
        rows = []
        for i in range(6):
            for engine in (('baseline', 'N') if i%2 == 0 else ('N', 'baseline')):
                rows.append(one(folder, cpu, key, engine, checks[key+'N']))
        report['routes'][key] = rows
        print(key, *[median(r['result']['inner_ns'] for r in rows if r['engine'] == e)
                     for e in ('baseline', 'N')], flush=True)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--cpu', type=int, required=True)
    p.add_argument('--export', type=Path, help='Carpeta Nexo.Image de 04076a2f sin Git')
    p.add_argument('--development', action='store_true')
    args = p.parse_args()
    os.environ.update(THREADS)
    write(args.output, diagnose(args.folder.resolve(), args.cpu, args.export, args.development))
