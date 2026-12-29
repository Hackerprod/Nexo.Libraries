"""A/B de los bucles antes y después del perfil. Cada variante es Nexo puro."""

import argparse
import csv
import os
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from run import HERE, ROOT, ROUNDS, SEED, TARGET, command, link, parse_case, put, read, require, sha, text, worker

CASES = (
    'mensajes.c.raw.m1.-.nexo.1',
    'mensajes.c.raw.m4096.-.nexo.1',
    'conocido.c.raw.R.-.nexo.0',
    'conocido.c.raw.R.-.nexo.1',
    'conocido.c.raw.L.-.nexo.1',
    'conocido.c.gzip.Z.-.nexo.0',
    'conocido.d.raw.Z.dynamic.nexo.-',
    'conocido.d.raw.R.stored.nexo.-',
    'conocido.d.raw.R.fixed.nexo.-',
    'conocido.d.raw.L.dynamic.nexo.-',
    'conocido.d.raw.P.fixed.nexo.-',
)


def compile_snapshot(folder, work, revision):
    product = ['nexo.toml', 'engine.n', 'compression.n', 'binary.n']
    product.extend('engine/' + item.name for item in (ROOT / 'engine').glob('*.n'))
    (folder/'engine').mkdir(parents=True)
    (folder/'bin').mkdir()
    (folder/'current').mkdir()
    shutil.copy2(work/'bin/launch', folder/'bin/launch')
    for path in product:
        if revision:
            content = subprocess.check_output(['git', '-C', ROOT, 'show',
                                               f'{revision}:Nexo.Compression/{path}'])
            (folder/path).write_bytes(content)
        else:
            shutil.copy2(ROOT/path, folder/path)
    dst = folder/'bench/nexo'
    dst.mkdir(parents=True)
    for name in ('nexo.toml', 'main.n'):
        shutil.copy2(HERE/'nexo'/name, dst/name)
    command(['nexo', 'lock'], cwd=dst)
    command(['nexo', 'build', '--no-hot', '-o', folder/'bin/nexo-worker'], cwd=dst)
    return dict(revision=revision or 'actual', source={p: sha(folder/p) for p in product},
                binary=sha(folder/'bin/nexo-worker'), main=sha(dst/'main.n'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--base', default='45c254a')
    parser.add_argument('--cpu', type=int, default=2)
    args = parser.parse_args()
    work = args.work.resolve()
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    base = text(['git', '-C', ROOT, 'rev-parse', args.base])
    cases = read(work/'cases.json')
    with tempfile.TemporaryDirectory() as tmp:
        variants = {'antes': base, 'despues': ''}
        metadata = {k: compile_snapshot(Path(tmp)/k, work, rev) for k, rev in variants.items()}
        os.sched_setaffinity(0, {args.cpu})
        put(out/'pilot.json', dict(cpu=args.cpu, seed=SEED, variants=metadata))
        with (out/'pilot.tsv').open('w') as f:
            writer = csv.writer(f, delimiter='\t', lineterminator='\n')
            writer.writerow(['round', 'order', 'key', 'version', 'ns', 'calls', 'read', 'made',
                             'fnv', 'rss', 'idle'])
            for r in range(ROUNDS):
                jobs = [(key, variant) for key in CASES for variant in variants]
                random.Random(SEED + r).shuffle(jobs)
                for i, (key, variant) in enumerate(jobs):
                    row = cases[key]
                    case = parse_case(row)
                    wd = Path(tmp)/variant
                    link(work/'sources'/case.source, wd/'current/input')
                    idle = worker(wd, case, -1, row['made'])
                    result = worker(wd, case, TARGET, row['made'])
                    require(result[2:5] == [row['used'], row['made'], row['fnv']], key, result)
                    writer.writerow([r, i, key, variant, *result[:5], result[-1], idle[-1]])
                print('Piloto', r+1, '/', ROUNDS, flush=True)


if __name__ == '__main__':
    main()
