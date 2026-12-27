"""Comparación diferencial por etapa. Los F32 se comparan por sus bits salvo NaN."""
import argparse
import copy
import math
import re
import struct
from pathlib import Path


def utf8(token):
    if token == "_":
        return ""
    value = bytes.fromhex(token)
    if not value or value.hex() != token:
        raise ValueError(token)
    return value.decode("utf-8")


def field(token, kind):
    if isinstance(kind, (set, frozenset)):
        if token not in kind:
            raise ValueError(token)
        return token
    if kind in ("text", "optional-text"):
        if token == "-" and kind == "optional-text":
            return token
        if "\0" in utf8(token):
            raise ValueError(token)
        return token
    if kind == "u32":
        if not token.isascii() or not token.isdecimal() or not 0 <= int(token) < 2**32 or str(int(token)) != token:
            raise ValueError(token)
        return token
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


# Cada argumento tiene un dominio. Una etiqueta designa siempre el nodo
# creado con ese nombre dentro del documento actual.
DOM_ARGS = {
    "new": (), "document": (), "inspect": ("node",), "find": ("text",),
    "element": ("label", "text"), "text": ("label", "text"), "comment": ("label", "text"),
    "append": ("node", "child"), "remove": ("node", "child"), "at": ("node", "index"),
    "attribute": ("node", "text"), "class": ("node", "text"), "state": ("node", "u32"),
    "set": ("node", "text", "text"),
}


def dom_catalog(path):
    seen = set()
    labels = frozenset()
    sets = 0
    for index, line in enumerate(path.read_text().splitlines(), 1):
        fields = line.split()
        try:
            case, op, *args = fields
            if case in seen or not re.fullmatch(r"[a-zA-Z0-9-]+", case):
                raise ValueError(case)
            seen.add(case)
            if op == "new":
                labels = frozenset(["root"])
                sets = 0
            if not labels or op not in DOM_ARGS or len(args) != len(DOM_ARGS[op]):
                raise ValueError(op)
            for value, kind in zip(args, DOM_ARGS[op]):
                if kind == "text":
                    utf8(value)
                elif kind == "label":
                    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", value) or value in labels:
                        raise ValueError(value)
                    labels = labels | {value}
                elif kind == "index":
                    if str(int(value)) != value or not -2**31 <= int(value) < 2**31:
                        raise ValueError(value)
                elif kind == "u32":
                    field(value, "u32")
                elif value not in labels or (kind == "child" and value == "root"):
                    raise ValueError(value)
            sets += op == "set"
        except ValueError:
            raise SystemExit(f"Catálogo DOM incorrecto en fila {index}: {line}") from None
        yield fields, labels, sets


def dom_schema(fields, labels, sets, output):
    # El prefijo se exige literalmente, incluidos operación y argumentos.
    schema = [{token} for token in fields]
    ref = labels | {"-"}
    op = fields[1]
    if op in ("inspect", "element", "text", "comment"):
        row = output[len(fields):]
        positions = {str(i) for i in range(len(labels))}
        sizes = positions | {"-"}
        schema.extend([{"0", "1", "2", "3"}, positions, ref, sizes, "b", "text",
                       "optional-text", "u32", "b", "b", "b", {"0", "1", "2"}])
        # La referencia C solo determina las longitudes variables, acotadas
        # por las creaciones y escrituras anteriores del catálogo.
        count = int(field(row[12], positions))
        children = row[13:13 + count]
        if len(set(children)) != count or fields[2] in children:
            raise ValueError(children)
        schema.extend([{str(count)}, *([labels - {"root"}] * count)])
        attrs = int(row[13 + count])
        if not 0 <= attrs <= sets or len(row) != 14 + count + attrs * 2:
            raise ValueError(attrs)
        keys = [utf8(k) for k in row[14 + count::2]]
        if keys != sorted(set(keys)):
            raise ValueError(keys)
        schema.extend([{str(attrs)}, *(["text", "text"] * attrs)])
    else:
        schema.extend({
            "new": ["0", "-", "-"], "document": ["0", ref, ref], "find": [ref],
            "append": [{"ok", "cycle"}], "remove": [{"ok", "not-child"}],
            "at": [ref, "optional-text", "optional-text"], "class": ["b"],
            "set": [{"ok", "not-element"}], "attribute": ["b", "optional-text"],
            "state": ["b", "u32"],
        }[op])
    return schema


