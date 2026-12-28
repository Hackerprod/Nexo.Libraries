"""D1–D5. Oráculos de fracciones exactas para los extremos de representación."""
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
import math
import struct
import sys

import numpy as np

EPS = 2.**-52
S = math.ulp(0.)
N = sys.float_info.min
M = sys.float_info.max
LD = np.longdouble
LIMIT = Fraction(M) + Fraction(2**970)
LOWER = Fraction(M) - Fraction(2**970)
OUT = "Error.OutOfRange"


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", float(x)))[0]


def word(x):
    return struct.unpack("<d", struct.pack("<Q", int(x)))[0]


def rounded(x):
    try:
        return float(x)
    except OverflowError:
        return math.copysign(math.inf, -1 if x < 0 else 1)


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def root(square):
    """Estimación decimal, con decisión de redondeo por puntos medios racionales."""
    if square >= LIMIT**2:
        return math.inf
    if not square:
        return 0.
    with localcontext() as ctx:
        ctx.prec = 100
        r = min(float((Decimal(square.numerator) / Decimal(square.denominator)).sqrt()), M)
    if r:
        middle = (Fraction(r) + Fraction(math.nextafter(r, 0.))) / 2
        if square < middle**2 or (square == middle**2 and bits(r) % 2):
            return math.nextafter(r, 0.)
    if r < M:
        middle = (Fraction(r) + Fraction(math.nextafter(r, math.inf))) / 2
        if square > middle**2 or (square == middle**2 and bits(r) % 2):
            return math.nextafter(r, math.inf)
    return r


def dot(x, y):
    return sum((u*v for u, v in zip(x, y)), Fraction(0))


def det_reference(a):
    # Cada fila y cada columna tiene una entrada no nula. Contar las
    # inversiones da el signo sin imitar el proceso de pivoteo de LU.
    p = [int(np.flatnonzero(row)[0]) for row in a]
    require(sorted(p) == list(range(len(a))) and np.count_nonzero(a) == len(a), "permutación")
    odd = sum(i > j for k, i in enumerate(p) for j in p[k+1:]) % 2
    product = math.prod(Fraction(float(row[j])) for row, j in zip(a, p))
    value = rounded(-product if odd else product)
    side = abs(product)*2 - Fraction(S)
    return dict(determinante=str(bits(value)) if value and math.isfinite(value) else OUT,
                respecto_a_s_medios="menor" if side < 0 else "mayor" if side > 0 else "igual",
                permutación_impar=bool(odd))


def qr_reference(a, b):
    # Una o dos columnas. Las expresiones analíticas de rango y ajuste
    # se calculan con fracciones sin ninguna operación F64 intermedia.
    m, n = a.shape
    x = [[Fraction(float(v)) for v in col] for col in a.T]
    y = [Fraction(float(v)) for v in b]
    squares = [dot(col, col) for col in x]
    if any(z >= LIMIT**2 for z in squares):
        return dict(qr=OUT, ajuste=OUT)
    p = sorted(range(n), key=lambda j: -squares[j])
    g = squares[p[0]]
    rank = int(bool(g))
    rhs = [dot(col, y) for col in x]
    if n == 2:
        cross = dot(x[0], x[1])
        determinant = squares[0]*squares[1] - cross**2
        rank += int(determinant > (Fraction(m*EPS)*g)**2)
    expected = dict(qr="Ok", rango=rank, orden=p, primera_norma=str(bits(root(g))))
    if rank < n:
        return dict(**expected, ajuste=f"Error.RankDeficient({rank})")
    if n == 1:
        solution = [rhs[0]/g]
    else:
        solution = [(squares[1-i]*rhs[i] - cross*rhs[1-i])/determinant for i in range(2)]
    residual = [dot(row, solution) - v for row, v in zip(zip(*x), y)]
    length = root(dot(residual, residual))
    result = [rounded(v) for v in solution]
    if not math.isfinite(length) or any(not math.isfinite(r) or (not r and z)
                                        for r, z in zip(result, solution)):
        return dict(**expected, ajuste=OUT)
    return dict(**expected, ajuste="Fit", solución=[str(bits(z)) for z in result],
                residuo=str(bits(length)))


