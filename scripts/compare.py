"""Comparación diferencial por etapa. Los F32 se comparan por sus bits salvo NaN."""
import math
import struct
import sys
from pathlib import Path


def field(token, kind):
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


def main(root):
    cases = list(catalog(root / "flex-input"))
    if not cases:
        raise SystemExit("No hay casos Flex")
    for mode in ("run", "build"):
        comparison = Comparison(root, mode)
        comparison.geometry()
        comparison.flex(cases)
        comparison.finish()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
