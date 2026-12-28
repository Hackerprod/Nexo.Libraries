"""Catálogo reproducible de preámbulos. Cada escenario tiene su propio grafo."""
import argparse
import ast
from collections import Counter
from itertools import product
import json
import math
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import sys
import tempfile

from ui_paths import ROOT, aether_path, verify_aether


def f32(value):
    return struct.unpack(">f", struct.pack(">f", value))[0]


def pattern(i):
    return struct.unpack(">f", struct.pack(">I", i))[0]


def adjacent(value):
    bits, = struct.unpack(">I", struct.pack(">f", value))
    return [pattern(bits + i) for i in (-1, 0, 1)]


def env(w=800, h=600, dpi=1, font=16, scheme=0, pointer=0, motion=0):
    bits = [struct.pack(">d", f32(x)).hex() for x in (w, h, dpi, font)]
    return " ".join(bits + list(map(str, (scheme, pointer, motion))))


def physical(w, h, dpi):
    # En estas muestras el motor redondea el producto F32 antes de consultar.
    return env(*(math.floor(f32(x * f32(dpi)) + 0.5) for x in (w, h)), dpi, f32(16 * dpi))


def encode(s):
    return s.encode().hex() or "_"


def require(test, reason):
    if not test:
        raise SystemExit(f"Catálogo de medios, {reason}")


ORDINARY = (env(),)
FLIP = (env(), env(320), env())
DIMENSIONS = [prefix + axis for axis in ("width", "height") for prefix in ("", "min-", "max-")]
DENSITIES = [prefix + "resolution" for prefix in ("", "min-", "max-")] + [
    "-webkit-" + prefix + "device-pixel-ratio" for prefix in ("", "min-", "max-")]
RANGE = ("0e-999", "1e-999", "-1e-999", "2.2250738585072012e-308", "2.2250738585072013e-308",
         "5e-324", f"{5**1074}e-1074")
EXTREMES = [env(*prefs) for prefs in product([800], [600], [1], [16], range(2), range(3), range(2))]
EXTREMES += [env(scheme=-2147483648, pointer=2147483647, motion=-1), env(scheme=2, pointer=3, motion=2)]
EXTREMES += [env(dpi=dpi) for dpi in (1.25, 1.3, 1.5, 2, 3, 0, -0., -1, pattern(1), pattern(0x7f7fffff))]
EXTREMES += [env(937.5, 600.75, 1.5, 19.25), env(0, 0), env(-0., -0.), env(-320, -20, 1, -5),
             env(0, 620), env(300, 0), env(400, 800), env(480, 350, 1, 12),
             env(pattern(1), pattern(1)), env(pattern(0x7f7fffff), pattern(0x7f7fffff), pattern(1))]
for field, x in product(range(4), (math.inf, -math.inf, math.nan)):
    a = [800, 600, 1, 16]
    a[field] = x
    EXTREMES.append(env(*a))
EXTREMES.append(EXTREMES[0])
LABELS = set()
TOTALS = Counter()


def scenario(label, queries, environments=ORDINARY, ops=(), kind="Q", extra=()):
    key = "m-" + label
    require(re.fullmatch("[a-z0-9-]{3,48}", key) and key not in LABELS, key)
    LABELS.add(key)
    require(1 <= len(environments) <= 96 and 1 <= len(queries) <= 32 and len(ops) <= 48, key)
    TOTALS.update(cases=1, queries=len(queries), evaluations=len(queries) * len(environments),
                  roots=len(ops), operations=sum(x[-1] for x in ops), environments=len(environments))
    print(key, "S", len(environments), len(queries), len(ops), kind)
    for i, value in enumerate(environments):
        print(key, "E", i, value)
    for i, value in enumerate(queries):
        if isinstance(value, tuple):
            print(key, "Q", i, *value)
        else:
            require(len(value.encode()) <= 65537, "usar una receta")
            print(key, "Q", i, encode(value))
    for i, op in enumerate(ops, len(queries)):
        print(key, "L", i, *op)
    for row in extra:
        print(key, *row)


def batch(label, values, environments=ORDINARY):
    for i in range(0, len(values), 32):
        scenario(f"{label}-{i // 32}", values[i:i + 32], environments)


