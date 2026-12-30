"""Contrastar cada avance con otra familia de constructores en los lotes históricos."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import matrix


def run(*args, cwd):
    subprocess.run(args, cwd=cwd, check=True, timeout=900)


def idat(exe):
    packet = bytes.fromhex('78 01 63 60 f8 cf d0 50 0f 00 05 81 01 ff')
    jobs = []
    for op in (2, 3):
        src = packet + (b'\xde\xad' if op == 2 else b'')
        for cut in range(15):
            for width in (1, 2, 7):
                jobs.append(matrix.Job(op, src, width, (cut, len(src)), (14, 6, 1, 0, 0)))
    expected = matrix.Result('ok', len(packet), data=bytes.fromhex('00 00 ff 00 80 7f'))
    assert matrix.run(exe, jobs) == [expected] * len(jobs)
    print(f'IDAT · {len(jobs)} casos en First y Whole', flush=True)


def idat_crc(package):
    # También se validan CRC, Adler y longitud de filas con la ruta recuperable.
    source = package / 'tests/idat.n'
    original = 'compression.NewDecoder(compression.Format.Zlib, compression.Mode.First, limits).MapErr(CodecError)?'
    checked = 'test.Value(compression.TryNewDecoder(compression.Format.Zlib, compression.Mode.First, limits))'
    code = source.read_text()
    assert code.count(original) == 1
    source.write_text('use std.test;\n' + code.replace(original, checked))
    run('nexo', 'test', 'tests/idat.n', cwd=package)


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, help='Carpeta de zlib.tar.gz y libdeflate.tar.gz')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        package = Path(temp) / ROOT.name
        shutil.copytree(ROOT, package)
        source = package / 'tests/stream/main.n'
        code = source.read_text()
        for name in ('Encoder', 'Decoder'):
            old = f'compression.New{name}('
            assert code.count(old) == 1
            code = code.replace(old, f'Pair{name}(')
        source.write_text(code + '\n' + (HERE / 'pair.n.in').read_text())
        run('nexo', 'fmt', 'main.n', '--check', cwd=source.parent)
        run('nexo', 'lock', '--check', cwd=source.parent)
        run('nexo', 'test', cwd=source.parent)
        exe = Path(temp) / 'stream'
        run('nexo', 'build', '--no-hot', '-o', exe, cwd=source.parent)
        idat(exe)
        idat_crc(package)
        python = (sys.executable, '-B')
        run(*python, 'tests/matrix.py', '--exe', exe, cwd=package)
        for script in ('readers', 'writer'):
            run(*python, f'tests/{script}.py', cwd=package)
        for seed in ('0x19501952', '0xd1950202'):
            run(*python, 'tests/differential.py', args.archives.resolve(), '--seed', seed, cwd=package)


if __name__ == '__main__':
    main()
