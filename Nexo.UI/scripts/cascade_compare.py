"""Esquema y controles de cascada. No evalúa selectores, prioridades ni CSS."""
from collections import Counter
from dataclasses import dataclass
import re

from cascade_transport import OUTPUT
from media_compare import measure, lines
from variable_compare import blob, limits, number, require

MAX = 2147483647
CONTROLS = {
    (12, "priorities", "193 M 0 0"): [("empate", 5, "-1"), ("última oferta", 7, "0")],
    (12, "priorities", "193 M 0 1"): [("signo", 5, "1"), ("presencia de índice", 6, "0")],
    (12, "priorities", "257 F"): [("orden de prefijos", 5, "0122445"), ("índice final", 7, "5")],
    (12, "body-8", "6 Q"): [("recuento de ganadores", 5, "1")],
    (12, "body-8", "6 W 0"): [
        ("orden de selección", 3, "1"), ("nombre decodificado", 4, "2d2d6d6978"),
        ("ordinal de bloque", 5, "3"), ("importancia", 6, "0"), ("personalizada", 7, "0"),
        ("referencia", 8, "1"), ("pendiente", 9, "0"), ("segmento", 10, "2"),
        ("primer byte", 11, "38"), ("dos puntos", 12, "43"), ("fin de intervalo", 13, "59"),
        ("valor ganador", 14, "_"), ("original ganador", 15, "-"), ("origen inline", 16, "1"),
        ("capa", 17, "1"), ("especificidad IDs", 18, "1"), ("especificidad clases", 19, "1"),
        ("especificidad tipos", 20, "0"), ("posición de grupo", 21, "2")],
    (12, "content-1-0", "8 Q"): [("destino", 4, "2"), ("contenido presente", 6, "0")],
    (12, "mixed", "19 T 0"): [("canal terminal", 3, "1"), ("estado terminal", 7, "1"),
                               ("herencia de anfitrión", 8, "_"), ("saldo terminal", 9, "0")],
    (12, "invalid", "18 V"): [("causa de preparación", 3, "repeat"), ("elemento inválido", 5, "0")],
}

# Los adaptadores comprueban todos los datos antes de resumir estas cargas.
LOADS = {
    "groups 10000": "10000 9999 2147483646", "groups 20000": "20000 19999 2147483646",
    "cross 32": "32 31", "branches 10000": "10000 9999",
    "true 10000": "10000 FFTF", "false 10000": "10000 FFFF", "unknown 10000": "10000 FUUF",
    "first 5000": "5000 0 10000", "last 5000": "5000 4999 14999",
    "chain 10000": "10000" + "".join(f" {v} 1048471 978166 1048471"*2 for v in ("6f6c64", "6e6577")),
    "bytes 16777215": "16777215 ok 1 0 0 3 5 1 -", "bytes 16777216": "16777216 ok 1 0 0 3 5 1 -",
    "segments 65535": "65535 ok 65535 65534 393204 393207 393209 1 -",
    "segments 65536": "65536 ok 65536 65535 393210 393213 393215 1 -",
    "bytes 16777217": "16777217 SourceTooLong 0 1 fixed",
    "segments 65537": "65537 TooManyDeclarations 0 1 fixed",
    "both 16777217": "16777217 SourceTooLong 0 1 fixed",
    "retained 16777216": "16777216 ok 2 1 1048608 1048638 1048675 36 36",
    "expanded-bytes 16777216": "16777216 ok 1 0 0 3 16777216 16777212 16777212",
    "expanded-box 32768": "32768 ok 32769 0 0 3 5 1 -", "nul 1": "1 ok 1 0 0 3 5 1 -",
}
EXPECTED = (
    dict(A=197, B=337, C=283, D=283, E=321, F=1474, G=583, I=4, J=5, K=663, L=0, M=1,
         P=222, Q=760, R=20, S=9, T=2014, V=334, X=1, Y=48, Z=1, custom=1202, content=40, rows=47679),
    dict(A=1531, B=4337, C=4284, D=4283, E=8321, F=11474, G=26488, I=4, J=5, K=12663, L=21, M=1,
         P=223, Q=13260, R=20, S=4009, T=14014, V=8334, X=1, Y=48, Z=1, custom=22758,
         content=1457, rows=188414),
)


def integer(x):
    return number(x, MAX, -MAX-1)


def reference(x, pool):
    return pool[number(x, len(pool)-1)]


def data(x):
    require(len(x) <= 131074)
    return blob(x)


def effective(x):
    return data(x).split(b"\0", 1)[0]


def terminal(fields, work, optional=False):
    if optional and fields == ["-", "-", "-"]:
        return None
    status, word, left = fields
    require(number(status, 2) == 0 or word == "_")
    require(len(blob(word)) <= 65537 and b"\0" not in blob(word))
    number(left, work)
    return tuple(fields)


