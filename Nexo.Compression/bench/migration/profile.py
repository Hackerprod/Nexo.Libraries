"""Perfilar, fuera de las medidas, todas las familias y ramas señaladas por tiempo."""
import argparse
from pathlib import Path

from common import digest, dump, load, text
from measure import SIDES, INIT, batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    report = work / 'report'
    keys = load(report / 'selection.json')
    cases = sorted({v[0] for v in load(report / 'alerts.json')['time']})
    selected = {}
    output = report / 'profiles'
    output.mkdir(exist_ok=True)
    for name in SIDES:
        side = work / name
        compiled = {}
        for key in cases:
            row = keys[key]
            families = INIT if row['mode'] == 'init' else ('main',)
            for family in families:
                if family != 'main':
                    src = side / family / 'worker.c'
                    expected = load(report / name / 'init-build.json')
                else:
                    src = side / 'bin' / ('consumer.c' if row['mode'] == 'example' else 'nexo-worker.c')
                    expected = load(report / name / 'binaries.json')
                assert digest(src) == expected[str(src.relative_to(side))]
                exe = src.with_suffix('.pg')
                if src not in compiled:
                    text('gcc', '-std=gnu11', '-O3', '-DNDEBUG', '-fno-strict-aliasing', '-ffp-contract=off',
                         '-pg', src, '-o', exe, '-lm', '-pthread')
                    compiled[src] = digest(exe)
                path = side / 'current/gmon.out'
                path.unlink(missing_ok=True)
                result = batch(work, key, row, name, family, target=500000000, profile=exe)
                assert path.exists()
                data = text('gprof', '-b', '-p', exe, path)
                assert 'Flat profile:' in data
                identifier = '.'.join([key, family, name])
                (output / (identifier + '.txt')).write_text(data + '\n')
                selected[identifier] = dict(source=digest(src), program=compiled[src], stats=result,
                                            child='last' if row['mode'] == 'example' else 'complete')
    dump(output / 'index.json', selected)
    print(len(cases), 'claves señaladas,', len(selected), 'perfiles separados')


if __name__ == '__main__':
    main()
