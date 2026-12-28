"""Entradas exclusivamente. Los resultados de CSS proceden de AetherUI."""
import argparse
import ast
import itertools
import random
import re
from pathlib import Path


def encode(value):
    return value.encode().hex() or "_"


def emit(name, op, source, *extra):
    print(name, op, "-" if source is None else encode(source), *extra)


def series(name, op, sources):
    for i, source in enumerate(sources):
        emit(f"{name}-{i}", op, source)


# Los originales fijados usan cadenas C++ sencillas y literales crudos sin
# delimitador personalizado. Conservar los escapes de byte y el UTF-8 literal.
LITERAL = r'R"\(.*?\)"|"(?:\\.|[^"\\])*"'


def literal(token):
    if token.startswith('R"('):
        return token[3:-2].encode()
    return ast.literal_eval(token.encode().decode("latin1")).encode("latin1")


def table(text, name):
    return re.search(r'\b' + name + r'(?:\[\])?\s*=\s*\{(.*?)\n\s*\};', text, re.S)[1]


def strings(body, size):
    values = list(map(literal, re.findall(LITERAL, body)))
    if len(values) != size:
        raise SystemExit(f"Tabla de {len(values)} entradas, se esperaban {size}")
    return values


def important(native):
    text = (native / "test_important_tokens.cpp").read_text()
    valid, payloads, invalid, atomic, malformed = [
        strings(table(text, name), n) for name, n in
        (("valid", 27), ("payloads", 11), ("invalid", 38), ("atomic", 13), ("malformed", 22))
    ]
    samples = []
    for marker in valid:
        samples.extend((b"37px" + marker, b" \f/**/ " + marker + b" /**/\t"))
        samples.extend(b"\f " + payload + b" \t" + marker + b" /**/\r\n" for payload in payloads)
    samples.extend(b"37px " + marker for marker in invalid)
    for value in atomic:
        samples.extend((b"\f " + value + b"\t", value + b" ! important"))
    if malformed[-1] != b"\xff !important":
        raise SystemExit("Revisar el único caso de prioridad fuera de UTF-8")
    samples.extend(malformed[:-1])
    individual = text.split("for (const auto& value : malformed)", 1)[1]
    samples.extend(map(literal, re.findall(r"^\s*expect\((" + LITERAL + r"),", individual, re.M)))
    deep = b"(" * 4096 + b"!important"
    samples.extend((deep + b")" * 4096, deep + b")" * 4096 + b" ! important", deep))
    if len(samples) != 455:
        raise SystemExit(f"Revisar los casos de prioridad, {len(samples)} representables")
    series("important", "priority", (s.decode() for s in samples))
    text = (native / "test_important.cpp").read_text()
    markers = re.findall(r'\{"[^"]+",\s*(' + LITERAL + r'), (?:true|false)\}', text)
    if len(markers) != 59:
        raise SystemExit("Revisar los marcadores de test_important")
    for kind in ("width", "margin", "--size"):
        suffix = ";width:var(--size)" if kind == "--size" else ""
        series("marker-" + kind, "inline", (
            f"{kind}:37px{literal(m).decode()};{kind}:91px{suffix}" for m in markers))


