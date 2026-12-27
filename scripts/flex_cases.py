"""Entradas compartidas, sin resultados precalculados. Un comando por línea.

'items' inicia una lista. 'item' la amplía. Cada 'resolve' usa la misma
lista hasta el siguiente 'items'. El segundo campo de las consultas es el
identificador que se comprueba en todas sus filas de salida.
"""
import argparse
import itertools
import math
import random
import struct


def f32(x):
    return struct.unpack("!f", struct.pack("!f", x))[0]


def neighbor(x, direction):
    """Un paso IEEE 754 desde un F32 positivo."""
    bits = struct.unpack("!I", struct.pack("!f", x))[0]
    return struct.unpack("!f", struct.pack("!I", bits + direction))[0]


def token(x):
    if isinstance(x, str):
        return x
    if x is None:
        return "_"  # None se distingue de Some(NaN) en Nexo.
    return format(f32(x), ".9g")


def emit(*fields):
    print(*(token(x) for x in fields))


def basis(kind="auto", specified=None, content=0, resolved=None, definite=False):
    return kind, specified, content, resolved, definite


def minimum(content=0, specified=None, transferred=None, maximum=None, scroll=False):
    return scroll, content, specified, transferred, maximum


def item(base, grow=0, shrink=1, lo=0, hi=None, *, margins=0, decoration=0, auto=minimum()):
    if not isinstance(base, tuple):
        base = basis("length", resolved=base, definite=True)
    return *base, lo, *auto, hi, margins, grow, shrink, decoration


def resolve(name, items, available, *, wrap=False, gap=0):
    emit("items")
    for entry in items:
        emit("item", *entry)
    if isinstance(available, tuple):
        for number, size in enumerate(available):
            emit("resolve", f"{name}-{number}", size, gap, wrap)
    else:
        emit("resolve", name, available, gap, wrap)


def scalar_cases():
    for name, seed in [
        ("auto", basis("auto", 75, 20)),
        ("absent", basis("auto", None, 20)),
        ("content", basis("content", 75, 20)),
        ("length", basis("length", None, 20, 40, True)),
        ("indefinite", basis("length", None, 20)),
        ("provisional", basis("length", None, 20, 80, False)),
        ("unknown", basis("unknown", 75, 20, 40, True)),
    ]:
        emit("new", f"new-{name}", *seed)
        emit("base", f"base-{name}", *seed)
    for name, m in [
        ("specified", minimum(80, 50, None, 70)),
        ("transferred", minimum(80, None, 60)),
        ("scroll", minimum(80, 50, 60, 70, True)),
        ("maximum", minimum(80, 60, 50, 40)),
        ("negative", minimum(-20)),
        ("negative-suggestion", minimum(80, 60, -20, 40)),
    ]:
        emit("minimum", f"minimum-{name}", *m)

    # Consultas directas de test_flex_inflexible_intrinsic_pure.cpp.
    def hypothetical(name, size, lo=None, hi=None, decoration=0, auto=minimum()):
        emit("hypothetical", f"intrinsic-{name}", size,
             *item(basis(), lo=lo, hi=hi, auto=auto, decoration=decoration))

    hypothetical("min", 50, 70, 80)
    hypothetical("min-over-max", 50, 70, 40)
    hypothetical("floor", 0, 0, 40, 24)
    hypothetical("capped", 20, auto=minimum(100, 70, None, 60))
    scroll = minimum(100, 70, None, 60, True)
    hypothetical("scroll", 20, auto=scroll)
    for invalid in (math.nan, math.inf, -math.inf):
        hypothetical(f"base-{invalid}", invalid, hi=10, auto=scroll)
    hypothetical("content-inf", 20, hi=10, auto=minimum(math.inf, 70, None, 60, True))
    hypothetical("decoration-inf", 20, hi=10, decoration=math.inf,
                 auto=minimum(0, 70, None, 60, True))
    hypothetical("negative", -5, -6, -10, -2)
    hypothetical("negative-zero", -0.0, -0.0, -0.0, -0.0)


