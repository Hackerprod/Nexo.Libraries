"""Matriz determinista. Las expectativas se calculan antes de lanzar los motores."""
import csv
import re
from dataclasses import dataclass

from corpora import CONFIG, NAMES, PATTERNS, WORK, digest, prepare

ENGINES = ("nexo", "general", "re2", "pcre2", "pcre2-jit", "python")
SIZES = (4096, 65536, 1048576, 8388608)
KEY = r"([A-Za-z]+)=([0-9]+)"
SEARCH = r"abc[0-9]+"
DANGER = {"nested": "^(a+)+$", "alt": "^(a|aa)+$", "empty": "^(a?)*b$", "suffix": "(a+)+b"}
DATA = WORK / "data"


@dataclass
class Case:
    label: str
    op: str
    pattern: str
    source: str
    expected: tuple
    output: str = "-"
    table: str = "-"
    overflow: bool = False
    engines: tuple = ENGINES

    def args(self):
        return [self.op, self.pattern, DATA / self.source,
                "-" if self.output == "-" else DATA / self.output,
                "-" if self.table == "-" else DATA / self.table,
                "overflow" if self.overflow else "-"]

    def check(self, values, n):
        a, b, c = self.expected
        expected = (a * n, b, c) if self.op == "compile" else (a * n, b * n, c * n)
        if tuple(values) != expected:
            raise ValueError(f"{self.label} {tuple(values)} != {expected}")


def save(name, data):
    (DATA / name).write_bytes(data if isinstance(data, bytes) else data.encode())
    return name


def sums(matches, groups=False):
    a = b = n = 0
    for match in matches:
        for lo, hi in match.regs if groups else (match.span(),):
            if lo >= 0:
                a += lo
                b += hi
                n += 1
    return a, b, n


def repeated(pattern, block, times, groups=False):
    # Todos los bloques de estos casos acaban en espacio y el patrón
    # termina antes de ese espacio o consume un único escalar.
    offsets = [len(block[:i].encode()) for i in range(len(block) + 1)]
    a = b = n = 0
    for match in re.finditer(pattern, block, re.ASCII):
        for lo, hi in match.regs if groups else (match.span(),):
            a += offsets[lo]
            b += offsets[hi]
            n += 1
    shift = n * offsets[-1] * times * (times - 1) // 2
    return a * times + shift, b * times + shift, n * times


def enumerations(name, pattern, source, values):
    n = values[2]
    yield Case("count." + name, "count", pattern, source, (n, 0, 0))
    yield Case("ranges." + name, "ranges", pattern, source, values, overflow=n > 1000000)
    if n <= 1000000:
        yield Case("list." + name, "list", pattern, source, values)


def compilation():
    controls = [" 500 ", "Crawl", "wp-admin", "192.168.1.35", "/api/item", "POST / HTTP",
                "/LOGIN", "GET", "a@example.com", "password=x&", "api_key=X&",
                "session_id=abc", "[1/Oct/2023:13:55:36 +0000]", "{{ TITLE }}"]
    specs = list(zip(NAMES, PATTERNS, controls, strict=True))
    specs.append(("class256", "[" + "".join(chr(256 + i) for i in range(256)) + "]", "xǿ"))
    for k in (8, 64, 512):
        specs.append((f"alt{k}", "|".join(f"v{j:04d}" for j in range(k)), f"v{k-1:04d}"))
    for name, pattern, doc in specs:
        p = re.compile(pattern, re.ASCII)
        hit = p.search(doc)
        assert hit is not None
        a, b = (len(doc[:i].encode()) for i in hit.span())
        yield Case("compile." + name, "compile", pattern, save("control." + name, doc),
                   (1 + p.groups, a, b))


def validation(name, source):
    return Case("validate." + name, "validate", r"\A", source, (1, 0, 0), engines=("pcre2",))


