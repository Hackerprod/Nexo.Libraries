"""Prueba de los signos y remuestreo empírico, por parejas o bloques AB/BA."""
from collections import Counter, defaultdict
from fractions import Fraction
from functools import cache
import math
import random
from statistics import median

# Se elige n por cálculo exacto. Se valida por Monte Carlo independiente.
SEED = 20261231
SIMULATIONS = 16384
CEILING = 500
GRID = tuple(range(20, CEILING + 1, 2))
GOAL = .82
DELTAS = dict(regression=math.log(1.05), exclusion=-math.log(1.05), gain=math.log(.95), null=0.)


@cache
def rank(n):
    # Puestos k, n+1-k en notación con origen uno.
    cumulative = 0
    for k in range(n + 1):
        p = cumulative + math.comb(n, k)
        if 40 * p > 2 ** n:
            return k, 1 - 2 * cumulative / (2 ** n)
        cumulative = p
    raise AssertionError(n)


def interval(values):
    sorted_values = sorted(values)
    k, coverage = rank(len(values))
    assert k > 0
    return sorted_values[k-1], sorted_values[-k], coverage


def sign_p(values):
    low = sum(r < 1 for r in values)
    high = sum(r > 1 for r in values)
    used = low + high
    tail = sum(math.comb(used, k) for k in range(min(low, high) + 1))
    return min(1., 2 * tail / (2 ** used))


def binomial(n, p):
    """Cola favorable y potencia bilateral para signos independientes sin empates."""
    k = rank(n)[0]
    favorable = sum(math.comb(n, i) * (1-p)**i * p**(n-i) for i in range(k))
    opposite = sum(math.comb(n, i) * p**i * (1-p)**(n-i) for i in range(k))
    return favorable, favorable + opposite


def shifts(ratios, scenario):
    # Orientar hacia el signo compatible con el desplazamiento elegido.
    logs = [math.log(r) for r in ratios]
    center = median(logs)
    delta = DELTAS[scenario]
    effect = [(x - center + delta) * (-1 if delta < 0 else 1) for x in logs]
    # Tolerancia solo para la cancelación numérica de logaritmos en el modelo.
    return tuple(int(x > 1e-14) - int(x < -1e-14) for x in effect)


def blocks(flags, width):
    # La unidad de cuatro rondas se forma por dos bloques AB/BA contiguos.
    # Se usan los cinco inicios circulares, sin perder las dos últimas rondas.
    assert width in (1, 2, 4) and len(flags) % 2 == 0
    result = []
    for i in range(0, len(flags), min(2, width)):
        part = (flags + flags)[i:i+width]
        result.append((part.count(1), part.count(-1)))
    return tuple(sorted(result))


def powers(distribution, total, n):
    # El intervalo conserva todos los empates. El contraste complementario los retira.
    favor = other = conditional = opposite = 0
    threshold = n - rank(n)[0]
    for (positive, negative), weight in distribution.items():
        if positive > threshold:
            favor += weight
        elif negative > threshold:
            other += weight
        k = rank(positive + negative)[0]
        if negative < k:
            conditional += weight
        elif positive < k:
            opposite += weight
    return favor / total, (favor + other) / total, conditional / total, (conditional + opposite) / total


@cache
def polynomial(group, width, ceiling=CEILING):
    """Coeficientes de la potencia del polinomio empírico. Pesos enteros exactos."""
    assert width in (1, 2)
    weights = Counter(group)
    # Si no hay empates se reduce a un solo índice de signos favorables.
    complete = all(a + b == width for a, b in weights)
    dist = [1]
    joint = {(0, 0): 1}
    total = 1
    curve = {}
    for n in range(width, ceiling+1, width):
        total *= len(group)
        if complete:
            enlarged = [0] * (n + 1)
            for (a, _), weight in weights.items():
                for k, count in enumerate(dist):
                    enlarged[k+a] += count * weight
            dist = enlarged
            if n % 2 == 0:
                k = rank(n)[0]
                favors, other = sum(dist[n-k+1:]), sum(dist[:k])
                curve[n] = (favors / total, (favors + other) / total) * 2
        else:
            after = defaultdict(int)
            for (a, b), weight in weights.items():
                for (positive, negative), count in joint.items():
                    after[positive+a, negative+b] += count * weight
            joint = after
            if n % 2 == 0:
                curve[n] = powers(joint, total, n)
    return curve


def curves(flags, ceiling=CEILING):
    return tuple(polynomial(blocks(flags, w), w, ceiling) for w in (1, 2))