def originals(ref):
    tests = ref / "native/tests"
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "v3"
        subprocess.run([os.getenv("CXX", "g++"), "-std=c++20", "-ffp-contract=off", "-UNDEBUG",
                        "-I", tests, ROOT / "tests/media_v3.cpp", "-o", exe], check=True)
        rows = subprocess.check_output([exe], text=True).splitlines()
    parser = (tests / "test_media_condition_parser.cpp").read_text()
    extra = re.findall(r'cases\.push_back\(\{(".*?"),(?:true|false),\d+\}\);', parser)
    require(len(rows) == 10558 and len(extra) == 11, "matriz V3")
    for width in (320, 800):
        values = [bytes.fromhex(r.split()[1]).decode() for r in rows if r.startswith(f"{width} ")]
        require(len(values) == 5279, f"V3 {width}")
        values.extend(ast.literal_eval(s) for s in extra)
        batch(f"v3-{width}", values, [env(width)])
    h5 = (ref / "tests/isolated_capture/h5_core_tests.cpp").read_text()
    values = re.findall('"([^"]*)"', "\n".join(h5.splitlines()[18:20]))
    require(len(values) == 28, "H5")
    scenario("h5", values)
    dpi = (tests / "test_media_dpi.cpp").read_text()
    matches = re.findall(r'^\s*expect\("([^"]+)", (\d+), (\d+), ([0-9.]+)f, (true|false)\);', dpi, re.M)
    require(len(matches) == 40, "DPI")
    for i, (query, w, h, scale, want) in enumerate(matches):
        scenario(f"dpi-{i}", [query], [physical(int(w), int(h), float(scale))])
    b = (tests / "test_media_percentage_lengths.cpp").read_text()
    values = re.findall(r'\{"B\d\d", "([^"]+)", \d+\}', b)
    nested = re.findall(r'conditional = "@media ([^{]+)\{@media ([^{]+)\{', b)
    require(len(values) == 10 and len(nested) == 2, "B01–12")
    scenario("percentage", values + list(nested[0]) + list(nested[1]),
             ops=[("and", 10, 11, 1), ("and", 12, 13, 1)])
    scenario("iterative", ["(min-width:700px)", "(max-height:40em)", "(prefers-color-scheme:dark)",
                            "(pointer:fine)", "(prefers-reduced-motion:reduce)"],
             [env(), env(320, 600, 1, 10, 1, 2, 1), env()])


def fixtures(ref):
    files = ["P0-12/media_queries", "VIS-01/media_query"] + [f"DPI-01/dpi_{n}" for n in (100, 125, 150, 200)]
    counts = Counter()
    for index, stem in enumerate(files):
        src = ref / "tests/visual/fixtures" / stem
        html = src.with_suffix(".html").read_text()
        meta = json.loads(src.with_suffix(".json").read_text())
        scale = meta.get("dpr", 1)
        require(scale == [1, 1, 1, 1.25, 1.5, 2][index], stem)
        environments = [physical(*window, scale) for window in meta["viewports"]]
        queries, ops, rules = [], [], []
        for line in html.splitlines():
            if not line.startswith("@media"):
                continue
            match = re.fullmatch(r"@media ([^{}]+)\{(?:@media ([^{}]+)\{)?([^{}]+)\{([^{}]+)\}(\}\}?)", line)
            require(match, line)
            outer, inner, selector, body, end = match.groups()
            require(bool(inner) == (len(end) == 2), line)
            root = len(queries)
            queries.append(outer)
            if inner:
                require(index == 0 and selector == "#m9", line)
                queries.append(inner)
                ops.append(("and", root, root + 1, 1))
                root = -1
            rules.append(("R", len(rules), root, encode(line), encode(selector), encode(body)))
        require(len(rules) == (11 if index == 0 else 2), stem)
        extra = [("H", encode(html), len(rules))]
        extra.extend((tag, i, len(queries) if root == -1 else root, *rest) for tag, i, root, *rest in rules)
        scenario(f"fixture-{index}", queries, environments, ops, "F", extra)
        counts.update(queries=len(queries), rules=len(rules), isolated=len(queries) * len(environments),
                      activations=len(rules) * len(environments))
    require(counts == dict(queries=22, rules=21, isolated=62, activations=58), counts)
    for i in range(1, 5):
        scenario(f"inherit-{i}", ["(min-width:700px)"], [env(320), env(), env(320)], kind=f"P{i}")
    scenario("no-substitution", ["(width:var(--p,800px))", "not (width:var(--p,800px))"], kind="V")


