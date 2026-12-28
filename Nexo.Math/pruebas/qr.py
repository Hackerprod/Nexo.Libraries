"""D4 y D5. Pivotes, rango y proyecciones de QR con esperados racionales previos."""
from collections import Counter
from fractions import Fraction
from itertools import permutations
import math
import random

import numpy as np

import colas

from fronteras import EPS, LIMIT, M, OUT, S, bits, dot, qr_reference, require, root, rounded, word


SEED = 793789


def reference(a, b):
    """Gram-Schmidt exacto sin raíces. R conserva diagonal unitaria en esta base."""
    m, n = a.shape
    columns = [[Fraction(float(x)) for x in col] for col in a.T]
    residuals = [col.copy() for col in columns]
    rhs = [Fraction(float(x)) for x in b]
    norms = [dot(col, col) for col in columns]
    first = max(norms)
    if first >= LIMIT**2:
        return dict(qr=OUT, ajuste=OUT)
    order = list(range(n))
    threshold = first * Fraction(m * EPS)**2
    rank = 0
    for k in range(n):
        # max conserva el primer índice *actual* si hay empate.
        j = max(range(k, n), key=lambda i: norms[order[i]])
        order[k], order[j] = order[j], order[k]
        size = norms[order[k]]
        if rank == k and size > threshold:
            rank += 1
        if not size:
            continue
        pivot = residuals[order[k]]
        for col in order[k+1:]:
            weight = dot(pivot, residuals[col]) / size
            residuals[col] = [x-weight*z for x, z in zip(residuals[col], pivot)]
            norms[col] = dot(residuals[col], residuals[col])
    expected = dict(qr="Ok", rango=rank, orden=order, primera_norma=str(bits(root(first))))
    if rank < n:
        return dict(**expected, ajuste=f"Error.RankDeficient({rank})")
    # Las proyecciones de la base ortogonal y la sustitución se hacen en Q.
    coefficients = [Fraction(0)] * n
    remaining = rhs.copy()
    for col in reversed(order):
        coefficients[col] = dot(residuals[col], remaining) / norms[col]
        remaining = [v-coefficients[col]*x for v, x in zip(remaining, columns[col])]
    solution = [rounded(x) for x in coefficients]
    length = root(dot(remaining, remaining))
    if not math.isfinite(length) or any(not math.isfinite(x) or (not x and c)
                                        for x, c in zip(solution, coefficients)):
        return dict(**expected, ajuste=OUT)
    return dict(**expected, ajuste="Fit", solución=[str(bits(x)) for x in solution],
                residuo=str(bits(length)))


def record(Case, name, a, b, small, exact=False):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    expected = reference(a, b)
    if a.shape[1] <= 2:
        # Un segundo camino usa solo productos escalares y determinantes.
        require(qr_reference(a, b) == expected, f"referencias distintas en {name}")
    expected["familia"] = name
    return Case(21, *a.shape, int(exact), (a, b), "extremos", expected, small)


