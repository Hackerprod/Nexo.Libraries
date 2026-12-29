"""Oráculos de prueba. Python 3.12.14 con enteros sin límite y filas de píxeles."""

from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

M = 2**63 - 1
MIN = -(2**63)
DEFAULT = (32768, 32768, 67108864, 268435456)
MAXIMUM = (M,) * 4
MODES = ("L", "LA", "RGB", "RGBA")
CROP_HASH = "43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42"
RGBA_HASH = "44b2e33c5ccf4d33db06fd9a66984ce9ff66b824d34cd54f83488a52fec270ec"
GO_HASH = "9f6a3722d6c4d4d2993664bf02d398f679626bc81669a99506224b35e0d0d74c"


def describe(strided, b, w, h, step, offset, *limits):
    """Código cero seguido de toda la geometría en éxito, solo el código en error."""
    if min(limits) < 0:
        return (1,)
    if min(w, h) <= 0:
        return (2,)
    if offset < 0:
        return (3,)
    if strided and step <= 0:
        return (4,)
    row = b * w
    if row > M:
        return (5,)
    if not strided:
        step = row
    if step < row:
        return (4,)
    pixels = w * h
    active = pixels * b
    # Forma alternativa al cálculo del paquete.
    span = active + (step - row) * (h - 1)
    end = span + offset
    if max(pixels, active, span, end) > M:
        return (5,)
    for code, value, limit in zip(range(6, 10), (w, h, pixels, span), limits, strict=True):
        if value > limit:
            return (code,)
    return (0, w, h, step, offset, row, active, span, end, int(span == active))