def syntax():
    # Primera muestra acotada para los controles negativos de las tres salidas.
    scenario("control", ["all,(x),(width:2%),(X:1),(pointer:bad),not,(x)", "(width:800px)",
                         "not print and (width:banana) and", "screen/*", "screen\0x", "(x)"],
             FLIP, [("and", 1, 5, 1), ("not", 6, "-", 1), ("or", 2, 1, 1)])
    ops = [(op, i, j, 1) for op, i, j in product(("and", "or"), range(3), range(3))]
    ops += [("not", i, "-", 1) for i in range(3)] + [("root", "-", "-", 1), ("and", 24, 2, 1),
                                                      ("or", 24, 2, 1), ("not", 24, "-", 1)]
    scenario("matrix", ["(max-width:100px)", "(min-width:100px)", "(x)"], FLIP, ops)
    values = ["", " \t\n\r\f", "/**/", "/*", "/*/", "screen/*", "screen)", "print and (height:1px)",
              "()", "(:)", "(PoInTeR:BAD)", "(WiDtH:X/*ñ*/Y)", "(ñ:é)", "(n\u0303:e\u0301)", "(🤔)",
              "(a:'c:d')", "(X:BrAnCh:(a:2))", r"(A\:B)", r"(x\(q:y)", "((width:10px))", "(a'b:c')",
              "(hover)", "(hover:hover)", "(orientation:portrait)", "(width>800px)", "(10px < width < 200px)",
              "not (width:0)", "not(width:0)", "screen and (width:1px)", "screen and(width:1px)",
              "only (width:1px)", "only only print", "not not screen", "not only screen", "only not print",
              "(x) (y)", "(x) and", "not (x) or (width:1px)", "screen/**/and/**/(width:1px)",
              ",", ",screen", "screen,", "print,,all", ")),all", "((a,b))", "(a],screen),print",
              "({[),all]}),screen", "(width:url(a b)),all", r"\73 creen", r"(w\69dth:1px)", r"(poin\74 er:fine)",
              "(pointer:f\\69 ne)", "\0", "s\0creen", "screen\0", "(é\0x)", "🔵\0zz", "\v", "\xa0", "\ufeffscreen",
              "screen\v", "\xa0screen", "screen\f", "(x:\v)", "not print and (width:banana)", "all,(x),(width:2%),(pointer:bad),not"]
    for key in ("screen", "print", "all", "speech", "other", "not", "only", "and", "or"):
        for spelling in (key, key.upper(), key.title()):
            values.extend((spelling, f"{spelling} ScReEn", f"{spelling} AND (width:1px)",
                           f"screen {spelling} (width:1px)", f"Not {spelling}"))
    for text in [r"scr\65 en and (width:1px)", "(width:'a\\61\r\n')", "(x:\"b\\\n\")", "(a:url(x\\)y))",
                 "(x:UrL(x y)),screen", "(a:/*ñ \n 😀*/foo)", "([{f(ñ)}])", "(width:calc((3px + 2px) / 4))",
                 "not print and (b:3)", "(x:URL('a)'))", "only screen and (x:⌚)", r"(a:\75rl(x\))", "all,(x),"]:
        values.extend(text[:n] for n in range(len(text) + 1))
    for b in map(chr, range(128)):
        values.extend((f"(width:'a{b}b'),screen", f"(width:url(a{b}b)),screen",
                       f"(width:url(a\\{b}b)),screen", f"screen{b}and (width:1px)"))
    for sign in ("'", '"', "url(", "UrL(", r"\75 rl("):
        end = sign if len(sign) == 1 else ")"
        for n, terminator in product(range(1, 8), (" ", "\t", "\r", "\n", "\r\n", "\f")):
            escaped = "\\" + "a" * n + terminator
            values.extend((f"(width:{sign}{escaped}{end})", f"(x:{sign}{escaped}\n{end}),all"))
        values += [f"(x:{sign}a{suffix}" for suffix in ("\\", "\n", "\\\r\n", "\\61\n", "/*", "\\)", ",foo")]
    for value in [r"url(a\)b)", "url(a,b)", "url(a   )", "url(  a b  )", "url(a/*ß*/)", "url(a b", "url(a",
                  "url( 'a' )", 'url(a"b)', "url(a'b)", "url(a( b)", "url(a\\\n)", r"\75rl(a b)", "url(a\\"]:
        values.extend((f"(width:{value}", f"(width:{value}),all"))
    batch("syntax", values)


