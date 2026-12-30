"""Oráculo léxico independiente de las posiciones internas del lector de Data."""
from itertools import product
import math
import random
import re
import struct
import sys

from common import ROOT, digest, require
sys.path.insert(0, str(ROOT / "tests"))
from differential import Case, output, surround

BOM = b"\xef\xbb\xbf"
ALPHABET = (97, 44, 34, 10, 13, 128)
REAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
MIN = -(1 << 63)
MAX = (1 << 63)-1
EXTREMES = ["-0", "-1e-999", "5e-324", "2.225073858507201e-308", "2.2250738585072014e-308",
            "1.7976931348623157e308", "9007199254740993", "1.0000000000000002", "0.1", "-0.3"]
INTEGERS = ["-0", "00", "00123", "9"*18, "0" + "9"*18, "-0009223372036854775808",
            "0"*20, "1", "123", "009007199254740993",
            *(str(n+d) for n in (-(1 << 53), 1 << 53) for d in (-1, 0, 1)), str(MIN), str(MAX)]


class Malformed(Exception):
    pass


def converted(kind, value):
    if kind == "t":
        return value
    if kind == "f" and value in ("true", "false"):
        return value == "true"
    if kind == "r" and REAL.fullmatch(value):
        result = float(value)
        if math.isfinite(result):
            return result
        raise OverflowError
    if kind == "i" and re.fullmatch(r"-?[0-9]+", value):
        digits = value.lstrip("-").lstrip("0") or "0"
        if len(digits) <= 19:
            n = int(digits) * (-1 if value.startswith("-") else 1)
            if MIN <= n <= MAX:
                return n
        raise OverflowError
    raise ValueError


def parse_csv(c):
    """Los registros se cierran antes de decodificar UTF-8 y convertir cada valor."""
    data, names = c.body, "abcdefgh"[:len(c.schema)]
    at, number, line = 0, 1, 1
    rows = []

    def fail(code, offset, physical, i=0, limit=-1):
        name = names[i] if i < len(names) else "-"
        raise Malformed(f"Code.{code},{offset},{physical},{number},{i+1},{name},{limit}")

    if data.startswith(BOM):
        if not c.allow:
            fail("UnexpectedBom", 0, 1)
        at = 3
    if c.header and at == len(data):
        fail("MissingHeader", at, line)
    while at < len(data):
        origin, row_line = at, line
        fields = []
        while True:
            index = len(fields)
            start, field_line = at, line
            quoting = at < len(data) and data[at] == 34
            open_quote = False
            while at < len(data):
                b = data[at]
                if not open_quote:
                    if b in (10, 13):
                        if b == 13 and data[at+1:at+2] != b"\n":
                            fail("BareCr", at, line, index)
                        break
                    if b == ord(c.sep) and index+1 >= c.columns:
                        fail("ColumnLimit", at, line, index, c.columns)
                separator = not open_quote and b == ord(c.sep)
                if not separator and at-start == c.field:
                    fail("FieldLimit", at, line, index, c.field)
                if at-origin == c.record:
                    fail("RecordLimit", at, line, index, c.record)
                if separator:
                    break
                if b == 34:
                    if not quoting:
                        fail("UnexpectedQuote", at, line, index)
                    open_quote = not open_quote
                elif quoting and not open_quote:
                    fail("TrailingText", at, line, index)
                elif b == 10:
                    line += 1
                at += 1
            if open_quote:
                fail("UnclosedQuote", at, line, index)
            raw = data[start:at]
            fields.append((start, field_line, quoting, raw[1:-1].replace(b'""', b'"') if quoting else raw))
            if at == len(data):
                break
            more = data[at] == ord(c.sep)
            at += 2 if data[at] == 13 else 1
            if not more:
                line += 1
                break
        parts = []
        for i, (pos, ln, _, raw) in enumerate(fields):
            try:
                parts.append(raw.decode())
            except UnicodeDecodeError:
                fail("InvalidUtf8", pos, ln, i)
        if number == 1 and c.header:
            if parts != list(names):
                fail("HeaderMismatch", origin, row_line)
        else:
            if len(parts) != len(names):
                fail("WrongWidth", origin, row_line)
            row = []
            for i, (kind, value, (pos, ln, quoted, _)) in enumerate(zip(c.schema, parts, fields, strict=True)):
                if value == c.token and not quoted:
                    if kind.isupper():
                        fail("NullRequired", pos, ln, i)
                    row.append(None)
                    continue
                try:
                    row.append(converted(kind.lower(), value))
                except ValueError:
                    fail("InvalidValue", pos, ln, i)
                except OverflowError:
                    fail("OutOfRange", pos, ln, i)
            rows.append(row)
        number += 1
    return rows


def vector(schema, body, **kwargs):
    c = Case(schema, body, "", **kwargs)
    try:
        c.expected = "OK," + output(parse_csv(c), c.sep, c.token) + ","
    except Malformed as error:
        c.expected = str(error)
    return c


def exhaustive():
    for n in range(7):
        for raw in product(ALPHABET, repeat=n):
            yield vector("t", bytes(raw))


