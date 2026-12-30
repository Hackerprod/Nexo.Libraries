"""Perfilar las alertas fuera de las series pareadas y acumular todos los hijos del ejemplo."""
import argparse
import gzip
from pathlib import Path
import subprocess
import tempfile

import clients as c
from common import digest, dump, load, sha, text
import measure
import series_io as campaign


FLAGS = ['-std=gnu11', '-O3', '-DNDEBUG', '-fno-strict-aliasing', '-ffp-contract=off', '-pg']


def requested(folder):
    a, b = [load(folder / name) for name in ('alerts.json', 'again.json')]
    keys = {e[0] for e in a['time'] + b['time']}
    keys.update(row[0] for row in a['lower_above_one'] if row in b['lower_above_one'])
    return sorted(keys)


def gather(work, key, spec, product, exe):
    side = work / product / 'B'
    example = spec['mode'] == 'example'
    goal = 250_000_000 if example else 500_000_000
    before = measure.ENV
    with tempfile.TemporaryDirectory(dir=side) as name:
        path = Path(name)
        default = side / 'current/gmon.out'
        default.unlink(missing_ok=True)
        try:
            if example:
                measure.ENV = dict(before, GMON_OUT_PREFIX=str(path / 'gmon'))
            stats = campaign.one(work, key, spec, product, goal, exe)
            logs = sorted(path.glob('gmon.*')) if example else [default]
            assert len(logs) == (stats['calls'] if example else 1)
            assert all(item.stat().st_size > 0 for item in logs)
            raw = subprocess.check_output(['gprof', '-b', '-p', exe, *logs], timeout=180)
            assert raw.startswith(b'Flat profile:')
        finally:
            measure.ENV = before
    return stats, goal, len(logs), raw


def run(work):
    folder = work / 'evidence'
    rows = load(folder / 'selection.json')
    assert rows == c.selection()
    keys = requested(folder)
    records = {}
    dest = folder / 'profiles'
    dest.mkdir()
    dump(dest / 'index.json', records)
    for product in c.PRODUCTS:
        side = work / product / 'B'
        compiled = load(folder / 'preparation' / product / 'report/B/binaries.json')
        for name in ('consumer', 'nexo-worker'):
            cases = [k for k in keys if product in c.versions(rows[k])
                     and (name == 'consumer') == (rows[k]['mode'] == 'example')]
            if not cases:
                continue
            code = side / 'bin' / (name + '.c')
            assert digest(code) == compiled['bin/' + code.name]
            binary = side / (name + '.pg')
            text('gcc', *FLAGS, code, '-o', binary, '-lm', '-pthread')
            for key in cases:
                ident = key + '.' + product
                stats, goal, count, raw = gather(work, key, rows[key], product, binary)
                (dest / (ident + '.txt.gz')).write_bytes(gzip.compress(raw, mtime=0))
                records[ident] = dict(source=digest(code), program=digest(binary), stats=stats,
                                      target=goal, children=count, sha256=sha(raw))
                dump(dest / 'index.json', records)
                print(ident, 'completo', count, 'hijos', flush=True)
    print(len(keys), 'claves y', len(records), 'perfiles')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    run(c.b.owned(p.parse_args().work))
