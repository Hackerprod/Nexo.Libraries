"""Esquema del catálogo y de las filas de variables. No interpreta CSS."""
from collections import Counter
from dataclasses import dataclass
from itertools import zip_longest
import re

MAX_WORK = (1 << 64) - 1
NORMAL = 1048576
MAX_LINE = 2097152
ABSENT = b"--absent-test".hex()
FLAG = {"0", "1"}
ROLES = {"P", "D", "I", "G", "C", "H", "F", "R", "L", "K", "Q", "E", "M", "X", "Y", "Z", "T"}
# Se muta una sola columna de una sola fila. El esquema y las otras copias
# no participan en la modificación.
CONTROLS = {
    (10, "var-check", "2C"): [("ordinal", 1, "3"), ("versión", 3, "2"),
                               ("padre", 4, "1"), ("cantidad local", 8, "5")],
    (10, "var-check", "2RN"): [("canal", 4, "B"), ("nombre", 5, "2d2d79"), ("presencia", 7, "0")],
    (10, "var-check", "3QN"): [("sustitución", 9, b"11/**/px".hex()),
                                ("barrera", 9, b"10px".hex())],
    (10, "var-check", "4QN"): [("cola de escape", 9, b"\\61".hex())],
    (10, "var-check", "5QN"): [("alternativa", 9, b"alt2".hex())],
    (10, "var-check", "6QN"): [("inválido por agotado", 8, "W")],
    (10, "var-check", "7QN"): [("agotado por inválido", 8, "I"),
                                ("agotamiento", 10, "0"), ("saldo parcial", 11, "206")],
    (10, "var-check", "8QN"): [("vacío por ausencia", 9, "-")],
    (10, "var-check", "11KN"): [("heredado", 9, b"11".hex())],
    (10, "var-check", "12LN"): [("ausencia por vacío", 9, "_")],
    (10, "var-check", "15QN"): [("saldo U64", 11, "18446744073709551608")],
}


def require(condition):
    if not condition:
        raise ValueError


def number(text, maximum=MAX_WORK, minimum=0):
    require(1 <= len(text) <= 20 and text.isascii())
    value = int(text)
    require(str(value) == text and minimum <= value <= maximum)
    return value


def blob(text):
    if text == "_":
        return b""
    value = bytes.fromhex(text)
    require(value and value.hex() == text)
    value.decode()
    return value


def limits(fields):
    d, z, w = fields
    return number(d, 2147483647, -2147483648), number(z, 2147483647, -2147483648), number(w)


def lines(path):
    with path.open(encoding="utf8", newline="") as f:
        while line := f.readline(MAX_LINE + 2):
            require(line.endswith("\n") and len(line) <= MAX_LINE + 1)
            words = line[:-1].split()
            require(len(words) >= 3 and " ".join(words) + "\n" == line)
            yield words


def catalog(path):
    it = lines(path)
    seen = set()
    label = "cabecera"
    try:
        for header in it:
            label, index, op, count = header
            require(re.fullmatch("[A-Za-z0-9-]{1,64}", label) and label not in seen and
                    index == "0" and op == "B")
            seen.add(label)
            rows = [header]
            for i in range(1, number(count, 2048, 1) + 1):
                row = next(it, None)
                require(row and row[:2] == [label, str(i)] and row[2] in ROLES)
                rows.append(row)
            yield label, rows
        require(seen)
    except (ValueError, UnicodeError, IndexError):
        raise SystemExit(f"Catálogo de variables incorrecto en {label}") from None