def numeric():
    require(len(set(EXTREMES)) >= 40, "entornos")
    extremes = ["(width:0px)", "not (width:0px)", "(min-width:0px)", "(min-width:calc(0px))",
                "(max-height:40em)", "(height:0px)", "(width:16rem)", "(height:3vmax)", "(min-width:100vmin)",
                "(min-height:100vmax)", "(width:625px)", "(min-resolution:1.3x)", "(resolution:1x)",
                "(prefers-color-scheme:light)", "(prefers-color-scheme:Dark)", "(pointer:none)", "(pointer:Coarse)",
                "(pointer:Fine)", "(prefers-reduced-motion:reduce)", "(prefers-reduced-motion:no-preference)",
                "(prefers-reduced-motion:reduced)", "(pointer:hover)", "(prefers-color-scheme:no-preference)",
                "(width:calc(1px + 0em))", "not (width:3.4e38em)", "(height:64vw)"]
    scenario("environment", extremes, EXTREMES)
    units = ["px", "rem", "em"] + [p + u for p, u in product(("", "d", "s", "l"), ("vw", "vh", "vmin", "vmax"))]
    values = ["10" + u for u in units] + ["auto", "0", "+0", "-0", "-0px", "1", "-1px", "+1e3PX", "1e-46",
             "-1e-46px", "+1e-46px", "1e-400", "1e-400px", "1e309px", "3.41e38px", "3.4e38em", "100px/* % */",
             "0%", "50%", "var(--x,2px)", "calc(0)", "calc(1)", "calc(1 - 1)", "calc((2px + 3px) * 2)",
             "calc(calc(1px))", "calc(2px/**/+/**/1px)", "calc(2px/**/-/**/1px)", "calc(50% - 50% + 1px)",
             "calc(0 * 50% + 1px)", "calc(3e38em - 3e38em + 3px)", "calc(16777217px - 16777216px)",
             "calc(1e308 * 1e308)", "calc(" + "(" * 64 + "1px" + ")" * 65] + [n + "px" for n in RANGE]
    batch("dimensions", [f"({name}:{value})" for name, value in product(DIMENSIONS, values)], FLIP)
    scenario("range", [q for v in RANGE for q in (f"(width:{v}px)", f"(resolution:{v}x)")], [env(0), env()])
    for axis in ("width", "height"):
        windows = [env(x if axis == "width" else 800, x if axis == "height" else 600)
                   for x in [*adjacent(.01), *(-v for v in adjacent(.01)), *adjacent(1)]]
        scenario("delta-" + axis, [f"({axis}:0px)", f"(min-{axis}:1px)", f"(max-{axis}:1px)"], windows)
    decimals = ["1.", ".25", "1.e+3", "+2.5", "+.5", "0", "-0", "-.00", "-1", "1e-320", "1e-324",
                "-1e-324", "-1e-320", "1.7976931348623157e308", "1e309", "96", "1.25", "35.56565656565656",
                "48.00000000000001", "1E+00", "1e", "1e+", "0x1", ".", "..", "+", "-", "nan", "inf",
                "1e.2", "2.0 ", "2.0/**/", "1/**/0", "calc(1)", "", "1.1.1"]
    batch("density", [f"({name}:{n}{unit})" for name, n, unit in product(
        DENSITIES, decimals, ("x", "DpPx", "DPI", "dpcm", ""))], [env(dpi=d) for d in (1, .25, 1000, 2.5)])
    pairs = [("resolution", "1.0001", "1.0001000000000002"), ("resolution", "0.9999", "0.9998999999999999"),
             ("min-resolution", "1.000001", "1.0000010000000004"), ("max-resolution", "0.999999", "0.9999989999999999")]
    scenario("tolerance", [f"({name}:{v}x)" for name, a, b in pairs for v in (a, b)])
    for n in (65535, 65536, 65537):
        for fill, zero in product(("ascii", "multi"), ("", "-first", "-middle", "-last")):
            tag = fill + zero
            scenario(f"edge-{tag}-{n}", [(tag, n)])


