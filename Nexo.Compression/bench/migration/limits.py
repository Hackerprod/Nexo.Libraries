"""Máximos públicos reales. Solo se materializan bloques y entradas comprimidas."""
import argparse
from pathlib import Path
import shutil
import struct
import zlib

from common import HERE, ROOT, compiler, digest, dump, load, tree, text


def stored(final, delta):
    size = 32768 + delta - 5
    return struct.pack('<BHH', int(final), size, 65535 - size) + bytes(size)


def compressed(delta):
    stream = zlib.compressobj(level=6)
    piece = bytes(1 << 20)
    first = b''.join(stream.compress(piece) for _ in range(255))
    return first + stream.compress(bytes(len(piece) + delta)) + stream.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=['A', 'B'])
    args = p.parse_args()
    side, report = args.work.resolve() / args.side, args.work.resolve() / 'report' / args.side
    assert compiler(args.side) == load(report / 'compiler.json')
    dest, files = side / 'limits' / ROOT.name, side / 'limits/fixtures'
    if not dest.exists():
        shutil.copytree(side / ROOT.name, dest)
    files.mkdir(exist_ok=True)
    (files / 'block').write_bytes(stored(False, 0))
    for delta in [-1, 0, 1]:
        (files / f'last{delta}').write_bytes(stored(True, delta))
        (files / f'z{delta}').write_bytes(compressed(delta))
    source = dest / 'bench/nexo/main.n'
    shutil.copyfile(HERE / 'limits.n.in', source)
    text('nexo', 'lock', '--check', cwd=source.parent)
    exe = side / 'limits/limits'
    text('nexo', 'build', '--no-hot', '--stack', '8', '-o', exe, cwd=source.parent)
    result = text('prlimit', '--as=134217728', '--core=0', '--', exe, cwd=files).splitlines()
    assert len(result) == 12 and result[:6] == result[6:]
    assert sum('InputLimit' in s for s in result) == 2 and sum('OutputLimit' in s for s in result) == 2
    dump(report / 'limits.json', dict(rlimit_as=134217728, inputs=tree(files), source=digest(source),
                                      binary=digest(exe), results=result))
    print(args.side, result)


if __name__ == '__main__':
    main()