def cases(Case):
    x, y = word(9216302312224011387), word(9216157443250706045)
    u, w = word(9218130564252598584), word(9212498473391867915)
    d = 3.*2.**972
    for name, a, b in (
            ("rango", [[x, 0], [y, 0], [0, d]], [x, y, d]),
            ("pivote 1", [[M, x], [0, y]], [M, 0]),
            ("pivote 2", [[u, M], [w, 0]], [M, 0]),
            ("proyección", [[S], [S*2**54]], [S*2**108, 0]),
            ("proyección permutada", [[S*2**54], [S]], [0, S*2**108]),
            ("término inferior a s", [[S], [2.]], [M, 0])):
        yield record(Case, name, a, b, True)
    # Dos normas que redondean al mismo F64 no son siempre iguales.
    for tail in (0., S, 1., 2.**970):
        for direction in (1, -1):
            a = np.array([[M, M], [0., tail]])[:, ::direction]
            yield record(Case, "empate de normas", a, np.zeros(2), True)
    # El tercer pivote se decide en el orden que dejó el primer intercambio.
    for h in (2.**-900, 1., 2.**900):
        for d in (-1, 0, 1):
            small = word(bits(4*EPS)+d)
            for order in ([0,1,2,3], [3,2,1,0], [2,1,3,0]):
                a = (np.diag([0.5, 0.5, 1., small])*h)[:, order]
                yield record(Case, "cuatro columnas", a, a.sum(axis=1), True)
    for row in permutations(range(3)):
        for side in (-1, 0, 1):
            # A 3ε·2^1024, un paso alrededor del caso de la revisión.
            d = word(bits(3.*2.**972)+side)
            a = np.array([[x, 0.], [y, 0.], [0., d]])[list(row)]
            yield record(Case, "filas permutadas", a, a.sum(axis=1), True)
    for m in (2, 3, 5):
        for d in (-1, 0, 1):
            h = word(bits(m*EPS)+d)
            for x, y in ((1.,1.), (35.,123.)):
                a = np.zeros((m, 2))
                a[0], a[1] = [x, -y*h], [y, x*h]
                yield record(Case, "columnas giradas", a, a.sum(axis=1), True)
    for h in (2.**-54, 2.**-500):
        for row in permutations(range(3)):
            a = np.array([[1.], [h], [1.]])[list(row)]
            b = np.array([1., 2., -1.])[list(row)]
            yield record(Case, "cancelación", a, b, True)

    yield from colas.fixed(Case,record)


def scales():
    x, y = word(9216302312224011387), word(9216157443250706045)
    u, w = word(9218130564252598584), word(9212498473391867915)
    for exponent in (0, -1, -700, -1024, -1777, -1990):
        for i in range(-3, 4):
            for p, q in ((x,y), (u,w), (M,0.), (0.,M), (M,S)):
                d = word(bits(3.*2**972)+i)
                for row in permutations(range(3)):
                    for direction in (1, -1):
                        a = np.array([[p,0.], [q,0.], [0.,d]])[list(row), ::direction]
                        yield "rango escalado", np.ldexp(a,exponent), np.ldexp(a.sum(axis=1),exponent)
    for exponent in (0, -1, -710, -1024, -1777, -2000):
        pairs = [(M,0.), (x,y), (u,w), (M,S), (M,-2.**970)]
        for a, b in pairs + [(M,1.), (M,2.**970)]:
            for c, d in pairs:
                for direction in (1, -1):
                    matrix = np.array([[a,c], [b,d]])[::direction]
                    yield "pivote escalado", np.ldexp(matrix,exponent), np.zeros(2)
    for power in (0,1,52,53,54,55,63,100,200,500,700,900,1000,1024,1038,1048,1074,1075,1076,1100,2000):
        for h in (S, 2*S, 5*S):
            for i in (-1,1):
                for j in (-1,1):
                    for direction in (-1,1):
                        a = np.array([[h*i],[math.ldexp(h*j,power)]])[::direction]
                        b = np.array([math.ldexp(S,min(2*power,2097)),0.])[::direction]
                        yield "proyección", a, b
    for lead in (1., -1., 3., 5., 2.**600, 2.**-600):
        for b in (1., 2., 3., -7., 2.**-300):
            for tiny in (2.**-54, 2.**-100, 2.**-500):
                for row in permutations(range(3)):
                    a = np.array([[lead],[tiny],[lead]])[list(row)]
                    rhs = np.array([b,1.,-b])[list(row)]
                    yield "cancelación", a, rhs
    for power in (0, 500, -500, -1022):
        for k in range(-2, 3):
            d = word(bits(2*EPS)+k)
            for sign in (-1.,1.):
                for direction in (1,-1):
                    a = np.array([[1.,sign],[0.,d]])[::direction]
                    yield "columna casi proporcional", np.ldexp(a,power), np.zeros(2)