def originals(native):
    important(native)
    text = (native / "test_pending_declaration_syntax.cpp").read_text()
    for label, size in (("valid", 50), ("invalid", 41)):
        series("pending-" + label, "all", (s.decode() for s in strings(table(text, label), size)))
    text = (native / "test_css_variable_boundaries.cpp").read_text()
    parts = [p.decode() for p in strings(table(text, "fragments"), 41)]
    series("fragment", "lex", parts)
    series("pair", "lex", (a + b for a, b in itertools.product(parts, repeat=2)))
    text = (native / "test_css_component_consumers.cpp").read_text()
    inputs = re.findall(r'(?:try_parse|css_split_components)\((' + LITERAL + r')',
                        "\n".join(text.splitlines()[53:96]))
    series("consumers", "parts", [literal(x).decode() for x in inputs] + ["a/**/b\f/**/c"])
    text = (native / "test_css_variable_strings.cpp").read_text()
    body = text.split("void string_decoder()", 1)[1]
    quoted = re.findall(r'\{\s*(?:std::string\()?(' + LITERAL + r')', table(body, "cases"))
    if len(quoted) != 27:
        raise SystemExit("Revisar cadenas de test_css_variable_strings")
    series("strings", "inspect", (literal(x).decode() for x in quoted))
    series("string-errors", "inspect", ["", "AB", "'AB", "'A\\", "'A'B", "'A\nB'", "'A\rB'", "'A\fB'"])
    series("identifiers", "inspect", ["--j", "--\\6A", "--\\6a", "--\\00006a", "\\2d\\2d j", "--x\\",
        "--x\\\n", "--x extra", "\\2d\\2d \\01f642\\00006a\r\nZ", "--x\\ ", "--x\\3b ;height:2px",
        "--\\e9", "--🙂", "\\", "\\\0", "a\\\0b", "\\000041B", "\\10ffff", "\\d800", "\\110000"])
    series("opaque", "all", ["'var(--x)'", '"var(--x)"', '"a\\"var(--x)"', "xvar(--x)", "#var(--x)",
        "@var(--x)", "1var(--x)", "var (--x)", "var/**/(--x)", "url(var(--x))", '"a\\\\" var(--family)',
        "VAR(--family)", "v\\61r(--family)", "'var(--x)' /* hi */ v\\61r(--family) url(\"var(--x)\")",
        "'var(--x)", "/* var(--x)", "'hero\\2e", "'hero\\2e\r"])
    body = (native / "test_background_layers.cpp").read_text().split("static void escaped_urls()", 1)[1]
    urls = re.findall(r'\{\s*(' + LITERAL + r')', table(body, "cases"))
    if len(urls) != 31:
        raise SystemExit(f"Revisar las {len(urls)} URL de test_background_layers")
    series("urls", "all", (literal(x).decode() for x in urls))
    # Dos entradas llevan literales adyacentes para separar un escape de
    # byte del siguiente dígito hexadecimal. Unir los bytes tras decodificar.
    groups = re.findall(r"(?:(?:" + LITERAL + r")\s*)+", table(body, "malformed"))
    bad = [b"".join(map(literal, re.findall(LITERAL, group))) for group in groups]
    if len(bad) != 24:
        raise SystemExit("Revisar las URL mal formadas de test_background_layers")
    series("bad-urls", "inspect", [x.decode() for x in bad[:-3]] + [
        "url(a\0b)", "url('a\0b')", "url(a\\\0b)", "url(\\0)", " url( A ) \f", "u\\72l(hello)"])
    for i, sep in enumerate((" ", "\t", "\n", "\r", "\r\n", "\f")):
        series(f"terminator-{i}", "inspect", [f"'hero\\2e{sep}png'", f"url(hero\\2e{sep}png)",
            f"url('hero\\2e{sep}png')", f"\\61{sep} b", f"--\\41{sep}z"])
        if i >= 2:
            series(f"newline-{i}", "inspect", [f"'A\\{sep}B'", f"'A\\42{sep}C'", f"url('he\\{sep}ro.png')"])


def controls():
    emit("decl-check", "block", "bad; x: ; --É:var(--x)/**/Red !important; a:2")
    emit("decl-empty", "inline", "")
    emit("decl-absent", "inline", None)
    emit("decl-num", "tokens", "12px 'open")
    emit("decl-space", "components", " é,x")
    emit("decl-null", "all", "\\\0")
    emit("decl-at", "at", "éx", 2)
    emit("decl-bad", "all", "a,f(")


