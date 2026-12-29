"""Suite 0.2.0. Compila, regenera entradas y compara resultados actuales sin retocar el archivo histórico."""

import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys

from compare import verify as verify_pixels
import private
import guards

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT/'tests'))
sys.path.insert(0, str(ROOT/'bench'))
import verify as foundation
import contracts

PRIMARY = '4badaa41d921902731fe644de9a8f8d27aefe680'
COMPAT = 'fc1d71fd9028b034fa278e92670b1e399c59214f'


def smoke(folder, tmp):
    """Una forma pequeña por trabajo en Nexo, Rust y Go, incluido el control de bytes."""
    import build
    import correct
    import spec
    from reference import cycle, final_bytes
    if folder is None:
        folder = tmp/'legacy'
        subprocess.run([sys.executable, '-B', ROOT/'bench/build.py', folder, '--offline'],
                       check=True, timeout=360)
    build.check(folder)
    directory = tmp/'smoke'
    directory.mkdir(exist_ok=True)
    correct.check_crops(folder, directory)
    total = 0
    for j in range(15):
        job = spec.Job(j, 3, 0, int(j < 12), j%2)
        expected = final_bytes(job)
        for route in spec.for_job(job):
            proc = subprocess.check_output(route.command(folder, 'correccion', 2, cycle(job)),
                                           cwd=directory, text=True, timeout=10)
            n, _, check, ls, cs, ld, cd = map(int, proc.split())
            assert n == 2 and check == 2*cycle(job)
            assert cs >= ls == len(expected[0]) and cd >= ld == len(expected[1])
            correct.compare(directory/'src.bin', expected[0])
            correct.compare(directory/'dst.bin', expected[1])
            total += 1
    assert total == 48
    print(f'Banco previo. {total} rutas de corrección y 320 recortes.', flush=True)


def storage(tmp, exe):
    records = []
    for mode, h, kib in [('pages', 0, 163840), ('copy', 0, 163840), ('control', 0, 163840),
                         ('reject', 0, 49152), *(('ring', h, 20480) for h in (64, 256, 1024))]:
        report = foundation.measure(tmp, 3, kib, exe, 'storage', mode, str(h),
                                    expected=101 if mode == 'control' else 0)
        if mode != 'control':
            a, b, c = map(int, report['stdout'].split())
            if mode in ['pages', 'copy']:
                assert a == b == 2**26 and c == a*(64 if mode == 'pages' else 54)
                assert 2**17*9 <= 10*report['rss_KiB'] <= 2**17*11
            elif mode == 'reject':
                assert (a, b, c) == (2**28, 0, 0)
            else:
                assert (a, b, c) == (2048*h, 14343, 2048*h*127)
        records.append(dict(mode=mode, height=h, **report))
    (tmp/'memory.json').write_text(json.dumps(records, indent=2)+'\n')
    print('Controles de memoria y anillo verificados.', flush=True)


def compatibility(tmp):
    contracts.verify(tmp)
    for args in [('fmt', '.', '--check'), ('test',), ('test', '--doc')]:
        run = foundation.run('nexo', *args)
        print(run.stdout.splitlines()[-1], flush=True)
    for project in contracts.NEW:
        exe = tmp/project.replace('/', '-')
        cwd = ROOT/project
        foundation.run('nexo', 'build', *foundation.FLAGS, '-o', exe, cwd=cwd)
        expected = foundation.run('nexo', 'run', '--no-hot', cwd=cwd).stdout
        assert foundation.run(exe, cwd=cwd).stdout == expected
        if project != 'bench/transform/nexo':
            foundation.run(exe, 'all', cwd=cwd)
    private.verify(tmp, quick=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--legacy-bin', type=Path, help='Opcional. Salida actual de bench/build.py')
    parser.add_argument('--compat', action='store_true', help='Contratos y muestra con fc1d71fd')
    parser.add_argument('--verified', action='store_true', help='Reutiliza tests/verify.py recién ejecutado en out')
    args = parser.parse_args()
    if not __debug__ or sys.version_info[:3] != (3, 12, 14):
        raise SystemExit('Usa Python 3.12.14 sin -O.')
    assert version('numpy') == '2.3.5' and version('mpmath') == '1.3.0'
    os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', VIPS_CONCURRENCY='1',
                      MALLOC_ARENA_MAX='1', GOMAXPROCS='1')
    if 'NEXO_REF' in os.environ:
        actual = subprocess.check_output(['git', '-C', os.environ['NEXO_REF'], 'rev-parse', 'HEAD'], text=True)
        assert actual.strip() == (COMPAT if args.compat else PRIMARY)
    tmp = args.out.resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    guards.verify(tmp)
    if args.compat:
        compatibility(tmp)
        return
    if not args.verified:
        subprocess.run([sys.executable, '-B', ROOT/'tests/verify.py', tmp], check=True)
    exe = tmp/'tests-transform'
    subprocess.run([tmp/'examples-transform', 'all'], check=True, timeout=20)
    subprocess.run([exe, 'all'], check=True, timeout=20)
    storage(tmp, exe)
    verify_pixels(tmp, exe)
    private.verify(tmp)
    smoke(args.legacy_bin.resolve() if args.legacy_bin else None, tmp)
    print('Comprobación 0.2.0 completa.', flush=True)


if __name__ == '__main__':
    main()