def layouts():
    seen = set()
    for strided, b, (w, h), budget in product(
        range(2), range(1, 5), [(1, 1), (5, 4), (8192, 8192)], [DEFAULT, MAXIMUM]
    ):
        row = b * w
        base = [w, h, row if strided else 0, 0, *budget]
        # Topes de tamaño, capacidad entera y ambos vecinos de cada valor pertinente.
        boundaries = [
            (w, budget[0], M // b, M // h, M // (b * h)),
            (h, budget[1], M // w, M // row),
            (row, (M - row) // max(1, h - 1)),
            (0, M - row * h),
            (w, budget[0]),
            (h, budget[1]),
            (w * h, budget[2]),
            (row * h, budget[3]),
        ]
        for i, edges in enumerate(boundaries):
            if not strided and i in (2, 3):
                continue
            values = {MIN, MIN + 1, -1, 0, 1, M - 1, M}
            values.update(n + delta for n in edges for delta in (-1, 0, 1))
            for field in sorted(n for n in values if MIN <= n <= M):
                args = base.copy()
                args[i] = field
                seen.add((strided, b, *args))
    for b, (w, h, step, offset), budget in product(
        range(1, 5),
        [
            (-1, 0, 0, -1), (1, 0, 0, -1), (1, 1, 0, -1), (1, 1, M, M - 1),
            (M, 1, 0, 0), (M, 1, 1, 0), (M, 2, M, 0), (2, 2**60, 8, 0),
            (1, 2, M, 0), (2**61, 1, M, 0), (8192, 8192, 32769, 0),
            (5, 4, 23, 3), (1, 1, M, M), (1, 1, M, 0), (2, 2, 8, 3),
        ],
        [DEFAULT, MAXIMUM, (2, 2, 4, 12), (0, 0, 0, 0), (-1, 0, 0, 0)],
    ):
        seen.add((1, b, w, h, step, offset, *budget))
        seen.add((0, b, w, h, 0, 0, *budget))
    for args in sorted(seen):
        yield (*args, *describe(*args))


def rects():
    cases = [MIN, -1, 0, 1, 2, 3, 4, 5, 6, M - 1, M]
    counts = {0: 0, 2: 0, 10: 0}
    for x, y, w, h in product(cases, repeat=4):
        if w < 1 or h < 1:
            out = (2,)
        elif x < 0 or y < 0 or x + w > 5 or y + h > 4:
            out = (10,)
        else:
            out = describe(1, 4, w, h, 23, 3 + 4 * x + 23 * y, *DEFAULT)
        counts[out[0]] += 1
        yield (x, y, w, h, *out)
    assert counts == {0: 150, 2: 6897, 10: 7594}, counts


def write_rows(path: Path, rows):
    with path.open("w", encoding="ascii", newline="\n") as dest:
        for row in rows:
            dest.write(",".join(map(str, row)) + "\n")


def windows():
    for mode, w, h, pad in product(MODES, [1, 2, 5, 17, 31], [1, 2, 4, 9], [0, 1, 3, 17]):
        b = len(mode)
        x, y = int(w > 2), int(h > 2)
        cw, ch = max(1, w - 2), max(1, h - 2)
        step = b * w + pad

        def pixel(i, j):
            sample = bytes((11 + 17 * i + 37 * j + 61 * c) % 256 for c in range(b))
            if (i, j) == (x, y) and "A" in mode:
                return sample[:-1] + bytes([0])
            return sample

        crop = b"".join(pixel(i, j) for j in range(y, y + ch) for i in range(x, x + cw))
        rows = [b"".join(pixel(i, j) for i in range(w)) for j in range(h)]
        minimal = bytes([165]) * 3 + (bytes([165]) * pad).join(rows)
        yield mode, w, h, step, minimal, (x, y, cw, ch), crop, b"".join(rows)


def crops():
    import numpy as np
    import pyvips
    from PIL import Image

    pyvips.cache_set_max(0)
    direct, rgba, go = bytearray(), bytearray(), bytearray()
    for number, case in enumerate(windows(), 1):
        mode, w, h, step, data, (x, y, cw, ch), expected, compact = case
        b = len(mode)
        raw = np.ndarray((h, w, b), np.uint8, data, 3, (step, b, 1))
        cut = raw[y:y + ch, x:x + cw]
        assert np.shares_memory(raw, cut) and cut.tobytes() == expected
        try:
            np.ndarray((h, w, b), np.uint8, data[:-1], 3, (step, b, 1))
        except ValueError:
            pass
        else:
            raise AssertionError("NumPy aceptó un respaldo corto")
        padded = data[3:] + bytes([165]) * (step - b * w)
        picture = Image.frombytes(mode, (w, h), padded, "raw", mode, step, 1)
        selection = picture.crop((x, y, x + cw, y + ch))
        assert selection.tobytes() == expected
        source = pyvips.Image.new_from_memory(compact, w, h, b, "uchar")
        assert bytes(source.crop(x, y, cw, ch).write_to_memory()) == expected
        direct.extend(expected)
        rgba.extend(selection.convert("RGBA").tobytes())
        if b in (1, 4):
            go.extend(expected)
    assert number == 320
    assert len(direct) == 21560 and sha256(direct).hexdigest() == CROP_HASH
    assert len(rgba) == 34496 and sha256(rgba).hexdigest() == RGBA_HASH
    assert len(go) == 10780 and sha256(go).hexdigest() == GO_HASH
    return direct, rgba, go


# Siete columnas y cinco filas. En las operaciones 0…8 se conserva la historia completa.
SEQ_W, SEQ_H, SEQ_STEPS = 7, 5, 2500
SEQ_HEADER = 11


def sequences(path: Path):
    rng = Random(731)
    counts = [0] * 4
    for b in range(1, 5):
        w, h = SEQ_W, SEQ_H

        def pixel(v):
            return bytes((v + 61 * c) % 256 for c in range(b))

        def snapshot():
            return b"\xa5" * 3 + (b"\xa5" * 3).join(b"".join(row) for row in rows) + b"\xa5" * 5

        rows = [[pixel(y * w + x) for x in range(w)] for y in range(h)]
        records = bytearray(snapshot())
        for index in range(SEQ_STEPS):
            op = index % 9
            rw, rh = (2, 2) if op == 4 else (rng.randint(1, w), rng.randint(1, h))
            x, y = rng.randint(0, w - rw), rng.randint(0, h - rh)
            dx, dy = rng.randint(0, w - rw), rng.randint(0, h - rh)
            v = rng.randrange(256)
            sample = pixel(v)
            invalid = rng.randrange(3) == 0
            if invalid:
                if op == 4 and rng.randrange(2):
                    rw = 1
                elif op in (0, 5, 7):
                    y = rng.choice([-1, h])
                elif op == 3 and rng.randrange(2):
                    dx = w - rw + 1
                elif rng.randrange(2):
                    x = rng.choice([-1, w - rw + 1])
                else:
                    rh = rng.choice([-1, 0])
            code = read = calls = 0
            if op == 1:
                rows = [[sample for _ in range(w)] for _ in range(h)]
            elif op in (0, 5, 7):
                if not (0 <= y < h and 0 <= x < w):
                    code = 2
                elif op == 0:
                    rows[y][x] = sample
                else:
                    read = rows[y][x][0]
            elif min(rw, rh) < 1:
                code = 1
            elif min(x, y) < 0 or x + rw > w or y + rh > h:
                code = 2
            elif op == 3:
                if min(dx, dy) < 0 or dx + rw > w or dy + rh > h:
                    code = 2
                else:
                    before = [row[x:x + rw] for row in rows[y:y + rh]]
                    for j, part in enumerate(before):
                        rows[dy + j][dx:dx + rw] = part
            elif op == 6:
                read = rows[y][x][0]
            elif op == 4 and (rw, rh) != (2, 2):
                code = 3
            else:
                for j in range(rh):
                    if op == 2:
                        rows[y + j][x:x + rw] = [sample] * rw
                    elif op == 4:
                        rows[y + j][x:x + rw] = [pixel(v + 2 * j + i) for i in range(rw)]
                    elif op == 8:
                        calls += 1
                        for i in range(rw):
                            rows[y + j][x + i] = bytes([(v + j) % 256]) * b
                    else:
                        raise AssertionError(op)
            counts[code] += 1
            records += bytes([op, x + 16, y + 16, rw + 16, rh + 16, dx + 16, dy + 16,
                              v, code, read, calls])
            records += snapshot()
        (path / f"sequence{b}.bin").write_bytes(records)
    assert all(counts) and sum(counts) == 10000
    return counts
