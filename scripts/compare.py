"""Comparación diferencial por etapa. Los F32 se comparan por sus bits salvo NaN."""
import math
import re
import struct
import sys
from pathlib import Path


def field(token, kind):
    if kind in ("bits64", "bits32", "resolved", "channel"):
        if kind == "resolved" and token == "none":
            return None
        if not token.isascii() or not token.isdecimal():
            raise ValueError(token)
        bits = int(token)
        value = struct.unpack("!d", struct.pack("!Q", bits))[0]
        if not math.isfinite(value) or (kind == "channel" and not 0 <= value <= 1):
            raise ValueError(token)
        if kind != "bits64" and struct.unpack("!f", struct.pack("!f", value))[0] != value:
            raise ValueError(token)
        return bits
    if kind == "f":
        value = float(token)
        if math.isnan(value):
            return "nan"
        if math.isinf(value) and token.lower().lstrip("+-") != "inf":
            raise ValueError(token)
        return struct.pack("!f", value)
    if kind == "i" and token.isascii() and token.isdecimal():
        return int(token)
    if kind == "b" and token in ("b0", "b1"):
        return token
    if kind == "basis" and token in ("auto", "length", "content"):
        return token
    if kind not in ("i", "b", "basis") and token == kind:
        return token
    raise ValueError(token)


def catalog(path):
    """La secuencia y el tamaño de las listas se leen de la entrada, no de las salidas."""
    seen = set()
    count = 0
    for row in path.read_text().splitlines():
        op, *fields = row.split()
        if op == "items":
            count = 0
        elif op == "item":
            count += 1
        else:
            case = fields[0]
            if case in seen or (op == "null" and count != 0):
                raise SystemExit(f"Catálogo Flex incorrecto en {case}")
            seen.add(case)
            yield case, "resolve" if op == "null" else op, count


def length_catalog(path):
    seen = set()
    for row in path.read_text().splitlines():
        case, op, nested, value, source = row.split()
        if (case in seen or op not in ("unit", "length", "with", "literal", "calc")
                or nested not in ("0", "1") or (nested == "1" and op not in ("with", "calc"))
                or not math.isfinite(float(value))):
            raise SystemExit(f"Catálogo de longitudes incorrecto en {case}")
        if source != "_":
            bytes.fromhex(source).decode("utf-8")
        seen.add(case)
        yield case, op, nested


def color_catalog(path):
    seen = set()
    for row in path.read_text().splitlines():
        case, op, source = row.split()
        text = "" if source == "_" else bytes.fromhex(source).decode("utf-8")
        if (case in seen or op not in ("bytes", "rgba", "strict", "color")
                or (op == "bytes" and not re.fullmatch(r"#[a-f0-9]{8}", text))):
            raise SystemExit(f"Catálogo de colores incorrecto en {case}")
        seen.add(case)
        yield case, op