def norm_case(Case, values):
    vector = np.array(values, dtype=float)
    square = sum(Fraction(float(v))**2 for v in vector)
    expected = qr_reference(vector[:, None], vector)
    expected.update(norma=str(bits(root(square))), empate_inferior=square == LOWER**2,
                    empate_superior=square == LIMIT**2)
    return Case(20, len(vector), 1, 0, (vector,), "extremos", expected, True)


def cases(Case):
    def qr(a, b, exact=False):
        a = np.asarray(a, dtype=float)
        b = np.asarray(b, dtype=float)
        return Case(18, *a.shape, int(exact), (a, b), "extremos", qr_reference(a, b), True)

    # Cambiar por separado la escala de la matriz y la del segundo miembro.
    for h in (S, 2*S, 3*S, 7*S, 31*S, 2.**-1050, N-S, N, 2*N, 2.**-900,
              2.**-600, 1., 2.**600, 2.**900, 2.**1019):
        for a, b in (([1, 1], [0, 2]), ([-1, -1], [2, 0]), ([-1, 1], [3, 1]),
                     ([-1, 0, 1], [-1, 2, 3]), ([1, 2, -3, 2], [3, 1, 2, 4])):
            yield qr(np.asarray(a)[:, None]*h, np.asarray(b)*h)
        for scale in (2., 8.):
            yield qr(np.array([[1., 0.], [1., scale], [1., scale*2.]])*h,
                     np.array([1., 2., 2.])*h)
        yield qr([[h, 2*h], [h, 2*h]], [h, -h])
    for a, b in ((S, 2*S), (S, N), (N, S), (N, 1.), (1., S), (1., N),
                 (1., 2.**1020), (2.**600, 2.**-400), (2.**-600, 2.**400)):
        yield qr([[a], [a]], [0., 2*b])
    for a, b in ((2.**1023, 2.**-1000), (2.**1023, 1.), (2.**1023, 0.),
                 (S, 2.), (2., S), (2., 2*S), (2., 3*S), (-2., 3*S)):
        yield qr([[a]], [b], True)
    for v in (S, -S, N, -N):
        for axis in ([[1.], [0.]], [[0.], [1.]]):
            yield qr(axis, [M, v], True)
            yield qr(axis, [v, M], True)
    for x, y in ((S, M), (N, 1.), (2.**-600, 2.**600), (S, S), (0., 0.)):
        yield qr([[x, 0.], [0., y]], [x, y], True)

    def determinant(values, permute):
        a = np.diag(values)
        if permute:
            a = np.roll(a, 1, axis=0)
        n = len(a)
        return Case(19, n, n, 0, (a,), "extremos", det_reference(a), n <= 4)

    # Dos pivotes alrededor de s/2 y de 2^1024. La malla contiene el
    # ejemplo de D, el empate y los dos vecinos. Probar ambos signos.
    for e0, e1 in ((-537, -538), (512, 512)):
        for i in range(-2, 3):
            for j in range(-2, 3):
                a, b = word(bits(2.**e0) + i), word(bits(2.**e1) + j)
                for sign in (1., -1.):
                    for permute in (False, True):
                        yield determinant([sign*a, b], permute)
    for odd in range(1, 18, 2):
        for sign in (1., -1.):
            yield determinant([sign*odd*2.**-537, 2.**-538], True)
    # El redondeo del producto de más de dos mantisas también es único.
    for count in (3, 4, 8, 16):
        for total in (-1075, -1074, -1073, -1030, -1023, -1022, 1023, 1024):
            e, remainder = divmod(total, count)
            for side in (-1, 0, 1):
                values = [word(bits(2.**(e + int(i < remainder))) + side*(1 + i%3))
                          for i in range(count)]
                values[-1] *= -1
                yield determinant(values, True)

    x = word(9216302312224011387)
    for i in range(-4, 5):
        y = word(9216157443250706045 + i)
        for padding in ([], [0.], [0., 0.]):
            yield norm_case(Case, [x, y, *padding])
            yield norm_case(Case, [-y, -x, *padding])
    for pair in ([M, M], [M, S], [-M, 0.], [M, N], [M, M*EPS], [M, 2.**998]):
        yield norm_case(Case, pair)
    # Los triples son enteros en unidades de 2^970. Una cuarta componente
    # s cambia el desempate inferior aunque su cuadrado solo aporte 2^-2148.
    u = (2**54 - 1)//3
    for triple, target in (([u, 2*u, 2*u], LIMIT),
                           ([8460306050964437, 13453722033422664, 8481694325418636], LOWER)):
        a, b, c = [v*2.**970 for v in triple]
        require(sum(Fraction(z)**2 for z in (a, b, c)) == target**2, "empate de norma")
        for i in (-1, 0, 1):
            y = word(bits(a)+i)
            yield norm_case(Case, [y, b, c])
            yield norm_case(Case, [-c, y, -b, S])
    # Pares distribuidos por el arco de la circunferencia de radio límite.
    for i in range(1, 32):
        x = i*2.**1019
        y = root(LIMIT**2-Fraction(x)**2)
        for step in (-1, 0, 1):
            yield norm_case(Case, [x, word(bits(y)+step)])


