"""Contrasta bytes, valores, selección y diagnósticos con una referencia léxica tipada."""
import argparse
import csv
from dataclasses import asdict, dataclass
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("NEXO_DATA_WORK", ROOT / "bench" / ".work")).resolve() / "dialect"
BOM = "\ufeff"
BIG = 1048576
csv.field_size_limit(max(BIG, csv.field_size_limit()))


def integer(raw):
    if not re.fullmatch("-?[0-9]+", raw):
        raise ValueError(raw)
    negative = raw.startswith("-")
    digits = raw.lstrip("-").lstrip("0") or "0"
    limit = "9223372036854775808" if negative else "9223372036854775807"
    if (len(digits), digits) > (19, limit):
        raise OverflowError(raw)
    return int(digits) * (-1 if negative else 1)


def plus(total, n):
    return integer(str(total + n))


def quoted(raw, sep, token):
    return raw.startswith(BOM) or raw == token or any(c in raw for c in (sep, '"', '\n', '\r'))


def surround(s):
    return '"' + s.replace('"', '""') + '"'


def formatted(value, sep, token):
    if value is None:
        assert token is not None
        return token
    if isinstance(value, float):
        raw = format(value, ".17g")
    elif isinstance(value, bool):
        raw = "true" if value else "false"
    else:
        raw = str(value)
    return surround(raw) if quoted(raw, sep, token) else raw


def output(rows, sep, token):
    return "".join(sep.join(formatted(v, sep, token) for v in row) + "\n" for row in rows).encode().hex()


@dataclass(frozen=True)
class Cell:
    kind: str
    value: object
    raw: str
    quote: bool

    def encode(self):
        return surround(self.raw) if self.quote else self.raw


@dataclass
class Case:
    schema: str
    body: bytes
    expected: str
    token: str | None = None
    header: bool = False
    sep: str = ","
    allow: bool = True
    batch: int = 3
    target: int = 4194304
    columns: int = 1024
    field: int = BIG
    record: int = 4194304
    truth: object = None

    def encode(self, seed):
        return "\t".join(map(str, [self.schema, int(self.header), ord(self.sep), int(self.allow),
                                 "-" if self.token is None else self.token.encode().hex(), self.batch,
                                 self.target, self.columns, self.field, self.record, seed, self.body.hex()]))


def random_cell(g, kind, value, sep, token):
    if value is None:
        return Cell(kind, None, token, False)
    if kind.lower() == "i":
        raw = ("-" if value < 0 else "") + "0"*g.randrange(3) + str(abs(value))
        assert integer(raw) == value
    elif kind == "r":
        raw = g.choice([repr(value), format(value, ".17e"), format(value, ".17g")])
        assert float(raw).hex() == value.hex()
    elif kind == "f":
        raw = str(value).lower()
    else:
        raw = value
    return Cell(kind, value, raw, quoted(raw, sep, token) or g.randrange(4) == 0)


def generated(g, number):
    sep = g.choice(",;\t|")
    token = g.choice(["", "null", "true", "1", "-2", "ø", "0"])
    header, bom = bool(g.randrange(2)), bool(g.randrange(2))
    rows = []
    for i in range(g.randint(1, 5)):
        values = [number*10 + i, g.choice([None, 0, -2, -2, 1, 42, g.randrange(-600, 601)]),
                  g.choice([None, "", "null", token, BOM + "日", "A\x00B", "á€🚀", "x\ry", "abc", "abc",
                            'x"y', "x" + sep + "y", "x\ny", "x\r\ny", "é", "e\u0301"]),
                  g.choice([None, False, True, True]),
                  g.choice([None, 0.0, -0.0, 5e-324, 1.2, -1.5e-20, 1e20, 1.7976931348623157e308])]
        rows.append([random_cell(g, t, v, sep, token) for t, v in zip("Iitfr", values, strict=True)])
    terms = [g.choice(["\n", "\r\n"]) for _ in rows]
    if g.randrange(2):
        terms[-1] = ""
    return sep, token, header, bom, rows, terms, g.randint(1, 4), g.randint(1, 130)


