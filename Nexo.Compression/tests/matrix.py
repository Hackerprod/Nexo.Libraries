"""Pruebas por lotes en un consumidor compilado. Ejecutar sin -O."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import random
import resource
import struct
import subprocess
import tempfile

from streams import raw_valid, raw_invalid
from wrappers import (zlib_valid, zlib_invalid, gzip_valid, gzip_invalid,
                      ZLIB, GZIP, OPTIONAL, gzip_header)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = (1 << 26, 1 << 28, 65536, 1024, 131072)
TAIL = b'\x1f\x8b\xde\xad\xbe\xef'
WIDTHS = (1, 2, 7, 257, 258)
SEED = 0x1951


def restrict():
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 << 20, 128 << 20))


@dataclass(frozen=True)
class Job:
    op: int
    src: bytes
    width: int = 257
    cuts: tuple = ()
    limits: tuple = DEFAULT

    def pack(self):
        cuts = self.cuts or (len(self.src),)
        assert self.width > 0 and cuts[-1] == len(self.src) and sorted(cuts) == list(cuts)
        return struct.pack(f'<{9 + len(cuts)}I', self.op, self.width, len(self.src), len(cuts),
                           *self.limits, *cuts) + self.src


@dataclass(frozen=True)
class Result:
    kind: str
    at: int
    bit: int = 0
    member: int = 0
    dictionary: int = 0
    data: bytes = b''


def build(work):
    exe = Path(work).resolve() / 'stream'
    subprocess.run(['nexo', 'build', '--no-hot', '-o', exe],
                   cwd=ROOT / 'tests/stream', check=True, timeout=180)
    return exe


def run(exe, jobs, timeout=40):
    """Un límite de tiempo por lote y verificación de todos los recuentos."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'cases.bin').write_bytes(b''.join(j.pack() for j in jobs))
        proc = subprocess.run([exe], cwd=root, preexec_fn=restrict, timeout=timeout,
                              stdout=subprocess.PIPE, check=True, text=True)
        lines = proc.stdout.splitlines()
        assert len(lines) == len(jobs), (len(lines), len(jobs))
        data = (root / 'actual.bin').read_bytes()
        offset = 0
        result = []
        for job, line in zip(jobs, lines):
            status, *fields = line.split()
            if status == 'ok':
                used, size = map(int, fields)
                assert 0 <= used <= min(len(job.src), job.limits[0])
                assert 0 <= size <= job.limits[1] and size <= len(data) - offset
                result.append(Result('ok', used, data=data[offset:offset + size]))
                offset += size
            else:
                assert status == 'err' and fields[0].startswith('Kind.') and len(fields) == 5
                issue = Result(fields[0][5:], *map(int, fields[1:]))
                assert 0 <= issue.at <= len(job.src) and 0 <= issue.bit <= 7
                result.append(issue)
        assert offset == len(data)
        return result


def cuts_for(n, rng):
    cuts = {0, n, *(c for c in (1, 32766, 32767, 32768, 32769, 32770,
                                  65534, 65535, 65536, n - 1) if 0 < c < n)}
    pos = 0
    while pos < n:
        pos += rng.randint(1, 1024)
        cuts.add(min(pos, n))
    return tuple(x for k in sorted(cuts) for x in (k, k))


def check(exe, label, tests):
    count = 0
    batch = []
    size = 0

    def flush():
        jobs = [t[1] for t in batch]
        actual = run(exe, jobs)
        for (name, job, expected), got in zip(batch, actual):
            if isinstance(expected, str):
                passed = got.kind == expected
            else:
                passed = got == expected
            if not passed:
                raise AssertionError((label, name, job.op, job.width, job.cuts[:6], job.limits,
                                      str(expected)[:180], str(got)[:180], job.src[:64].hex()))
        batch.clear()

    for case in tests:
        size += len(case[1].src)
        batch.append(case)
        count += 1
        if len(batch) == 384 or size >= 4 << 20:
            flush()
            size = 0
    if batch:
        flush()
    print(f'{label} · {count} ejecuciones', flush=True)
    return count