def validate(c, reader, verdict):
    ref = c.expected
    if c.op == 19:
        require(reader.pop() == ref["determinante"], "bits o rechazo del determinante")
        return
    if c.op == 20:
        b, = c.inputs
        a = b[:, None]
        expected = word(ref["norma"])
        fixed, numeric = reader.integer(), reader.integer()
        require(fixed == numeric, "normas fija y dinámica")
        if not math.isfinite(expected) or expected == M or ref["empate_inferior"]:
            require(fixed == bits(expected), "clasificación o empate de norma")
        else:
            verdict.bound("D3 norma relativa", abs(LD(word(fixed))-LD(expected))/LD(expected), 16*EPS)
    else:
        a, b = c.inputs
    if ref["qr"] == OUT:
        require(reader.pop() == reader.pop() == OUT, "desbordamiento de columna y ajuste")
        return
    m, n = a.shape
    require(reader.integer() == ref["rango"], "rango relativo en escala original")
    p = reader.permutation(n)
    require(p == ref["orden"], "pivote por norma original")
    q, r = reader.array(m, n), reader.array(n, n)
    require(np.all(np.tril(r, -1) == 0.), "triangular superior")
    require(bits(abs(r[0,0])) == int(ref["primera_norma"]), "primera norma de R por bits")
    a, b = a.astype(LD), b.astype(LD)
    tol = 128*m*EPS

    def infnorm(x):
        return np.max(np.sum(abs(x), axis=1))

    verdict.bound("QR extremo ortogonalidad", infnorm(q.T @ q - np.eye(n)), tol)
    # R se exporta en la malla F64, con hasta s/2 por entrada subnormal.
    verdict.bound("QR extremo reconstrucción", infnorm(q @ r - a[:, p]),
                  tol*infnorm(a) + LD(S)*n/2)
    for column, target in ref.get("direcciones", {}).items():
        j = int(column)
        d = LD(word(target["diagonal"]))
        unit = np.array([word(v) for v in target["unitario"]], dtype=LD)
        require(r[j,j] != 0., "diagonal de cola perdida")
        verdict.bound("D5 dirección de Q", np.max(abs(np.sign(r[j,j])*q[:,j]-unit)), tol)
        require(abs(r[j,j]) == d, "redondeo de diagonal de cola")
        verdict.bound("D5 diagonal de R", abs(abs(r[j,j])-d)/d, tol)
    first = reader.position
    for _ in range(2):
        require(reader.pop() == ref["ajuste"], "resultado tipado del ajuste")
        if ref["ajuste"] != "Fit":
            continue
        actual = [reader.pop() for i in range(n)]
        residual = reader.pop()
        if c.k == 1:
            require(actual == ref["solución"] and residual == ref["residuo"], "ajuste axial por bits")
        solution = np.array([word(z) for z in ref["solución"]], dtype=LD)
        for v, w in zip(actual, solution):
            x = LD(word(v))
            require(x != 0. or w == 0., "componente perdida")
            verdict.bound("QR extremo solución", abs(x-w), max(2*LD(S), tol*abs(w)))
        scale = np.sqrt(np.sum(a*a)*np.sum(solution*solution)) + np.sqrt(np.sum(b*b))
        verdict.bound("QR extremo residuo", abs(LD(word(residual))-LD(word(ref["residuo"]))),
                      2*tol*scale + LD(S)/2)
    mid = (first+reader.position)//2
    require(reader.stream[first:mid] == reader.stream[mid:reader.position], "interfaces de ajuste")