def original_cases():
    # main de test_flex_resolver.cpp.
    resolve("grow", [item(50, 1)] * 2, 200)
    resolve("partial-grow", [item(50, .25)] * 2, 200)
    resolve("weighted", [item(100), item(200)], 150)
    resolve("automatic-zero", [item(0, 1, lo=None, auto=minimum(x)) for x in (100, 70)], 150)
    resolve("redistribute-min", [item(100, lo=80), item(100)], 100)
    resolve("redistribute-max", [item(50, 1, hi=60), item(50, 1)], 200)
    resolve("exact-wrap", [item(60, hi=30), item(70), item(40)], 100, wrap=True)
    resolve("zero-available", [item(20)] * 2, 0)
    negative = [item(28), item(28, margins=-8)]
    resolve("negative-margin", negative, (48, 40))
    resolve("negative-wrap", [*negative, item(28)], 48, wrap=True)
    resolve("positive-margin", [item(28), item(28, margins=4)], 60)

    # test_fractional_contract.
    quarter = item(100, 0, .25)
    pair = [quarter] * 2
    resolve("partial-equal", pair, 100)
    resolve("partial-weighted", [quarter, item(200, 0, .25)], 150)
    resolve("single-partial", [item(550, 0, .9)], 50)
    resolve("two-partial", [item(75, 0, .25)] * 2, 50)
    resolve("freeze-after", [item(100, 0, .25, 90), quarter], 100)
    resolve("freeze-before", [item(50, 0, 1, 100), quarter], 100)
    resolve("zero-grow", [item(100, hi=50), item(50, .5)], 200)
    resolve("zero-base", [item(0, 0, .25), quarter], 50)
    for shrink in (0, .5, .75):
        resolve(f"shrink-sum-{shrink}", [item(100, 0, shrink)] * 2, 100)
    resolve("different-partial", [quarter, item(100, 0, .5)], 100)
    resolve("zero-factor", [item(0, 0, 0), quarter], 50)
    resolve("zero-weights", [item(0, 0, .25, margins=50)] * 2, 50)
    resolve("tiny-grow", [item(0, .00005)] * 2, 20000)
    resolve("tiny-shrink", [item(10000000, 0, .00005)] * 2, 0)
    resolve("no-deficit", pair, (200, 250))
    resolve("positive-freeze", [item(100, 1, hi=50), item(50, .5)], 200)
    resolve("min-over-max", [item(100, 0, .25, 90, 80), quarter], 100)
    resolve("three-shrink", [item(100, 0, .5, lo) for lo in (90, 60, 0)], 180)
    resolve("three-grow", [item(0, .5, hi=hi) for hi in (10, 45, None)], 120)
    resolve("opposite", [item(100, lo=90), item(100, hi=40), item(100)], 150)
    resolve("cancelled", [item(100, lo=60), item(100, hi=40), item(100)], 150)
    resolve("partial-gap", pair, 100, gap=20)
    resolve("partial-margin", [quarter, item(100, 0, .25, margins=-20)], 100)
    resolve("wrap-shrink", [item(200, 0, .25), item(300, 0, .5)], 100, wrap=True, gap=20)
    resolve("wrap-grow", [item(40, .25)] * 3, 100, wrap=True)
    resolve("small-deficit", [item(100, 0, .25, hi=10), *pair], 150)
    resolve("small-room", [item(0, .25, lo=90), item(0, .25), item(0, .25)], 120)
    resolve("rounding-max", [item(10000, 1, hi=10000), item(10000, 1), item(10000, 1)], 30001)
    resolve("rounding-min", [item(10000, lo=10000), item(10000), item(10000)], 29999)
    resolve("large-shrink", [item(100, 0, 1e38), item(200, 0, 1e38)], 150)
    resolve("large-grow", [item(0, 2e38)] * 2, 100)
    resolve("empty", [], 100)
    emit("null", "null-pointer", 100, 20, True)
    resolve("indefinite", [item(50, .25, .25, 100), item(100, .25, .25)], None, wrap=True, gap=20)
    resolve("reuse", pair, (100, 200, 50, 100))


