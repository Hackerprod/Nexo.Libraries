"""Vuelve a muestrear solo los perfiles sin una marca de tiempo propio."""
import argparse
import json
import os
from pathlib import Path

from run import ROUTES, digest, select, stamp, text, validate, worker


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    folder = parser.parse_args().work.resolve()
    results = folder / 'results'
    system = json.loads((results / 'system.json').read_text())
    cases = json.loads((results / 'cases.json').read_text())
    validate(folder, cases, json.loads((results / 'build.json').read_text()))
    os.sched_setaffinity(0, {system['affinity']})
    for key in sorted({item[0] for item in system['flagged']}):
        for route in ROUTES:
            old = results / 'profile' / f'{key}-{route}.txt'
            if 'no time accumulated' not in old.read_text():
                continue
            new = old.with_name('extended-' + old.name)
            assert not new.exists()
            select(folder, key)
            image = folder / route / 'profile'
            start = stamp()
            stats = worker(folder, route, key, cases[key], 5_000_000_000, 'profile')
            end = stamp()
            raw = text('gprof', '-b', '-p', image, folder / 'current/gmon.out')
            output = [' '.join(map(str, stats)), f'{start} {end} {digest(image)}',
                      *(s.rstrip() for s in raw.splitlines())]
            new.write_text('\n'.join(output) + '\n')
            print(new.name, 'sin muestras' if 'no time accumulated' in raw else 'con muestras')


if __name__ == '__main__':
    main()