def lexical():
    g = random.Random(74232)
    words = [b"a", b"b", b",", b'"', b"\n", b"\r", b"\r\n", b"\x80", b"\x00", b"\xed\xa0\x80",
             b"\xef", b"\xef\xbb", BOM, "ú🚀".encode(), b'""', b'"\xc3\xa9"', b"null", b" ", b""]
    for i in range(29952):
        width = 1+i % 3
        sep = ",;\t|"[i // 3 % 4]
        header = bool((i // 12) % 2)
        prefix = sep.join("abc"[:width]).encode() + b"\r\n" if header and g.randrange(3) else b""
        prefix = g.choice([b"", b"", BOM, b"\xef", b"\xef\xbb"]) + prefix
        part = b"".join(g.choices([*words, *[sep.encode()]*3], k=g.randrange(17)))
        body = prefix + part
        yield vector("t"*width, body, header=header, sep=sep, target=g.randint(1, 30),
                     token=g.choice([None, "", "a", "null"]), allow=bool(g.randrange(2)),
                     field=g.randint(1, 16), record=g.randint(1, 24), columns=g.randint(width, 6))


def floating(g):
    while True:
        x, = struct.unpack(">d", g.getrandbits(64).to_bytes(8, "big"))
        if math.isfinite(x):
            return x


def numeric():
    g = random.Random(80355)
    common = ["", "+1", " 2", "2 ", "2\x00", "é", "∞", "١", "-0", "00", "--9", "10.0.0", "-",
              "true", "TRUE", "False", "false", "1.2", "1.", ".1", "1e", "1E-", "1e+2", "1e999",
              "1e999x", "NaN", "inf", "-infinity", "0"*4301, str(MAX+1), str(MIN-1), *EXTREMES, *INTEGERS]
    for n in range(36350):
        mode = n % 10
        kind = "irf"[n % 3]
        if n < len(common)*3:
            value = common[n//3]
        elif mode in (0, 1, 2, 3):
            kind = "r"
            value = format(floating(g), g.choice([".17e", ".17g", ".20g"]))
        elif mode in (4, 5):
            kind = "i"
            value = str(g.randrange(MIN-2000, MAX+2000)) if mode == 4 else g.choice(INTEGERS)
        elif mode == 6:
            kind, value = "f", g.choice(["true", "false", "True", "TRUE", "true0", "false\x00"])
        elif mode == 7:
            kind = "r"
            value = f"{g.randrange(-10**18, 10**18)}.{g.randrange(1000000)}e{g.randrange(-390, 330):+}"
        elif mode == 8:
            value = "".join(g.choices("01.eE+-x92", k=g.randrange(27)))
        else:
            kind = g.choice("ir")
            value = str(g.choice((MIN, MAX, 10**17, 10**18, 10**19, 1 << 53, -(1 << 53)))+g.randrange(-3, 4))
        literal = surround(value) if n%4 == 1 else value
        yield vector(kind, literal.encode() + (b"\n" if n%2 or not literal else b"\r\n"))


def integer_runs():
    g = random.Random(1568808)
    for i in range(5100):
        width = 1 + g.randrange(8)
        sep = g.choice(",;\t|")
        token = g.choice([None, "00123", "-0", str(MAX), "123", "NA"])
        header = bool(g.randrange(2))
        data = bytearray(BOM if g.randrange(2) else b"")
        if header:
            data.extend((sep.join("abcdefgh"[:width]) + "\r\n").encode())
        count = 1+g.randrange(3)
        for j in range(count):
            fields = []
            for k in range(width):
                value = g.choice(INTEGERS + ([token] if token is not None else []))
                if i >= 5096 and j == 0 and k == 0:
                    value = "0"*4301 + value.lstrip("-")
                fields.append((surround(value) if g.randrange(4) == 0 else value).encode())
            if i % 3 == 2 and j == count-1 and (i < 5096 or j > 0 or width > 1):
                fields[g.randrange(1 if i >= 5096 and j == 0 else 0, width)] = g.choice([b"+1", b"\x80", b'"\xc3"', b"3x", b"1e0", str(MAX+1).encode(),
                                                      str(MIN-1).encode()])
            data.extend(sep.encode().join(fields))
            data.extend(g.choice([b"\n", b"\r\n"] + ([b""] if j == count-1 else [])))
        yield vector("i"*width, bytes(data), token=token, sep=sep, header=header,
                     batch=g.randint(1, 3), target=g.randint(1, 140))


def dialect_source(original):
    text = original.replace("use data;\n", "")
    for old, new in [
        ('return "{e.Code},', 'AssertEq(e.Detail, "Registro CSV inválido.");\n    return "{e.Code},'),
        ("back.options.Header = false;", "back.options.Header = false;\n            back.limits = data.DefaultLimits();"),
    ]:
        require(text.count(old) == 1, old)
        text = text.replace(old, new)
    return text


def check_vectors(run, binary, client):
    data = {}
    for label, source, total in [("alphabet", exhaustive, 55987), ("lexical", lexical, 29952),
                                 ("numbers", numeric, 36350), ("integers", integer_runs, 5100)]:
        vectors = list(source())
        require(len(vectors) == total, label)
        reports = {}
        for mode in ("compiled", "interpreted"):
            cases = vectors if mode == "compiled" else [v for v in vectors[::97] if len(v.body) <= 512]
            request = "".join(c.encode(1568808+i) + "\n" for i, c in enumerate(cases)).encode()
            expected = "".join(c.expected + "\n" for c in cases).encode()
            cmd = [binary, "all"] if mode == "compiled" else ["nexo", "run", "--no-hot"]
            result = run(cmd, cwd=client, data=request, keep=False)
            if result != expected:
                pairs = zip(cases, result.decode().splitlines())
                for i, (case, found) in enumerate(pairs):
                    require(case.expected == found, (label, i, case.encode(1568808+i), case.expected, found))
                raise AssertionError("Número de respuestas incorrecto")
            reports[mode] = dict(count=len(cases), unit=sum(len(c.body) <= 512 for c in cases) if mode == "compiled" else 0,
                                 errors=sum(not c.expected.startswith("OK,") for c in cases),
                                 input=digest(request), output=digest(result))
        data[label] = reports
    return data