def vectors(exe, op, valid, invalid, complete=None):
    """Fijar salida o error y comparar el cursor y la salida a través de cortes."""
    rng = random.Random(SEED + op)
    for name, src, expected in list(valid) + list(invalid):
        ok = isinstance(expected, bytes)
        full = Job(op + 1, src)
        got, = run(exe, [full])
        if ok:
            assert got == Result('ok', len(src), data=expected), (name, str(got)[:100])
        else:
            assert got.kind == expected, (name, expected, got)
        yield name, full, got
        n = len(src)
        first = got
        if complete:
            for member, outcome in complete.items():
                if src.startswith(member):
                    first = outcome
                    break
        for width in WIDTHS:
            if n <= 160:
                for cut in range(n + 1):
                    yield name, Job(op + 1, src, width, (0, cut, cut, n, n)), got
                    if first.kind == "ok":
                        yield name, Job(op, src + TAIL, width, (cut, cut, n + len(TAIL))), first
            else:
                yield name, Job(op + 1, src, width, cuts_for(n, rng)), got
                if ok:
                    yield name, Job(op, src + TAIL, width, cuts_for(n + len(TAIL), rng)), first
        if ok:
            for cut in range(n, n + len(TAIL) + 1):
                yield name, Job(op, src + TAIL, 1, (cut, n + len(TAIL))), first
        ends = range(n) if n <= 160 else sorted({0, 1, n // 2, n - 1, n - 2})
        prefixes = [Job(op + 1, src[:i]) for i in ends]
        results = run(exe, prefixes)
        for prefix, answer in zip(prefixes, results):
            i = len(prefix.src)
            special = complete.get(prefix.src) if complete else None
            if special is not None:
                assert answer == special
            elif ok:
                assert answer.kind == 'Truncated' and (answer.at, answer.bit) == (i, 0), (name, i, answer)
            else:
                assert answer.kind != 'ok', (name, i, answer)
            for width in WIDTHS:
                yield name, Job(op + 1, prefix.src, width, (0, i // 2, i // 2, i)), answer


def boundaries(name, op, src, data, requirements, limits=DEFAULT):
    names = ('InputLimit', 'OutputLimit', 'BlockLimit', 'MemberLimit', 'HeaderLimit')
    for slot, cost in enumerate(requirements):
        if cost is None:
            continue
        for value in range(max(0, cost - 1), cost + 2):
            budgets = list(limits)
            budgets[slot] = value
            answer = names[slot] if value < cost else Result('ok', len(src), data=data)
            for width in (1, 257):
                yield name, Job(op, src, width, (len(src) // 2, len(src)), tuple(budgets)), answer


def raw_limits():
    for name, src, data in raw_valid():
        blocks = 1
        if name.startswith(('distancia-', 'solapamiento-', 'quince-', 'bases-')):
            blocks = 2
        elif name == 'mixto':
            blocks = 6
        elif name == 'muchos-vacíos':
            blocks = 65536
        yield from boundaries(name, 1, src, data, [len(src), len(data), blocks])
        yield name, Job(0, src + TAIL, 2, (), (len(src), len(data), blocks, 0, 0)), Result('ok', len(src), data=data)
        yield name, Job(1, src + TAIL), Result('TrailingData', len(src))
    yield 'reservado', Job(1, b'\x07'), Result('ReservedBlock', 0, 3)
    yield 'historial', Job(1, b'\x03\x02\0'), Result('InvalidDistance', 1, 7)
    yield 'límite-sin-byte', Job(1, b'\x03', limits=(1, 0, 1, 0, 0)), Result('Truncated', 1)
    yield 'límite-con-byte', Job(1, b'\x03\0', limits=(1, 0, 1, 0, 0)), Result('InputLimit', 1)
    pair = bytes.fromhex('000100feff001b0500')
    for width in WIDTHS:
        yield 'antes-de-copiar', Job(1, pair, width, (), (9, 258, 2, 0, 0)), Result('OutputLimit', 8, 0)


def wrapper_limits():
    yield from boundaries('zlib', 3, ZLIB, b'A', (9, 1, 1))
    yield from boundaries('gzip', 5, GZIP, b'A', (21, 1, 1, 1, 10))
    yield from boundaries('opciones', 5, OPTIONAL, b'A', (38, 1, 1, 1, 27))
    yield from boundaries('doble', 5, OPTIONAL * 2, b'AA', (76, 2, 2, 2, 27))
    members = GZIP * 1024
    yield from boundaries('1024', 5, members, b'A' * 1024, (None, 1024, 1024, 1024, 10))
    yield '1025', Job(5, members + GZIP), Result('MemberLimit', len(members), 0, 1025)
    name = gzip_header(name=b'z' * 131062, crc=False)
    yield 'nombre-largo', Job(5, name), Result('HeaderLimit', 131072, 0, 1)
    yield 'nombre-sin-fin', Job(5, name[:-1]), Result('Truncated', 131072, 0, 1)
    for cut in range(10):
        yield 'presupuestos', Job(5, GZIP, 1, (cut, 21), (cut, 4, 1, 1, cut)), 'InputLimit'
        yield 'cabecera', Job(5, GZIP, 1, (cut, 21), (21, 4, 1, 1, cut)), Result('HeaderLimit', cut, 0, 1)
    for width in WIDTHS:
        yield 'first-zlib', Job(2, ZLIB + TAIL, width, (), (9, 1, 1, 0, 0)), Result('ok', 9, data=b'A')
        yield 'whole-zlib', Job(3, ZLIB + TAIL, width), Result('TrailingData', 9)
        yield 'first-gzip', Job(4, GZIP * 2, width, (), (21, 1, 1, 1, 10)), Result('ok', 21, data=b'A')
        yield 'diccionario', Job(3, bytes.fromhex('7820deadbeef'), width), Result('DictionaryRequired', 6, dictionary=0xdeadbeef)


def main():
    if not __debug__:
        raise SystemExit('Se requieren las aserciones de Python.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=Path, help='Consumidor ya compilado')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = args.exe.resolve() if args.exe else build(tmp)
        check(exe, 'Raw', vectors(exe, 0, raw_valid(), raw_invalid()))
        check(exe, 'Límites raw', raw_limits())
        check(exe, 'Zlib', vectors(exe, 2, zlib_valid(), zlib_invalid()))
        complete = {src: Result('ok', len(src), data=b'A') for src in (GZIP, OPTIONAL)}
        check(exe, 'Gzip', vectors(exe, 4, gzip_valid(), gzip_invalid(), complete))
        check(exe, 'Límites de envolturas', wrapper_limits())


if __name__ == '__main__':
    main()
