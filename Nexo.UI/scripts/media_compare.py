"""Validar el transporte, la lógica y las vistas sin volver a analizar CSS."""
from collections import Counter
from dataclasses import dataclass
import math
import re
import struct

from variable_compare import blob, number, require

CONTROLS = {
    (11, "m-control", "Q 0"): [
        ("identificador de medios", 0, "m-otro"), ("bytes efectivos", 3, "45"),
        ("consumo pleno", 4, "0"), ("perfil", 5, "1"), ("descartes", 6, "0"),
        ("consumo en bytes", 7, "47"), ("cantidad de diagnósticos", 8, "5")],
    (11, "m-control", "D 0 1"): [
        ("orden del diagnóstico", 3, "0"), ("código del diagnóstico", 4, "AUIMED005"),
        ("propiedad del diagnóstico", 5, "78"), ("valor del diagnóstico", 6, "_"),
        ("mensaje del diagnóstico", 7, "31")],
    (11, "m-control", "M 1 0"): [
        ("índice de entorno", 3, "1"), ("trivalor", 4, "U"),
        ("coincidencia", 5, "0"), ("negación", 6, "1")],
    (11, "m-control", "L 6"): [("composición", 3, "or"), ("operando", 4, "0")],
    (11, "m-inherit-1", "V 1 1 N"): [("activación de padre", 5, "0")],
    (11, "m-inherit-1", "I 1 1 N cv"): [
        ("presencia heredada", 6, "0"), ("estado heredado", 7, "I"),
        ("vista heredada", 4, "B"), ("texto heredado", 8, "412f2a2a2f42"),
        ("saldo heredado", 9, "0")],
}

EXPECTED = (
    (508, 13636, 716, 18918, 31, 31, 45672, 11998, 209),
    (1869, 24693, 3127, 62041, 39, 80031, 138943, 49696, 1136),
)
ACTIVATION = [
    ["01011000000", "11100010011", "10100111011", "10001110111"],
    ["00", "10", "11"], *[["01"] for _ in range(4)]]
DPI = "0110101001010101110101010110101101010110"
CODES = {f"AUIMED00{i}" for i in range(2, 7)}
PREDICATES = {"T": ["1", "0"], "F": ["0", "1"], "U": ["0", "0"]}
NEGATION = {"T": "F", "F": "T", "U": "U"}


@dataclass
class Scenario:
    header: list
    windows: list
    queries: list
    links: list
    rules: list


def measure(word):
    require(re.fullmatch("[0-9a-f]{16}", word))
    bits = bytes.fromhex(word)
    x, = struct.unpack(">d", bits)
    if math.isnan(x):
        require(word == "7ff8000000000000")
    else:
        require(math.isinf(x) or abs(x) <= float.fromhex("0x1.fffffep+127"))
        require(struct.pack(">d", struct.unpack(">f", struct.pack(">f", x))[0]) == bits)