def directed(native):
    # Primer byte y continuación, incluidas las posiciones de NUL.
    for i in range(128):
        c = chr(i)
        series(f"ascii-{i}", "all", [
            c + "b", "a" + c + "b", "x:" + c + "b", "x:a" + c + "b",
            "'" + c + "b'", "'a" + c + "b'", "url(" + c + "b)", "url(a" + c + "b)"])
    series("syntax", "syntax", ["", "var(", "var(--x", "var(--x,)", "var(--x, var())",
        "var(--x, !important)", "var(--x, f(!;))", "bad;", "var(--x, var(--y,))", "var(--x,{a} {b})",
        "{x}", "{x}y", "url(a b)", "url(a b", "/*", "var(/*", "#var(--x)", "var(--x ,a,b)"])
    series("special", "all", [
        "", " ", "/**/", "\v\f ; /**/;", "éÉéİ🚀", "--", "\\2d\\2d Brand", "é x/**/y",
        "calc(1px + f(a,[b/c])) / x,y", "ab/ /**/a,,", "a/f(", "a,f(", "a/**/b\f/**/c",
        "url(a/**/b)", "var(--x, f(!;))", "var(--x, !important)", "a\0b", "url('x\0y')",
        "url(a\\)b)", "url(a\\", "url(a b\\61", "--a\\", "--x\\A\r", "--x\\A\r\n",
        "<!-- --> --x() 1e2px #é @🚀", "ab\\(cd", "foo\\20 ! important", "37px !!important",
        "37px !important !important", "(-.2e-3px)", "+.2E+3% 2e+foo 1. 5% -0e-0",
        " /*comment*/ \\49 D /**/", "\\2d\\2d", "-\\2d a", "--\\é", "'\\0'", "'\\\0'",
        "'\\5c 42'", "'\\3b\\3a\\7d '", "url(\\5c 2e)", "'a\\\r\nb'", "x:1\0y:2"])
    series("bodies", "block", [
        "--Brand:Red;--brand:Blue;WIDTH:var(--Brand);width:var(--brand);unknown:??;width:MiXeD",
        "--:1;--a:;--b:!important;color:;font:! important;content:'MiXeD /*literal*/ !important'",
        ";;;bad;:3;bad name:2; x:; --x:; y:f(;z:3", "x:];y:3", "x:([)];z:3", "x:(];y:3);z:4",
        "x:1/*é\r\n🚀*/;--A:1/*é\r\n🚀*/2;--B:1/**/2", "--x:1/*abierto", "--x:1 !important/*abierto",
        "--x:url(a/**/b);y:'/**/';z:\"/*\";content:var(--x)", "backdrop-filter:a/**/b !important",
        "-WebKit-Backdrop-Filter:a/**/b!important;backdrop-filter:var(--x) !important/*abierto",
        "x:'bad\n;y:3", "a:f(;b:3", "a:'open", "content:'A;B';x:[a;b];y:{a:b};z:q",
        "\\ color:abc\\ ;color:a\\41\t;color:b\\41\r\n;color:c\\41\f;--Name:var()",
        "width:1px", "width:2px", "width:3px", "width:4px", "width:5px", "width:6px",
        "width:7px", "width:42px", "width:43px", "--Gap:7px;MARGIN:var(--Gap);width:37px;height:1px",
        "margin:11px 22px 33px 44px! important;margin-left:91px;margin:99px",
        "--empty:! important;--empty:91px;width:var(--empty)37px",
        "--size:37px;width:var(--size)! /**/important;width:91px",
        "width:37px! important;width:var(--missing,91px !important)",
        "content:var(--label)! important;content:'later';width:37px! \\69mportant;width:91px"])
    text = "\n".join((native / "test_custom_property_case.cpp").read_text().splitlines()[109:184])
    series("custom", "block", (literal(s).decode() for s in re.findall(
        r'both\("[^"]+",\s*(' + LITERAL + r')', text)))
    forms = ("--\\6A", "--\\6a", "--j", "--\\00006a")
    series("identity", "block", (f"{a}:37px;width:var({b},11px);height:1px"
                                for a, b in itertools.product(forms, repeat=2)))
    for i, term in enumerate((" ", "\t", "\r", "\n", "\f", "\r\n")):
        series(f"separators-{i}", "block", [
            f"--\\41{term}z:37px;width:var(--Az);height:1px",
            f"--Az:37px;width:var(--\\41{term}z);height:1px",
            f"--Az:37px;--\\41{term} z:99px;width:var(--Az);height:1px",
            f"--Bad\\{term}:99px;--Good:37px;width:var(--Good);height:var(--Bad,1px)"])
    for i, c in enumerate(":;,(){}\\"):
        simple, escaped = "\\" + c, f"\\{ord(c):x} "
        series(f"punctuation-{i}", "block", [
            f"--x{a}:37px;--next:1px;width:var(--x{b},11px);height:var(--next)"
            for a, b in ((simple, escaped), (escaped, simple))])
    series("names", "block", (f"{name}:37px;\\57 IDTH:var({name});HEIGHT:1px" for name in (
        "--Brand", "--brand", "\\2d\\2d Brand", "-\\2d Brand", "--", "--\\0", "--\\d800",
        "--\\110000", "--É", "--é", "--é", "--İ", "--🚀", "--\\1f680")))
    for i, s in enumerate(("xvar(--x)", "é🚀var(--x)", "xéø", "'a,b'", "--É🚀", "\\é;")):
        for j in range(len(s) + 1):
            emit(f"at-{i}-{j}", "at", s, len(s[:j].encode()))
    series("direct", "inline", [
        "", "color:Red;--É:x/**/Y;WIDTH:var(--É) !important", "x:1\0y:2",
        "--x:1 !important/*abierto", "content:'&amp;';width:1", "color:1\r\n;foo:2"])
    series("markup", "html", [
        "<p id=m></p>", "<p id=m STYLE></p>", "<p id=m style=''></p>",
        "<p id=m style='--Ink:#123; COLOR:var(--Ink) !important'></p>",
        "<p id=m style='content:&quot;a&amp;b&quot;;x:1&#59;y:2'></p>",
        '<p id="m" STYLE="--é:x\r\n;content:\'x&amp;y\';color:Red"></p>',
        "<p id=m style='x:1&#13;&#10;;y:2' style='z:3'></p>", "<p id=m style=x:1></p>"])


