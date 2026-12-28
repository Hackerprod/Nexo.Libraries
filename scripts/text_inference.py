"""Contraste equilibrado de la confirmación. Decidir siempre con fracciones."""
from collections import Counter
from fractions import Fraction
from math import comb, sqrt
from statistics import median, quantiles

from text_measure import check

UNIT = Fraction(1)
LIMIT = Fraction(1, 20)
UNRESOLVED = "pendiente"
SLOWER = "deterioro confirmado"
RESOLVED = "sin exceso a la resolución medida"


def spread(values):
    ordered = sorted(values)
    return [ordered[0], *quantiles(ordered, method="inclusive"), ordered[-1]]


def calibration(pairs):
    check(len(pairs) == 16 and all(min(a, b) > 0 for a, b in pairs), "Calibración incompleta")
    ordered = [Fraction(b, a) for a, b in pairs]
    ratios = [max(q, 1/q) for q in ordered]
    return dict(times=pairs, signed=ordered, ratios=ratios, signed_spread=spread(ordered),
                spread=spread(ratios), h=median(ratios))


def distribution(values):
    """Contar los órdenes posibles por multiplicidad, incluidos los empates."""
    n = len(values)
    counts = Counter(values)
    positive, negative, zero = (counts[k] for k in (1, -1, 0))
    check(n and n % 2 == 0 and positive + negative + zero == n, "Signos inválidos")
    result = Counter()
    for i in range(positive + 1):
        for j in range(negative + 1):
            k = n//2 - i - j
            if 0 <= k <= zero:
                score = 2*(i-j) - (positive-negative)
                result[score] += comb(positive, i) * comb(negative, j) * comb(zero, k)
    check(sum(result.values()) == comb(n, n//2), "Distribución incompleta")
    return result


def tails(orders, products, scale):
    n = len(orders)
    check(n == len(products) and orders.count(1) == orders.count(-1) == n//2, "Órdenes no equilibrados")
    signs = [int(q > scale**2) - int(q < scale**2) for q in products]
    fixed = [z * s for z, s in zip(orders, signs, strict=True)]
    scores = distribution(fixed)
    total = sum(scores.values())
    observed = sum(signs)
    upper = sum(count for value, count in scores.items() if value >= observed)
    lower = sum(count for value, count in scores.items() if value <= observed)
    check(n != 32 or total == 601080390, "Denominador incorrecto")
    return dict(scale=scale, signs=signs, b=fixed, ties=signs.count(0), T=observed, upper=upper,
                lower=lower, total=total, p_plus=Fraction(upper, total), p_minus=Fraction(lower, total))


def classify(one, calibrated, centers, m):
    check(m > 0 and len(centers) == 2, "Falta la familia o un orden")
    if one["p_plus"] <= LIMIT / m and min(centers) > 1:
        return SLOWER
    if one["p_plus"] <= LIMIT:
        return UNRESOLVED
    if calibrated["p_minus"] <= LIMIT and max(centers) < calibrated["scale"]**2:
        return RESOLVED
    return UNRESOLVED


def evaluate(orders, times, h, m):
    check(len(orders) == len(times) == 32 and h >= 1, "Bloques incompletos o escala inválida")
    products, data = [], []
    for z, block in zip(orders, times, strict=True):
        check(len(block) == 4 and min(block) > 0, "Bloque incompleto o tiempo no positivo")
        x, y, w, v = block
        c1, c2, r1, r2 = (x, v, y, w) if z == 1 else (y, w, x, v)
        product = Fraction(c1*c2, r1*r2)
        products.append(product)
        data.append(dict(z=z, times=block, c1=c1, c2=c2, r1=r1, r2=r2, q=product, ratio=sqrt(product)))
    one, calibrated = (tails(orders, products, t) for t in (UNIT, h))
    groups = {}
    for key, z in (("all", 0), ("outer", 1), ("inner", -1)):
        group = [item for item in data if not z or item["z"] == z]
        q = [r["q"] for r in group]
        ratios = [r["ratio"] for r in group]
        groups[key] = dict(products=spread(q), ratios=spread(ratios), change=median(ratios)-1,
                           above=sum(x > 1 for x in q), below=sum(x < 1 for x in q), equal=q.count(UNIT),
                           reference=spread(Fraction(r["r2"], r["r1"]) for r in group),
                           candidate=spread(Fraction(r["c2"], r["c1"]) for r in group),
                           positions=[spread(r["times"][i] for r in group) for i in range(4)])
    centers = [groups[key]["products"][2] for key in ("outer", "inner")]
    return dict(one=one, calibrated=calibrated, blocks=data, groups=groups, m=m,
                status=classify(one, calibrated, centers, m))