def recipe(name, count):
    """Longitud total y efectiva. Ninguna reserva depende de datos de la salida."""
    n = number(count, 16777217, 1)
    if re.fullmatch("(ascii|multi)(-first|-middle|-last)?", name):
        require(n in (65535, 65536, 65537))
        return n, {"first": 0, "middle": n//2, "last": n-1}.get(name.split("-")[-1], n)
    if name in ("comment", "name"):
        require(n == 1048577)
        size = n + (10 if name == "comment" else 6)
    elif name in ("space", "tail"):
        require(n == 16777217)
        return (n + 7, 6) if name == "tail" else (n, n)
    elif name in ("and", "or"):
        require(n in (10000, 20000))
        size = n*22 + 17 if name == "and" else n*18 + 11
    else:
        require(n == 10000)
        sizes = dict(commas=n, deep=n*9+9, open=n*5+8, wrong=n*9+14, fold=n*18+3, tiny=n*22+45)
        sizes.update({"false": n*16+27, "true": n*12+21})
        require(name in sizes)
        size = sizes[name]
    return size, size


def data(word):
    require(0 < len(word) <= 131074)
    return blob(word)


def lines(path):
    with path.open("rb") as stream:
        while line := stream.readline(131202):
            words = line.decode("ascii").split()
            require(len(line) <= 131201 and len(words) >= 3 and line == (" ".join(words) + "\n").encode())
            yield words


def catalog(path):
    key = "cabecera"
    seen = set()
    it = lines(path)

    def row(op, i, lengths):
        f = next(it)
        require(len(f) in lengths and f[:2] == [key, op] and (i is None or f[2] == str(i)))
        return f

    try:
        for h in it:
            key, start, e, q, n, mode = h
            require(start == "S" and re.fullmatch("m-[a-z0-9-]{1,46}", key) and key not in seen)
            seen.add(key)
            ne, nq, nl = number(e, 96, 1), number(q, 32, 1), number(n, 48)
            require(mode in ("Q", "F") or (mode == "V" and (ne, nq, nl) == (1, 2, 0)) or
                    (mode in ("P1", "P2", "P3", "P4") and (ne, nq, nl) == (3, 1, 0)))
            windows, queries, links, rules = [], [], [], []
            for i in range(ne):
                fields = row("E", i, (10,))[3:]
                for word in fields[:4]:
                    measure(word)
                for word in fields[4:]:
                    number(word, 2**31-1, -(2**31))
                windows.append(tuple(fields))
            recipes = 0
            for i in range(nq):
                f = row("Q", i, (4, 5))
                if len(f) == 4:
                    source = data(f[3])
                    queries.append((len(source), len(source.split(b"\0", 1)[0])))
                else:
                    recipes += 1
                    require(recipes == 1 and mode == "Q")
                    queries.append(recipe(*f[3:]))
            for i in range(nq, nq+nl):
                f = row("L", i, (7,))
                op, a, b, count = f[3:]
                require(count == "1" or (count == "10000" and nl == 1))
                require(op in ("and", "or", "not", "share") or (op == "root" and count == "1"))
                require((a == "-") == (op == "root") and (b != "-") == (op in ("and", "or")))
                for index in (a, b):
                    if index != "-":
                        number(index, i-1)
                links.append(f)
            if mode == "F":
                f = row("H", None, (4,))
                data(f[2])
                for i in range(number(f[3], 32, 1)):
                    f = row("R", i, (7,))
                    for item in f[4:]:
                        data(item)
                    rules.append(number(f[3], nq+nl-1))
            yield Scenario(h, windows, queries, links, rules)
        require(seen)
    except (ValueError, StopIteration) as error:
        raise SystemExit(f"Etapa 11, catálogo inválido en {key}") from error


def compose(link, previous):
    op, a, b, count = link[3:]
    if op == "root":
        return "T"
    left = previous[int(a)]
    if op == "not":
        return NEGATION[left] if int(count) % 2 else left
    if op == "share":
        return left
    right = previous[int(b)]
    # Las repeticiones con el mismo operando derecho son idempotentes.
    table = ["FFF", "FTU", "FUU"] if op == "and" else ["FTU", "TTT", "UTU"]
    return table["FTU".index(left)]["FTU".index(right)]


def diagnostic(fields):
    code, p, v, msg = fields
    require(code in CODES)
    prop, value, message = map(blob, (p, v, msg))
    require(all(b"\0" not in item for item in (prop, value, message)))
    if code in ("AUIMED002", "AUIMED004", "AUIMED006"):
        require(not value)
    if code == "AUIMED006":
        require(not prop)
    elif code in ("AUIMED003", "AUIMED005"):
        require(prop)
    if code not in ("AUIMED002", "AUIMED006"):
        require(prop.lower() == prop)
    messages = {
        "AUIMED002": b"Media feature '%s' requires a value." % prop,
        "AUIMED003": b"Invalid media length '%s'." % value,
        "AUIMED004": b"Unsupported media feature '%s'." % prop,
        "AUIMED005": b"Invalid value '%s' for media feature '%s'." % (value, prop),
        "AUIMED006": b"Invalid media query syntax.",
    }
    require(message == messages[code])
    return code


class Rows:
    def __init__(self, c):
        self.c = c
        self.count = Counter()
        self.truths = Counter()
        self.codes = Counter()
        self.random = Counter()
        self.windows = set()

    def read(self, suffix, width=512):
        self.c.width = width
        self.c.operation = suffix
        row = self.c.read(self.key)
        require(row[:len(suffix.split())+1] == [self.key, *suffix.split()])
        # Los literales se comparan byte a byte incluso si coinciden por
        # casualidad con el nombre de un tipo del comparador de geometría.
        self.c.check(*({word} for word in row), node=suffix)
        return row[len(suffix.split())+1:]

    def query(self, i, length, effective):
        count, full, supported, saw, consumed, size = self.read(f"Q {i}")
        require(count == str(effective))
        require(all(x in ("0", "1") for x in (full, supported, saw)))
        n = number(size, effective+1)
        if not length or length > 65536 or length != effective:
            require((full, supported, saw, consumed) == ("0", "0", "0", "0"))
        else:
            require(consumed == str(length) and saw != supported)
            if supported == "1":
                require(full == "1" and n == 0)
        self.count.update(queries=1, diagnostics=n, accepted=int(supported))
        if self.key.startswith("m-mixed-"):
            self.random["H" + supported] += 1
        for j in range(n):
            code = diagnostic(self.read(f"D {i} {j}", effective*16+512))
            self.codes[code] += 1
            if self.key.startswith("m-mixed-"):
                self.random[code] += 1
        if self.key == "m-h5":
            require(int(supported) == (i < 9))
        if self.key == "m-range":
            require(int(supported) == (i in (0, 8, 12)) and n == (i in (2, 4, 6, 10)))
        if self.key in ("m-load-false-10000", "m-load-true-10000"):
            require(n == 10000)
        if self.key == "m-load-commas-10000":
            require(n == 10001)
        if self.key == "m-no-substitution":
            require(n == 1 and code == "AUIMED003")
        return supported

    def observations(self, i, s, table, link=None, supported=None):
        know = {}
        for e, window in enumerate(s.windows):
            value, yes, no = self.read(f"M {i} {e}")
            require(value in PREDICATES and [yes, no] == PREDICATES[value])
            require(know.setdefault(window, value) == value)
            if link:
                require(compose(link, table[e]) == value)
            else:
                require(supported != "1" or value != "U")
                self.count["evaluations"] += 1
            table[e].append(value)
            self.truths[value] += 1
            if self.key.startswith("m-mixed-"):
                self.random[value] += 1
            if self.key == "m-tolerance":
                require(value == "TF"[i % 2])
            if self.key.startswith("m-dpi-"):
                require(yes == DPI[number(self.key[6:], 39)])
            if self.key == "m-percentage" and (i < 10 or i >= 14):
                require(yes == "0000110101100100"[i])
            if self.key.startswith("m-delta-"):
                require(value == ["TFFTFFFFF", "FFFFFFFTT", "TTTTTTTTF"][i][e])
            if self.key == "m-range":
                expected = "U" if i in (2, 4, 6, 10) else "T" if i in (0, 8, 12) and not e else "F"
                require(value == expected)
            if self.key.startswith("m-load-"):
                if self.key.startswith(("m-load-and-", "m-load-tiny-")):
                    require(value == "TFT"[e])
                if self.key.startswith("m-load-or-"):
                    require(value == "TUT"[e])
                if self.key.startswith(("m-load-space-", "m-load-tail-", "m-load-fold-")):
                    require(value == "T")
            if self.key == "m-no-substitution":
                require(value == "U")

    def fixture(self, s, table):
        expected = ACTIVATION[number(self.key.removeprefix("m-fixture-"), 5)]
        require(len(expected) == len(s.windows))
        self.count.update(rules=len(s.rules), preambles=len(s.queries), isolated=len(s.queries)*len(table))
        for i, root in enumerate(s.rules):
            n, k, *hosts = self.read(f"R {i} {root}")
            require(number(k, 64) == len(hosts))
            positions = [number(p, 65536) for p in hosts]
            require(positions == sorted(set(positions)))
            if self.key == "m-fixture-0" and i == 6:
                require(not hosts)
            for j in range(number(n, 16, 1)):
                name, text = self.read(f"B {i} {j}")
                require(blob(name) and blob(text))
                self.count["declarations"] += 1
            for e, row in enumerate(table):
                hit = str(int(row[root] == "T"))
                require(hit == expected[e][i])
                require(self.read(f"A {i} {e}") == [hit, *([k, *hosts] if hit == "1" else ["0"])])
                self.count["activations"] += 1

    def inheritance(self, s, table):
        saved = {}
        for step, v in enumerate((0, 1, 2, 1)):
            active = table[v][0] == "T"
            require(active == (v == 1))
            for ch in "NB":
                tag = f"{step} {v} {ch}"
                require(self.read("V " + tag) == [str(int(active)), str(int(active)), "1"])
                entries = {}
                for op in ("pr", "pl", "pv", "cr", "cl", "cv", "ar", "al", "av", "rp", "ra"):
                    present, state, text, credit = self.read(f"I {tag} {op}")
                    require(present in ("0", "1"))
                    if present == "0":
                        require((state, text, credit) == ("-", "_", "-"))
                    else:
                        require(state in ("V", "I", "W") and (state == "V" or text == "_"))
                        number(credit, 1048576)
                        blob(text)
                    entries[op] = (state, text, credit)
                require(entries["pr"] == entries["pl"] == entries["pv"] == entries["cv"])
                require(entries["cr"] == entries["cl"] == ("-", "_", "-"))
                require(entries["ar"] == entries["al"] == entries["av"])
                require(entries["ar"][:2] == entries["rp"][:2] == entries["ra"][:2])
                normal = "412020202042" if ch == "N" else "412f2a2a2f42"
                parent = {"P1": ("V", normal), "P2": ("V", "_"), "P3": ("I", "_"), "P4": ("W", "_")}
                result = parent[s.header[5]] if active else ("-", "_")
                require(entries["pv"][:2] == result)
                require(entries["av"][:2] == (("V", "377078") if result[0] in ("-", "I") else result))
                require(saved.setdefault((active, ch), entries) == entries)
                self.count["views"] += 1

    def scenario(self, s):
        self.key = s.header[0]
        require(self.read("S") == s.header[2:])
        self.windows.update(s.windows)
        self.count.update(cases=1, windows=len(s.windows), roots=len(s.links))
        if self.key.startswith(("m-mixed-", "m-tokens-", "m-threshold-", "m-v3-")):
            self.count[self.key.split("-")[1]] += len(s.queries)
        if self.key.startswith("m-mixed-"):
            require(len(set(s.windows)) >= 4 and s.windows[0] == s.windows[-1])
        table = [[] for _ in s.windows]
        for i, bounds in enumerate(s.queries):
            supported = self.query(i, *bounds)
            self.observations(i, s, table, supported=supported)
        for i, link in enumerate(s.links, len(s.queries)):
            require(self.read(f"L {i}") == link[3:])
            self.count["operations"] += int(link[6])
            self.observations(i, s, table, link)
        if s.header[5] == "F":
            self.fixture(s, table)
        if s.header[5].startswith("P"):
            self.inheritance(s, table)
        if s.header[5] == "V":
            for i in (0, 1):
                require(self.read(f"A {i} 0") == ["0", "0"])

    def finish(self):
        d = self.count
        d["rows"] = self.c.row
        totals = tuple(d[key] for key in ("cases", "queries", "windows", "evaluations", "roots", "operations",
                                           "rows", "diagnostics", "accepted"))
        stress = bool(d["mixed"])
        require(totals == EXPECTED[stress])
        require((d["preambles"], d["rules"], d["isolated"], d["activations"], d["declarations"],
                 d["views"], d["v3"]) == (22, 21, 62, 58, 26, 32, 10580))
        require(len(self.windows) >= 40 and set(self.codes) == CODES and set(self.truths) == set(PREDICATES))
        if stress:
            require((d["mixed"], d["tokens"], d["threshold"]) == (6000, 4000, 1024))
            require(set(self.random) == CODES | {"H0", "H1", "F", "T", "U"})
        self.c.report(f"{d['cases']} casos, {d['rows']} filas idénticas")
        self.c.report(f"{d['queries']} consultas, {d['evaluations']} evaluaciones, {len(self.windows)} entornos "
                      f"distintos, {d['operations']} operaciones, {d['roots']} raíces, {d['accepted']} H5")
        self.c.report(f"{d['diagnostics']} diagnósticos {dict(self.codes)}, resultados {dict(self.truths)}")
        self.c.report("22 preámbulos, 21 reglas, 62 evaluaciones aisladas, 58 activaciones, 26 declaraciones, 32 vistas")
        if stress:
            self.c.report(f"6000 mezclas, 4000 secuencias, 1024 umbrales, mezclas {dict(self.random)}")


def compare(c, complete=True):
    c.start(11, "@media")
    rows = Rows(c)
    try:
        for scenario in catalog(c.root / "media-input"):
            rows.scenario(scenario)
        if complete:
            rows.finish()
    except ValueError as error:
        raise SystemExit(f"Esquema de medios inválido, {c.diagnostic()}") from error