@cache
def circular(n, group, extra):
    """Distribución exacta con bloques circulares de cuatro y una cola de dos si hace falta."""
    weights = Counter(group)
    dist = {(0, 0): 1}
    total = 1
    for choices in [weights] * (n // 4) + ([Counter(extra)] if extra else []):
        after = defaultdict(int)
        for (a, b), weight in choices.items():
            for (positive, negative), count in dist.items():
                after[positive+a, negative+b] += count * weight
        dist = after
        total *= sum(choices.values())
    return powers(dist, total, n)


def four_rounds(flags, n):
    assert n % 2 == 0
    return circular(n, blocks(flags, 4), blocks(flags, 2) if n % 4 else ())


def upper_bound_size(flags):
    # Cota superior para el n necesario cuando existe sesgo hacia el signo previsto.
    # Cada bloque de dos aporta de -2 a 2. Usar Hoeffding en ambas colas.
    margin = 2 * flags.count(1) / len(flags) - 1
    if margin <= 0:
        return None
    a = math.sqrt(2*math.log(40))
    b = math.sqrt(4*math.log(1 / (1-GOAL)))
    return 2 * math.ceil(((a+b)/margin)**2 / 2)


def confidence(successes):
    # Intervalo bilateral de Wilson al 95 %, condicionado al piloto.
    n = SIMULATIONS
    z = 1.959963984540054
    p = successes/n
    denominator = 1 + z*z/n
    center = (p + z*z/(2*n))/denominator
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))/denominator
    return p, math.sqrt(p*(1-p)/n), max(0., center-half), min(1., center+half)


def draw_function(rng, group, size):
    # Conteos multinomiales por categoría de bloque mediante binomiales condicionales.
    # Da la misma distribución que sortear con reemplazo los bloques completos.
    bins = list(Counter(group).items())
    items = []
    left = len(group)
    for (positive, negative), count in bins[:-1]:
        items.append((positive, negative, count / left))
        left -= count
    last_p, last_n = bins[-1][0]
    def draw():
        positive = negative = 0
        pending = size
        for p, n, chance in items:
            take = rng.binomialvariate(pending, chance)
            positive += take*p
            negative += take*n
            pending -= take
        return positive + pending*last_p, negative + pending*last_n
    return draw


@cache
def simulate(n, width, group, extra):
    rng = random.Random(SEED)
    draw = draw_function(rng, group, n//width)
    tail = draw_function(rng, extra, 1) if extra else None
    favorite = opposite = conditional = other = 0
    threshold = n - rank(n)[0]
    for _ in range(SIMULATIONS):
        positive, negative = draw()
        if tail:
            a, b = tail()
            positive += a
            negative += b
        if positive > threshold:
            favorite += 1
        elif negative > threshold:
            opposite += 1
        cutoff = rank(positive + negative)[0]
        if negative < cutoff:
            conditional += 1
        elif positive < cutoff:
            other += 1
    return favorite, favorite + opposite, conditional, conditional + other


def monte_carlo(flags, n, width):
    assert n % 2 == 0
    extra = blocks(flags, 2) if n % width else ()
    return simulate(n, width, blocks(flags, width), extra)


def stats(values):
    mid = median(values)
    return mid, median(abs(x - mid) for x in values)


def diagnose(ratios, first, *, power=True):
    assert len(ratios) == len(first) and first.count(True) == first.count(False)
    ab, ab_mad = stats([r for r, flag in zip(ratios, first) if flag])
    ba, ba_mad = stats([r for r, flag in zip(ratios, first) if not flag])
    lo, hi, coverage = interval(ratios)
    mid, mad = stats(ratios)
    reasons = []
    if lo <= Fraction(21, 20) <= hi:
        reasons.append("threshold")
    if lo > 1:
        reasons.append("slower")
    order_factor = max(ab, ba) / min(ab, ba)
    if order_factor >= Fraction(21, 20):
        reasons.append("order")
    if mid <= Fraction(19, 20) and hi < 1:
        reasons.append("gain")
    n = len(ratios)
    if n - ratios.count(1) < 6:
        reasons.append("ties")
    # La selección conjunta de tamaños, incluido LangArena, se hace en design.py.
    return dict(n=n, ties=ratios.count(1), n_sign=n-ratios.count(1), median=mid, mad=mad,
                lo=lo, hi=hi, coverage=coverage, sign_p=sign_p(ratios),
                ab=ab, ab_mad=ab_mad, ba=ba, ba_mad=ba_mad, order_factor=order_factor,
                plan=power, reasons=" ".join(reasons))


if __name__ == "__main__":
    assert rank(10) == (2, .978515625)
    assert rank(20)[0] == 6
    assert rank(5)[0] == 0
    assert sign_p([1.] * 10) == 1
    assert sign_p([1.] * 7 + [2.] * 3) == .25
    signs = (1,)*8 + (-1,)*2
    individual, paired = curves(signs, 20)
    for n, value in ((10, .375814), (20, .804208)):
        assert abs(individual[n][1] - value) < 1e-6
        assert abs(individual[n][1] - binomial(n, .8)[1]) < 1e-12
    tied = curves((0, 0) + signs, 10)[0]
    assert tied[10][1] < individual[10][1]
    ambiguous = shifts([1/1.05, 1.05] * 5, "exclusion")
    assert ambiguous == (1, 0) * 5 and upper_bound_size(ambiguous) is None
    single, pair = curves(ambiguous, 20)
    assert pair[20] == (0., 0., 1., 1.)
    assert abs(single[20][0] - .020695) < 1e-6 and abs(single[20][2] - .979305) < 1e-6
    dependence = shifts([.99]*5 + [1.01]*5, "null")
    assert curves(dependence, 10)[1][10][1] == .07168
    print("Signos y potencia comprobados para tamaños 10 y 20")
