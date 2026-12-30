"""Fuerza una denegación por posición y verifica los mapas del proceso nativo."""
import argparse
from collections import deque
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

from compat import COMPILER, ROOT, base_copy, command

# Linux x86-64, páginas de 4 KiB y glibc 2.41. El orden no se infiere de
# los fallos. Se contrasta con un éxito antes de usar cada prefijo.
SIZES = {'D': [36, 12, 4, 4, 4], 'S': [36, 36], 'F': [68, 132, 516, 36]}
CLIENT = [68, 4]
HELD = 39317504
SPAN = 68719542272


def child(exe, mode, kib, trace=None):
    args = [shutil.which('prlimit'), f'--as={kib * 1024}', '--core=0', '--', exe]
    if trace:
        args = [shutil.which('strace'), '-f', '-e', 'trace=mmap,mremap,munmap,brk', '-o', trace, *args]
    return subprocess.run(args, env=dict(MODE=mode, MALLOC_ARENA_MAX='1', MALLOC_MMAP_THRESHOLD_='1'),
                          capture_output=True, timeout=5)


def events(lines):
    # Separa el arranque por el único mapa de held. Las únicas bajas que
    # pueden quedar al final son las de mapas documentados antes de held.
    start = next(i for i, s in enumerate(lines) if f'mmap(NULL, {HELD},' in s)
    assert any(f'mmap(NULL, {SPAN},' in s and 'ENOMEM' in s for s in lines[:start])
    startup = {s.split(' = ')[-1] for s in lines[:start] if 'mmap(' in s and ' = 0x' in s}
    brk = None
    active = set()
    for line in lines[start:]:
        call = line.split(maxsplit=1)[1]
        if call.startswith('+++ exited with '):
            continue
        if m := re.fullmatch(r'brk\((NULL|0x\w+)\)\s+= (0x\w+)', call):
            if m[1] == 'NULL' and brk is None:
                brk = m[2]
            assert m[2] == brk, line
            continue
        if m := re.fullmatch(r'mmap\(NULL, (\d+), .*?\)\s+= (0x\w+|-1 ENOMEM .*)', call):
            size, addr = int(m[1]), m[2]
            if addr.startswith('-1'):
                yield ('deny', size, None)
            else:
                assert addr not in active
                active.add(addr)
                yield ('map', size, addr)
            continue
        if m := re.fullmatch(r'munmap\((0x\w+), (\d+)\)\s+= 0', call):
            addr, size = m[1], int(m[2])
            if addr in active:
                active.remove(addr)
                yield ('free', size, addr)
            else:
                assert not active and addr in startup and size == 4096, line
                startup.remove(addr)
            continue
        raise AssertionError(line)  # incluye mremap o una señal inesperada


def take(seq, kind, size):
    op, n, addr = seq.popleft()
    assert (op, n) == (kind, size), (op, n, kind, size)
    return addr


def acquire(seq, sizes):
    return [(n * 1024, take(seq, 'map', n * 1024)) for n in sizes]


def release(seq, maps):
    for size, addr in reversed(maps):
        assert take(seq, 'free', size) == addr, maps


def rejected(seq, kib, retries):
    # Por cada intento de glibc se ve el mapa principal y la alternativa
    # de 1 MiB tras brk. El control de 44110 U8 verifica la multiplicidad.
    for _ in range(retries):
        take(seq, 'deny', kib * 1024)
        take(seq, 'deny', 1 << 20)


def trace(exe, mode, kib, expected=0):
    path = exe.with_name(f'{exe.name}-{mode}-{kib}.trace')
    proc = child(exe, mode, kib, path)
    assert proc.returncode == expected and not proc.stdout, (path, proc.returncode, proc.stderr)
    if expected == 0:
        assert not proc.stderr, (path, proc.stderr)
    elif expected == 101:
        assert b'no queda memoria' in proc.stderr
    data = deque(events(path.read_text().splitlines()))
    held = take(data, 'map', HELD)
    return data, held


def finish(data, held, rebuilt=()):
    assert take(data, 'free', HELD) == held
    release(data, acquire(data, rebuilt))
    assert not data, data


def calibrate(exe):
    lo, hi = 40960 // 4, 65536 // 4
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if child(exe, 'hold', mid * 4).returncode:
            lo = mid
        else:
            hi = mid
    path = exe.with_name(f'{exe.name}-hold-{lo * 4}.trace')
    proc = child(exe, 'hold', lo * 4, path)
    assert proc.returncode == 1 and b'-9901' in proc.stderr
    assert next(events(path.read_text().splitlines())) == ('deny', HELD, None)
    finish(*trace(exe, 'hold', hi * 4))
    data, held = trace(exe, 'probe', hi * 4)
    rejected(data, 44, 4)
    finish(data, held)
    return hi * 4


def check(exe, checked, output):
    floor = calibrate(exe)
    print(exe.name, hashlib.sha256(exe.read_bytes()).hexdigest(), f'mínimo {floor} KiB', flush=True)
    for state, sizes in SIZES.items():
        for task in ('o', 'z', 'm', 'c') if checked else ('',):
            data, held = trace(exe, state + task, 65536)
            release(data, acquire(data, (CLIENT if task == 'c' else []) + sizes))
            finish(data, held)
        if checked:
            for slot in range(5):
                finish(*trace(exe, state + str(slot), floor))
        for task in ('!', '+') if checked else ('',):
            for index, size in enumerate(sizes):
                prefix = (CLIENT if task == '+' else []) + sizes[:index]
                limit = floor + sum(prefix)
                code = 0 if checked else 101
                seq, held = trace(exe, state + task, limit, code)
                attempts = 4 if checked else 1
                for _ in range(attempts):
                    owned = acquire(seq, prefix)
                    rejected(seq, size, 4 if checked else 2)
                    if checked:
                        release(seq, owned)
                if checked:
                    finish(seq, held, sizes)
                else:
                    assert not seq, seq
                row = (exe.name, state, int(task == '+'), index + 1, limit, size,
                       attempts, len(prefix) * attempts if checked else '-', code)
                print(*row, sep='\t', file=output)


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path, help='Directorio nuevo para binarios, trazas y tabla')
    work = parser.parse_args().work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    assert not any(work.iterdir()) and os.sysconf('SC_PAGE_SIZE') == 4096
    assert COMPILER in command(ROOT, 'nexo', 'version', '--verbose')
    base = base_copy(work)
    classic = Path('tests/init/classic.n')
    (base / classic.parent).mkdir()
    shutil.copyfile(ROOT / classic, base / classic)
    with (work / 'pressure.tsv').open('w') as output:
        print('ruta\testado\tcliente\tlista\ttope_KiB\tmapa_KiB\tintentos\tliberados\tsalida', file=output)
        for name, root, source in (('base', base, classic), ('classic', ROOT, classic),
                                   ('checked', ROOT, 'tests/init/pressure.n')):
            exe = work / name
            command(root, 'nexo', 'build', '--no-hot', '--stack', '8', source, '-o', exe)
            check(exe, name == 'checked', output)
    print('22 rechazos clásicos, 15 límites negativos, 88 ReserveFailed, 22 flujos reconstruidos')


if __name__ == '__main__':
    main()
