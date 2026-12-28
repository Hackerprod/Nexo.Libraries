"""Comparación diferencial por etapa. Los F32 se comparan por sus bits salvo NaN."""
import argparse
import copy
from contextlib import ExitStack
import math
import re
import struct
import variable_compare
import media_compare
import cascade_compare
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
    if kind in ("span", "optional-span"):
        if token != "-" or kind == "span":
            utf8(token)
        return token
    if kind in ("text", "optional-text"):
        if token == "-" and kind == "optional-text":
            return token
        if "\0" in utf8(token):
            raise ValueError(token)
        return token
    if kind in ("size", "ref"):
        if kind == "ref" and token == "-":
            return token
        if not token.isascii() or not token.isdecimal() or int(token) >= 2**63 or str(int(token)) != token:
            raise ValueError(token)
        return token
    if kind == "signed32":
        if str(int(token)) != token or not -2**31 <= int(token) < 2**31:
            raise ValueError(token)
        return token
    if kind == "u32":
        if not token.isascii() or not token.isdecimal() or not 0 <= int(token) < 2**32 or str(int(token)) != token:
            raise ValueError(token)
        return token
    if kind == "work64":
        variable_compare.number(token)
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


def input_lines(path):
    with path.open(newline="") as source:
        for index, line in enumerate(source, 1):
            if not line.endswith("\n"):
                raise SystemExit(f"Catálogo {path.name} truncado en fila {index}")
            yield line[:-1]


def counted(cases, name):
    count = 0
    for case in cases:
        count += 1
        yield case
    if not count:
        raise SystemExit(f"No hay casos de {name}")


def catalog(path):
    """La secuencia y el tamaño de las listas se leen de la entrada, no de las salidas."""
    seen = set()
    count = 0
    for row in input_lines(path):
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
    for row in input_lines(path):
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
    for row in input_lines(path):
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
    for index, line in enumerate(input_lines(path), 1):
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


HTML_ARGS = {
    "parse": ("source",), "replace": ("source",), "new": (),
    "element": ("size", "source"), "text": ("size", "source"), "comment": ("size", "source"),
    "detach": ("size", "size"), "append": ("size", "size"),
    "set": ("size", "source", "source"), "state": ("size", "u32"),
}


def html_catalog(path):
    seen = set()
    version = None
    for index, line in enumerate(input_lines(path), 1):
        try:
            case, op, *rest = line.split(" ")
            if not re.fullmatch("[a-zA-Z0-9-]+", case) or case in seen:
                raise ValueError(case)
            seen.add(case)
            kinds = HTML_ARGS[op]
            args, tail = rest[:len(kinds)], rest[len(kinds):]
            if len(tail) < 2 or tail[0] != "?" or len(set(tail[1:])) != len(tail) - 1:
                raise ValueError(tail)
            for token, kind in zip(args, kinds):
                if kind == "source":
                    utf8(token)
                else:
                    field(token, kind)
            for key in tail[1:]:
                utf8(key)
            if op in ("new", "parse"):
                version = 0
            if version is None:
                raise ValueError(op)
            if op in ("parse", "replace"):
                version += 1
        except (KeyError, ValueError):
            raise SystemExit(f"Catálogo HTML incorrecto en fila {index}: {line}") from None
        yield case, op, args, tail[1:], str(version)


class HtmlTree:
    """Comprueba las referencias contra la enumeración y conserva los números tras editar."""

    def prepare(self, op, args):
        self.fresh = op in ("new", "parse", "replace")
        if self.fresh:
            self.limit = 1 if op == "new" else 1 + len(utf8(args[0]).split("\0", 1)[0].encode())
            self.attrs = self.limit - 1
            self.children = {}
            self.parents = {}
            self.kinds = {}
            self.next_id = 0
            if op != "replace":
                self.root_state = "0"
            self.state = {"0": self.root_state}
            return
        parent = args[0]
        if parent not in self.children:
            raise ValueError(parent)
        if op == "state":
            self.state[parent] = args[1]
            if parent == "0":
                self.root_state = args[1]
        elif op == "set":
            if self.kinds[parent] != "1":
                raise ValueError(parent)
            self.attrs += 1
        elif op == "detach":
            child = args[1]
            self.children[parent].remove(child)
            del self.parents[child]
        else:
            if op == "append":
                child = args[1]
                if child == "0" or child not in self.children:
                    raise ValueError(child)
                ancestor = parent
                while ancestor is not None:
                    if ancestor == child:
                        raise ValueError(child)
                    ancestor = self.parents.get(ancestor)
                if child in self.parents:
                    self.children[self.parents[child]].remove(child)
            else:
                child = str(self.next_id)
                self.next_id += 1
                self.limit += 1
                self.children[child] = []
                self.kinds[child] = {"element": "1", "text": "2", "comment": "3"}[op]
            self.children[parent].append(child)
            self.parents[child] = parent

    def node(self, row, style, parent, position, visited, waiting):
        kind, _, _, _, _, tag, text, count, attrs = row[2:11]
        count, attrs = int(field(count, "size")), int(field(attrs, "size"))
        children = row[11:11 + count]
        if (visited + waiting + count > self.limit or attrs > self.attrs or len(row) != 11 + count + attrs * 2
                or len(set(children)) != count or any(int(field(x, "size")) >= self.limit for x in children)):
            raise ValueError(row)
        if self.fresh:
            if (style != str(self.next_id) or (kind in ("2", "3") and count)
                    or (kind == "2" and text == "_")
                    or (kind == "1" and not re.fullmatch("[a-z][a-z0-9_.:-]*", utf8(tag)))):
                raise ValueError(style)
            self.next_id += 1
            self.children[style] = children
            self.kinds[style] = kind
            if style != "0":
                self.parents[style] = parent
        elif self.children[style] != children or self.kinds[style] != kind:
            raise ValueError(children)
        if ((kind == "0") != (style == "0") or (kind == "1") != (tag != "-")
                or (kind != "1" and attrs) or (kind in ("0", "1") and text != "_")):
            raise ValueError(row)
        pairs = row[11 + count:]
        keys = [utf8(x) for x in pairs[::2]]
        if (any(a >= b for a, b in zip(keys, keys[1:])) or any(re.search("[A-Z]", k) for k in keys)
                or self.fresh and any(not re.fullmatch("[a-z0-9_.:-]+", k) for k in keys)):
            raise ValueError(keys)
        schema = [{"0", "1", "2", "3"}, {style}, {parent}, {position}, {self.state.get(style, "0")},
                  "optional-text", "text", "size", "size", *(["size"] * count), *(["text"] * len(pairs))]
        return schema, children, "-" if tag == "-" else utf8(tag), dict(zip(keys, pairs[1::2]))