def rotated():
    rng = random.Random(SEED)
    for i in range(1200):
        m = rng.randint(2,12)
        top = rng.choice([-1074,-1030,-800,-130,-50,-1,0,120,941,1008])
        col = np.ldexp(np.asarray([float(rng.randint(-2047,2047)) for _ in range(m)]),top)
        second = col[rng.sample(range(m),m)]*[rng.choice([-1.,1.]) for _ in range(m)]
        if i%3:
            second[i%m] = math.nextafter(second[i%m], -math.inf if i%2 else math.inf)
        yield "normas contiguas", np.column_stack([col,second])
    for m in (2,3,4,5,7,8,17):
        for x, y in ((1.,1.), (3.,4.), (11.,13.), (35.,123.), (2.,1.), (.375,.875), (5.,7.), (13.,333.)):
            for offset in range(-2,3):
                d = word(bits(m*EPS)+offset)
                for sign in (1.,-1.):
                    for exponent in (-950,-512,0,900):
                        for direction in (-1,1):
                            a = np.zeros((m,2))
                            a[0], a[1] = [x,-sign*y*d], [sign*y,x*d]
                            yield "columnas giradas", np.ldexp(a[:,::direction],exponent)
    for _ in range(800):
        m = rng.randint(2,8)
        x, y = rng.randint(1,1023), rng.randint(0,1023)
        x, y = max(x,y), min(x,y)
        h = word(bits(m*EPS)+rng.randint(-10,10))
        scale = float(rng.choice([1,-1]))
        a = np.zeros((m,2))
        a[0], a[1] = [x,scale*x-h*y], [y,scale*y+h*x]
        yield "perturbación oblicua", a
    for _ in range(200):
        m = rng.randint(3,8)
        h = word(bits(m*EPS)+rng.randint(-2,2))
        a = np.zeros((m,2))
        a[0], a[1], a[2] = [3.,3.], [4.,4.], [0.,5*h]
        yield "perturbación axial", a


def sample(Case):
    counts = Counter()
    for name, a, b in scales():
        yield record(Case, name, a, b, counts[name]%64 == 0)
        counts[name] += 1
    for name, a in rotated():
        index = counts[name]
        counts[name] += 1
        yield record(Case, name, a, np.zeros(len(a)), index%64 == 0)
        if name != "normas contiguas" and index%5 == 0:
            for b in (a[:,0], a[:,1], a.sum(axis=1), np.full(len(a), np.max(abs(a)))):
                yield record(Case, name+" con carga", a, b, index%320 == 0)
    for name, a, b in multiple():
        yield record(Case, name, a, b, counts[name]%47 == 0)
        counts[name] += 1

    yield from colas.sample(Case,record)


MULTI_SEED = 511679


def multiple():
    """Perfiles de dependencia y empates después de más de una reflexión."""
    from scipy.linalg import hadamard
    rng = np.random.default_rng(MULTI_SEED)
    x, y = word(9216302312224011387), word(9216157443250706045)
    for n in (3,4,5,7,9):
        m = n+1
        for offset in (-2,-1,0,1):
            d = word(bits(float(m)*2.**972)+offset)
            a = np.zeros((m,n))
            a[0,0], a[1,1], a[2,1], a[3,2] = M, x, y, d
            for i in range(3,n):
                a[i+1,i] = M/(2*i)
            for _ in range(10):
                mat = a[rng.permutation(m)][:,rng.permutation(n)] * rng.choice([-1.,1.],n)
                yield "bloque extremo", mat, mat.sum(axis=1)
    for n in (3,4,5,7,8,9):
        for i in range(20):
            m = n+i%3
            a = rng.integers(-32,33,(m,n)).astype(float) + np.eye(m,n)*256
            b = rng.integers(-128,129,m).astype(float)
            yield "densa rectangular", a, b
    for n in (4,8):
        h = hadamard(n)
        for offset in (-1,0,1):
            d = word(bits(n*EPS)+offset)
            for _ in range(30):
                a = h[rng.permutation(n)][:,rng.permutation(n)] * rng.choice([-1.,1.],n)
                a[:,rng.integers(n)] *= d
                yield "Hadamard", a, np.zeros(n)
    for n in (3,4,5):
        for _ in range(50):
            a = rng.integers(-9,10,(n+1,n)).astype(float)
            a[:,2] = a[:,0]+a[:,1]
            yield "dependencia", a, np.zeros(n+1)
