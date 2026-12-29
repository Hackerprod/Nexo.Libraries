"""Decisiones del escritor, límites, determinismo y recuperación externa."""

from collections import defaultdict, deque
import random
import sys
import tempfile

from blockscan import inspect, summary
from matrix import ROOT, Job, Result, WIDTHS, boundaries, build, check, cuts_for, run
from readers import python_read
from streams import Bits, DIST, DBITS, FIXED
from wrappers import GZIP, ZLIB, ROWS

sys.path.insert(0, str(ROOT / 'bench'))
from corpus import LENGTHS, collisions, corpus


def positions(src, i):
    triple = int.from_bytes(src[i:i+3], 'little')
    return (triple * 2654435761 & 0xffffffff) >> 17


def reference(src, fast):
    """Modelo con diccionarios de los dieciséis últimos índices y bits individuales."""
    chains = defaultdict(lambda: deque(maxlen=16))
    bits = Bits()
    visits = 0
    for start in range(0, max(1, len(src)), 32768):
        stop = min(len(src), start + 32768)
        final = int(stop == len(src))
        if fast:
            size, offset = len(bits.data), bits.off
            saved = bits.data[-1] if offset else 0
            bits.fixed(final)
            i = start
            while i < stop:
                length, distance = 0, 0
                if i + 3 <= stop:
                    count = 0
                    for prev in reversed(chains[positions(src, i)]):
                        if prev < i - 32768:
                            break
                        count += 1
                        n = 0
                        while n < min(258, stop-i) and src[i+n] == src[prev+n]:
                            n += 1
                        if n > length:
                            length, distance = n, i - prev
                        if n == 258:
                            break
                    visits = max(visits, count)
                if length == 3:
                    code = max(j for j, base in enumerate(DIST) if base <= distance)
                    if 12 + DBITS[code] >= sum(FIXED[b] for b in src[i:i+3]):
                        length = 1
                if length >= 3:
                    bits.match(length, distance)
                else:
                    length = 1
                    bits.symbol(src[i])
                for j in range(i, min(stop - 2, i + length)):
                    chains[positions(src, j)].append(j)
                i += length
            bits.symbol(256)
            cost = len(bits.data) * 8 - (0 if final else -bits.off % 8)
            alternative = (size * 8 - (-offset % 8) + 10) // 8 * 8 + 32 + 8 * (stop - start)
            if cost < alternative:
                continue
            del bits.data[size:]
            if offset:
                bits.data[-1] = saved
            bits.off = offset
        bits.stored(src[start:stop], final)
    return bytes(bits.data), visits


def cases(exe):
    rng = random.Random(0x7716)
    samples = [b'', b'A', b'ABABABAB', ROWS, bytes(range(144, 174)), b'A' * 258]
    samples += [b'x' * size for size in LENGTHS[5:]]
    # El segundo bloque empieza con una referencia a distancia 32768
    # incluso si el anterior se almacenó.
    block = rng.randbytes(32768)
    samples.extend([block, block * 2, collisions(32768),
                    block + b'x' * 32768 + block, b'A' * 32768 + block])
    for i, src in enumerate(samples):
        refs = [reference(src, True), reference(src, False)]
        if src == collisions(32768):
            assert refs[0][1] == 16
        for op in range(6, 12):
            fmt, strategy = divmod(op - 6, 2)
            base, = run(exe, [Job(op + 6, src)])
            assert base.kind == 'ok' and base.at == len(src)
            assert python_read(fmt * 2 + 1, base.data) == (len(base.data), src)
            raw = base.data[(0, 2, 10)[fmt]:len(base.data) - (0, 4, 8)[fmt]]
            assert raw == refs[strategy][0], (i, op, len(raw), len(refs[strategy][0]))
            blocks = inspect(base.data, fmt, own=True)
            assert sum(b[1] for b in blocks) == len(src)
            if src == block * 2 and not strategy:
                assert blocks[0][0] == 0 and blocks[1][-1] == 32768
            if i == 1 and not strategy:
                assert base.data == (bytes.fromhex('730400'), ZLIB, GZIP)[fmt]
            if fmt == 0:
                requirements = [len(src), len(base.data), len(blocks)]
            else:
                requirements = [len(src), len(base.data), len(blocks), 1 if fmt == 2 else None, 10 if fmt == 2 else None]
            yield from boundaries(f'coste-{i}', op, src, base.data, requirements)
            yield f'decodificación-{i}', Job(18 + fmt * 2, base.data), Result('ok', len(base.data), data=src)
            for width in WIDTHS:
                if len(src) <= 32:
                    for cut in range(len(src)+1):
                        yield f'corte-{i}', Job(op, src, width, (0, cut, cut, len(src))), base
                else:
                    yield f'corte-{i}', Job(op, src, width, cuts_for(len(src), rng)), base


def goals(exe, data):
    for name, src in data.items():
        fast, store = run(exe, [Job(6, src, 65536), Job(7, src, 65536)])
        for result in (fast, store):
            assert result.kind == 'ok' and result.at == len(src)
            assert python_read(1, result.data) == (len(result.data), src)
        info = summary(inspect(fast.data, own=True))
        stored = summary(inspect(store.data, own=True))
        assert not sum(stored['types'][1:]) and stored['bytes'] == len(src)
        if name == 'R':
            assert info['types'][0] > 0
        else:
            assert info['pairs'] > 0
            assert len(fast.data) < len(src) * (0.60 if name == 'L' else 0.05)
        print(f'{name} original={len(src)} Fast={len(fast.data)} Store={len(store.data)} '
              f'parejas={info["pairs"]} almacenados={info["types"][0]}')


def main():
    if not __debug__:
        raise SystemExit('Se requieren las aserciones de Python.')
    with tempfile.TemporaryDirectory() as work:
        exe = build(work)
        check(exe, 'Escritura', cases(exe))
        goals(exe, corpus())


if __name__ == '__main__':
    main()