def summary(cases):
    d4 = [c.expected for c in cases if c.op == 21 and "revisión" not in c.expected]
    d5 = [c.expected for c in cases if c.op == 21 and c.expected.get("revisión") == "D5"]
    return {
        "D4 familias": Counter(e["familia"] for e in d4),
        "D4 ajustes": Counter(e["ajuste"] for e in d4),
        "D5 familias": Counter(e["familia"] for e in d5),
        "D5 ajustes": Counter(e["ajuste"] for e in d5),
        "D5 direcciones": sum(len(e.get("direcciones",{})) for e in d5),
        "D1 ajustes": Counter(c.expected["ajuste"] for c in cases if c.op == 18),
        "D2 respecto a s/2": Counter(c.expected["respecto_a_s_medios"] for c in cases if c.op == 19),
        "D2 resultados": Counter("OutOfRange" if c.expected["determinante"] == OUT else "bits"
                                 for c in cases if c.op == 19),
        "D3 normas": Counter("infinito" if c.expected["qr"] == OUT else "finita"
                             for c in cases if c.op == 20),
    }


SAMPLE_SEED = 20261230


def sample(Case):
    """Mil matrices o vectores por familia, independientes de la malla fija."""
    import random
    rng = random.Random(SAMPLE_SEED)
    for _ in range(1000):
        n = rng.choice([2, 3, 4, 7, 8, 15, 16, 32])
        target = rng.choice([Fraction(S)*(2*rng.randint(0, 65)+1)/2, Fraction(S)/2, LIMIT])
        leading = target.numerator.bit_length() - target.denominator.bit_length()
        e = round(leading/n - 0.5)
        values = [math.ldexp(1+rng.random(), e) for j in range(n-1)]
        last = float(target/math.prod(Fraction(z) for z in values))
        values.append(word(bits(last)+rng.randint(-1, 1)))
        signed = [v*rng.choice([-1, 1]) for v in values]
        rng.shuffle(signed)
        a = np.diag(signed)[rng.sample(range(n), n)]
        yield Case(19, n, n, 0, (a,), "extremos", det_reference(a), n <= 4)
    for _ in range(1000):
        m = rng.choice([2, 3, 4])
        values = [rng.uniform(-0.49999, 0.49999)*M for j in range(m-1)]
        target = rng.choice([LIMIT, LOWER])
        last = root(target**2 - sum(Fraction(z)**2 for z in values))
        values.append(word(bits(last)+rng.randint(-1, 1)))
        rng.shuffle(values)
        yield norm_case(Case, values)
    for _ in range(1000):
        m = rng.randint(2, 16)
        scale = rng.choice([1, 2, 3, 5, 7, 11, 1024, 100000, 2**48])*S
        a = np.array([rng.randint(-32, 32)*scale for j in range(m)])[:, None]
        b = np.array([rng.randint(-32, 32)*scale for j in range(m)])
        yield Case(18, m, 1, 0, (a, b), "extremos", qr_reference(a, b), m <= 4)