def valid(spec, mutated=False):
    sep, token, header, bom, rows, terms, batch, target = spec
    terms = terms.copy()
    if mutated:
        terms[-1] = "\n" if terms[-1] != "\n" else "\r\n"
    body = bytearray((BOM if bom else "").encode())
    if header:
        body += (sep.join("abcde") + "\r\n").encode()
    positions, values = [], []
    for cells, term in zip(rows, terms, strict=True):
        values.append([c.value for c in cells])
        offsets = []
        for idx, cell in enumerate(cells):
            if idx:
                body += sep.encode()
            offsets.append(len(body))
            body += cell.encode().encode()
        positions.append(offsets)
        body += term.encode()
    # Segundo control. Python pierde las comillas y, con ellas, la distinción de nulo.
    stream = csv.reader(io.StringIO(body[3 if bom else 0:].decode(), newline=""), delimiter=sep, strict=True)
    if header:
        assert next(stream) == list("abcde")
    assert list(stream) == [[c.raw for c in r] for r in rows]
    selected = [[c, a] for a, b, c, d, e in values if b is not None and b >= 0 and d is True]
    groups = {}
    for a, b, c, d, e in values:
        state = groups.setdefault((c, d), [0, 0, None, None, None])
        state[0] += 1
        if b is not None:
            state[1] += 1
            state[2] = plus(state[2] or 0, b)
            state[3] = b if state[3] is None else min(state[3], b)
            state[4] = b if state[4] is None else max(state[4], b)
    reduced = [[*key, *state] for key, state in groups.items()]

    def key(numbered):
        ordinal, (a, b, c, d, e) = numbered
        return (e is None, -(e or 0), c is not None, (c or "").encode(), d is not None,
                -int(d or False), b is None, -(b or 0), ordinal)

    ordered = [v for _, v in sorted(enumerate(values), key=key)]
    results = [values, selected, reduced, ordered, ordered[:2]]
    expected = "OK," + ",".join(output(result, sep, token) for result in results)
    truth = dict(cells=[[asdict(c) for c in r] for r in rows], bom=bom, terminators=terms,
                 offsets=positions, mutation="terminator" if mutated else None)
    return Case("Iitfr", bytes(body), expected, token, header, sep, batch=batch, target=target, truth=truth)


def error(code, offset, line=1, record=1, col=1, limit=-1):
    return f"Code.{code},{offset},{line},{record},{col},{'abcdefgh'[col-1]},{limit}"


def broken(spec, idx):
    # Se sustituye un solo campo de la fila final, conservando el prefijo válido.
    base = valid(spec)
    offsets = base.truth["offsets"][-1]
    records = len(base.truth["offsets"]) + int(base.header)
    kind, bad, delta, code = [
        (2, b'x"y', 1, "UnexpectedQuote"), (4, b"1\r", 1, "BareCr"),
        (3, b'"true"x', 6, "TrailingText"), (4, b'"0', 2, "UnclosedQuote"),
        (2, b"\xe2\x82", 0, "InvalidUtf8"), (0, b"+1", 0, "InvalidValue"),
        (1, b"9223372036854775808", 0, "OutOfRange"), (4, b"1e+999", 0, "OutOfRange"),
        (3, b"False", 0, "InvalidValue"), (0, base.token.encode(), 0, "NullRequired")
    ][idx % 10]
    pos = offsets[kind]
    suffix = base.body[offsets[kind+1]-1:] if kind < 4 else b""
    base.body = base.body[:pos] + bad + suffix
    base.expected = error(code, pos + delta, 1 + base.body[:pos].count(b"\n"), records, kind+1)
    base.truth.update(mutation=code, original_offset=pos, replacement=bad.hex())
    return base