@dataclass
class Group:
    source: bytes
    layer: str
    order: int
    items: int
    segments: int
    flip: str


@dataclass
class Selection:
    target: str
    found: bool
    custom: dict
    content: tuple


@dataclass
class Scope:
    parent: int
    local: int
    names: set
    work: int
    observed: dict


class Scenario:
    def __init__(self, c, label, counts, coverage):
        self.c, self.label, self.counts = c, label, counts
        self.random = label.startswith("random-")
        self.coverage = coverage
        self.pool = self.environments = 0
        self.generation = -1
        self.nodes, self.expired = [], []
        self.groups, self.versions, self.queries, self.scopes = [], [], [], []

    def read(self, marker, suffix=""):
        row = self.c.read(self.label)
        require(row[:3] == [*self.prefix, marker])
        self.c.check(*({x} for x in row), node=f"{self.prefix[1]} {marker}{suffix}")
        return row[3:]

    def matrix(self):
        require(self.pool == 192)
        signs = {}
        for i in range(192):
            for j in range(192):
                a, b, sign, present, index = self.read("M", f" {i} {j}")
                require([a, b, present] == [str(i), str(j), "1"])
                number(index, 1)
                value = number(sign, 1, -1)
                require((value == 0) == (i == j))
                if j < i:
                    require(signs[j, i] == -value)
                elif i < j:
                    signs[i, j] = value

    def sequence(self, args):
        size = len(args)
        require(size <= 32)
        for word in args:
            number(word, self.pool-1)
        count, signs, prefixes, present, index = self.read("F")
        require(count == str(size) and present == str(int(size > 0)))
        require(signs == "_" if size < 2 else len(signs) == size-1 and set(signs) <= set("0+-"))
        if size == 0:
            require(prefixes == "_" and index == "-1")
        else:
            require(len(prefixes) == size and re.fullmatch("[0-9a-v]+", prefixes))
            for i, x in enumerate(prefixes):
                require(int(x, 32) <= i)
            require(int(prefixes[-1], 32) == number(index, size-1))

    def group(self, args):
        i, layer, order, flip, selector, source, *conditions = args
        require(i == str(len(self.groups)) and len(self.groups) < 256 and len(conditions) <= 8)
        number(layer, 2)
        data(selector)
        for condition in conditions:
            data(condition)
        src = effective(source)
        branches, items, segments = self.read("G")
        number(branches, 65537)
        n = number(segments, min(len(src)+1, 65536))
        count = number(items, n)
        number(flip, count-1, -1)
        self.groups.append(Group(src, layer, integer(order), count, n, flip))

    def version(self, args):
        require(args and args[0] == str(len(self.versions)) and len(args) <= 257)
        groups = [reference(x, self.groups) for x in args[1:]]
        status, index, item = self.read("V")
        result = {}
        failure = ["ok", "-", "-"]
        for i, g in enumerate(groups):
            if not 0 <= g.order < MAX:
                failure = ["order", str(i), "-"]
            elif g.order in result:
                failure = ["repeat", str(i), "-"]
            elif g.flip != "-1":
                failure = ["custom", str(i), g.flip]
            if failure[0] != "ok":
                break
            result[g.order] = g
        require([status, index, item] == failure)
        self.versions.append(result if status == "ok" else None)

    def winner(self, slot, target, versions, style):
        fields = self.read("W", f" {slot}")
        (index, name, item, important, custom, variable, pending, segment, begin, colon, end,
         value, original, inline, layer, ids, classes, types, order) = fields
        require(index == str(slot) and custom == str(int(slot >= 0)))
        for x in (important, variable, pending, inline):
            number(x, 1)
        for x in (ids, classes, types):
            number(x, MAX)
        if inline == "1":
            require(target == "0" and [layer, ids, classes, types, order] == ["2", "1", "0", "0", str(MAX)])
            require(style is not None)
            # Cada segmento empieza tras un delimitador o al inicio del texto.
            src, items, segments = style, style.count(b";")+1, style.count(b";")+1
        else:
            position = number(order, MAX-1)
            require(position in versions and layer == versions[position].layer)
            g = versions[position]
            src, items, segments = g.source, g.items, g.segments
        seg = number(segment, segments-1)
        number(item, min(items-1, seg))
        a, b, z = (number(x, len(src)) for x in (begin, colon, end))
        require(a <= b < z and src[b] == 58 and seg <= src[:a].count(b";"))
        for offset in (a, b, z):
            require(offset == len(src) or src[offset] & 192 != 128)
        key = blob(name)
        require(len(key) <= 3*(b-a) and b"\0" not in key)
        require(key.startswith(b"--") and len(key) > 2 if slot >= 0 else key == b"content")
        for word in [value] + ([] if original == "-" else [original]):
            text = blob(word)
            require(len(text) <= z-b-1 and b"\0" not in text)
        self.counts["custom" if slot >= 0 else "content"] += 1
        if self.random:
            self.coverage["inline" if inline == "1" else "layer"+layer] += 1
            self.coverage["target"+target] += 1
        return tuple(fields)

    def selection(self, args):
        i, v, gen, node, t, env = args
        require(i == str(len(self.queries)) and gen == str(self.generation))
        version = reference(v, self.versions)
        require(version is not None)
        is_element, style = reference(node, self.nodes)
        number(t, 2)
        number(env, self.environments-1)
        status, target, count, has = self.read("Q")
        require(target == t and status == ("ok" if is_element else "none"))
        bound = sum(g.items for g in version.values())
        if t == "0" and style is not None:
            bound += style.count(b";")+1
        n = number(count, bound)
        content = number(has, int(t != "0"))
        require(is_element or n + content == 0)
        custom = {}
        for slot in range(n):
            w = self.winner(slot, t, version, style)
            require(w[1] not in custom)
            custom[w[1]] = w
        body = self.winner(-1, t, version, style) if content else ()
        self.queries.append(Selection(t, is_element, custom, body))

    def replay(self, args):
        i, = args
        q = reference(i, self.queries)
        require(self.read("R") == ["ok" if q.found else "none", q.target,
                                   str(len(q.custom)), str(int(bool(q.content)))])
        for slot, w in enumerate(q.custom.values()):
            require(tuple(self.read("W", f" {slot}")) == w)
            self.counts["custom"] += 1
        if q.content:
            require(tuple(self.read("W", " -1")) == q.content)
            self.counts["content"] += 1

    def compute(self, args):
        index, query, parent, *parameters = args
        require(index == str(len(self.scopes)))
        p = number(parent, len(self.scopes)-1, -1)
        work = limits(parameters)[2]
        q = reference(query, self.queries)
        require(q.found)
        count, marker, *result = self.read("K")
        n = number(count, len(q.custom))
        self.scopes.append(Scope(p, n, set(q.custom), work, {}))
        if not q.content:
            require(marker == "-" and terminal(result, 0, True) is None)
        elif q.content[5] == "0":
            require(marker == "L" and result == ["0", q.content[11], "1048576"])
        else:
            require(marker == "V")
            terminal(result, 1048576)
        if self.label.startswith("content-"):
            old = index == "1" or self.label.endswith("-3")
            require(result[:2] == ["0", b"'old'".hex() if old else b"'new'".hex()])

    def observe(self, args):
        version, name, source, *parameters = args
        data(name)
        data(source)
        scope = reference(version, self.scopes)
        budget = limits(parameters)[2]
        pair = []
        for channel in ("0", "1"):
            row = self.read("T", " "+channel)
            require(row[0] == channel)
            local = terminal(row[1:4], scope.work, True)
            visible = terminal(row[4:7], 2**64-1, True)
            result = terminal(row[7:], budget)
            key = (name, channel)
            if local:
                require(local == visible and name in scope.names and scope.local)
            elif scope.parent == -1:
                require(visible is None)
            else:
                parent = self.scopes[scope.parent]
                if key in parent.observed:
                    require(visible == parent.observed[key][1])
            require(scope.observed.setdefault(key, (local, visible)) == (local, visible))
            require(sum(k[1] == channel and v[0] is not None for k, v in scope.observed.items()) <= scope.local)
            pair.append((local, visible, result))
            if self.random and visible:
                self.coverage["status"+visible[0]] += 1
            if self.label.startswith("basic-"):
                require(result[:2] == ("0", ("."+self.label[-1]).encode().hex()))
            if self.label.startswith("inherited-"):
                require(result[:2] == ("0", (self.label.rsplit("-", 1)[1]+"px").encode().hex()))
            if self.label.startswith("marker-"):
                _, _, inline, flag = self.label.split("-")
                w, = self.queries[0].custom.values()
                expected = b"37px" if flag == "1" else b"91px"
                require(w[1:4] == (b"--size".hex(), str(1-int(flag)), flag) and w[13] == inline)
                require(w[11] == expected.hex() and result[:2] == ("0", expected.hex()))
        if self.random and pair[0] != pair[1]:
            self.coverage["channels"] += 1

    def step(self, fields):
        id_, ordinal, op, *args = fields
        self.prefix = [id_, ordinal]
        self.c.operation = f"{ordinal} {op}"
        self.counts[op] += 1
        if op == "C":
            require(self.read("C") == args)
        elif op == "P":
            require(len(args) == 9 and args[0] == str(self.pool) and self.pool < 256)
            for x, max_ in zip(args[1:4], (1, 1, 2)):
                number(x, max_)
            for x in args[4:]:
                integer(x)
            self.pool += 1
        elif op == "M":
            require(not args)
            self.matrix()
        elif op == "F":
            self.sequence(args)
        elif op == "D":
            gen, html = args
            data(html)
            self.generation += 1
            require(gen == str(self.generation))
            self.expired, self.nodes = self.nodes, []
        elif op == "B":
            gen, index, name = args
            require(self.generation >= 0 and gen == str(self.generation) and index == str(len(self.nodes)))
            style, = self.read("B")
            self.nodes.append((bool(data(name)), None if style == "-" else data(style)))
        elif op == "Z":
            gen, i = args
            require(self.generation > 0 and gen == str(self.generation-1))
            reference(i, self.expired)
        elif op in ("A", "S", "J"):
            gen, node, *tail = args
            require(gen == str(self.generation))
            index = number(node, len(self.nodes)-1)
            if op == "A":
                name, value = map(effective, tail)
                if name.lower() == b"style":
                    self.nodes[index] = (True, value)
            else:
                require(len(tail) == (2 if op == "J" else 1))
                if op == "J":
                    reference(tail[0], self.nodes)
                number(tail[-1], 1)
        elif op == "E":
            require(len(args) == 8 and args[0] == str(self.environments))
            for x in args[1:5]:
                measure(x)
            for x in args[5:]:
                integer(x)
            self.environments += 1
        elif op == "X":
            prelude, = args
            data(prelude)
        elif op == "G":
            self.group(args)
        elif op == "I":
            require(not args and self.groups)
        elif op == "Y":
            group, env = args
            reference(group, self.groups)
            number(env, self.environments-1)
            truth, = self.read(op)
            require(truth in ("T", "F", "U"))
        elif op == "V":
            self.version(args)
        elif op == "Q":
            self.selection(args)
        elif op == "R":
            self.replay(args)
        elif op == "K":
            self.compute(args)
        elif op == "T":
            self.observe(args)
        elif op == "L":
            recipe, n = args
            load = f"{recipe} {n}"
            require(load in LOADS and self.read(op) == [recipe, *LOADS[load].split()])
        else:
            raise ValueError
        if op in ("P", "D", "Z", "A", "S", "J", "E", "X", "I"):
            require(not self.read(op))

    def finish(self):
        if self.random:
            require(1 <= len(self.groups) <= 12 and len(self.queries) >= 3 and len(self.versions) == 2)
            self.coverage["changes"] += int(self.queries[0] != self.queries[1])
            self.coverage["random"] += 1
            if len(self.queries) == 4:
                # Invertir grupos puede cambiar el orden de visita, no los ganadores.
                second, fourth = self.queries[1], self.queries[3]
                require({k: v[1:] for k, v in second.custom.items()} ==
                        {k: v[1:] for k, v in fourth.custom.items()})