def decoration_cases():
    # test_decoration_contract y los dos vecinos de cada frontera.
    def decorated(base, decoration, *args, **kwargs):
        return item(base, *args, decoration=decoration, **kwargs)

    resolve("inner", [decorated(200, 100), item(200)], 300)
    resolve("unequal", [decorated(200, 100), decorated(200, 50)], 300)
    resolve("content-box", [decorated(300, 100), item(200)], 300)
    for size in (200, 300):
        resolve(f"partial-inner-{size}", [decorated(size, 100, 0, .25), item(200, 0, .25)], 300)
    negative = [decorated(0, 100, 1), item(200, 1)]
    resolve("negative-inner", negative, (300, 350, 400, 500, 300))
    for size in (0, 100, neighbor(100, -1), neighbor(100, 1)):
        resolve(f"inner-{size}", [decorated(size, 100, 0, .25), item(200, 0, .25)], 200)
    resolve("zero-inner", [decorated(100, 100)] * 2, 100)
    resolve("tiny-growth", negative, (neighbor(300, -1), neighbor(300, 1)))
    resolve("decoration-redistribute", [decorated(200, 100, 0, 10), item(200)], 150)
    near_floor = [decorated(200, 100, 0, .75), decorated(300, 100, 0, .125),
                  decorated(1500, 900, 0, 10)]
    resolve("tiny-floor", near_floor, (600, neighbor(600, -1), neighbor(600, 1)))
    resolve("floor-over-max", [decorated(200, 100, 1, hi=50), item(200, 1)], 500)
    resolve("explicit-over-floor", [decorated(200, 100, 1, 1, 250, 50), item(200, 1)], 500)
    scrolling = decorated(0, 100, 1, lo=None, auto=minimum(500, scroll=True))
    resolve("scroll-floor", [scrolling, item(200, 1)], 300)
    resolve("signed-gap", [decorated(200, 100, margins=20), item(200, margins=-10)], 300, gap=10)
    resolve("wrap-floor", [*negative, item(200, 1)], 300, wrap=True)
    resolve("wrap-isolated", negative, 299, wrap=True)