def directed():
    def ok(schema, raw, rows, token=None, **kw):
        return Case(schema, raw.encode(), "OK," + output(rows, ",", token) + ",", token=token, **kw)

    def bad(schema, raw, code, pos, line=1, rec=1, col=1, limit=-1, **kw):
        return Case(schema, raw.encode() if isinstance(raw, str) else raw, error(code, pos, line, rec, col, limit), **kw)

    yield ok("t", "\n", [[""]])
    yield ok("t", "\n", [[None]], "")
    for token in ("", None):
        yield ok("t", '""\n', [[""]], token)
    yield ok("t", 'null\n"null"', [[None], ["null"]], "null")
    yield ok("i", "001\n", [[1]], "1")
    yield ok("f", '"true"\n', [[True]], "true")
    yield ok("t", BOM + "x", [["x"]])
    yield bad("t", BOM + "x", "UnexpectedBom", 0, allow=False)
    for allow in (True, False):
        yield ok("t", f'"{BOM}x"', [[BOM + "x"]], allow=allow)
    yield ok("t", BOM + BOM, [[BOM]])
    yield ok("t", "Ａ", [["Ａ"]])
    yield ok("tt", "a,", [["a", ""]])
    yield ok("tt", 'a,b\r\n"\r\nx""y",a\x00\n', [['\r\nx"y', "a\x00"]], header=True)
    yield ok("t", "", [])
    yield ok("t", "a", [], header=True)
    for s in ("x"*131073, "a"*BIG):
        yield ok("t", s, [[s]])
    for s in ("0"*4301, "-0", "0009223372036854775807", "-009223372036854775808"):
        yield ok("i", s, [[integer(s)]])
    for s in ("9223372036854775808", "-9223372036854775809", "0"*4301 + "9223372036854775808"):
        try:
            integer(s)
        except OverflowError:
            yield bad("i", s, "OutOfRange", 0)
        else:
            raise AssertionError("Se aceptó entero fuera de rango")
    for s in ("-0", "-1e-332", "5e-324", "1.7976931348623157e308", "-3.7500E+3"):
        yield ok("r", s, [[float(s)]])
    for s in ("+1", " 2", "4 ", ".1", "1.", "1e", "1e-", "1.0.0", "NaN", "inf", "1e999x", "\n"):
        yield bad("r", s, "InvalidValue", 0)
    for s in ("+1", "1.0", "1e2", "9223372036854775808x", '""', "\n"):
        yield bad("i", s, "InvalidValue", 0)
    for raw in (b"\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xef", b"\xef\xbb"):
        yield bad("t", raw, "InvalidUtf8", 0)
    yield bad("it", 'a,b\n1,"x"z', "TrailingText", 9, 2, 2, 2, header=True)
    yield bad("t", "", "MissingHeader", 0, header=True)
    yield bad("t", BOM, "MissingHeader", 3, header=True)
    for s in ("a,a\n", "b,a\n", "a\n"):
        yield bad("tt", s, "HeaderMismatch", 0, header=True)
    yield bad("it", b'x,\x80', "InvalidUtf8", 2, col=2)
    yield bad("it", b'x,\x80"', "UnexpectedQuote", 3, col=2)
    yield bad("it", "x", "WrongWidth", 0)
    yield bad("ti", '"x\ny",z\r\n', "InvalidValue", 6, 2, 1, 2)
    yield bad("i", "1\n2\n3\n1.x", "InvalidValue", 6, 4, 4)
    yield bad("t", "x,y", "ColumnLimit", 1, limit=1, columns=1)
    yield bad("t", 'x"', "FieldLimit", 1, limit=1, field=1, record=1)
    yield bad("tt", "1,2", "RecordLimit", 2, col=2, limit=2, record=2)
    yield bad("t", '"é"', "FieldLimit", 3, limit=3, field=3)
    yield ok("t", '"é"', [["é"]], field=4, record=4)
    yield ok("t", '"é"', [["é"]], field=5, record=5)
    yield ok("t", "x\r\n", [["x"]], field=1, record=1)


def suite(seed, count):
    rng = random.Random(seed)
    specs = [generated(rng, n+1) for n in range(count)]
    valid_cases = list(map(valid, specs))
    mutations = [valid(s, True) for s in specs[:count//2]]
    mutations += [broken(s, i) for i, s in enumerate(specs[count//2:])]
    assert len({c.body for c in mutations}) == count
    return [*directed(), *valid_cases, *mutations]


def run(command, cases, seed, label):
    request = "".join(c.encode(seed+i) + "\n" for i, c in enumerate(cases)).encode()
    start = time.monotonic()
    proc = subprocess.run(command, input=request, cwd=ROOT, stdout=subprocess.PIPE)
    lines = proc.stdout.decode().splitlines()
    for i, case in enumerate(cases):
        if i >= len(lines) or lines[i] != case.expected:
            detail = dict(seed=seed, index=i, case=asdict(case), received=lines[i:i+1])
            (WORK / "failure.json").write_text(json.dumps(detail, default=bytes.hex, indent=2))
            (WORK / "failure.tsv").write_text(case.encode(seed+i)+"\n")
            raise AssertionError(f"{label}, caso {i}: {case.expected[:250]!r} frente a {str(lines[i:i+1])[:250]}. {WORK}")
    proc.check_returncode()
    assert len(lines) == len(cases)
    info = dict(count=len(cases), seconds=round(time.monotonic()-start, 3),
                sha256=hashlib.sha256(proc.stdout).hexdigest())
    print(label, info, flush=True)
    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=6400000)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--compiled-only", action="store_true")
    args = parser.parse_args()
    assert args.count > 0 and args.count % 2 == 0
    WORK.mkdir(parents=True, exist_ok=True)
    cases = suite(args.seed, args.count)
    binary = args.binary or WORK / "dialect"
    if not args.binary:
        subprocess.run(["nexo", "build", "--no-hot", "tests/dialect.n", "-o", binary], cwd=ROOT, check=True)
    with (WORK / "cases.jsonl").open("w") as out:
        for item in cases:
            print(json.dumps(asdict(item), default=bytes.hex), file=out)
    summary = dict(seed=args.seed, directed=len(cases)-2*args.count, generated=args.count,
                   valid_mutations=args.count//2, invalid_mutations=args.count//2)
    summary["compiled"] = run([binary, "all"], cases, args.seed, "binario")
    if not args.compiled_only:
        small = [c for c in cases if len(c.body) <= 512]
        summary["interpreted"] = run(["nexo", "run", "--no-hot", "tests/dialect.n"], small,
                                     args.seed, "intérprete")
    (WORK / "summary.json").write_text(json.dumps(summary, indent=2)+"\n")


if __name__ == "__main__":
    main()