def mixtures():
    rng = random.Random(110019)
    values = []
    for i in range(6000):
        axis = rng.choice(DIMENSIONS)
        unit = rng.choice(["px", "px", "rem", "vw", "em"])
        atom = f"({axis}:{rng.randrange(1100)}{unit})"
        query = rng.choice(["", "screen and ", "not ", "only print and ", "not screen and "]) + atom
        if i % 7 == 1:
            query += rng.choice([",all", " and (pointer:bad)", ",(x)", " and (hover:bad)", " or screen", ",print"])
        if i % 7 == 2:
            query = query.replace(unit + ")", rng.choice(["%)", "x)", "/*", "px", "px])"]))
        if i % 7 in (3, 4):
            j = rng.randrange(len(query))
            item = rng.choice(["\0", "\r\n", " ", "/*", "*/", "\\", "%", "(", ",", ")", "and", "✨", "\v", r"\71 "])
            query = query[:j] + item + query[j + i % 2:]
        if i % 7 == 5:
            query = query[:rng.randrange(len(query))]
        if i % 7 == 6:
            query = rng.choice([atom.upper(), "screen", "all", "(width:bad)", "(max-width:1px)", "(min-width:0px)"])
        values.append(query)
    batch("mixed", values, [env(), env(320), env(921.25, 700, 1.3), env(800, 920, 1.5, 21, 1, 2, 1), env()])
    rng = random.Random(110023)
    tokens = ["(", ")", "[", "]", "{", "}", ",", "/**/", "/*", "*/", "ñ", "url(", "URL(", r"\75rl(",
              " a ", "a", "a\\)", "\\", "\\61", "\\31\r\n", "'x", '"y', "\n", "\r", "\f", "\t", "\x7f", "😀"]
    values = []
    for i in range(4000):
        start = rng.choice(["(width:", "not print and (width:", "(x:", r"(\78 :", ""])
        middle = "".join(rng.choices(tokens, k=rng.randrange(1, 14)))
        values.append(start + middle + rng.choice(["", ")", "),all", ",screen", ")),all", "*/),print"]))
    batch("tokens", values, FLIP)
    rng = random.Random(110027)
    for i in range(1024):
        scale = f32(rng.uniform(.25, 4))
        font = f32(rng.uniform(4, 50))
        width = f32(rng.uniform(0.01, 4096))
        height = f32(rng.uniform(0.01, 2160))
        if i % 2:
            name = rng.choice(DIMENSIONS)
            measured = width if name.endswith("width") else height
            unit = rng.choice(("em", "px", "rem"))
            x = f32(measured / scale)
            if unit != "px":
                x = f32(x / f32(font / scale))
            value = rng.choice(adjacent(x))
        else:
            name = rng.choice(DENSITIES[:3])
            unit = rng.choice(["dpi", "dpcm", "x", "dppx"])
            factor = {"dpi": 96., "dpcm": 96. / 2.54}.get(unit, 1.)
            target = scale + {"resolution": rng.choice([-.0001, .0001]), "min-resolution": .000001,
                              "max-resolution": -.000001}[name]
            value = math.nextafter(target * factor, rng.choice([0, math.inf]))
        number = format(value, rng.choice([".17g", ".20g", ".17e", ".9g"]))
        if i % 16 == 0:
            number = f"{int(value * 10**15)}" + "0" * 400 + "e-415"
        elif i % 29 == 0:
            number = rng.choice(["-0", "+0"])
        scenario(f"threshold-{i}", [f"({name}:{number}{unit})"], [env(width, height, scale, font)])


def loads():
    for op, count in (("and", 10000), ("and", 20000), ("or", 10000), ("or", 20000),
                      ("false", 10000), ("true", 10000), ("commas", 10000),
                      ("deep", 10000), ("open", 10000), ("wrong", 10000),
                      ("comment", 1048577), ("name", 1048577), ("space", 16777217), ("tail", 16777217),
                      ("fold", 10000), ("tiny", 10000)):
        inputs = [(op, count)]
        if op == "tiny":
            inputs.append("(min-width:640px)")
        scenario(f"load-{op}-{count}", inputs, FLIP)
    for op, seed in product(("and", "or", "not", "share"), range(2)):
        rhs = {"and": 0, "or": 1}.get(op, "-")
        scenario(f"chain-{op}-{seed}", ["(min-width:700px)", "(x)"], FLIP, [(op, seed, rhs, 10000)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--aether")
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    ref = aether_path(args.aether, "native/tests/media_v3_cases.h")
    verify_aether(ref)
    for filename in ("test_media_condition_parser", "test_media_condition_iterative", "test_media_dpi",
                     "test_media_typed_values", "test_media_percentage_lengths"):
        require((ref / "native/tests" / (filename + ".cpp")).is_file(), filename)
    syntax()
    fixtures(ref)
    originals(ref)
    numeric()
    if args.stress:
        mixtures()
        loads()
    expected = (Counter(cases=1869, queries=24693, evaluations=62041, roots=39, operations=80031, environments=3127)
                if args.stress else
                Counter(cases=508, queries=13636, evaluations=18918, roots=31, operations=31, environments=716))
    require(TOTALS == expected, f"Recuentos de medios {TOTALS}, se esperaba {expected}")
    print(f"Medios, {dict(TOTALS)}", file=sys.stderr)
    verify_aether(ref)


if __name__ == "__main__":
    main()