def check_section(root, combined=False, cascade=False):
    # Exigir también el delimitador y el final real en el flujo combinado.
    with (root / "input").open("rb") as full, (root / "variables-input").open("rb") as alone:
        for line in full:
            if cascade and line == b"@cascade\n":
                raise SystemExit("@cascade antes de @variables")
            if combined and line == b"@media\n":
                raise SystemExit("@media antes de @variables")
            if line == b"@variables\n":
                break
        else:
            raise SystemExit("Falta @variables en el catálogo combinado")
        found = False
        for line in alone:
            if not line.endswith(b"\n") or line.startswith(b"@") or next(full, None) != line:
                raise SystemExit("La sección @variables no coincide con su catálogo")
            found = True
        if not found:
            raise SystemExit("Sección @variables vacía")
        if not combined:
            if next(full, None) is not None:
                raise SystemExit("Datos tras @variables")
            return
        if next(full, None) != b"@media\n":
            raise SystemExit("Falta @media tras @variables")
        found = False
        with (root / "media-input").open("rb") as media:
            for right in media:
                if next(full, None) != right or not right.endswith(b"\n") or right.startswith(b"@"):
                    raise SystemExit("La sección @media no coincide con su catálogo")
                found = True
        if not found:
            raise SystemExit("Sección @media vacía")
        if not cascade:
            if next(full, None) is not None:
                raise SystemExit("La sección @media no coincide con su catálogo")
            return
        if next(full, None) != b"@cascade\n":
            raise SystemExit("Falta @cascade tras @media")
        found = False
        with (root / "cascade-input").open("rb") as last:
            for left, right in zip_longest(full, last):
                if left != right or not right.endswith(b"\n") or right.startswith(b"@"):
                    raise SystemExit("La sección @cascade no coincide con su catálogo")
                found = True
        if not found:
            raise SystemExit("Sección @cascade vacía")


def name(text):
    return text.encode().hex()


def generated(kind, count):
    n = number(count, 10000)
    if kind == "portion" and n == 24:
        return [name("--" + "p" * 22)], False
    if kind == "many" and n == 5000:
        return [name(f"--independent{i}") for i in range(n)] + [name("--over")], False
    if kind == "keys" and n in range(4):
        big = 4095 if n % 2 else 0
        return [name("--" + "j" * 1048574 if i == big else f"--short{i}") for i in range(4096)], False
    if kind == "linear" and n == 10000:
        return [name("--deep9999")], True
    if kind == "serial" and n in (1, 2):
        return [name(f"--r{n}")], True
    if kind == "repeat" and n in (2048, 4096, 8192):
        return [name("--k0")], True
    raise ValueError


TEXT_SIZES = {
    "blocks": (20000,), "broken": (20000,), "fallback": (10000,), "early": (16777216,),
    "plain": (200000,), "token": (1048576,),
    **{x: (45000,) for x in ("escape1", "escape3", "escape4")},
    **{x: (65535, 65536, 65537) for x in ("ascii", "multibyte", "barrier", "hex", "slash", "cr")},
}


@dataclass(frozen=True)
class Answer:
    status: str
    value: str
    remaining: int


class Version:
    def __init__(self, parent=None, bounds=None):
        self.parent = parent
        self.bounds = bounds
        self.results = {}
        self.consumers = {}
        # Las lecturas de los dos canales coinciden si coinciden todos
        # los terminales visibles. El saldo guardado no se consume.
        self.equivalent = parent is None or parent.equivalent
        self.live = True

    def lookup(self, pair, local):
        at = self
        while at is not None:
            if pair in at.results:
                return at.results[pair], at.bounds
            at = None if local else at.parent
        return None, (0, 0, 0)