def edge_cases():
    for value in (-20, -0.0, math.nan, math.inf, -math.inf):
        for name, seed in [
            ("auto", basis(specified=value, content=30)),
            ("content", basis("content", content=value)),
            ("length", basis("length", 70, 30, value, True)),
        ]:
            emit("base", f"base-{name}-{value}", *seed)
            resolve(f"seed-{name}-{value}", [item(seed, 1), item(60, 1)], None)
    for value in (math.nan, math.inf, -math.inf):
        for name in ("content", "specified", "transferred", "maximum"):
            fields = dict(content=80, specified=70, transferred=60, maximum=50)
            fields[name] = value
            emit("minimum", f"minimum-{name}-{value}", *minimum(**fields))
            # El contenido y las sugerencias se validan incluso con scroll y mínimo explícito.
            entry = item(20, lo=10, auto=minimum(**fields, scroll=True))
            emit("hypothetical", f"unused-{name}-{value}", 20, *entry)
            resolve(f"late-{name}-{value}", [item(40), entry], 80)
            resolve(f"automatic-{name}-{value}", [item(20, lo=None, auto=minimum(**fields))], 20)
        for name in ("lo", "hi", "decoration", "grow", "shrink", "margins"):
            entry = item(20, auto=minimum(40), **{name: value})
            emit("hypothetical", f"constraint-{name}-{value}", 20, *entry)
            resolve(f"field-{name}-{value}", [item(40, 1), entry], (30, 200, None))
        pair = [item(50, 1), item(60, 1)]
        resolve(f"available-{value}", pair, value, wrap=True, gap=20)
        resolve(f"gap-{value}", pair, 200, gap=value)
        resolve(f"wrap-gap-{value}", pair, 100, wrap=True, gap=value)
        resolve(f"one-gap-{value}", [item(40, 1)], 100, gap=value)

    for x in (0, 100):
        threshold = f32(x + f32(.0001))
        for step in (-1, 0, 1):
            second = neighbor(threshold, step)
            resolve(f"threshold-{x}-{step}", [item(0), item(second)], x, wrap=True)
    resolve("negative-gap", [item(40, 1)] * 3, (80, 120), gap=-10, wrap=True)
    resolve("margin-signed-zero", [item(-0.0, margins=-0.0, decoration=-0.0)], -0.0, gap=-0.0)
    resolve("gap-repeated", [item(24, .5)] * 7, (74, 106, 200), wrap=True, gap=2)
    resolve("mixed-lines", [item(x, 1, .25) for x in (100, 20, 60, 100, 30, 15, 20)],
            90, wrap=True, gap=3)
    resolve("tiny-subnormal", [item(neighbor(0, 1)), item(0)], None)
    resolve("overflow-line", [item(3e38), item(3e38)], (None, 3e38))
    resolve("overflow-negative", [item(1, margins=-3e38)] * 2, (None, 100))
    resolve("overflow-target", [item(0, 1, margins=-3e38)], 3e38)
    resolve("nan-line", [item(1, margins=-3e38)] * 2 + [item(3e38, margins=3e38)], (None, 100))
    resolve("exact-mode", [item(0, 1, lo=90), item(110, 1, shrink=.25)], 200)
    resolve("fractional-gap", [item(10.25, 1, margins=.1)] * 6, (42, 42.0002), gap=.25, wrap=True)
    resolve("indefinite-basis", [item(basis("length", None, 50, 90, False), 1),
                                 item(basis("unknown", 40, 20), 1)], (None, 100))


def sweep():
    factors = (-.25, 0, .125, .75, 1.5)
    limits = ((0, None), (None, 35), (40, 25), (45, 90))
    for a, b, (lo, hi) in itertools.product(factors, factors, limits):
        items = [
            item(32, a, b, lo, hi, margins=-4, decoration=12, auto=minimum(60, 38)),
            item(58, b, a, 10, 76, margins=2, decoration=7),
            item(12, .25, .125, 0, 70, decoration=14),
        ]
        resolve(f"sweep-{a}-{b}-{lo}-{hi}", items, (-5, 0, 40, 75, 111, 125, 200), gap=2.5)


def stress():
    """Combina F32 arbitrarios con medidas habituales. La semilla fija permite repetir cada caso."""
    rng = random.Random(72134)

    def value():
        return rng.choice([rng.uniform(-100, 300), rng.uniform(-1, 1),
                           struct.unpack("!f", struct.pack("!I", rng.getrandbits(32)))[0],
                           0.0, -0.0])

    def factor():
        return rng.choice([value(), rng.random() * .5, rng.random() * 10,
                           0, 1, math.inf, -math.inf, math.nan])

    def optional():
        return rng.choice([None, value(), None])

    for n in range(3500):
        entries = []
        for _ in range(rng.randint(1, 10)):
            entries.append(item(value(), factor(), factor(), optional(), optional(),
                                margins=value(), decoration=value(),
                                auto=minimum(value(), optional(), optional(), optional(),
                                             rng.choice([False, True]))))
        resolve(f"fuzz{n}", entries, (value(), rng.random() * 1000, None),
                wrap=rng.choice([True, False]), gap=value())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true", help="añadir 10 500 consultas con semilla fija")
    args = parser.parse_args()
    scalar_cases()
    original_cases()
    decoration_cases()
    edge_cases()
    sweep()
    if args.stress:
        stress()