def selections():
    for n in SIZES:
        left = "x" * (n - 6)
        for label, doc, first in (("begin", "abc123" + left, 0),
                                  ("end", left + "abc123", n - 6),
                                  ("missing", "x" * n, -1)):
            name = f"{label}.{n}"
            source = save(name, doc)
            yield Case("exists." + name, "exists", SEARCH, source, (int(first >= 0), 0, 0))
            yield Case("find." + name, "find", SEARCH, source,
                       (first, -1 if first < 0 else first + 6, 0))
        yield validation("plain." + str(n), source)


def blocks():
    save("key-map", "k\tlookup\n")
    for target in SIZES:
        for label, block, patterns in [
            ("ascii", "abc 123 ", [("letters", "[A-Za-z]+")]),
            ("utf8", "ñ 漢 🙂 ", [("dot", "."), ("words", "[^ ]+")]),
        ]:
            times = target // len(block.encode())
            source = save(f"{label}.{target}", block * times)
            for name, pattern in patterns:
                yield from enumerations(f"{name}.{target}", pattern, source,
                                        repeated(pattern, block, times))
            yield validation(f"{label}.{target}", source)
        block = "k=123 "
        times = target // len(block)
        source = save(f"pairs.{target}", block * times)
        yield Case("captures." + source, "captures", KEY, source,
                   repeated(KEY, block, times, groups=True))
        for op, replacement in [("literal", "$1"), ("format", "123:k"),
                                ("constant", "$1"), ("map", "lookup")]:
            expected = (replacement + " ") * times
            path = save(f"{op}.{target}.out", expected)
            yield Case(op + "." + source, op, KEY, source, (len(expected), 0, 0),
                       path, "key-map" if op == "map" else "-")
        yield validation(source, source)


def arena():
    prepare("run", DATA)
    log = (DATA / "original.log").read_text()
    for i, p in enumerate(PATTERNS[:13]):
        values = sums(re.finditer(p, log, re.ASCII))
        assert values[2] == CONFIG["run"]["counts"][i]
        yield from enumerations("log." + NAMES[i], p, "original.log", values)
    yield validation("log", "original.log")
    doc = (DATA / "original.tpl").read_text()
    p = PATTERNS[13]
    values = sums(re.finditer(p, doc, re.ASCII), groups=True)
    assert values[2] == 300002
    yield Case("captures.template", "captures", p, "original.tpl", values)
    constant = re.sub(p, "$1", doc)
    for op in ("literal", "constant"):
        yield Case(op + ".template", op, p, "original.tpl", (len(constant), 0, 0),
                   save("constant.tpl", constant))
    yield Case("map.template", "map", p, "original.tpl", (CONFIG["run"]["length"], 0, 0),
               "original.out", "table.tsv")
    yield validation("template", "original.tpl")


def scaling():
    for n in (12, *(2**i for i in range(10, 21))):
        source = save(f"reject.{n}", "a" * n + "!")
        for label, pattern in DANGER.items():
            yield Case(f"adverse.{label}.{n}", "exists", pattern, source, (0, 0, 0),
                       engines=ENGINES if n == 12 else ENGINES[:3])
        if n != 12:
            label = f"quadratic.{n}"
            yield Case(label, "limit", ".*[^A-Z]|[A-Z]", save(label, "A" * n),
                       (-1, 100000, 0), engines=ENGINES[:2])


def matrix():
    DATA.mkdir(parents=True, exist_ok=True)
    cases = [*compilation(), *selections(), *blocks(), *arena(), *scaling()]
    assert len({case.label for case in cases}) == len(cases)
    return cases


def manifest(cases, path):
    files = {}
    for case in cases:
        for name in (case.source, case.table, case.output):
            if name != "-" and name not in files:
                data = (DATA / name).read_bytes()
                files[name] = (len(data), digest(data))
    with path.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("case", "op", "pattern", "bytes", "expected_a", "expected_b", "expected_c",
                         "input_sha256", "table_sha256", "output_sha256", "overflow", "engines"))
        for case in cases:
            size, sha = files[case.source]
            if case.op == "compile":
                size = len(case.pattern.encode())
            writer.writerow((case.label, case.op, case.pattern, size, *case.expected, sha,
                             files.get(case.table, ("", ""))[1], files.get(case.output, ("", ""))[1],
                             int(case.overflow), " ".join(case.engines)))
