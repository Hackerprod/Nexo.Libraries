"""Extensión de presión. 12 rutas, límites combinados y dueño del cliente conservado."""
import argparse
from pathlib import Path
import shutil
import sys

from common import HERE, ROOT, compiler, digest, dump, load, text


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=['A', 'B'])
    args = p.parse_args()
    work = args.work.resolve()
    side, report = work / args.side, work / 'report' / args.side
    assert compiler(args.side) == load(report / 'compiler.json')
    directory = side / 'extra'
    root = directory / ROOT.name
    if not root.exists():
        shutil.copytree(side / ROOT.name, root)
    sys.path.insert(0, str(root / 'tests/init'))
    import pressure as pr
    original = (root / 'tests/init/pressure.n').read_text()
    start = original[:original.index('fn Acquire(')]
    rebuild = original[original.index('fn Rebuild('):original.index('fn Negative(')]
    source = root / 'tests/init/extra.n'
    source.write_text(start + rebuild + (HERE / 'extra.n.in').read_text())
    exe = directory / 'extra'
    text('nexo', 'build', '--no-hot', '--stack', '8', 'tests/init/extra.n', '-o', exe, cwd=root)
    floor = pr.calibrate(exe)
    item = dict(minimum_KiB=floor, source=digest(source), binary=digest(exe), cases=[], routes=[])
    for state in 'DWSF':
        sizes = pr.SIZES['D' if state == 'W' else state]
        for fmt in range(3):
            route = f'{state}{fmt}'
            for suffix in 'cCtT':
                negative = suffix.isupper()
                seq, held = pr.trace(exe, route + suffix, floor if negative else 65536)
                if not negative:
                    for _ in range(32):
                        pr.release(seq, pr.acquire(seq, sizes))
                pr.finish(seq, held)
                item['routes'].append(dict(name=route + suffix, invalid=negative, calls=31 if negative else 32,
                                           allocations=0 if negative else 32 * len(sizes)))
            seq, held = pr.trace(exe, route + '+', 65536)
            own = pr.acquire(seq, [68])
            for _ in range(3):
                pr.release(seq, pr.acquire(seq, sizes))
            pr.release(seq, own)
            pr.finish(seq, held)
            for slot, wanted in enumerate(sizes):
                limit = floor + 68 + sum(sizes[:slot])
                seq, held = pr.trace(exe, route + '!', limit)
                own = pr.acquire(seq, [68])
                for _ in range(3):
                    maps = pr.acquire(seq, sizes[:slot])
                    pr.rejected(seq, wanted, 4)
                    pr.release(seq, maps)
                pr.release(seq, own)
                pr.finish(seq, held, sizes)
                item['cases'].append(dict(route=route, position=slot + 1, size_KiB=wanted, limit_KiB=limit,
                                          denied=3, freed=3 * slot, recovered=1))
    assert len(item['cases']) == 48 and sum(r['freed'] for r in item['cases']) == 243
    item['traces'] = {f.name: digest(f) for f in sorted(directory.glob('*.trace'))}
    dump(report / 'extra.json', item)
    print('48 posiciones, 144 rechazos, 243 liberaciones y 48 reconstrucciones')
    print('Por familia, 384 construcciones válidas y 372 rechazos sin reservas')


if __name__ == '__main__':
    main()
