#!/usr/bin/env python3
"""Construye el corpus antes de ejecutar Nexo y contrasta resultados completos."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tomllib
from fractions import Fraction
from decimal import Decimal, localcontext
from dataclasses import dataclass
from collections import Counter

for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np
import scipy
import scipy.linalg as la
import scipy.special
import scipy.integrate
from scipy.spatial.transform import Rotation

import colas
import fronteras
import qr
from distribucion import external, preflight, unchanged

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "corpus"
SEED = 20261228
SIZES = (1, 2, 3, 4, 7, 8, 15, 16, 17, 31, 32, 33)
EPS = 2.0 ** -52
TINY = math.ulp(0.0)
MAX = sys.float_info.max
NORMAL = sys.float_info.min
LD = np.longdouble
NAMES = {1: "LU", 2: "Cholesky", 3: "QR", 4: "condición alta",
         5: "pivote pequeño", 6: "división subnormal"}


@dataclass
class Case:
    op: int
    m: int
    n: int
    k: int
    inputs: tuple
    group: str = "ordinario"
    expected: str | dict = ""
    small: bool = False

    def pack(self):
        return struct.pack("<4Q", self.op, self.m, self.n, self.k) + b"".join(
            np.asarray(a, dtype="<f8").tobytes(order="C") for a in self.inputs)


def systems():
    # Las escalas entre 2^-8 y 2^8 dejan también dentro del rango todos los determinantes.
    rng = np.random.Generator(np.random.PCG64(SEED))
    for i in range(120):
        n = SIZES[i % len(SIZES)]
        scale = 2.0 ** (-8, 0, 8, -4, 4)[i // len(SIZES) % 5]

        def sample(*shape):
            return rng.integers(-1024, 1025, size=shape) / 1024

        d = sample(n, n)
        a = d + np.diag(1 + np.sum(np.abs(d), axis=1))
        a = a[rng.permutation(n)] * scale
        b = sample(n) * scale
        spd = (d.T @ d + n * np.eye(n)) * scale
        m = n if i % 5 == 0 else n + 1 + i % 4
        design = (sample(m, n) + (n + 1) * np.eye(m, n)) * scale
        design = design[:, rng.permutation(n)]
        yield Case(1, n, n, 0, (a, b), small=i < 4)
        yield Case(2, n, n, 0, (spd, b), small=i < 4)
        yield Case(3, m, n, 0, (design, sample(m) * scale), small=i < 4)
    yield Case(4, 2, 2, 0, (np.diag([1., 2**-40]), np.ones(2)),
               expected="rango 2, solución [1, 2^40]", small=True)
    yield Case(5, 2, 2, 0, (np.diag([1., EPS]), np.ones(2)),
               expected="SmallPivot(1), rango 1 y RankDeficient(1)", small=True)
    yield Case(6, 1, 1, 0, (np.array([[2.**1023]]), np.array([2.**-1000])),
               "extremos", "OutOfRange dos veces, 2^-1023 y +0", True)


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


class Reader:
    def __init__(self, path):
        self.stream = path.read_text().splitlines()
        self.position = 0

    def pop(self):
        line = self.stream[self.position]
        self.position += 1
        return line

    def integer(self):
        return int(self.pop())

    def array(self, *shape):
        count = math.prod(shape)
        end = self.position + count
        data = np.array(self.stream[self.position:end], dtype="<u8").view("<f8")
        self.position = end
        check(np.all(np.isfinite(data)), "resultado ordinario no finito")
        return data.reshape(shape).astype(LD)

    def scalar(self):
        return self.array(1)[0]

    def permutation(self, n):
        p = [self.integer() for _ in range(n)]
        check(sorted(p) == list(range(n)), f"permutación inválida {p}")
        return p


def norm(x):
    a = np.abs(np.asarray(x, dtype=LD))
    return a.max() if a.ndim == 1 else a.sum(axis=1).max()


class Verdict:
    def __init__(self):
        self.index = None
        self.worst = {}
        self.extremes = []
        self.fsum_differences = []

    def bound(self, metric, error, limit):
        check(np.isfinite(error) and np.isfinite(limit), f"{metric} no finito")
        check(error <= limit, f"{metric}: {error} > {limit}")
        ratio = float(error / limit) if limit else 0.
        if metric not in self.worst or ratio > self.worst[metric]["fracción"]:
            self.worst[metric] = {"caso": self.index, "fracción": ratio,
                                  "error": str(error), "límite": str(limit)}

    def system(self, c, reader):
        op, m, n = c.op, c.m, c.n
        a, b = c.inputs
        condition = float(np.linalg.cond(a))
        if op == 4:
            rank = reader.integer()
            pivots = np.diag(reader.array(n, n))
            x = reader.array(n)
            residual = norm(a @ x - b)
            check(rank == 2 and list(x) == [1., 2.**40] and residual == 0, "sistema mal condicionado")
            check(list(pivots) == [1., 2.**-40], "pivotes")
            self.extremes.append(dict(caso=self.index, condición=condition, rango=rank,
                                      pivotes=pivots.astype(float).tolist(), residuo=float(residual)))
            return
        if op == 5:
            check(reader.pop() == "Error.SmallPivot(1)", "pivote")
            check(reader.integer() == 1 and reader.pop() == "Error.RankDeficient(1)", "rango")
            self.extremes.append(dict(caso=self.index, condición=condition, rango=1,
                                      fallo="SmallPivot(1) y RankDeficient(1)"))
            return
        if op == 6:
            check([reader.pop() for _ in range(2)] == ["Error.OutOfRange"] * 2, "subdesbordamiento")
            check([reader.integer(), reader.integer()] == [2251799813685248, 0], "subnormal")
            return
        self.bound(f"{NAMES[op]} condición", condition, 1e3)
        a64, b64 = a, b
        a, b = a.astype(LD), b.astype(LD)
        tol = 128 * max(m, n) * EPS
        if op == 1:
            p = reader.permutation(n)
            lower, upper = reader.array(n, n), reader.array(n, n)
            check(np.all(np.diag(lower) == 1) and not np.any(np.triu(lower, 1)), "L de LU")
            check(not np.any(np.tril(upper, -1)), "U de LU")
            self.bound("LU reconstrucción", norm(lower @ upper - a[p, :]), tol * norm(a))
            x = reader.array(n)
            inverse = reader.array(n, n)
            self.bound("inversa", norm(a @ inverse - np.eye(n)), tol * (norm(a)*norm(inverse) + 1))
            ref_det = LD(la.det(a64))
            self.bound("LU determinante frente a SciPy", abs(reader.scalar() - ref_det),
                       2 * tol * abs(ref_det))
            ref_x = la.lu_solve(la.lu_factor(a64), b64)
        elif op == 2:
            lower, x = reader.array(n, n), reader.array(n)
            check(np.all(np.diag(lower) > 0) and not np.any(np.triu(lower, 1)), "L de Cholesky")
            self.bound("Cholesky reconstrucción", norm(lower @ lower.T - a), tol * norm(a))
            reference = la.cholesky(a64, lower=True)
            self.bound("Cholesky frente a SciPy", norm(lower-reference), tol * norm(reference))
            ref_x = la.cho_solve((reference, True), b64)
        else:
            check(reader.integer() == n, "rango completo")
            p = reader.permutation(n)
            q, r = reader.array(m, n), reader.array(n, n)
            check(not np.any(np.tril(r, -1)), "R")
            self.bound("QR reconstrucción", norm(q @ r - a[:, p]), tol * norm(a))
            self.bound("QR ortogonalidad", norm(q.T @ q - np.eye(n)), tol)
            x, length = reader.array(n), reader.scalar()
            ref_x, _, rank, _ = la.lstsq(a64, b64)
            check(rank == n, "rango SciPy")
            residual = a @ x - b
            self.bound("ajuste Aᵀr", norm(a.T @ residual),
                       2 * tol * norm(a.T) * (norm(a)*norm(x)+norm(b)))

            def two(v):
                return np.sqrt(np.sum(v*v, dtype=LD))

            self.bound("ajuste norma del residuo", abs(length - two(a @ ref_x - b)),
                       2 * tol * (two(a)*two(x)+two(b)))
        if op != 3:
            self.bound(f"{NAMES[op]} residuo", norm(a @ x-b), tol * (norm(a)*norm(x)+norm(b)))
        self.bound(f"{NAMES[op]} solución frente a SciPy", norm(x-ref_x),
                   8 * tol * max(1, condition) * norm(ref_x))


NAMES.update({7: "vectores", 8: "productos", 9: "probabilidades", 10: "dimensión fija",
              11: "extremos finitos", 12: "semisuma", 13: "Simpson", 14: "rechazos",
              15: "geometría", 16: "bisección", 17: "IEEE especiales",
              18: "D1 ajuste extremo", 19: "D2 determinante extremo", 20: "D3 norma extrema",
              21: "D4 pivote, rango y proyección"})


def family(c):
    if c.op == 21 and c.expected.get("revisión") == "D5":
        return "D5 reflectores de colas subnormales"
    return NAMES[c.op]


def corpus():
    yield from systems()
    rng = np.random.Generator(np.random.PCG64(SEED + 1))

    def values(*shape):
        # Hasta 52 bits de mantisa. Con los factores recíprocos de 2^±80, cada
        # producto no nulo mide al menos 2^-104 y las sumas tienen como máximo 33 términos.
        return rng.uniform(-1.0, 1.0, size=shape)

    for i in range(120):
        n = SIZES[i % 12]
        scale = 2.0 ** (-80, -20, 0, 20, 80)[(i // 12) % 5]
        x, y = values(n)*scale, values(n)/scale
        yield Case(7, 1, n, 0, (x, y), small=i < 4)
        m = SIZES[(i*5+1) % 12] if i % 3 else n
        k = SIZES[(i*7+3) % 12] if i % 4 else n
        yield Case(8, m, n, k, (values(m,k)*scale, values(k,n)/scale), small=i in (0, 12, 24))
        yield Case(9, 1, n, 0, (values(n)*4 + (1000, -1000, 0)[i // 12 % 3],), small=i < 4)
        dim = 2 + i % 3
        yield Case(10, dim, dim, dim,
                   (values(dim,dim)*scale, values(dim,dim)/scale, values(dim)*scale, values(dim)/scale),
                   small=i < 3)
        yield Case(15, 3, 3, 0, (values(3)*scale, values(3), values(1)*math.pi), small=i < 2)
        yield Case(16, 1, 1, 0, (values(1) + 2.0,), small=i < 2)

    for x in ([0., -40.], [MAX, -MAX], [1000., 1001., 999.], [-1000., -999., -1001.],
              [3.] * 4, [1.]):
        yield Case(9, 1, len(x), 0, (np.array(x),), "extremos", "SciPy y Decimal", True)

    for exponent in (-538, -537):
        expected = "producto a +0" if exponent == -538 else "producto al menor subnormal"
        yield Case(11, 1, 1, 0, ([2.**exponent], [2.**-537]), "extremos", expected, True)
    for x, y in (([-0., -0.], [1., 1.]), ([-0., 0.], [1., 1.]), ([], []),
                 ([2.**54, 1., -2.**54], [1.]*3), ([TINY, TINY], [1., 1.]),
                 ([NORMAL, TINY], [1., 1.]), ([2.**600]*2, [1., 1.]),
                 ([2.**-600]*2, [1., 1.])):
        yield Case(11, 1, len(x), 0, (x, y), "extremos", "bits IEEE, suma exacta y norma Decimal", True)
    for x, y in (([math.inf, math.nan], [1., 1.]), ([-math.inf], [1.]), ([math.inf], [0.]),
                 ([MAX], [2.]), ([MAX, MAX], [1., -1.]), ([math.inf, -math.inf], [1., 1.])):
        yield Case(17, 1, len(x), 0, (x,y), "extremos", "clase, signo o bits de la secuencia IEEE", True)
    for magnitude in (MAX, TINY, NORMAL, 2.**600, 2.**-600):
        matrix = np.diag([2.**-538, 2.**-537, 0.])
        yield Case(10, 3, 3, 3, (matrix, np.eye(3)*2.**-537,
                                [magnitude, magnitude, 0.], [2.**-537, 2.**-537, 0.]),
                   "extremos", "normalización escalada y bits por producto", True)
    q = 2.**971
    regressions = [
        [1., 1e16, 5e15, 2., 1., 0.],
        [TINY, 4*TINY, 2*TINY, 2*TINY, 1., 0.],
        [-TINY, 0., TINY, 0., 2., TINY],
        [NORMAL+TINY, NORMAL+3*TINY, TINY, NORMAL+2*TINY, 1., 0.],
        [MAX-2*q, MAX, q, MAX-q, 1., 0.],
        [MAX-q, MAX, q, MAX-q, 1., -q/2],
        [-MAX, MAX, MAX, 0., 1., 0.], [-TINY, MAX, MAX, 0., 1., 0.],
        [-MAX, TINY, MAX, 0., 1., 0.],
    ]
    for row in regressions:
        midpoint = float((exact(row[0])+exact(row[1]))/2)
        yield Case(12, 1, 1, 0, (row,), "extremos", f"bits {bits(midpoint)}, 0 iteraciones", True)
    for degree in range(5):
        for panels in (16, 32):
            high = 1. if degree < 4 else math.pi
            for limits in ([0., high], [high, 0.]):
                yield Case(13, degree, panels, 0, (limits,), small=panels == 16 and limits[0] == 0)
    yield Case(14, 0, 0, 0, (), "extremos", "errores tipados y centinela 17", True)
    yield from fronteras.cases(Case)
    yield from qr.cases(Case)


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", float(x)))[0]


def word(value):
    return struct.unpack("<d", struct.pack("<Q", value))[0]


def exact(x):
    return Fraction.from_float(float(x))


def rounded(value):
    try:
        return float(value)
    except OverflowError:
        return -math.inf if value < 0 else math.inf


def product(x, y):
    if math.isnan(x) or math.isnan(y) or (math.isinf(x) and y == 0) or (math.isinf(y) and x == 0):
        return math.nan
    negative = math.copysign(1., x) != math.copysign(1., y)
    if math.isinf(x) or math.isinf(y):
        return -math.inf if negative else math.inf
    if x == 0 or y == 0:
        return -0. if negative else 0.
    return rounded(exact(x)*exact(y))


def add(x, y):
    if math.isnan(x) or math.isnan(y) or (math.isinf(x) and x == -y):
        return math.nan
    if math.isinf(x) or math.isinf(y):
        return x if math.isinf(x) else y
    if x == 0 and y == 0 and bits(x) == bits(y) == bits(-0.):
        return -0.
    return rounded(exact(x)+exact(y))


def sequence(x, y):
    total = 0.
    for a, b in zip(x, y):
        total = add(total, product(a, b))
    return total


def ieee(actual, expected, what):
    if math.isnan(expected):
        check(math.isnan(actual), f"{what}: se esperaba NaN")
    else:
        check(bits(actual) == bits(expected), f"{what}: {bits(actual)} != {bits(expected)}")


def decimal_norm(x, precision):
    with localcontext() as ctx:
        ctx.prec = precision
        return sum((Decimal.from_float(float(v)) ** 2 for v in x), Decimal(0)).sqrt()


def stable_norm(x):
    previous = None
    for precision in (80, 160, 320, 640, 1280, 2560):
        current = decimal_norm(x, precision)
        if previous is not None and float(previous) == float(current):
            return current
        previous = current
    raise ValueError("norma Decimal sin estabilizar")


def lse_small():
    previous = None
    for precision in (80, 160, 320):
        with localcontext() as ctx:
            ctx.prec = precision
            current = float((Decimal(1)+Decimal(-40).exp()).ln())
            if previous == current:
                return current
            previous = current
    raise ValueError("logsumexp sin estabilizar")


def ordinary(value):
    check(value == 0 or NORMAL <= abs(value) <= MAX, "secuencia fuera del grupo ordinario")


def direct(verdict, metric, actual, left, right, extreme=False):
    if extreme:
        ieee(actual, sequence(left, right), metric)
        return
    # Los productos se forman con fracciones exactas. En paralelo se comprueba cada
    # redondeo intermedio de la reducción ordenada, independientemente del error final.
    total = magnitude = Fraction(0)
    running = 0.
    for a, b in zip(left, right):
        term = exact(a)*exact(b)
        ordinary(term)
        total += term
        magnitude += abs(term)
        step = exact(running)+exact(rounded(term))
        ordinary(step)
        running = rounded(step)
    ieee(actual, running, metric)
    error = abs(exact(actual)-total)
    limit = 8 * max(1,len(left)) * exact(EPS) * magnitude
    check(error <= limit, f"{metric} frente a la suma racional")
    verdict.bound(metric, float(error), float(limit))


def accurate(verdict, metric, actual, terms, extreme=False):
    total = sum(map(exact, terms), Fraction(0))
    try:
        comparison = math.fsum(map(float, terms))
    except OverflowError:
        comparison = math.inf
    if math.isfinite(comparison) and comparison != rounded(total):
        # El contraste secundario se registra. Solo la referencia racional decide.
        verdict.fsum_differences.append(dict(caso=verdict.index, métrica=metric,
                                             fsum=bits(comparison), racional=bits(rounded(total))))
    if extreme:
        ieee(actual, rounded(total), metric)
        return
    error = abs(exact(actual)-total)
    limit = 8 * max(1,len(terms)) * exact(EPS) * sum(abs(exact(x)) for x in terms)
    check(error <= limit, metric)
    verdict.bound(metric, float(error), float(limit))


def euclidean(verdict, value, x):
    if any(math.isnan(t) for t in x):
        ieee(value, math.nan, "norma NaN")
        return
    if any(math.isinf(t) for t in x):
        ieee(value, math.inf, "norma infinita")
        return
    expected = stable_norm(x)
    ref = float(expected)
    if ref == 0. or math.isinf(ref):
        ieee(value, ref, "clase de norma")
    elif ref < NORMAL:
        verdict.bound("norma subnormal (pasos)", abs(bits(value)-bits(ref)), 2)
    else:
        with localcontext() as ctx:
            ctx.prec = 100
            rel = abs(Decimal.from_float(value)-expected) / expected
        verdict.bound("norma relativa", float(rel), 16*EPS)


def close(verdict, metric, x, y):
    delta = np.max(np.abs(x-y) / np.maximum(1., np.maximum(np.abs(x), np.abs(y))))
    verdict.bound(metric, delta, 64*EPS)


def check_case(verdict, c, reader):
    op, m, n, k = c.op, c.m, c.n, c.k
    special = c.group == "extremos"
    if op <= 6:
        verdict.system(c, reader)
    elif op in (7, 11, 17):
        x, y = c.inputs
        direct(verdict, "Dot", word(reader.integer()), x, y, special)
        if op != 17:
            accurate(verdict, "DotAccurate", word(reader.integer()),
                     [product(a,b) for a,b in zip(x,y)], special)
            accurate(verdict, "Sum", word(reader.integer()), x, special)
        euclidean(verdict, word(reader.integer()), x)
        if op != 7:
            for action in ("GEMM", "GEMV"):
                ieee(word(reader.integer()), sequence(x,y), action)
    elif op == 8:
        a, b = c.inputs
        result, transposed, mv = reader.array(m,n), reader.array(n,m), reader.array(m)
        for i in range(m):
            for j in range(n):
                direct(verdict, "GEMM", result[i,j], a[i], b[:,j])
                ieee(transposed[j,i], sequence(b[:,j],a[i]), "GEMM transpuesta")
            direct(verdict, "GEMV", mv[i], a[i], b[:,0])
    elif op == 9:
        x, = c.inputs
        p, log = reader.array(n), reader.scalar()
        with np.errstate(over="ignore", under="ignore"):
            close(verdict, "softmax", p, scipy.special.softmax(x))
            close(verdict, "logsumexp", log, scipy.special.logsumexp(x))
        check(np.all((p>=0) & (p<=1)), "probabilidad fuera de rango")
        verdict.bound("suma de probabilidades", abs(math.fsum(p)-1.), 64*EPS)
        if np.array_equal(x, [0., -40.]):
            ref = lse_small()
            check(log > 0, "logsumexp perdió la cola")
            verdict.bound("logsumexp corrección relativa", abs(log-ref)/ref, 16*EPS)
    elif op == 10:
        a, b, x, y = c.inputs
        direct(verdict, "fixed.Dot", word(reader.integer()), x, y, special)
        euclidean(verdict, word(reader.integer()), x)
        denominator = stable_norm(x)
        ref = [float(Decimal.from_float(float(v))/denominator) for v in x]
        close(verdict, "normalización", reader.array(n), np.array(ref))
        mv, mm = reader.array(n), reader.array(n,n)
        for i in range(n):
            direct(verdict, "fixed matriz-vector", mv[i], a[i], y, special)
            for j in range(n):
                direct(verdict, "fixed matriz-matriz", mm[i,j], a[i], b[:,j], special)
    elif op == 12:
        a, b = c.inputs[0][:2]
        for expected in (float((exact(a)+exact(b))/2), a, b):
            ieee(word(reader.integer()), expected, "semisuma")
        check(reader.integer() == 0, "iteraciones")
    elif op == 13:
        a,b = c.inputs[0]
        x = np.linspace(a,b,n+1)
        y = x**m if m < 4 else np.sin(x)
        actual = reader.scalar()
        close(verdict, "Simpson frente a SciPy", actual, scipy.integrate.simpson(y,x=x))
        if m < 4:
            ieee(actual, (b**(m+1)-a**(m+1))/(m+1), "integral polinómica")
    elif op == 14:
        for name in INVALID:
            expected = "Error."+name if name else str(bits(17.))
            check(reader.pop() == expected, f"error tipado {expected}")
    elif op == 15:
        axis, v, angle = c.inputs
        rotation = Rotation.from_rotvec(axis*(angle[0]/la.norm(axis)))
        close(verdict, "rotación", reader.array(3), rotation.apply(v))
        close(verdict, "matriz de rotación", reader.array(3,3), rotation.as_matrix())
    elif op == 16:
        value = c.inputs[0][0]
        result, low, high = reader.array(3)
        iterations = reader.integer()
        ref = math.sqrt(value)
        check(low <= ref <= high and 0 < iterations <= 80, "intervalo de bisección")
        ieee(result, float((exact(low)+exact(high))/2), "semisuma de la raíz")
        close(verdict, "raíz positiva", result, ref)
    elif op in (18, 19, 20, 21):
        fronteras.validate(c, reader, verdict)


INVALID = ["InvalidShape", "SizeOverflow", "SizeOverflow", "LengthMismatch", "LengthMismatch",
           "NonFinite", "NonFinite", "Empty", "NonFinite", None, "InvalidParameter", "NoBracket", "ZeroNorm"]


def prior(case):
    """Congela los esperados de extremos en el manifiesto antes de lanzar el consumidor."""
    def outcome(value):
        return "NaN" if math.isnan(value) else str(bits(value))

    def norm_ref(values):
        if any(math.isnan(x) for x in values):
            return "NaN"
        if any(math.isinf(x) for x in values):
            return "+inf"
        return str(stable_norm(values))

    if case.group != "extremos" or case.op in (18, 19, 20, 21):
        return case.expected
    if case.op == 6:
        return ["Error.OutOfRange", "Error.OutOfRange", "2251799813685248", "0"]
    if case.op == 9:
        x, = case.inputs
        with np.errstate(over="ignore", under="ignore"):
            log = lse_small() if np.array_equal(x, [0., -40.]) else float(scipy.special.logsumexp(x))
            return dict(probabilidades=scipy.special.softmax(x).tolist(), logsumexp=log)
    if case.op == 10:
        a,b,x,y = case.inputs
        length = stable_norm(x)
        return dict(norma=str(length), unitario=[float(Decimal.from_float(float(v))/length) for v in x],
                    escalar=outcome(sequence(x,y)), mv=[outcome(sequence(v,y)) for v in a],
                    mm=[[outcome(sequence(v,w)) for w in b.T] for v in a])
    if case.op in (11,17):
        x,y = case.inputs
        result = dict(producto_GEMM_GEMV=outcome(sequence(x,y)), norma=norm_ref(x))
        if case.op == 11:
            result["compensado"] = outcome(rounded(sum(exact(product(a,b)) for a,b in zip(x,y))))
            result["suma"] = outcome(rounded(sum(map(exact,x))))
        return result
    if case.op == 12:
        return case.expected
    if case.op == 14:
        return ["Error."+name if name else str(bits(17.)) for name in INVALID]
    raise RuntimeError(f"falta referencia previa para {case.op}")


def inputs(cases, target, seeds):
    blob = bytearray()
    catalog = []
    for i, case in enumerate(cases):
        data = case.pack()
        catalog.append(dict(id=i, familia=family(case), forma=[case.m, case.n, case.k],
                            grupo=case.group, esperado=prior(case), pequeño=case.small,
                            offset=len(blob), sha256=digest(data)))
        blob.extend(data)
    (target / "corpus.bin").write_bytes(blob)
    small = b"".join(c.pack() for c in cases if c.small)
    (target / "pequeños.bin").write_bytes(small)
    manifest = dict(**seeds, sha256=digest(blob), pequeños=digest(small), casos=catalog)
    save(target / "manifiesto.json", manifest)
    return manifest


def compare(cases, path):
    verdict = Verdict()
    reader = Reader(path)
    for index, case in enumerate(cases):
        verdict.index = index
        try:
            check_case(verdict, case, reader)
        except Exception as exc:
            raise AssertionError(f"{path.name}, caso {index} {family(case)} {case.m}×{case.n}") from exc
    check(reader.position == len(reader.stream), "salida sobrante")
    return verdict


def run(target, extended=False):
    check((np.__version__, scipy.__version__) == ("2.3.5", "1.17.0"), "versiones incorrectas")
    check(np.finfo(LD).nmant >= 63, "se necesita longdouble con al menos 64 bits significativos")
    if extended:
        cases = list(fronteras.sample(Case)) + list(qr.sample(Case))
        seeds = dict(semilla_fronteras=fronteras.SAMPLE_SEED, semilla_qr=qr.SEED, semilla_columnas=qr.MULTI_SEED,
                     semilla_colas=colas.SEED, semilla_colas_densas=colas.MIXED_SEED)
    else:
        cases = list(corpus())
        seeds = dict(semilla_sistemas=SEED, semilla_vectores=SEED+1)
    small = [c for c in cases if c.small]
    manifest = inputs(cases, target, seeds)
    actions = []

    def execute(*cmd, output=None):
        args = list(map(str, cmd))
        actions.append([arg.replace(str(target), "$OUT") for arg in args])
        if output:
            with (target / output).open("wb") as f:
                subprocess.run(args, check=True, cwd=PROGRAM, stdout=f)
        else:
            subprocess.run(args, check=True, cwd=PROGRAM)

    original = preflight()
    execute("nexo", "lock", "--check")
    execute("nexo", "check")
    execute("nexo", "fmt", ".", "--check")
    execute("nexo", "run", "--no-hot", ".", target / "pequeños.bin", output="intérprete.txt")
    compare(small, target / "intérprete.txt")
    hashes = {}
    for mode, flags in (("normal", []), ("debug", ["--debug"])):
        exe = target / mode
        execute("nexo", "build", "--no-hot", *flags, "-o", exe)
        execute(exe, target / "pequeños.bin", output=mode + ".txt")
        path = target / (mode + ".txt")
        compare(small, path)
        hashes[mode] = digest(path.read_bytes())
        check(path.read_bytes() == (target / "intérprete.txt").read_bytes(),
              f"palabras distintas en {mode}")
    execute(target / "normal", target / "corpus.bin", output="resultados.txt")
    result = compare(cases, target / "resultados.txt")
    lock = tomllib.loads((PROGRAM/"nexo.lock").read_text())["package"][0]["checksum"]
    report = dict(estado="verificado", nexomath_lock=lock, numpy=np.__version__, scipy=scipy.__version__,
                  **seeds, sha256=manifest["sha256"], pequeños=manifest["pequeños"],
                  casos=len(cases), casos_pequeños=len(small),
                  familias=Counter(family(c) for c in cases), fronteras=fronteras.summary(cases),
                  salidas_pequeñas={"intérprete": digest((target / "intérprete.txt").read_bytes()), **hashes},
                  salida=digest((target / "resultados.txt").read_bytes()),
                  peores=result.worst, mal_condicionados=result.extremes, órdenes=actions)
    if result.fsum_differences:
        report["diferencias_fsum"] = result.fsum_differences
    unchanged(original)
    save(target / "exactitud.json", report)
    print(f"{len(cases)} casos verificados, {len(small)} idénticos en tres modos, SHA-256 {manifest['sha256']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directorio", type=Path, help="directorio para entradas, ejecutables y resultados")
    parser.add_argument("--ampliado", action="store_true", help="muestreo adicional de las fronteras D1–D5")
    options = parser.parse_args()
    target = options.directorio.resolve()
    external(target)
    target.mkdir(parents=True, exist_ok=True)
    check(not any(target.iterdir()), "elige un directorio vacío")
    run(target, options.ampliado)