def selector_catalog(path):
    seen = set()
    with path.open(newline="") as catalog_file:
        for index, line in enumerate(catalog_file, 1):
            try:
                if not line.endswith("\n"):
                    raise ValueError(line)
                case, token = line[:-1].split(" ")
                if case in seen or not re.fullmatch("[a-zA-Z0-9-]+", case):
                    raise ValueError(case)
                seen.add(case)
                yield case, utf8(token).encode()
            except ValueError:
                raise SystemExit(f"Catálogo de selectores incorrecto en fila {index}: {line!r}") from None
    if not seen:
        raise SystemExit("No hay casos de selectores")


BIT = {"0", "1"}
ORIENTATIONS = {"0", "1", "2"}
ELEMENTS = {"0", "1", "2", "3", "4"}


class SelectorTree:
    """Límites independientes de las salidas. Cada rama, paso o componente
    requiere al menos un byte de fuente. Las filas se validan al consumirlas."""

    def __init__(self, comparison, case, source, op):
        self.c = comparison
        self.case = case
        self.op = op
        self.source = source
        self.prefix = source.split(b"\0", 1)[0]
        self.size = len(self.prefix)
        self.branches = self.steps = self.components = self.size
        self.c.operation = op
        # Incluye fuente y anclajes en hexadecimal, incluso U+FFFD tras barra final.
        self.c.width = 256 + len(case) + 24 * self.size

    def check(self, marker, index, *schema):
        self.c.check(marker, str(index), *schema, node=(self.op, marker, index))

    def header(self):
        row = self.c.read(self.case)
        diagnostic = self.op in ("list", "prelude")
        self.c.check({self.case}, self.op, BIT, BIT if diagnostic else "-",
                     {row[2]} if self.op == "strict" else "-", "size", node=(self.op, "header"))
        ok, discarded, count = row[2] == "1", row[3] == "1", int(row[5])
        if (count > self.size or (not ok and count) or (not self.size and (ok or discarded))
                or (ok and not count and not (self.op == "prelude" and discarded))
                or (self.op == "single" and count > 1)
                or (diagnostic and self.size and not ok and not discarded)
                or (self.op == "strict" and ok and (len(self.source) > 65536 or self.prefix != self.source))):
            self.c.fail()
        self.branches -= count
        return count

    def attribute(self, index):
        row = self.c.read(self.case)
        presence = row[3] == "0"
        self.check("A", index, "text", set("0123456"), "-" if presence else "text",
                   "0" if presence else ORIENTATIONS, BIT)
        if row[2] == "_" or re.search("[A-Z]", utf8(row[2])):
            self.c.fail()

    def pseudo(self, index, depth, forbidden):
        row = self.c.read(self.case)
        kind = int(field(row[2], "size"))
        if kind > 12:
            self.c.fail()
        state = "-"
        if kind == 0:
            state = {str(1 << i) for i in range(10)}
        elif kind == 1:
            state = {"16", "128"}
        signed = "signed32" if kind == 8 else "-"
        self.check("P", index, str(kind), state, signed, signed, "size" if kind >= 9 else "-")
        if kind >= 9:
            count = int(row[6])
            if (count > self.branches or (not count and (kind >= 11 or self.op == "strict"))
                    or (self.op == "strict" and depth >= 32)):
                self.c.fail()
            self.branches -= count
            if count:
                return (0, count, None, depth + 1, forbidden or kind >= 11)

    def step(self, index, last, anchor, depth, forbidden, children):
        row = self.c.read(self.case)
        ids, classes, attrs, pseudos = (int(field(x, "size")) for x in row[4:8])
        self.components -= ids + classes + attrs + pseudos
        if self.components < 0 or len(row) != 8 + ids + classes:
            self.c.fail()
        self.check("T", index, "0" if last else set("1234"), "optional-text", "size", "size", "size", "size",
                   *(["text"] * (ids + classes)))
        if ("_" in row[3:] or (row[3] != "-" and re.search("[A-Z]", utf8(row[3])))):
            self.c.fail()
        if not index and anchor != [row[8] if ids else "-", row[8 + ids] if classes else "-", row[3]]:
            self.c.fail()
        for i in range(attrs):
            self.attribute(i)
        for i in range(pseudos):
            group = self.pseudo(i, depth, forbidden)
            if group:
                children.append(group)

    def run(self):
        count = self.header()
        pending = [(0, count, None, 0, False)] if count else []
        while pending:
            index, count, previous, depth, forbidden = pending.pop()
            row = self.c.read(self.case)
            source = self.prefix.hex() if not depth and self.op == "single" else "-"
            self.check("S", index, "size", {source}, "size", "size", "size", "u32",
                       "optional-text", "optional-text", "optional-text", ELEMENTS,
                       ORIENTATIONS if row[11] == "4" else "0", BIT, {"-1", "0", "1"})
            steps = int(row[2])
            self.steps -= steps
            spec = tuple(map(int, row[4:7]))
            order = 0 if previous is None else int(spec > previous) - int(spec < previous)
            anchor = row[8:11]
            if (not steps or self.steps < 0 or sum(spec) > self.size or int(row[7]) > 255
                    or (forbidden and row[11] != "0") or (depth and row[11] == "3")
                    or (row[11] == "4" and (depth or self.op != "prelude"))
                    or (row[13] == "1") != (anchor == ["-", "-", "-"]) or int(row[14]) != order):
                self.c.fail()
            if index + 1 < count:
                pending.append((index + 1, count, spec, depth, forbidden))
            children = []
            for i in range(steps):
                self.step(i, i == steps - 1, anchor, depth, forbidden, children)
            pending.extend(reversed(children))