def registration(aether):
    view = aether / "examples/dotnet/RegistrationApp/Views"
    html = (view / "RegistrationView.view.html").read_bytes().decode()
    css = (view / "RegistrationView.view.css").read_bytes().decode()
    rules = re.findall(r"^([^{}\n]+)\{([^{}]*)\}", css, re.M)
    if len(rules) != 11 or sum(body.count(";") for _, body in rules) != 45:
        raise SystemExit("Revisar cuerpos de RegistrationView")
    for i, (prelude, body) in enumerate(rules):
        emit(f"body-{i}", "block", body)
        emit(f"rule-{i}", "rule", body, encode(prelude), encode(html))


def random_sources():
    rng = random.Random(927031)
    names = ["color", "--X", "--é", "foo", "\\57 IDTH", "content", "--x\\:", "backdrop-filter",
             "\\2d\\2d Z", "a\\;b", "x y", "--", "É", "🚀", "--\\0", "box", "x]"]
    atoms = ["red", "1px", "calc(1px + 2%)", "var(--x)", "var()", "var(--x, var(--Y,))", "'😀'",
             "url(a b)", "url('a\\2e b')", "url(x\\))", "'a\\'b'", "v\\61r(--x, !important)", "x/**/y",
             "fn([x] { a:b })", "{x}", "[]", "/**/", "\\2d \\2d x", "/*é*/", "#var", "10e+3", ""]
    trivia = [" ", "\f", "\t", "\r\n", "", "/*é*/", "/**/", "\v", "/*x\n*/"]
    markers = ["", "", "", "!important", "!/**/IMPORTANT", "!\\69mportant", "!important junk", "!!important"]
    seen = set()
    while len(seen) < 5000:
        body = []
        for _ in range(rng.randint(1, 3)):
            value = rng.choice(trivia).join(rng.choices(atoms, k=rng.randint(1, 3)))
            body.append(rng.choice(names) + ":" + value + rng.choice(markers))
        s = ";".join(body)
        i = rng.randrange(len(s))
        mode = rng.randrange(6)
        if mode == 0:
            s = s[:i]
        elif mode == 1:
            s = s[:i] + rng.choice("[](){};,:!\n\0/\\'\"") + s[i+1:]
        elif mode == 2:
            s = s[:i] + rng.choice(["/*", "url(", "! /**/", "--🚀", "\\61\r", "var(", "'"]) + s[i:]
        elif mode == 3:
            s = s[:i] + s[i+1:]
        elif mode == 4:
            s = s.replace(":", rng.choice((";", "/", ",", "\\:")), 1)
        if not s or s in seen or len(s.encode()) > 256:
            continue
        seen.add(s)
        yield s


def stress():
    series("random", "all", random_sources())
    for n in (16777215, 16777216, 16777217):
        print(f"bytes-{n} limit bytes {n}")
    for name, n in (("early", 16777217), ("nul", 16777216), ("both", 16777217), ("trivia", 65536)):
        print(f"limit-{name} limit {name} {n}")
    for name in ("valid", "malformed", "empty"):
        for n in (65535, 65536, 65537):
            print(f"{name}-{n} limit {name} {n}")
    deep = "(" * 20000 + "var(--x)"
    series("deep", "nest", [deep + ")" * 20000, deep + ")" * 20000 + " !important",
                            deep + "]" + ")" * 19999, deep])
    nested = "var(--x," * 9999
    series("nested", "nest", [nested + inner + ")" * 9999 for inner in
                             ("var(--n,red)", "var()", "var(--n,!)")] + [nested + "var(--n,red"])
    emit("wide", "parts", "a , " * 10000)
    emit("early-delimiter", "parts", "a,f(")
    series("long", "inspect", ["a" * 200000, "/*" + "x" * 199996 + "*/",
                               "url(" + "x" * 199995 + ")", "\\41 " * 45000])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aether", type=Path, required=True)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    tests = args.aether / "native/tests"
    controls()
    originals(tests)
    directed(tests)
    registration(args.aether)
    if args.stress:
        stress()
