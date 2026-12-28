"""Contraste independiente por enumeración, posiciones y escalas."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations, product

from text_inference import RESOLVED, SLOWER, UNRESOLVED, calibration, classify, distribution, evaluate, tails
from text_confirm import audit, compute, get_calibration, sequence
from text_measure import check
from text_tiebreak import controls


def orders(n):
    for outer in combinations(range(n), n//2):
        yield [1 if i in outer else -1 for i in range(n)]


def brute_scores(b):
    return Counter(sum(x*y for x, y in zip(b, order)) for order in orders(len(b)))


def score(values, z):
    x, y, w, v = values
    ends = x*v
    middle = y*w
    return z*(int(ends > middle) - int(ends < middle))


def direct(n, z, scale):
    # Eliminar la escala de los dos puestos asignados a C y probar
    # directamente todos los órdenes para los cuatro datos de cada bloque.
    raw = [[100+j, 100+j*j % 5, 101+2*j, 102+j] for j in range(n)]
    q, adjusted = [], []
    for order, values in zip(z, raw):
        x, y, w, v = values
        if order == 1:
            q.append(F(x*v, y*w))
            adjusted.append([x/scale, y, w, v/scale])
        else:
            q.append(F(y*w, x*v))
            adjusted.append([x, y/scale, w/scale, v])

    def total(allocation):
        return sum(score(values, order) for values, order in zip(adjusted, allocation))

    observed = total(z)
    alternatives = list(map(total, orders(n)))
    upper = sum(x >= observed for x in alternatives)
    lower = sum(x <= observed for x in alternatives)
    actual = tails(z, q, scale)
    check((actual["upper"], actual["lower"], actual["total"]) == (upper, lower, len(alternatives)),
          "Error al reasignar después de dividir por la escala")
    return actual["p_minus"]


def enumerate_small():
    cases, scales = 0, 0
    for n in (2, 4, 6, 8, 10):
        vectors = product((-1, 0, 1), repeat=n) if n <= 6 else (
            [1]*i + [-1]*j + [0]*(n-i-j) for i in range(n+1) for j in range(n-i+1))
        for vector in vectors:
            check(brute_scores(vector) == distribution(vector), f"Pesos incorrectos {vector}")
            cases += 1
    for n in (2, 4, 6):
        for z in orders(n):
            values = [direct(n, z, F(t, 100)) for t in (90, 99, 100, 101, 103, 120)]
            check(values == sorted(values, reverse=True), "La cola inferior no es monótona")
            scales += len(values)
    check((cases, scales) == (930, 168), "Enumeración incompleta")
    print(cases, "distribuciones y", scales, "contrastes de escala correctos")


def examples():
    controls()
    pairs = [(100, 103), (105, 100)] * 8
    h = calibration(pairs)["h"]
    check(h == calibration([(b, a) for a, b in pairs])["h"] == F(104, 100), "Calibración incorrecta")
    z = [1, -1] * 16

    def blocks(c, data):
        return [[c, x, y, c] if order == 1 else [x, c, c, y] for order, (x, y) in zip(z, data, strict=True)]

    def test(c, t):
        return evaluate(z, blocks(c, [(100, 100)] * 32), t, 6)

    check(test(100, F(1))["status"] == UNRESOLVED, "Sin ruido los empates no autorizan el cierre")
    tie = test(100, F(102, 100))
    check(tie["one"]["ties"] == 32 and tie["calibrated"]["lower"] == 1 and tie["status"] == RESOLVED,
          "Empate con margen observado")
    position = evaluate(z, [[104, 100, 100, 104]] * 32, F(1), 6)
    check(position["one"]["p_plus"] == position["one"]["p_minus"] == 1, "Efecto de posición")
    slow = test(104, h)
    check(slow["one"]["upper"] == 1 and slow["calibrated"]["p_minus"] == slow["calibrated"]["p_plus"] == 1,
          "Escala del 4 por ciento")
    check(test(104, F(108, 100))["status"] == SLOWER, "El ruido no compensa un aumento sostenido")
    crossed = [(100, 100), (100, 105), (105, 100), (100, 100)] * 8
    first = evaluate(z, blocks(104, crossed), h, 6)
    other = evaluate(z, blocks(104, [(b, a) for a, b in crossed]), h, 6)
    check(first["one"]["upper"] == 1 and first["one"] == other["one"] and first["status"] == other["status"]
          and [t["q"] for t in first["blocks"]] == [t["q"] for t in other["blocks"]], "Referencias cruzadas")
    reverse = evaluate([-x for x in z], blocks(104, crossed), h, 6)
    check(reverse["one"]["upper"] == first["one"]["lower"] and reverse["one"]["lower"] == first["one"]["upper"],
          "Las dos colas no se intercambian")
    for wins, count in ((22, 22720081), (24, 3640657), (26, 328257)):
        q = [F(11, 10)] * wins + [F(9, 10)] * (32-wins)
        one = tails(z, q, F(1))
        check(one["upper"] == count, f"Numerador incorrecto con {wins} signos positivos")
        for m, threshold in ((6, 24), (44, 26)):
            expected = SLOWER if wins >= threshold else UNRESOLVED
            check(classify(one, one, [F(11, 10)] * 2, m) == expected, "Corrección por familia")
            check(classify(one, one, [F(1), F(11, 10)], m) == UNRESOLVED, "Falta un orden")
    print("Calibración, empates, cruces, posición, inversión y familias de 6 y 44 verificadas")


def records():
    spec = dict(outer=list(range(0, 32, 2)), key="build-example", name="example", repeats=4,
                inputs={"measure": "entrada"}, reference="base")
    steps = list(sequence(spec))
    data = []
    for i, (stage, index, slot, role) in enumerate(steps):
        row = dict(name="example", repeats=4, read=100 + slot, fields=1, size=2, content="3")
        data.append(dict(stage=stage, index=index, slot=slot, role=role, pid=i+1, status=0, wall=1000,
                         key=spec["key"], stamp="plan", input="entrada", throttled=0, affinity=[4],
                         version="base" if role == "R" else "candidate", row=row))
    check(len(data) == 164, "Número de procesos incorrecto")
    aa = get_calibration(data)

    def validate(rows, control):
        audit(spec, steps, rows, "plan", 4, [1, 2, "3"])
        return compute(spec, rows, control, 6)

    validate(data, aa)
    bad = [data[:-1], data+[data[-1]], data[:4]+[data[3]]+data[5:]]
    for i, j in ((36, 37), (35, 36), (0, 2)):
        changed = deepcopy(data)
        changed[i], changed[j] = changed[j], changed[i]
        bad.append(changed)
    for field in ("stamp", "input", "version"):
        changed = deepcopy(data)
        changed[37][field] = "alterado"
        bad.append(changed)
    for field in ("read", "repeats", "size"):
        changed = deepcopy(data)
        changed[37]["row"][field] = 0
        bad.append(changed)
    for traces, expected in [*((rows, aa) for rows in bad), (data, dict(aa, h=2))]:
        try:
            validate(traces, expected)
        except ValueError:
            continue
        raise ValueError("Se aceptó una alteración de las muestras")
    data[36]["throttled"] = 1
    check(validate(data, aa)["status"] == UNRESOLVED, "Se aceptó una ejecución con cuota limitada")
    print(len(bad)+1, "registros alterados rechazados. Ejecución con cuota limitada pendiente")


if __name__ == "__main__":
    examples()
    enumerate_small()
    records()
