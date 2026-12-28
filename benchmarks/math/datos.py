"""Banco de entradas común y oráculo independiente de los tres ejecutables."""
import hashlib
import json
import math
from dataclasses import dataclass

import numpy as np
import scipy.linalg as la
import scipy.special as special

EPS = 2.0 ** -52
SEED = 20261228
LIBS = ["Nexo", "Eigen", "nalgebra"]


@dataclass(frozen=True)
class Case:
    name: str
    id: int
    op: int
    m: int
    k: int
    n: int

    def args(self, path, reps):
        return list(map(str, [path, self.op, self.m, self.k, self.n, reps]))

    @property
    def batch(self):
        return self.m if self.op <= 4 else 1

    @property
    def filename(self):
        return f"entrada-{self.id:02}.bin"


def cases():
    yield Case("V3-dot", 1, 1, 65536, 3, 1)
    yield Case("V3-cross", 1, 2, 65536, 3, 3)
    yield Case("M4-MM", 2, 3, 8192, 4, 4)
    yield Case("M4-MV", 3, 4, 8192, 4, 1)
    yield Case("MV", 4, 5, 256, 384, 1)
    sizes = [(32, 32, 32), (128, 128, 128), (256, 256, 256), (63, 97, 31)]
    for ident, (m, k, n) in enumerate(sizes, 5):
        for op, label in ((6, "reuso"), (7, "nueva")):
            yield Case(f"MM-{m}x{k}x{n}-{label}", ident, op, m, k, n)
    for ident, n in enumerate((64, 128), 9):
        yield Case(f"LU-1-{n}", ident, 8, n, n, 1)
        yield Case(f"LU-16-{n}", ident, 9, n, n, 16)
        yield Case(f"SPD-1-{n}", ident+2, 10, n, n, 1)
    yield Case("IA", 13, 11, 256, 128, 1)


def check(ok, text):
    if not ok:
        raise RuntimeError(text)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def make(case):
    m, k, n, op = case.m, case.k, case.n, case.op
    rng = np.random.Generator(np.random.PCG64(SEED + case.id))

    def values(*size):
        return rng.integers(-1024, 1025, size=size) / 1024

    for _ in range(2):
        if op <= 2:
            yield {"A": values(m, 3), "B": values(m, 3)}
        elif op <= 4:
            yield {"A": values(m, 4, 4), "B": values(m, 4, n)}
        elif op <= 7:
            yield {"A": values(m, k), "B": values(k, n)}
        elif op <= 9:
            a = values(m, m)
            a[np.diag_indices(m)] += 1 + np.abs(a).sum(axis=1)
            yield {"A": a, "b": values(16, m)}
        elif op == 10:
            d = values(m, m)
            yield {"A": d.T @ d + m * np.eye(m), "b": values(1, m)}
        else:
            scores = values(m, k)
            scores[::2] += 1000
            scores[1::2] -= 1000
            yield {"A": scores}


def build_inputs(root):
    manifest = {}
    for c in cases():
        arrays = list(make(c))
        data = b"".join(v.astype("<f8").tobytes(order="C") for bank in arrays for v in bank.values())
        path = root / c.filename
        if path.exists():
            check(path.read_bytes() == data, f"datos distintos {path}")
        else:
            path.write_bytes(data)
        manifest[c.name] = dict(id=c.id, semilla=SEED+c.id, op=c.op, m=c.m, k=c.k, n=c.n,
                                archivo=c.filename, sha256=digest(data), bancos=2,
                                orden=[[key, list(a.shape)] for key, a in arrays[0].items()])
    save(root / "entradas.json", manifest)
    return manifest


def reference(case, bank):
    op = case.op
    a, b = bank["A"], bank.get("B")
    if op == 1:
        return (a*b).sum(axis=1)
    if op == 2:
        return np.cross(a, b)
    if op <= 7:
        return a @ b
    if op <= 10:
        rhs = bank["b"] if op == 9 else bank["b"][:1]
        if op == 10:
            check(np.array_equal(a, a.T), "simetría")
            la.cholesky(a)
        else:
            check(np.all(np.diag(a) > np.abs(a).sum(axis=1) - np.abs(np.diag(a))), "dominancia")
        check(np.linalg.cond(a) <= 1e3, "condición")
        return la.solve(a, rhs.T, assume_a="pos" if op == 10 else "gen").T
    return special.softmax(a, axis=1)


def serial_sum(data):
    result = 0.
    for x in data:
        result += float(x)
    return result


def verify(case, banks, expected, output):
    words = np.fromstring(output, sep="\n", dtype="<u8")
    values = words.view("<f8").reshape(expected.shape)
    check(np.all(np.isfinite(values)), f"{case.name}: salida no finita")
    errors = np.abs(values - expected)
    worst = float(np.max(errors))
    residual = 0.
    if case.op <= 7:
        # El denominador de cada dato es 1024. Todos los productos y sumas caben exactamente.
        check(worst == 0., f"{case.name}: producto no exacto, error {worst}")
    elif case.op <= 10:
        for j, bank in enumerate(banks):
            a = bank["A"].astype(np.longdouble)
            for x, b in zip(values[j], bank["b"]):
                den = np.max(np.sum(np.abs(a), axis=1)) * np.max(np.abs(x)) + np.max(np.abs(b))
                residual = max(residual, float(np.max(np.abs(a @ x - b)) / den))
        check(residual <= 128 * case.m * EPS and worst <= 128 * case.m * EPS,
              f"{case.name}: residuo {residual}, error {worst}")
    else:
        check(worst <= 64 * EPS and np.all((values >= 0) & (values <= 1)), "softmax")
        check(all(abs(math.fsum(row) - 1.) <= 64*EPS for bank in values for row in bank), "suma softmax")
    sums = [serial_sum(serial_sum(row) for row in v) if case.op == 9 else serial_sum(v.flat) for v in values]
    return dict(palabras=len(words), sha256=digest(words.tobytes()), error_máximo=worst,
                residuo_máximo=residual, sumas=sums)
