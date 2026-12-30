"""Perfiles ajenos a las series ordinarias, a partir del mismo C sin editar."""
import argparse
import gzip
from pathlib import Path
import subprocess

import baseline as b
from common import digest, dump, load, sha, text
from measure import batch

FLAGS = ['-std=gnu11', '-O3', '-DNDEBUG', '-fno-strict-aliasing', '-ffp-contract=off', '-pg']


def requested(report):
    keys = {'inicio.D-create', 'inicio.D-empty', 'inicio.S-create'}
    first, second = (load(report / f) for f in ('alerts.json', 'again.json'))
    for item in [first, second]:
        keys.update(row[0] for row in item['time'])
    for row in first['lower_above_one']:
        if row in second['lower_above_one']:
            keys.add(row[0])
    return sorted(keys)


def run(work):
    report = work / 'evidence'
    cases = load(report / 'selection.json')
    paths = requested(report)
    dest = report / 'profiles'
    dest.mkdir()
    records = {}
    for product in 'OK':
        for name in 'AB':
            side = work / product / name
            index = load(report / 'preparation' / product / 'report' / name / 'init-build.json')
            for label, family in b.FAMILIES.items():
                code = side / family / 'worker.c'
                assert digest(code) == index[family + '/worker.c']
                exe = code.with_suffix('.pg')
                text('gcc', *FLAGS, code, '-o', exe, '-lm', '-pthread')
                binary = digest(exe)
                for key in paths:
                    ident = key + '.' + label + product + name
                    file = side / 'current/gmon.out'
                    file.unlink(missing_ok=True)
                    result = batch(work / product, key, cases[key], name, family, target=500000000, profile=exe)
                    output = subprocess.check_output(['gprof', '-b', '-p', exe, file], timeout=120)
                    assert output.startswith(b'Flat profile:')
                    (dest / (ident + '.txt.gz')).write_bytes(gzip.compress(output, mtime=0))
                    records[ident] = dict(source=digest(code), program=binary, stats=result, sha256=sha(output))
                    dump(dest / 'index.json', records)
                    print(ident, 'completo', flush=True)
    print(len(paths), 'tareas y', len(records), 'perfiles')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    run(b.owned(parser.parse_args().work))