MATCH_ARGS = {
    **HTML_ARGS, "cycle": ("size", "size"), "unrelated": ("size", "size"),
    "compile": ({"single", "list", "prelude", "strict"}, "source"), "query": ("size", "size"),
}


def match_catalog(path):
    seen = set()
    with path.open(newline="") as source:
        for line_no, line in enumerate(source, 1):
            try:
                if not line.endswith("\n"):
                    raise ValueError(line)
                case, op, *args = line[:-1].split(" ")
                if not re.fullmatch("[a-zA-Z0-9-]+", case) or case in seen:
                    raise ValueError(case)
                if not seen and op not in ("new", "parse"):
                    raise ValueError(op)
                kinds = MATCH_ARGS[op]
                if len(args) != len(kinds):
                    raise ValueError(args)
                for token, kind in zip(args, kinds):
                    if kind == "source":
                        utf8(token)
                    else:
                        field(token, kind)
                seen.add(case)
            except (KeyError, ValueError):
                raise SystemExit(f"Catálogo de coincidencias incorrecto en fila {line_no}: {line!r}") from None
            yield case, op, args


class MatchTree:
    """La topología HTML se recibe al crear el documento. A partir de ahí
    solo las operaciones del catálogo pueden cambiar sus intervalos."""

    def __init__(self, comparison):
        self.c = comparison
        self.tree = HtmlTree()
        self.rule = None
        self.queries = self.random = self.hits = 0

    def project(self, row, prefix):
        tree = self.tree
        count = int(field(row[len(prefix)], "size"))
        if not 1 <= count <= tree.limit or len(row) != len(prefix) + 1 + 2 * count:
            self.c.fail()
        self.c.check(*prefix, str(count), "0", "-1", *([{"1", "2", "3"}, "size"] * (count - 1)))
        ancestors = []
        for i in range(count):
            node = str(i)
            start = len(prefix) + 1 + 2 * i
            kind, parent = row[start:start + 2]
            if i:
                while ancestors and ancestors[-1] != parent:
                    ancestors.pop()
                if not ancestors or tree.kinds[parent] not in ("0", "1"):
                    self.c.fail()
                tree.parents[node] = parent
                tree.children[parent].append(node)
            tree.kinds[node] = kind
            tree.children[node] = []
            ancestors.append(node)
        tree.next_id = count

    def reject(self, op, parent, child):
        tree = self.tree
        if parent not in tree.children or child not in tree.children or child == "0":
            self.c.fail()
        if op == "unrelated":
            if tree.parents.get(child) == parent:
                self.c.fail()
        else:
            ancestor = parent
            while ancestor != child:
                if ancestor not in tree.parents:
                    self.c.fail()
                ancestor = tree.parents[ancestor]

    def compile(self, row, prefix, mode, source):
        self.c.check(*prefix, BIT, BIT if mode in ("list", "prelude") else "-", "size", node="compile")
        ok, discarded, count = row[4] == "1", row[5] == "1", int(row[6])
        data = utf8(source).encode()
        size = len(data.split(b"\0", 1)[0])
        if (count > size or (not ok and count) or (not size and (ok or discarded))
                or (ok and not count and not (mode == "prelude" and discarded))
                or (mode == "single" and count > 1)
                or (mode in ("list", "prelude") and size and not ok and not discarded)
                or (mode == "strict" and ok and (len(data) > 65536 or size != len(data)))):
            self.c.fail()
        self.rule = (mode, count) if ok else None

    def result(self, case, mode, index, subject, interval):
        union = index == "union"
        marker = "union" if union else "branch"
        number = "-" if union else str(index)
        self.c.operation = f"query {mode} {marker} {number}"
        row = self.c.read(case)
        count = int(field(row[4], "size"))
        if count > len(interval) or len(row) != count + 5:
            self.c.fail()
        self.c.check({case}, marker, number, BIT, "size", *(["size"] * count), node=index)
        hit, result = row[3] == "1", row[5:]
        if hit and self.tree.kinds[subject] != "1":
            self.c.fail()
        if subject in interval and hit != (subject in result):
            self.c.fail()
        previous = -1
        for node in result:
            if node not in interval or interval[node] <= previous or self.tree.kinds[node] != "1":
                self.c.fail()
            previous = interval[node]
        return hit, result

    def query(self, case, prefix, subject, root):
        if self.rule is None or subject not in self.tree.children or root not in self.tree.children:
            self.c.fail()
        mode, count = self.rule
        self.c.check(*prefix, mode, str(count))
        interval = {}
        stack = [root]
        while stack:
            node = stack.pop()
            interval[node] = len(interval)
            stack.extend(reversed(self.tree.children[node]))
        self.c.width = 128 + len(case) + len(interval) * (1 + len(str(self.tree.next_id)))
        any_hit, all_nodes = False, set()
        for index in range(count):
            hit, found = self.result(case, mode, index, subject, interval)
            any_hit |= hit
            all_nodes.update(found)
        if mode != "single":
            hit, found = self.result(case, mode, "union", subject, interval)
            if hit != any_hit or set(found) != all_nodes:
                self.c.fail()
        self.queries += 1
        if case.startswith("random-"):
            if case != f"random-{self.random}" or not count:
                self.c.fail()
            self.random += 1
            self.hits += any_hit

    def run(self, case, op, args):
        self.c.operation = op
        prefix = [{token} for token in (case, op, *args)]
        size = len(case) + len(op) + sum(map(len, args))
        # Un par (tipo, padre) por nodo nuevo, acotado por los bytes HTML.
        self.c.width = 128 + size
        if op in ("parse", "replace"):
            self.c.width += (1 + len(args[0]) // 2) * (4 + len(str(size)))
        row = self.c.read(case)
        if op == "compile":
            self.compile(row, prefix, *args)
        elif op == "query":
            self.query(case, prefix, *args)
        elif op in ("cycle", "unrelated"):
            self.c.check(*prefix)
            self.reject(op, *args)
        else:
            self.tree.prepare(op, args)
            if self.tree.fresh:
                self.project(row, prefix)
            else:
                self.c.check(*prefix)



# La fase 9 transporta intervalos de longitud explícita, también con NUL.
DECLARATION_OPS = {"block", "inline", "html", "rule", "priority", "syntax", "decode", "tokens", "at",
                   "components", "split", "first", "lex", "all", "inspect", "parts", "nest", "limit"}
LIMITS = {"bytes": {16777215, 16777216, 16777217}, "early": {16777217}, "nul": {16777216},
          "both": {16777217}, "trivia": {65536},
          **{k: {65535, 65536, 65537} for k in ("valid", "empty", "malformed")}}
FLAG = {"0", "1"}
# El lector conserva la categoría de tres errores recuperables al fin.
# BadString forma parte de la API, pero el lector actual no lo emite.
TOKEN_PAIRS = {
    **{name: {name} for name in ("Whitespace", "Comment", "Ident", "Function", "End")},
    "Error": {"Error", "Comment", "String", "Url"},
    "Open": {"OpenParenthesis", "Other"},
    "Close": {"Other"},
    "Comma": {"Other"},
    "Other": {"AtKeyword", "Hash", "Number", "Percentage", "Dimension", "Url", "BadUrl",
              "String", "Delimiter", "Cdo", "Cdc"},
}
TOKEN_KINDS = {"Kind." + name for name in TOKEN_PAIRS}
NUMBER_PREFIX = re.compile(rb"[+-]?(?:[0-9]*[.][0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?")
SERIALIZATIONS = {"Serialization." + name for name in (
    "Other Ident Function AtKeyword Hash Number Percentage Dimension Url BadUrl String BadString "
    "Delimiter OpenParenthesis Cdo Cdc Whitespace Comment End Error").split()}
ESCAPE_TAILS = {"EscapeTail." + name for name in ("None", "Backslash", "Hex", "HexCr")}
TOKEN_FIELDS = (TOKEN_KINDS, SERIALIZATIONS, "size", "size", "size", "size", FLAG, FLAG, FLAG,
                ESCAPE_TAILS, FLAG, FLAG)


def boundary(data, index):
    return 0 <= index <= len(data) and (index == len(data) or data[index] & 192 != 128)


def declaration_catalog(path):
    seen = set()
    for index, line in enumerate(input_lines(path), 1):
        try:
            case, op, source, *extra = line.split()
            if (line != " ".join((case, op, source, *extra)) or case in seen or
                    not re.fullmatch("[A-Za-z0-9-]{1,64}", case) or op not in DECLARATION_OPS or
                    len(extra) != {"rule": 2, "at": 1, "limit": 1}.get(op, 0)):
                raise ValueError
            seen.add(case)
            if op == "limit":
                if int(field(extra[0], "size")) not in LIMITS[source]:
                    raise ValueError
                data = None
            elif op == "inline" and source == "-":
                data = None
            else:
                data = utf8(source).encode()
                if len(data) > 1048576:
                    raise ValueError
                if op == "rule":
                    for arg in extra:
                        field(arg, "text")
                if op == "at" and not boundary(data, int(field(extra[0], "size"))):
                    raise ValueError
        except (ValueError, KeyError):
            raise SystemExit(f"Catálogo de declaraciones incorrecto en fila {index}: {line}") from None
        yield line, case, op, source, data, extra


class DeclarationRows:
    def __init__(self, comparison):
        self.c = comparison
        self.random = self.success = self.errors = self.recovered = 0
        self.registration = {"body": [], "rule": []}

    def row(self, label, *fields, node=None):
        self.c.read(self.case)
        return self.c.check({self.case}, {label}, *fields, node=node)

    def limit(self, recipe, n):
        # Recuentos exactos de las recetas, sin materializar millones de bytes.
        if recipe == "both" or (recipe == "bytes" and n > 16777216):
            self.row("block", "err", "SourceTooLong")
        elif recipe in ("valid", "malformed", "empty") and n > 65536:
            self.row("block", "err", "TooManyDeclarations")
        else:
            segments = 1 if recipe in ("early", "bytes", "nul") else n
            errors = n - 1 if recipe == "malformed" else 0
            empty = n - 1 if recipe == "empty" else 0
            size = {"early": 3, "valid": 4 * n, "malformed": 2 * n + 2, "empty": 3 * n + 1,
                    "trivia": 11 * n}.get(recipe, n)
            self.row("block", "ok", "1", str(size), str(segments), str(errors), str(empty), "0",
                     str(segments - errors - empty))

    def gap(self, data, start, end, skipped, final=False):
        # Cada segmento omitido ocupa al menos un byte y termina en ';'
        # o al fin. Sin omisiones solo caben separadores, blancos y comentarios.
        if (skipped > data.count(b";", start, end) + final
                or 2 * skipped > end - start + final):
            self.c.fail()
        if not skipped:
            rest = data[start:end].lstrip(b"; \t\n\r\v\f")
            if rest and not rest.startswith(b"/*"):
                self.c.fail()

    def block(self, data):
        if data is None:
            self.row("block", "ok", "0")
            return
        data = data.partition(b"\0")[0]
        size = len(data)
        header = self.row("block", "ok", "1", str(size), "size", "size", "size", FLAG, "size", node="header")
        segments, errors, empty, lexical, count = map(int, header[5:])
        if segments > min(65536, (size + 1) // 2) or segments != errors + empty + count:
            self.c.fail()
        previous, last = -1, -1
        recovery = False
        for i in range(count):
            row = self.row("D", str(i), "size", "size", "size", "size", "text", "text", "optional-text",
                           FLAG, FLAG, FLAG, FLAG, node=("D", i))
            segment, begin, colon, end = map(int, row[3:7])
            if (not previous < segment < segments or segment > i + errors + empty
                    or not last < begin < colon < end <= size
                    or not all(boundary(data, j) for j in (begin, colon, end))
                    or data[colon] != 58 or (begin and data[begin - 1] != 59)
                    or (end < size and data[end] != 59)):
                self.c.fail()
            self.gap(data, last + 1, begin, segment - previous - 1)
            name, value = (utf8(v).encode() for v in row[7:9])
            custom = row[11] == "1"
            if (not name or len(name) > 3 * (colon - begin) or len(value) > end - colon - 1
                    or custom != (len(name) > 2 and name.startswith(b"--"))
                    or (not custom and (name.lower() != name or not value))):
                self.c.fail()
            if row[9] != "-":
                raw = utf8(row[9]).encode()
                if not custom or raw == value or raw not in data[colon+1:end]:
                    self.c.fail()
            recovery |= segment > i + empty
            previous, last = segment, end
        self.gap(data, min(last + 1, size), size, segments - previous - 1, final=True)
        if self.case.startswith("random-"):
            if self.case != f"random-{self.random}":
                self.c.fail()
            self.random += 1
            self.success += bool(count and not errors and not lexical)
            self.errors += bool(errors or lexical)
            self.recovered += recovery
        for prefix, counts in self.registration.items():
            if self.case.startswith(prefix + "-"):
                if self.case != f"{prefix}-{len(counts)}" or count != segments or not count or lexical:
                    self.c.fail()
                counts.append(count)

    def token(self, data, index, label, start):
        component = label == "C"
        suffix = ("size", FLAG, "span") if component else ()
        row = self.row(label, str(index), *TOKEN_FIELDS, *suffix, node=(label, index))
        kind, category = row[3].removeprefix("Kind."), row[4].removeprefix("Serialization.")
        begin, end, number, delimiter = map(int, row[5:9])
        if (not boundary(data, begin) or not boundary(data, end)
                or (begin < start if component else begin != start)
                or not begin <= end or delimiter > 255):
            self.c.fail()
        if category not in TOKEN_PAIRS[kind]:
            self.c.fail()
        if kind == "End":
            if component or begin != end or end != len(data):
                self.c.fail()
        elif begin == end:
            self.c.fail()
        if kind == "Function" and (end - begin < 2 or data[end - 1] != 40):
            self.c.fail()
        if kind == "Whitespace" and data[begin:end].strip(b" \t\n\r\f"):
            self.c.fail()
        if category == "Comment" and (not data.startswith(b"/*", begin, end)
                                      or kind == "Comment" and not data.endswith(b"*/", begin, end)):
            self.c.fail()
        if category == "String" and (data[begin] not in b"'\"" or
                                     kind == "Other" and (end - begin < 2 or data[end - 1] != data[begin])):
            self.c.fail()
        if category in ("Url", "BadUrl") and (data.find(b"(", begin, end) < 0 or
                                              kind == "Other" and data[end - 1] != 41):
            self.c.fail()
        if kind == "Error" and (row[11] == "1") == (category == "Error"):
            self.c.fail()
        if kind == "Open" and (delimiter not in (40, 91, 123) or
                              category != ("OpenParenthesis" if delimiter == 40 else "Other")):
            self.c.fail()
        if kind in ("Close", "Comma") and (category != "Other" or delimiter not in (
                (41, 93, 125) if kind == "Close" else (44,))):
            self.c.fail()
        if category in ("Number", "Dimension", "Percentage"):
            # Solo para los prefijos declarados. No deducir en Python
            # qué categoría de token debería producir el lector.
            prefix = NUMBER_PREFIX.match(data, begin)
            if (not prefix or prefix.end() != number or number > end
                    or (category == "Number") != (number == end)
                    or (category == "Percentage" and data[number:end] != b"%")
                    or (category == "Dimension" and data[number] == 37)):
                self.c.fail()
        elif number:
            self.c.fail()
        if (row[9] == "1" and kind != "Function") or (row[10] == "1" and kind not in ("Ident", "Function")):
            self.c.fail()
        if row[11] == "1" and (kind != "Error" or end != len(data) or category not in ("Comment", "String", "Url")):
            self.c.fail()
        if row[12] != "EscapeTail.None" and end != len(data):
            self.c.fail()
        double = data[begin:begin+2] == b"--" and end - begin >= 2
        if ((row[13] == "1") != double
                or (row[14] == "1") != (double and end == begin + 2 and category == "Ident")):
            self.c.fail()
        punct = kind in ("Open", "Close", "Comma") or category == "Delimiter"
        if punct and (end != begin + 1 or delimiter != data[begin]):
            self.c.fail()
        if not punct and delimiter != (40 if kind == "Function" else 0):
            self.c.fail()
        if component:
            full = int(row[15])
            if (kind in ("Whitespace", "Comment", "Close", "Error") or full < end
                    or not boundary(data, full) or (kind in ("Open", "Function")) != (full > end)
                    or utf8(row[17]).encode() != data[begin:full] or (row[16] == "1" and start == begin)):
                self.c.fail()
            return full
        return None if kind == "End" else end

    def split(self, data, name, delimiter, split, first, components):
        valid = False
        expected = "-"
        if split:
            row = self.row("split", name, FLAG, "size")
            valid, count = row[3] == "1", int(row[4])
            if (valid != bool(count) or count > len(data) + 1 or
                    (components is not None and valid != components)):
                self.c.fail()
            at = 0
            for i in range(count):
                value = self.row("part", name, str(i), "span")[4]
                part = utf8(value).encode()
                if not data.startswith(part, at):
                    self.c.fail()
                at += len(part)
                if i < count - 1:
                    if at >= len(data) or data[at] != delimiter:
                        self.c.fail()
                    if i == 0:
                        expected = str(at)
                    at += 1
            if valid and at != len(data):
                self.c.fail()
        if first:
            result = self.row("first", name, "ref")[3]
            if valid and result != expected:
                self.c.fail()
            if result != "-" and (int(result) >= len(data) or data[int(result)] != delimiter):
                self.c.fail()

    def project(self, case, op, source, data, extra):
        self.case, self.c.operation = case, op
        # Cuatro textos de hasta 3N bytes, en hexadecimal, más los campos fijos.
        self.c.width = 512 + 24 * len(data or b"")
        if op == "limit":
            return self.limit(source, int(extra[0]))
        if op == "at":
            return self.token(data, 0, "at", int(extra[0]))
        if op in ("inline", "html"):
            observed = self.row("inline", "optional-text", node="inline")[2]
            published = None if observed == "-" else utf8(observed).encode()
            if op == "inline":
                if published != (None if data is None else data.partition(b"\0")[0]):
                    self.c.fail()
            elif published is not None and len(published) > 3 * len(data):
                self.c.fail()
            return self.block(published)
        if op == "rule":
            size = len(utf8(extra[1]).encode())
            self.c.width += 24 * size
            fields = self.c.read(case)
            count = int(field(fields[2], "size"))
            if count > size:
                self.c.fail()
            row = self.c.check({case}, "hosts", str(count), *(["size"] * count))
            ids = list(map(int, row[3:]))
            unexpanded = utf8(extra[0]).strip() in (".submit-button", ".submit-button.highlighted")
            if (ids != sorted(set(ids)) or any(not 1 <= i <= size for i in ids)
                    or not ids and not unexpanded):
                self.c.fail()
        all_ops = op == "all"
        inspect = all_ops or op == "inspect"
        if all_ops or op in ("block", "rule"):
            self.block(data)
        if all_ops or op in ("priority", "nest"):
            row = self.row("priority", "span", FLAG)
            if utf8(row[2]).encode() not in data:
                self.c.fail()
        if inspect or op in ("syntax", "nest"):
            self.row("syntax", FLAG, FLAG)
        if inspect or op == "decode":
            row = self.row("decode", *(["optional-span"] * 4))
            if any(v != "-" and len(utf8(v).encode()) > 3 * len(data) for v in row[2:]):
                self.c.fail()
        if inspect or op in ("tokens", "lex"):
            start = index = 0
            while start is not None:
                start = self.token(data, index, "T", start)
                index += 1
        valid = None
        if inspect or op in ("components", "lex", "nest", "parts"):
            row = self.row("components", FLAG, "size")
            valid, count = row[2] == "1", int(row[3])
            if count > len(data) or (not valid and count):
                self.c.fail()
            start = 0
            for i in range(count):
                start = self.token(data, i, "C", start)
        for name, byte in (("comma", 44), ("slash", 47)):
            self.split(data, name, byte, all_ops or op in ("split", "parts"),
                       all_ops or op in ("first", "parts"), valid)

    def finish(self):
        if self.random:
            if self.random != 5000 or not min(self.success, self.errors, self.recovered):
                self.c.fail()
            self.c.report(f"{self.random} fuentes aleatorias, {self.success} limpias, "
                          f"{self.errors} con errores, {self.recovered} con recuperación")
        body, rule = self.registration.values()
        if body or rule:
            if body != rule or len(body) != 11 or sum(body) != 45:
                self.c.fail()
            self.c.report("11 cuerpos de RegistrationView, 45 declaraciones")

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
    (6, "control-html"): [("versión HTML", 2, "2"), ("consulta por ID", 7, "-")],
    (6, "control-html", "0"): [("orden de hijos HTML", slice(11, 13), ["4", "1"])],
    (6, "control-html", "1"): [("primer atributo", 14, "6c6f7374")],
    (6, "control-html", "2"): [("número de estilo", 3, "3"), ("padre HTML", 4, "0"),
                              ("texto decodificado", 8, "26616d703b")],
    (6, "control-html", "3"): [("comentario literal", 8, "26")],
    (6, "control-html", "5"): [("texto literal", 8, "26")],
    (7, "control-tree", ("list", "header")): [("éxito del selector", 2, "0"), ("descarte", 3, "0")],
    (7, "control-tree", ("list", "S", 0)): [("especificidad", 5, "2"), ("dependencias", 7, "86"),
                                           ("anclaje", 8, "79")],
    (7, "control-tree", ("list", "T", 0)): [("relación entre pasos", 2, "1"),
                                           ("orden de IDs", slice(8, 10), ["79", "78"])],
    (7, "control-tree", ("list", "A", 0)): [("modo de atributo", 5, "1")],
    (7, "control-tree", ("list", "P", 0)): [("coeficiente An+B", 4, "2")],
    (7, "control-tree", ("list", "P", 1)): [("argumento presente vacío", 6, "-")],
    (7, "control-scroll", ("prelude", "S", 0)): [("calificador de barra", 12, "2")],
    (8, "control-menu", 0): [("respuesta puntual", 3, "1"), ("índice de rama", 2, "2"),
                              ("cantidad de coincidencias", 4, "3"), ("identidad del nodo", 5, "2")],
    (8, "control-order-match", 0): [("orden de aciertos", slice(5, 7), ["4", "2"]),
                                    ("acierto duplicado", 6, "2")],
    (8, "control-menu", "union"): [("unión de ramas", 6, "2")],
    (8, "control-omitted", "compile"): [("lista publicada vacía", 6, "1")],
    (9, "decl-check", "header"): [("segmentos mal formados", 6, "0"), ("valores vacíos", 7, "0")],
    (9, "decl-check", ("D", 0)): [("nombre de propiedad", 7, "2d2d58"), ("texto del valor", 8, "31"),
                                  ("valor original", 9, "-"), ("prioridad", 10, "0"),
                                  ("propiedad personalizada", 11, "0"), ("referencia var", 12, "0"),
                                  ("sintaxis pendiente", 13, "0"), ("fin del intervalo", 6, "0"),
                                  ("orden de segmento", 3, "1")],
    (9, "decl-num", ("T", 0)): [("categoría de token", 4, "Serialization.Number"),
                                ("prefijo numérico", 7, "1")],
    (9, "decl-num", ("T", 2)): [("recuperación al fin", 11, "0")],
    (9, "decl-space", ("C", 0)): [("blanco previo", 16, "0")],
    (9, "decl-empty", "inline"): [("atributo ausente o vacío", 2, "-")],
}

CONTROLS.update(variable_compare.CONTROLS)
CONTROLS.update(media_compare.CONTROLS)
CONTROLS.update(cascade_compare.CONTROLS)


class Comparison:
    def __init__(self, root, files, controls=False):
        # Leer cada fichero una vez. Las dos salidas se contrastan por
        # separado con la misma fila ya validada de AetherUI.
        self.root = root
        self.sample = None
        self.controls = CONTROLS.copy() if controls else {}
        self.width = -1
        self.operation = None
        self.expected = files.enter_context((root / "expected").open(newline=""))
        self.actual = {mode: files.enter_context((root / mode).open(newline="")) for mode in ("run", "build")}

    def report(self, message):
        for mode in self.actual:
            print(f"etapa {self.stage}, {mode}, {message}")

    def diagnostic(self):
        op = f", operación {self.operation}" if self.operation else ""
        return (f"etapa {self.stage}, {self.mode}, caso {self.case}{op}, fila {self.row}: "
                f"AetherUI [{self.a}], Nexo.UI [{self.b}]")

    def fail(self):
        raise SystemExit(self.diagnostic())

    def read(self, case):
        self.row += 1
        self.case = case
        expected = self.expected.readline(self.width)
        if self.sample is not None:
            self.sample.append(expected)
        self.a = expected.rstrip("\n")
        lines = {mode: stream.readline(self.width) for mode, stream in self.actual.items()}
        self.rows = {mode: line.rstrip("\n") for mode, line in lines.items()}
        for self.mode, self.b in self.rows.items():
            if (not self.a or not self.b or (self.stage >= 7 and
                    (not expected.endswith("\n") or not lines[self.mode].endswith("\n")))):
                self.fail()
        self.mode, self.b = "run", self.rows["run"]
        return self.a.split()

    def check(self, *schema, node=None):
        result = self.validate(schema)
        key = (self.stage, self.case) if node is None else (self.stage, self.case, node)
        if key in self.controls:
            if self.stage == 1 and self.row != 2:
                return result
            if self.stage == 2 and self.b.split()[1:3] != ["item", "0"]:
                return result
            for name, column, value in self.controls.pop(key):
                altered = self.b.split()
                altered[column] = value
                probe = copy.copy(self)
                probe.rows = {"run": " ".join(altered)}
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
            fields = self.a.split()
            if len(fields) != len(schema) or (self.stage >= 6 and self.a != " ".join(fields)):
                self.fail()
            expected = [field(x, k) for x, k in zip(fields, schema)]
            for self.mode, self.b in self.rows.items():
                if self.b == self.a:
                    continue
                # Las primeras etapas normalizan números. Desde HTML la fila
                # completa, incluidos los separadores, debe ser idéntica.
                actual = self.b.split()
                if (self.stage >= 6 or len(actual) != len(schema)
                        or [field(x, k) for x, k in zip(actual, schema)] != expected):
                    self.fail()
            self.mode, self.b = "run", self.rows["run"]
            return expected
        except (ValueError, OverflowError, struct.error):
            self.fail()

    def start(self, stage, marker):
        self.stage = stage
        self.row = -1
        self.width = 32
        self.operation = None
        self.read("cabecera")
        self.width = -1
        self.check(marker)

    def finish(self):
        if self.controls:
            raise SystemExit(f"Controles ausentes: {list(self.controls)}")
        self.operation = None
        self.a = next(self.expected, None)
        for self.mode, stream in self.actual.items():
            self.b = next(stream, None)
            if self.a is not None or self.b is not None:
                self.case = "fin"
                self.row += 1
                self.fail()

    def geometry(self):
        self.start(1, "@geometry")
        for _ in range(8326 + 64):
            fields = self.read("geometría")
            self.check(*("b" if x.startswith("b") else "f" for x in fields))
        self.report(f"{self.row} filas idénticas")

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
        total = 0
        for case, op, count in cases:
            total += 1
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
        self.report(f"{total} casos, {self.row} filas idénticas")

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
        self.report(f"{self.row} filas idénticas")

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
        self.report(f"{self.row} filas idénticas")


    def dom(self, cases):
        self.start(5, "@dom")
        for fields, labels, sets in cases:
            row = self.read(fields[0])
            try:
                schema = dom_schema(fields, labels, sets, row)
            except (ValueError, IndexError):
                self.fail()
            self.check(*schema)
        self.report(f"{self.row} filas idénticas")


    def html(self, cases):
        self.start(6, "@html")
        tree = HtmlTree()
        count = 0
        for case, op, args, queries, version in cases:
            count += 1
            header = self.read(case)
            where = self.row, self.a, self.b
            columns = [column for key in queries for column in ({key}, "ref")]
            self.check({case}, {op}, {version}, "0", "ref", "ref", *columns)
            pending = [("0", "-", "-")]
            seen = set()
            first, html, body = "-", "-", "-"
            ids = {}
            try:
                tree.prepare(op, args)
                while pending:
                    style, parent, position = pending.pop()
                    row = self.read(case)
                    if style in seen:
                        self.fail()
                    seen.add(style)
                    schema, children, tag, attrs = tree.node(row, style, parent, position, len(seen), len(pending))
                    self.check({case}, "node", *schema, node=style)
                    for i in reversed(range(len(children))):
                        pending.append((children[i], style, str(i)))
                    if parent == "0":
                        if first == "-":
                            first = style
                        if html == "-" and tag == "html":
                            html = style
                    if body == "-" and tag == "body":
                        body = style
                    if "id" in attrs and attrs["id"] != "_":
                        ids.setdefault(utf8(attrs["id"]), style)
            except (KeyError, IndexError, ValueError):
                self.fail()
            winners = [ids.get(utf8(key).split("\0", 1)[0], "-") for key in queries]
            if header[4] != (first if html == "-" else html) or header[5] != body or header[7::2] != winners:
                self.row, self.a, self.b = where
                self.fail()
        if not count:
            raise SystemExit("No hay casos HTML")
        self.report(f"{count} casos, {self.row} filas idénticas")

    def selectors(self, cases):
        self.start(7, "@selectors")
        count = 0
        for case, source in cases:
            count += 1
            for op in ("single", "list", "prelude", "strict"):
                try:
                    SelectorTree(self, case, source, op).run()
                except (ValueError, IndexError):
                    self.fail()
        self.report(f"{count} casos, {self.row} filas idénticas")


    def matches(self, cases):
        if self.controls:
            self.sample = []
        inputs = []
        self.start(8, "@matches")
        tree = MatchTree(self)
        for case, op, args in cases:
            try:
                tree.run(case, op, args)
                if self.sample is not None:
                    # Guardar únicamente el pequeño escenario inicial para
                    # alterar las tres salidas sin releer las series completas.
                    inputs.append(" ".join([case, op, *args]) + "\n")
                    if case == "control-omitted-query":
                        (self.root / "sample-input").write_text("".join(inputs))
                        (self.root / "sample-output").write_text("".join(self.sample))
                        self.sample = None
                    elif len(inputs) > 32:
                        self.fail()
            except (KeyError, ValueError, IndexError):
                self.fail()
        if not tree.queries:
            raise SystemExit("No hay consultas de coincidencias")
        if tree.random:
            if tree.random != 3200 or not 0 < tree.hits < tree.random:
                self.fail()
            self.report(f"{tree.random} consultas aleatorias, {tree.hits} aciertos puntuales")
        self.report(f"{tree.queries} consultas, {self.row} filas idénticas")


    def declarations(self, cases):
        if self.controls:
            self.sample = []
        self.start(9, "@declarations")
        inputs = []
        rows = DeclarationRows(self)
        count = 0
        for line, case, op, source, data, extra in cases:
            try:
                count += 1
                rows.project(case, op, source, data, extra)
                if self.sample is not None:
                    inputs.append(line + "\n")
                    if case == "decl-bad":
                        (self.root / "declaration-sample-input").write_text("".join(inputs))
                        (self.root / "declaration-sample-output").write_text("".join(self.sample))
                        self.sample = None
                    elif len(inputs) > 16:
                        self.fail()
            except (ValueError, KeyError, IndexError):
                self.fail()
        if not count:
            raise SystemExit("No hay casos de declaraciones")
        rows.finish()
        self.report(f"{count} casos, {self.row} filas idénticas")


def main(root, controls=False):
    with ExitStack() as files:
        comparison = Comparison(root, files, controls)
        comparison.geometry()
        comparison.flex(counted(catalog(root / "flex-input"), "Flex"))
        comparison.lengths(counted(length_catalog(root / "lengths-input"), "longitudes"))
        comparison.colors(counted(color_catalog(root / "colors-input"), "colores"))
        comparison.dom(counted(dom_catalog(root / "dom-input"), "DOM"))
        comparison.html(html_catalog(root / "html-input"))
        comparison.selectors(selector_catalog(root / "selectors-input"))
        comparison.matches(match_catalog(root / "matches-input"))
        comparison.declarations(declaration_catalog(root / "declarations-input"))
        variable_compare.check_section(root, combined=True, cascade=True)
        variable_compare.compare(comparison)
        media_compare.compare(comparison)
        cascade_compare.compare(comparison)
        comparison.finish()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    main(args.root, args.controls)