class Comparison:
    def __init__(self, root, mode):
        self.mode = mode
        self.expected = iter((root / "expected").read_text().splitlines())
        self.actual = iter((root / mode).read_text().splitlines())

    def fail(self):
        raise SystemExit(f"etapa {self.stage}, {self.mode}, caso {self.case}, fila {self.row}: "
                         f"AetherUI [{self.a}], Nexo.UI [{self.b}]")

    def read(self, case):
        self.row += 1
        self.case = case
        self.a = next(self.expected, None)
        self.b = next(self.actual, None)
        if not self.a or not self.b:
            self.fail()
        return self.a.split()

    def check(self, *schema):
        try:
            for row in (self.a, self.b):
                if len(row.split()) != len(schema):
                    self.fail()
            expected = [field(x, k) for x, k in zip(self.a.split(), schema)]
            actual = [field(x, k) for x, k in zip(self.b.split(), schema)]
            if expected != actual:
                self.fail()
            return expected
        except (ValueError, OverflowError, struct.error):
            self.fail()

    def start(self, stage, marker):
        self.stage = stage
        self.row = -1
        self.read("cabecera")
        self.check(marker)

    def finish(self):
        self.a = next(self.expected, None)
        self.b = next(self.actual, None)
        if self.a is not None or self.b is not None:
            self.case = "fin"
            self.row += 1
            self.fail()

    def geometry(self):
        self.start(1, "@geometry")
        for _ in range(8326 + 64):
            fields = self.read("geometría")
            self.check(*("b" if x.startswith("b") else "f" for x in fields))
        print(f"etapa 1, {self.mode}, {self.row} filas idénticas")

    def resolution(self, case, count):
        *_, lines = self.check(case, "resolve", "ok", str(count), "i")
        if lines > count or bool(lines) != bool(count):
            self.fail()
        for i in range(count):
            self.read(case)
            self.check(case, "item", str(i), "f", "f", "f", "b", "f")
        start = 0
        for i in range(lines):
            row = self.read(case)
            # El vector de índices de C++ y el intervalo expandido de Nexo deben
            # cubrir el mismo tramo consecutivo y no vacío de la lista original.
            size = len(row) - 5
            if size <= 0 or start + size > count:
                self.fail()
            indices = map(str, range(start, start + size))
            self.check(case, "line", str(i), "f", str(size), *indices)
            start += size
        if start != count:
            self.fail()

    def flex(self, cases):
        self.start(2, "@flex")
        for case, op, count in cases:
            row = self.read(case)
            if op == "new":
                self.check(case, op, "basis", "b", "f", "f", "b", "b", "f",
                           "b", "b", "b", "b", "f", "f", "f", "f")
            elif op in ("resolve", "hypothetical") and row[2:3] == ["err"]:
                self.check(case, op, "err", "NonFiniteHypothetical")
            elif op == "resolve":
                self.resolution(case, count)
            else:
                self.check(case, op, "ok", "f")
        print(f"etapa 2, {self.mode}, {len(cases)} casos, {self.row} filas idénticas")

    def lengths(self, cases):
        self.start(3, "@lengths")
        for case, op, nested in cases:
            row = self.read(case)
            if row[3:4] == ["err"]:
                self.check(case, op, nested, "err")
                continue
            prefix = [case, op, nested, "ok"]
            if op == "literal":
                prefix.append("bits64")
            fields = row[len(prefix):]
            if fields[:1] == ["number"] and op in ("literal", "calc"):
                self.check(*prefix, "number", "bits64")
                continue
            if len(fields) < 2 or fields[0] != "dimension":
                self.fail()
            unit = fields[1]
            if op == "calc" and unit != "linear":
                self.fail()
            if unit == "linear" and op in ("length", "with", "calc"):
                count = 6
            elif unit == "auto" and op in ("length", "with"):
                count = 0
            elif unit in ("px", "em", "rem", "vw", "vh", "vmin", "vmax") or (unit == "%" and op != "unit"):
                count = 1
            else:
                self.fail()
            self.check(*prefix, "dimension", unit, *(["bits32"] * count), "resolved", "resolved", "resolved")
        print(f"etapa 3, {self.mode}, {self.row} filas idénticas")

    def colors(self, cases):
        self.start(4, "@colors")
        for case, op in cases:
            row = self.read(case)
            if op != "bytes" and row[2:3] == ["err"]:
                self.check(case, op, "err")
                continue
            # Un símbolo solo tiene canales tras resolverlo. Los valores de
            # estilo se prueban en dos contextos, también para los concretos.
            symbolic = op == "color" and row[3:4] == ["current"]
            groups = (0 if symbolic else 1) + (2 if op == "color" else 0)
            self.check(case, op, "ok", "current" if symbolic else "concrete",
                       *(["channel"] * (4 * groups)))
        print(f"etapa 4, {self.mode}, {self.row} filas idénticas")


def main(root):
    cases = list(catalog(root / "flex-input"))
    lengths = list(length_catalog(root / "lengths-input"))
    colors = list(color_catalog(root / "colors-input"))
    if not cases:
        raise SystemExit("No hay casos Flex")
    if not lengths:
        raise SystemExit("No hay casos de longitudes")
    if not colors:
        raise SystemExit("No hay casos de colores")
    for mode in ("run", "build"):
        comparison = Comparison(root, mode)
        comparison.geometry()
        comparison.flex(cases)
        comparison.lengths(lengths)
        comparison.colors(colors)
        comparison.finish()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