def compare(c, complete=True):
    c.start(12, "@cascade")
    c.width = OUTPUT["cascade"]+2
    counts, coverage = Counter(), Counter()
    labels = set()
    it = lines(c.root/"cascade-input")
    try:
        for i, header in enumerate(it):
            ident, start, marker, label, size = header
            require([ident, start, marker] == [str(i), "0", "C"] and
                    re.fullmatch("[a-z0-9-]{1,64}", label) and label not in labels)
            labels.add(label)
            scenario = Scenario(c, label, counts, coverage)
            scenario.step(header)
            for j in range(1, number(size, 12000, 1)+1):
                fields = next(it, None)
                require(fields and fields[:2] == [ident, str(j)] and fields[2] != "C")
                scenario.step(fields)
            scenario.finish()
        require(labels)
        counts["rows"] = c.row
        if complete:
            require(counts == Counter(EXPECTED[bool(counts["L"])]))
            if counts["L"]:
                require(coverage["random"] == 4000 and all(coverage[k] for k in (
                    "changes", "layer0", "layer1", "layer2", "inline", "target0", "target1", "target2",
                    "status0", "status1", "status2", "channels")))
    except (ValueError, IndexError, UnicodeError):
        raise SystemExit("Esquema de cascada incorrecto, " + c.diagnostic()) from None
    operations = sum(v for k, v in counts.items() if len(k) == 1 and k != "C")
    winners = counts["custom"] + counts["content"]
    c.report(f"{len(labels)} escenarios, {operations} operaciones, {counts['V']} preparaciones, "
             f"{counts['Q']} selecciones, {winners} ganadores, {counts['K']} ámbitos, "
             f"{counts['T']} consultas dobles, {c.row} filas idénticas")
    if coverage:
        c.report("Cobertura ampliada " + " ".join(f"{k}={coverage[k]}" for k in sorted(coverage)))
