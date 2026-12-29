"""Interoperabilidad de lectura en memoria y desde archivo."""

import gzip
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import zlib

from matrix import ROOT, Job, Result, TAIL, build, cuts_for, restrict, run
from streams import raw_valid
from wrappers import GZIP, OPTIONAL, PNG, ROWS, changed, zlib_valid, gzip_valid, gzip_header

CAP = 4 << 20
SEED = 0x48


def compile_go(work):
    exe = Path(work) / 'oracle'
    subprocess.run(['go', 'build', '-o', exe, ROOT / 'tests/oracle.go'], check=True, timeout=180)
    return exe


def batches(exe, cases):
    """Cada respuesta válida incluye tamaño original consumido y salida completa."""
    data = b''.join(struct.pack('<BI', op, len(src)) + src for op, src in cases)
    result = subprocess.run(exe if isinstance(exe, list) else [exe], input=data, stdout=subprocess.PIPE, timeout=40,
                            preexec_fn=restrict, check=True).stdout
    offset = 0
    answers = []
    for op, src in cases:
        used, size = struct.unpack_from('<iI', result, offset)
        offset += 8
        assert size <= len(result) - offset and -1 <= used <= len(src)
        if used < 0:
            assert size == 0
            answers.append(None)
        else:
            answers.append((used, result[offset:offset + size]))
        offset += size
    assert offset == len(result)
    return answers


def python_read(op, src, bound=CAP):
    if len(src) > CAP:
        raise ValueError('entrada excesiva')
    consumed = 0
    output = bytearray()
    while True:
        obj = zlib.decompressobj((-15, 15, 31)[op // 2])
        try:
            output += obj.decompress(src[consumed:], bound - len(output) + 1)
        except zlib.error:
            return None
        if not obj.eof or obj.unconsumed_tail or len(output) > bound:
            return None
        new = len(src) - len(obj.unused_data)
        assert new > consumed
        consumed = new
        if op != 5 or consumed == len(src):
            break
    if op % 2 and consumed != len(src):
        return None
    return consumed, bytes(output)


def png_cases(go):
    def chunk(tag, data, bad=False):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) ^ int(bad)))

    def image(stream, i, damaged=False):
        header = struct.pack('>IIBBBBB', 2, 2, 8, 0, 0, 0, 0)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) +
                chunk(b'IDAT', stream[:i], damaged) + chunk(b'IDAT', stream[i:]) + chunk(b'IEND', b''))

    pngs = [image(PNG, i) for i in range(15)] + [image(PNG, 12, True), image(changed(PNG, -1), 12)]
    answers = batches(go, [(12, p) for p in pngs])
    assert answers == [(83, b'\0\xff\x80\x7f')] * 15 + [None, None]
    assert python_read(3, PNG) == (14, ROWS)
    print('PNG · 15 cortes válidos y dos fallos de integridad en image/png')


def external(go, stream):
    rng = random.Random(SEED)
    payloads = [b'', b'A', bytes(range(256)) * 140, b'GET /200\n' * 17789, rng.randbytes(145729)]
    go_cases = [(op, data) for op in range(6, 12) for data in payloads]
    samples = []
    for (op, data), (used, encoded) in zip(go_cases, batches(go, go_cases)):
        assert used == len(data)
        samples.append((op - op % 2 - 6, encoded, data))
    for op, window in enumerate((-15, 15, 31)):
        for level, strategy in ((0, 0), (1, zlib.Z_FIXED), (6, 0)):
            for data in payloads:
                obj = zlib.compressobj(level, zlib.DEFLATED, window, 8, strategy)
                encoded = obj.compress(data) + obj.flush()
                samples.append((op * 2, encoded, data))
    long_names = set()
    for op, source in enumerate((raw_valid(), zlib_valid(), gzip_valid())):
        for name, encoded, data in source:
            if name not in ('hdist-31', 'hdist-32'):
                samples.append((op * 2, encoded, data))
                if name == 'cabecera-4':
                    long_names.add(encoded)
    for n in (511, 512):
        encoded = gzip_header(name=b'N' * n, crc=False) + GZIP[10:]
        samples.append((4, encoded, b'A'))
        if n == 512:
            long_names.add(encoded)
    jobs = []
    expected = []
    for op, encoded, data in samples:
        for mode in (0, 1):
            src = encoded if mode else encoded + TAIL
            plain = python_read(op + mode, src)
            assert plain is not None
            used, output = plain
            if mode or encoded not in (GZIP * 2, OPTIONAL * 2):
                assert (used, output) == (len(encoded), data)
            jobs.append(Job(op + mode, src, 257, cuts_for(len(src), rng)))
            expected.append(Result('ok', used, data=output))
    assert run(stream, jobs) == expected
    known = 0
    for idx, (actual, expected_one) in enumerate(zip(batches(go, [(job.op, job.src) for job in jobs]), expected)):
        if jobs[idx].src[:expected_one.at] in long_names:
            # Go 1.27.5 guarda el terminador en el mismo búfer de 512 bytes.
            assert actual is None
            known += 1
            continue
        assert actual == (expected_one.at, expected_one.data), (idx, jobs[idx].op, len(jobs[idx].src), str(actual)[:80])
    assert known == 4
    print(f'Lecturas · {len(jobs)-known} coincidencias con Go y Python/zlib, {known} rechazos de nombres largos en Go')


def files(work):
    exe = Path(work) / 'consumer'
    subprocess.run(['nexo', 'build', '--no-hot', '-o', exe], cwd=ROOT / 'examples/consumer',
                   check=True, timeout=180)
    src = Path(work) / 'input'
    dst = Path(work) / 'output'
    data = random.Random(SEED).randbytes(145729)
    src.write_bytes(data)
    gnu = subprocess.run(['gzip', '-n', '-c', src], stdout=subprocess.PIPE, check=True,
                         timeout=10, preexec_fn=restrict).stdout
    together = gzip.compress(data[:77777], mtime=0) + gzip.compress(data[77777:], mtime=0)
    for name, encoded in (('raw', zlib.compress(data, wbits=-15)), ('zlib', zlib.compress(data)),
                          ('gzip', gnu), ('gzip', together)):
        src.write_bytes(encoded)
        if name == 'gzip':
            subprocess.run(['gzip', '-t', src], check=True, timeout=10, preexec_fn=restrict)
            actual = subprocess.run(['gzip', '-dc', src], check=True, timeout=10,
                                    stdout=subprocess.PIPE, preexec_fn=restrict)
            assert actual.stdout == data
        proc = subprocess.run([exe, name, src, dst], check=True, timeout=10, text=True,
                              stdout=subprocess.PIPE, preexec_fn=restrict)
        assert dst.read_bytes() == data
        assert proc.stdout.strip() == f'bytes={len(data)} crc32={zlib.crc32(data)}'
        dst.unlink()
        src.write_bytes(encoded[:-1])
        proc = subprocess.run([exe, name, src, dst], capture_output=True, timeout=10,
                              preexec_fn=restrict)
        assert proc.returncode == 1 and b'Truncated' in proc.stderr
        assert not dst.exists() and not Path(str(dst) + '.part').exists()
    print('Archivos · 4 recuperados y 4 truncados sin publicar')


def main():
    if not __debug__:
        raise SystemExit('Se requieren las aserciones de Python.')
    print('zlib de Python', zlib.ZLIB_RUNTIME_VERSION)
    with tempfile.TemporaryDirectory() as work:
        go = compile_go(work)
        png_cases(go)
        external(go, build(work))
        files(work)


if __name__ == '__main__':
    main()