class Variables:
    def __init__(self, comparison):
        self.c = comparison
        self.total = Counter()
        self.random = Counter()
        self.distinct = set()

    def header(self, fields, *extra):
        self.c.width = 96 + sum(len(v) + 1 for v in fields)
        self.c.read(self.case)
        return self.c.check(*({v} for v in fields), *extra, node=fields[1] + fields[2])

    def answer(self, op, ch, key, bounds, work="-", present=True):
        depth, size, initial = bounds
        # El nombre proviene de la operación. El texto no puede superar ni
        # el límite de bytes ni las unidades de trabajo de su productor.
        self.c.width = 256 + len(key) + 2 * min(max(size, 0), initial)
        self.c.read(self.case)
        prefix = [self.case, self.ordinal, op, self.version, ch, key, work]
        schema = ("1", {"V", "I", "W"}, "span", FLAG, "work64") if present else ("0", "-", "-", "-", "-")
        row = self.c.check(*({v} for v in prefix), *schema, node=self.ordinal + op + ch)
        self.total["results"] += 1
        if not present:
            self.total["absent"] += 1
            return None
        status, value, exhausted, remaining = row[8:]
        left = number(remaining, initial)
        require((status == "W") == (exhausted == "1"))
        if status == "V":
            minimum = 1 if op in ("R", "Y", "L", "K") else 0
            require(depth >= minimum and len(blob(value)) <= min(size, initial - left))
        else:
            require(value == "_")
        self.total[status] += 1
        if self.is_random and op in ("E", "Q", "X"):
            self.random[status + ("0" if value == "_" else "+")] += 1
            if status == "W":
                self.random["left" if left else "zero"] += 1
            if op == "E" and status == "V" and value == name("recovered"):
                self.random["recovery"] += 1
        return Answer(status, value, left)

    def remember(self, version, ch, identity, bounds, result, named):
        # Tanto R e Y como las proyecciones de C calculan la misma raíz
        # si coinciden lote, padre, nombre, vista y límites. Un consumidor
        # depende solo de su versión retenida, aunque cambie el lote.
        equivalent = version.equivalent
        if named:
            if identity in self.initial:
                require(result is not None and result.status != "V")
            equivalent = equivalent and self.same_sources
            cache = self.roots
        else:
            cache = version.consumers
        query = (version if named else None), "N" if equivalent else ch, identity, bounds
        require(cache.setdefault(query, result) == result)

    def prepare(self, row):
        op, args = row[2], row[3:]
        self.roots = {}
        self.initial = set()
        self.same_sources = True
        self.single = False
        self.recipe = None
        if op == "P":
            n = number(args[0], 512)
            require(len(args) == 1 + 4 * n)
            self.keys = args[1::4]
            for i in range(1, len(args), 4):
                blob(args[i])
                blob(args[i + 1])
                require(args[i + 2] in FLAG)
                if args[i + 3] != "-":
                    blob(args[i + 3])
                if args[i + 2] == "1":
                    self.initial.add(args[i])
                elif args[i + 3] not in ("-", args[i + 1]):
                    self.same_sources = False
        elif op == "G":
            self.keys, self.single = generated(*args)
            self.recipe = args[0]
        else:
            body, dropped, count, *self.keys = args
            raw = blob(body)
            size = len(raw)
            # D e I no anuncian los originales. Sin apertura de comentario
            # ni siquiera es posible una diferencia debida al enmascarado.
            self.same_sources = not self.keys or b"/*" not in raw
            require(len(self.keys) == number(count, 512) and len(self.keys) <= size)
            require(number(dropped, 2, -1) in (-1, 0, 1, 2))
            for key in self.keys:
                decoded = blob(key)
                require(decoded.startswith(b"--") and 2 < len(decoded) <= 3 * size)
        require(len(self.keys) == len(set(self.keys)) and ABSENT not in self.keys)
        self.header(row)

    def get(self, text):
        scope = self.versions[number(text, len(self.versions) - 1)]
        require(scope.live)
        return scope

    def create(self, row):
        require(row[3] == str(len(self.versions)))
        parent = self.get(row[4])
        self.total["versions"] += 1
        if row[2] == "H":
            require(row[5:] == ["50000"])
            self.versions.append(Version(parent))
            self.header(row, "0")
            return
        require(self.keys is not None and not self.single)
        bounds = limits(row[5:])
        scope = Version(parent, bounds)
        self.versions.append(scope)
        self.header(row, str(len(self.keys)))
        for key in [*self.keys, ABSENT]:
            for ch in "NB":
                present = key != ABSENT
                result = self.answer("R", ch, key, bounds, present=present)
                self.remember(parent, ch, key, bounds, result, True)
                for role in ("L", "K"):
                    require(self.answer(role, ch, key, bounds, present=present) == result)
                if present:
                    scope.results[ch, key] = result
                    if self.recipe == "many":
                        if key == name("--over"):
                            require(result.status == "W")
                        else:
                            require(result.status == "V" and result.value == name("x" * 32))
                    if self.recipe in ("keys", "portion"):
                        expect = "x" if self.recipe == "keys" else "short"
                        require(result.status == "V" and result.value == name(expect))
            if key != ABSENT:
                normal, backdrop = (scope.results[ch, key] for ch in "NB")
                if (normal.status, normal.value) != (backdrop.status, backdrop.value):
                    scope.equivalent = False
                if self.is_random:
                    self.random["different"] += normal.value != backdrop.value

    def query(self, row):
        op, ch = row[2], row[4]
        scope = self.get(row[3])
        require(ch in ("N", "B"))
        if op in ("L", "K"):
            require(len(row) == 6)
            blob(row[5])
            self.header(row)
            result, producer = scope.lookup((ch, row[5]), op == "L")
            require(self.answer(op, ch, row[5], producer, present=result is not None) == result)
            return
        named = op in ("R", "Y")
        sweep = op in ("Y", "Z")
        key = row[5] if named else "-"
        present = True
        if named:
            require(self.keys is not None)
            present = key in self.keys
            if self.single:
                require(present and op == "R")
        if op == "T":
            require(number(row[6]) in TEXT_SIZES[row[5]])
            identity = (row[5], row[6])
            bounds = limits(row[7:])
        else:
            data = blob(row[5])
            identity = key if named else data.partition(b"\0")[0]
            bounds = limits(row[6:9])
        depth, size, work = bounds
        if sweep:
            require(len(row) == 10 and work == NORMAL and present)
            cap = number(row[9], 8192, 1)
            header = self.header(row, "work64")
            cost = number(header[-1], cap)
            require(cost <= MAX_WORK - 2)
        elif op == "X":
            require(len(row) == 9)
            flags = self.header(row, FLAG, FLAG)[-2:]
            require(self.flags.setdefault(row[5], flags) == flags)
        else:
            if op == "M":
                require(len(row) in (11, 12))
                for fragment in row[9:]:
                    blob(fragment)
                if self.case.startswith("matrix-"):
                    self.total["matrix"] += 1
                if self.case.startswith("split-"):
                    self.total["split"] += 1
            elif op == "E":
                require(len(row) == 10)
                blob(row[9])
                if self.case.startswith("independent-"):
                    self.total["pairs"] += 1
            else:
                require(len(row) == (10 if op == "T" else 9))
            self.header(row)
        result = self.answer(op, ch, key, bounds, str(work), present)
        self.remember(scope, ch, identity, bounds, result, named)
        if op == "E":
            require(result.status == "V" and result.value == row[9])
        if op == "M":
            require(result.status == "V")
        if named and self.recipe in ("serial", "repeat"):
            require(result.status == "V" and result.value == "_")
        if named and self.recipe == "linear":
            require(result.status == ("W" if work == NORMAL else "V" if depth == 10000 else "I"))
            if result.status == "V":
                require(result.value == name("end"))
        if op == "T":
            kind, n = row[5], int(row[6])
            if kind == "blocks":
                require(result.status == "V" and len(blob(result.value)) == 2 * n)
            elif kind == "broken":
                require(result.status == "I")
            elif kind == "early" and work == NORMAL:
                require(result.status == "V" and result.value == name("ok"))
            elif kind in ("ascii", "multibyte", "barrier", "hex", "slash", "cr"):
                require(result.status == ("V" if n <= size else "I"))
                if result.status == "V":
                    require(len(blob(result.value)) == n)
            else:
                require(result.status == "W")
        if sweep:
            require(result.status != "W" and work - result.remaining == cost)
            self.total["sweeps"] += 1
            self.total["trials"] += cost + 2
            for available in range(cost + 2):
                trial_limits = depth, size, available
                trial = self.answer(op, ch, key, trial_limits, str(available))
                self.remember(scope, ch, identity, trial_limits, trial, named)
                if available < cost:
                    require(trial.status == "W")
                else:
                    require(trial == Answer(result.status, result.value, available - cost))
        if self.is_random:
            self.queries += 1

    def scenario(self, label, rows):
        self.case = label
        self.c.case = label
        self.versions = [Version()]
        self.flags = {}
        self.roots = {}
        self.keys = None
        self.single = False
        self.recipe = None
        self.total["cases"] += 1
        self.is_random = label.startswith("random-")
        self.queries = 0
        self.c.operation = "0 B"
        self.header(rows[0])
        for row in rows[1:]:
            self.total["operations"] += 1
            self.ordinal, op = row[1:3]
            self.c.operation = f"{self.ordinal} {op}"
            self.version = row[3]
            if op in ("P", "D", "I", "G"):
                self.prepare(row)
            elif op in ("C", "H"):
                self.create(row)
            elif op == "F":
                require(len(row) == 4 and row[3] != "0")
                self.get(row[3]).live = False
                self.header(row)
            else:
                self.query(row)
        if self.is_random:
            require(self.queries >= 4 and 1 <= len(self.versions) - 1 <= 5)
            require(label == f"random-{self.random['cases']}")
            fingerprint = tuple(tuple(row[2:]) for row in rows[1:])
            require(fingerprint not in self.distinct)
            self.distinct.add(fingerprint)
            self.random["cases"] += 1
            self.random["queries"] += self.queries

    def finish(self):
        c, t, r = self.c, self.total, self.random
        if r:
            if r["cases"] != 4000 or not all(r[k] for k in
                    ("V0", "V+", "I0", "zero", "left", "recovery", "different")):
                c.fail()
            c.report(f"{r['cases']} escenarios aleatorios, {r['queries']} consultas, {r['V0']} válidas vacías, "
                     f"{r['V+']} válidas no vacías, {r['I0']} inválidas, {r['zero']} agotadas sin saldo, "
                     f"{r['left']} agotadas con saldo, {r['recovery']} recuperaciones, "
                     f"{r['different']} diferencias de texto entre vistas")
        if t["matrix"] and (t["matrix"], t["pairs"], t["split"]) != (6724, 21, 25):
            c.fail()
        c.report(f"{t['matrix']} consultas de matriz, {t['pairs']} pares explícitos, {t['split']} particiones")
        c.report(f"{t['operations']} operaciones, {t['versions']} versiones, {t['sweeps']} barridos, "
                 f"{t['trials']} intentos adicionales")
        c.report(f"{t['results']} resultados, {t['V']} válidos, {t['I']} inválidos, "
                 f"{t['W']} agotados, {t['absent']} ausentes")
        if c.row != t["cases"] + t["operations"] + t["results"]:
            c.fail()
        c.report(f"{t['cases']} casos, {c.row} filas idénticas")


def compare(c):
    capture = bool(c.controls)
    if capture:
        c.sample = []
    c.start(10, "@variables")
    reader = Variables(c)
    for label, rows in catalog(c.root / "variables-input"):
        try:
            if capture and label == "root-budgets":
                c.sample = ["@variables\n"]
            reader.scenario(label, rows)
            if c.sample is not None:
                prefix = {"var-check": "variable-sample", "root-budgets": "variable-budgets"}[label]
                text = "".join(" ".join(row) + "\n" for row in rows)
                (c.root / (prefix + "-input")).write_text(text)
                (c.root / (prefix + "-output")).write_text("".join(c.sample))
                c.sample = None
        except (ValueError, TypeError, KeyError, IndexError):
            c.fail()
    reader.finish()