# Columna desde cero y sustitución en una copia independiente de la fila.
# Los dos controles de grow parten del mismo elemento sin acumular cambios.
CONTROLS = {
    (1, "geometría"): [("cero con signo", 2, "-0")],
    (2, "grow"): [("congelado", 6, "b0"), ("objetivo", 5, "101")],
    (3, "unit-px"): [("unidad", 5, "em")],
    (3, "round-literal"): [("bit de Original", 4, "4607182419068452865")],
    (3, "half-calc0"): [("coeficiente px", 6, "4620693217682128896")],
    (4, "symbol-rgba"): [("éxito de color", 2, "ok")],
    (4, "symbol-color"): [("símbolo", 3, "concrete")],
    (4, "zero-alpha-rgba"): [("bit de canal", 5, "3936146074321813504")],
    (4, "round-alpha-strict"): [("bit de alfa", 7, "4602678819172646912")],
    (4, "same-context-color"): [("segunda resolución", 15, "0")],
    (5, "control-order"): [("orden de hijos", slice(16, 18), ["second", "first"])],
    (5, "control-winner"): [("ganador de ID", 3, "second")],
    (5, "control-empty"): [("presencia de vacío", 5, "-")],
    (5, "control-attribute"): [("byte de atributo", 5, "434146c388")],
    (5, "control-state"): [("estado", 5, "6")],
    (5, "control-rejection"): [("rechazo de ciclo", 4, "ok")],
}


class Comparison:
    def __init__(self, root, mode, controls=False):
        self.controls = CONTROLS.copy() if controls else {}
        self.mode = mode
        self.expected = iter((root / "expected").read_text().splitlines())
        self.actual = iter((root / mode).read_text().splitlines())

    def diagnostic(self):
        return (f"etapa {self.stage}, {self.mode}, caso {self.case}, fila {self.row}: "
                f"AetherUI [{self.a}], Nexo.UI [{self.b}]")

    def fail(self):
        raise SystemExit(self.diagnostic())

    def read(self, case):
        self.row += 1
        self.case = case
        self.a = next(self.expected, None)
        self.b = next(self.actual, None)
        if not self.a or not self.b:
            self.fail()
        return self.a.split()

    def check(self, *schema):
        result = self.validate(schema)
        key = (self.stage, self.case)
        if key in self.controls:
            if self.stage == 1 and self.row != 2:
                return result
            if self.stage == 2 and self.b.split()[1:3] != ["item", "0"]:
                return result
            for name, column, value in self.controls.pop(key):
                altered = self.b.split()
                altered[column] = value
                probe = copy.copy(self)
                probe.b = " ".join(altered)
                try:
                    probe.validate(schema)
                except SystemExit as error:
                    if error.code != probe.diagnostic():
                        raise
                    print(f"Control negativo correcto ({name}), {error}")
                else:
                    raise SystemExit(f"El comparador aceptó el cambio en {name}")
        return result

    def validate(self, schema):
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
        if self.controls:
            raise SystemExit(f"Controles ausentes: {list(self.controls)}")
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


    def dom(self, cases):
        self.start(5, "@dom")
        for fields, labels, sets in cases:
            row = self.read(fields[0])
            try:
                schema = dom_schema(fields, labels, sets, row)
            except (ValueError, IndexError):
                self.fail()
            self.check(*schema)
        print(f"etapa 5, {self.mode}, {self.row} filas idénticas")


def main(root, controls=False):
    cases = list(catalog(root / "flex-input"))
    lengths = list(length_catalog(root / "lengths-input"))
    colors = list(color_catalog(root / "colors-input"))
    dom = list(dom_catalog(root / "dom-input"))
    if not dom:
        raise SystemExit("No hay casos DOM")
    if not cases:
        raise SystemExit("No hay casos Flex")
    if not lengths:
        raise SystemExit("No hay casos de longitudes")
    if not colors:
        raise SystemExit("No hay casos de colores")
    for mode in ("run", "build"):
        comparison = Comparison(root, mode, controls and mode == "run")
        comparison.geometry()
        comparison.flex(cases)
        comparison.lengths(lengths)
        comparison.colors(colors)
        comparison.dom(dom)
        comparison.finish()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    main(args.root, args.controls)
