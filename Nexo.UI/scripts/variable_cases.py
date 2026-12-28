"""Catálogo determinista de fuentes, versiones y operaciones de ui.variable."""
import argparse
import re
from itertools import permutations, product
import random
from ui_paths import aether_path
from variable_events import events

DEFAULT = (32, 65536, 1048576)
FULL = 2**64 - 1
SEED = 1027031


def hextext(value):
    return "-" if value is None else value.encode().hex() or "_"


class Case:
    def __init__(self, label):
        self.label = label
        self.ops = []
        self.v = 0

    def add(self, *args):
        self.ops.append(" ".join(map(str, args)))

    def prepared(self, pairs):
        fields = []
        for name, source in pairs:
            text, initial, alternative = source if isinstance(source, tuple) else (source, False, None)
            fields.extend((hextext(name), hextext(text), int(initial), hextext(alternative)))
        self.add("P", len(pairs), *fields)
        return self

    def declarations(self, body, names, mode="D", drop=-1):
        # Los nombres esperados son datos de cada caso. No se interpreta CSS aquí.
        self.add(mode, hextext(body), drop, len(names), *map(hextext, names))
        return self

    def compute(self, parent=None, limits=DEFAULT):
        parent = self.v if parent is None else parent
        self.v += 1
        self.add("C", self.v, parent, *limits)
        return self.v

    def read(self, op, key, v=None, channel="N"):
        self.add(op, self.v if v is None else v, channel, hextext(key))

    def ask(self, text, v=None, channel="N", limits=DEFAULT, op="Q", extra=()):
        self.add(op, self.v if v is None else v, channel, hextext(text), *limits, *extra)

    def exact(self, text, expected, v=None, channel="N", limits=DEFAULT):
        self.ask(text, v, channel, limits, "E", (hextext(expected),))

    def root(self, key, parent=0, limits=DEFAULT, channel="N"):
        self.ask(key, parent, channel, limits, "R")

    def sweep(self, text, cap, *, root=False, v=None, channel="N"):
        self.ask(text, v, channel, DEFAULT, "Y" if root else "Z", (cap,))

    def emit(self):
        print(self.label, 0, "B", len(self.ops))
        for i, op in enumerate(self.ops, 1):
            print(self.label, i, op)


def control():
    a = Case("var-check")
    a.prepared([("--x", ("10", False, "11")), ("--e", ""), ("--hex", "\\61"),
                ("--bad", ("old", True, None))]).compute()
    a.ask("var(--x)px")
    a.ask("var(--hex)")
    a.ask("var(--missing,alt)")
    a.ask("var(--bad)")
    a.ask("var(--x)", limits=(32, 65536, 260))
    a.ask("var(--e)")
    a.declarations("--x:inherit;width:var(--x)", [], "I").compute(limits=(0, 0, 1))
    a.read("K", "--x")
    a.read("L", "--x")
    a.read("K", "--x", 1, "B")
    a.root("--x", 1)
    a.ask("", limits=(32, 65536, FULL))
    a.sweep("", 8)
    a.emit()


def boundaries():
    fragments = ("", " ", "\n", "/*comment*/", "a", "é", "--", "--x", "--x()", "#x", "@x",
                 "10", "2e3", "7px", "7%", "%", "-", "+", ".", "#", "@", "/", "*", "<", "!", ">",
                 "<!", "!-", "!--", "<!--", "-->", "calc(1px)", "url(var--fake)", "'var(--fake)'",
                 "\\61", "\\000061", "\\61\r", "\\61\r\n", "a\\", "7p\\78", "\\2d\\2d")
    assert len(fragments) == 41
    for i, (left, right) in enumerate(product(fragments, repeat=2)):
        a = Case(f"matrix-{i}")
        a.prepared([("--a", left), ("--b", right), ("--alias", "var(--a)")]).compute()
        for source in ("var(--a)var(--b)", "var(--alias)var(--b)", "var(--a)var(--missing,)var(--b)",
                       "var(--missing,var(--a))var(--b)"):
            a.ask(source, op="M", extra=(hextext(left), hextext(right)))
        a.emit()
    pairs = [("10", "px", "10/**/px"), ("10", "%", "10/**/%"), ("a", "zz", "a/**/zz"),
             ("7px", "11px", "7px/**/11px"), ("7%", "11px", "7%11px"), ("+", "2", "+/**/2"),
             (".", "2", "./**/2"), ("/", "*", "//**/*"), ("--", ">", "--/**/>"),
             ("<", "!--", "</**/!--"), ("<!", "--", "<!/**/--"), ("<!-", "-", "<!-/**/-"),
             ("!", "--x", "!/**/--x"), ("!", "--x()", "!/**/--x()"), ("!", "-->", "!/**/-->"),
             ("\\61", "\n+", "\\61 \n+"), ("\\61\r", "\n+", "\\61 \n+"),
             ("\\61\r\n", "\n+", "\\61\r\n\n+"), ("a\\", "b", "a�/**/b"),
             (" ", " ", "  "), (" /*x*/", " ", " /*x*/ ")]
    assert len(pairs) == 21
    for i, (left, right, expected) in enumerate(pairs):
        a = Case(f"independent-{i}")
        a.prepared([("--a", left), ("--b", right)]).compute()
        a.exact("var(--a)var(--b)", expected)
        for text in [left + "var(--b)", "var(--a)" + right, "var(--a)var(--z,)" + right]:
            a.ask(text)
        a.emit()
    i = 0
    for literal in ["<!--", "-->"]:
        for first in range(len(literal) + 1):
            for second in range(first, len(literal) + 1):
                pieces = [literal[:first], literal[first:second], literal[second:]]
                a = Case(f"split-{i}")
                a.prepared(list(zip(("--a", "--b", "--c"), pieces))).compute()
                a.ask("var(--a)var(--b)var(--c)", op="M", extra=map(hextext, pieces))
                a.emit()
                i += 1
    assert i == 25
    for i, (left, right) in enumerate([
        ("10", "px"), ("10", "%"), ("calc", "(10px)"), ("é", "界"), ("\\61", "\n+"),
        ("\\61\r", "\n+"), ("\\61\r\n", "\n+"), ("a\\", "b"), ("--", ">"), ("<", "!--"),
        ("/*comment*/", "a"), ("", "b"), ("'var(--missing)'", "url(var--missing)")]):
        a = Case(f"generation-{i}")
        a.prepared([("--left", left), ("--right", right), ("--alias", "var(--left)var(--right)")]).compute()
        a.ask("var(--alias)")
        previous = "--alias"
        for j in range(3):
            key = f"--copy{j}"
            a.prepared([("--left", "overridden"), (key, f"var({previous})")]).compute()
            a.ask("var(--alias)")
            a.ask(f"var({key})")
            a.read("K", "--alias")
            previous = key
        a.emit()
    a = Case("extra-edges")
    a.prepared([("--empty", ""), ("--bad", "url(a b)"), ("--ident", "a"),
                ("--n", "10"), ("--f", "calc"), ("--x", "<"), ("--hex", "\\61\r"),
                ("--alias", "var(--hex)"), ("--é", "10")]).compute()
    for text in ["var(--x)!--", "var(--f)(10px)", "var(--hex)\n+", "var(--alias)\n+",
                 "var(--missing,\\61\r)\n+", "var(--\\e9)px", "var(--é)%", "@var(--ident)",
                 "var(--ident)var(--bad)", "var(--n)-", "var(--n)var(--empty)px", "var(--empty)var(--ident)",
                 "/var(--empty)*", "<var(--empty)!--", "var(--ident)/**/var(--ident)", "var(--a,1)px"]:
        a.ask(text)
    a.emit()


def identity():
    def check(body, names, queries, drop=-1):
        nonlocal count
        for mode in ("D", "I"):
            a = Case(f"identity-{count}-{mode}")
            a.declarations(body, names, mode, drop).compute()
            for q in queries:
                a.ask(q)
            a.emit()
        count += 1
    count = 0
    both = ("var(--brand)", "var(--Brand)")
    check("--Brand:37px;width:var(--Brand,11px);height:1px", ["--Brand"],
          ["var(--Brand,11px)", "var(--brand,11px)", "var(--brand)"])
    for body, order, drop in [("--brand:23px;--Brand:37px", ["--brand", "--Brand"], -1),
                              ("--Brand:37px;--brand:23px", ["--Brand", "--brand"], -1),
                              ("--Brand:17px;--brand:23px;--Brand:37px", ["--brand", "--Brand"], 0),
                              ("--brand:23px;--Brand:37px!important;--Brand:19px", ["--brand", "--Brand"], 2)]:
        check(body + ";width:var(--brand);height:var(--Brand)", order, both, drop)
    for fn in ("var", "VAR", "vAr", "v\\61r"):
        check(f"--Brand:37px;WIDTH:{fn}(--Brand);HEIGHT:1px", ["--Brand"], [fn + "(--Brand)"])
    check("--Brand:37px;\\57 IDTH:var(--Brand);HEIGHT:1px", ["--Brand"], ["var(--Brand)"])
    check("--A:var(--a);--a:37px", ["--A", "--a"], ["var(--A,11px)"])
    check("--Brand:37px;--Alias:var(--Brand)", ["--Brand", "--Alias"], ["var(--Alias)"])
    check("--A:var(--a);--a:var(--A)", ["--A", "--a"], ["var(--A,11px)"])
    check("--A:var(--\\41)", ["--A"], ["var(--A,11px)"])
    check("--Brand:37px;width:99px;width:var(--brand);height:1px", ["--Brand"], ["var(--brand)"])
    check("--Gap:7px;MARGIN:var(--Gap);width:37px;height:1px", ["--Gap"], ["var(--Gap)"])
    for left, right in product(["--\\6A", "--\\6a", "--j", "--\\00006a"], repeat=2):
        check(f"{left}:37px;width:var({right},11px);height:1px", ["--j"], [f"var({right},11px)"])
    check("--\\4A:37px;--\\6a:23px", ["--J", "--j"], ["var(--J)", "var(--j)"])
    check("--\\41:37px;--a:23px", ["--A", "--a"], ["var(--A)", "var(--\\41)", "var(--\\61)"])
    check("--\\G:37px;--g:23px", ["--G", "--g"], ["var(--G)", "var(--g)"])
    for body, drop, ref in [("--j:17px;--\\6A:37px", 0, "--j"), ("--\\6A:17px;--j:37px", 0, "--\\6a"),
                            ("--j:37px!important;--\\6A:17px", 1, "--\\6a"),
                            ("--\\6A:37px!important;--j:17px", 1, "--j")]:
        check(body + f";width:var({ref});height:1px", ["--j"], [f"var({ref})"], drop)
    for name in ("\\2d\\2d Brand", "--Brand", "-\\2d Brand"):
        check(name + ":37px", ["--Brand"], ["var(\\2d\\2d Brand,11px)"])
    check("--:99px;--Good:37px", ["--Good"], ["var(--Good)", "var(--,11px)"])
    for term in (" ", "\t", "\n", "\r", "\f", "\r\n"):
        check("--\\41" + term + "z:37px", ["--Az"], ["var(--Az)", "var(--\\41" + term + "z)"])
        check("--Az:37px;--\\41" + term + " z:99px", ["--Az"], ["var(--Az)"])
    check("--\\000041z:37px", ["--Az"], ["var(--Az)"])
    check("--x\\ :37px;--x:23px", ["--x ", "--x"], ["var(--x\\20 )", "var(--x)"])
    check("--x\\20 :37px", ["--x "], ["var(--x\\ ,11px)"])
    for symbol in ":;,){}\\":
        short, long = "\\" + symbol, f"\\{ord(symbol):x} "
        for left, right in [(short, long), (long, short)]:
            check(f"--x{left}:37px;--next:1px", ["--x" + symbol, "--next"],
                  [f"var(--x{right},11px)", "var(--next)"])
    for spelling, key, ref in [("é", "é", "\\e9"), ("\\e9", "é", "é"), ("\\é", "é", "é"),
                               ("\\1f680", "🚀", "🚀"), ("🚀", "🚀", "\\1F680"),
                               *((e, "�", "�") for e in ("\\0", "\\d800", "\\110000"))]:
        check("--" + spelling + ":37px", ["--" + key], ["var(--" + ref + ")"])
    for first, second in [("É", "é"), ("é", "é")]:
        check(f"--{first}:37px;--{second}:23px", ["--" + first, "--" + second],
              [f"var(--{first})", f"var(--{second})"])
    for bad in ["--Bad extra", "--Bad\\\n", "--Bad\\\r", "--Bad\\\f"]:
        check(bad + ":99px;--Good:37px", ["--Good"], ["var(--Good)", "var(--Bad,1px)"])
    a = Case("explicit-identities")
    keys = ["--Brand", "--brand", "--j", "--\\6A", "--É", "--é", "--é", "--🚀", "--�", "--x "]
    keys += ["--x" + c for c in ":;,){}\\"]
    a.prepared([(key, str(i)) for i, key in enumerate(keys)]).compute()
    for q in ["--Brand", "--brand", "--j", "--\\6A", "--\\\\6A", "--\\c9", "--\\e9", "--é",
              "--\\1f680", "--\\0", "--x\\20 "] + ["--x\\" + c for c in ":;,){}\\"]:
        a.ask(f"var({q})")
    a.emit()


def inheritance(native):
    base = "--base:20px;--alias:var(--base)"
    keys = ["--base", "--alias"]
    child = "--base:90px"
    source = (native / "test_inherited_custom_properties.cpp").read_text()
    # Extraer solo las columnas literales de las dos tablas del original.
    initial = re.findall(r'^  \{"(?:CONTROL|FAIL) [^"]*","([^"]*)","([^"]*)",(\d+)\}', source, re.M)
    more = re.findall(r'^  \{"([^"]*)","([^"]*)",(\d+),"[^"]*"\}', source, re.M)
    assert len(initial) == 10 and len(more) == 11
    for i, (p, c, expected) in enumerate(initial + more):
        pn, cn, key = [
            ("base", "", "base"), ("base", "base", "base"), ("", "base alias", "alias"),
            ("base alias", "base", "alias"), ("alias", "missing", "alias"), ("alias", "missing", "alias"),
            ("base alias", "base", "alias"), ("base alias", "base alias", "alias"),
            ("base alias", "base", "alias"), ("base alias", "base", "alias"),
            ("base alias", "base", "alias"), ("alias", "alias", "alias"), ("alias", "alias", "alias"),
            ("a", "a", "a"), ("", "ok a", "a"), ("", "a", "a"), ("", "a b c", "c"),
            ("a b", "a", "b"), ("Base base alias", "Base", "alias"), ("alias", "missing", "alias"),
            ("alias", "missing", "alias")
        ][i]
        a = Case(f"inherited-{i}")
        a.declarations(p, ["--" + k for k in pn.split()]).compute()
        a.declarations(c, ["--" + k for k in cn.split()]).compute()
        a.exact(f"var(--{key},{7 if i < 10 else 11}px)", f"{expected}px")
        for channel in ("N", "B"):
            a.read("L", "--" + key, channel=channel)
            a.read("K", "--" + key, channel=channel)
            a.root("--" + key, 1, channel=channel)
        a.emit()
    for mode in ("D", "I"):
        a = Case("mutations-" + mode)
        old = a.declarations(base, keys).compute()
        before = a.declarations("width:var(--alias,7px)", [], mode).compute()
        a.exact("var(--alias,7px)", "20px")
        a.declarations(child, ["--base"], mode).compute(old)
        a.exact("var(--alias,7px)", "20px")
        new = a.declarations(base.replace("20px", "40px"), keys, mode).compute(0)
        a.declarations(child, ["--base"], mode).compute(new)
        for _ in range(2):
            a.exact("var(--alias,7px)", "40px")
        a.declarations("", [], mode).compute(new)
        a.exact("var(--alias,7px)", "40px")
        a.exact("var(--alias,7px)", "20px", before)
        a.emit()
    cycle = [("--a", "var(--b) var(--c)"), ("--b", "var(--a)"),
             ("--c", "var(--d,33px)"), ("--d", "var(--a,44px)")]
    for i, order in enumerate(permutations(cycle)):
        a = Case(f"permutation-{i}")
        body = "".join(k + ":" + v + ";" for k, v in order) + "--independent:17px"
        a.declarations(body, [k for k, _ in order] + ["--independent"]).compute()
        a.exact("var(--d,11px)", "11px")
        a.exact("var(--c,13px)", "13px")
        a.exact("var(--independent)", "17px")
        a.emit()
    for i, order in enumerate(permutations([("--base", "23px"), ("--middle", "var(--base)"),
                                             ("--alias", "var(--middle)")])):
        a = Case(f"aliases-{i}")
        a.prepared(order).compute()
        a.declarations("--base:81px", ["--base"]).compute()
        a.exact("var(--alias,11px)", "23px")
        a.emit()
    a = Case("family")
    p = a.declarations("--base:2em;--alias:var(--base);font-size:10px", keys).compute()
    c = a.declarations("--base:9em;font-size:20px;--local:var(--base)", ["--base", "--local"]).compute()
    g = a.declarations(child, ["--base"]).compute()
    a.exact("var(--alias)", "2em")
    a.exact("var(--local)", "9em")
    a.declarations("--base:70px", ["--base"]).compute(p)
    a.exact("var(--alias)", "2em")
    a.exact("var(--base)", "90px", g)
    a.exact("var(--base)", "9em", c)
    a.emit()


def semantics():
    a = Case("syntax")
    a.prepared([("--x", "ok"), ("--empty", ""), ("--a", "var(--a,own)"), ("--bad", "foo["),
                ("--opaque", "'var(--missing)'")]).compute()
    for q in ["var(--a)", "var(--a,)", "var(--a, )", "var(--a, !important)", "var(--a,,,x,y)",
              "var(--a,{x:[a,b],c} f(1,2))", "var(/**/--x/**/,no)", "var(--x,var())", "var(--a,var())",
              "var(--x,[)", "var(--x", "var(--x,bad[)", "var(--x, 'oops)", "var(--x extra,alt)",
              "var( ,x)", "var(-,a)", "ok var(--x)]", "var(--bad,yes)", "var(--empty,wrong)", "var(--opaque)",
              "url(var(--a))", "url(x y)", "url('var(--a)')", "calc(var(--x))", "'var(--x)'", "/*var(--x)*/",
              "abc/*", "foo)", "{]", "[[ ]", "x(v)", "foo\n", "var(--a,'a,b')", "var(--x,var(bad))",
              "var(--x,url(a b))", "var(--a,url(a b))", "var(--x,var(--bad,]))", "var(--bad,ü🙂)",
              "var(--a, var(--x)  ,x)", "var(--x,/*yes*/)", "var(--a, /*note*/ )", "--", "", "q\0rest"]:
        a.ask(q, op="X")
    a.emit()
    a = Case("explicit-nul")
    marker = "\0aether-invalid-custom-property\0"
    assert len(marker) == 32
    a.prepared([("--nul\0key", "n"), ("--y", "a\0b"), ("--m", marker),
                ("--i", "initial"), ("--j", ("text", True, "ignored")),
                ("--u", "unset"), ("", "empty name"), ("--", "dash"), ("text", "not dashed"),
                ("--ref", "var(--nul\\\0key,other)")]).compute()
    for q in ["var(--y)", "var(--ref)", "var(--m)", "var(--i)", "var(--j,ok)", "var(--u)", "a\0b"]:
        a.ask(q)
    a.emit()
    a = Case("globals")
    a.declarations("--a:A;--b:B", ["--a", "--b"]).compute()
    a.declarations("--a:InHeRiT!important;--b:UnSeT;--c:INITIAL;--d:rEveRT;--e:revert-layer;"
                   "--f:\\69 nitial;--g:var(--missing,initial);--h:;--i:var(--g);--j:in/**/herit",
                   [f"--{c}" for c in "cdefghij"]).compute()
    for name in "abcdefghij":
        a.ask(f"var(--{name},alt)")
    a.emit()
    a = Case("channels")
    p = a.declarations("--a:calc(1px/**/+/**/2px);--b:var(--a)", ["--a", "--b"]).compute()
    child = a.declarations("--a:4px;--c:var(--b)", ["--a", "--c"]).compute()
    a.declarations("--a:inherit/**/;--b:unset/**/;--z:/**/initial", ["--z"]).compute()
    a.declarations("--other:1/*\n*/2", ["--other"]).compute(p)
    a.declarations("--a:9px", ["--a"]).compute(child)
    for version in range(1, a.v + 1):
        for channel in ("N", "B"):
            for q in ("var(--b)", "blur(var(--b))", "var(--c,fallback)", "var(--other,)"):
                a.ask(q, version, channel)
    a.emit()
    for label, *nodes in events():
        a = Case(label)
        for mode, body, keys, queries in nodes:
            a.declarations(body, keys, mode).compute()
            for channel, text in queries:
                a.ask(text, channel=channel)
        a.emit()
    a = Case("backdrop")
    parts = ["--tw-backdrop-" + name for name in ("blur", "brightness", "contrast", "grayscale",
                                                 "hue-rotate", "invert", "opacity", "saturate", "sepia")]
    backdrop = " ".join(f"var({k})" for k in parts)
    a.declarations(";".join(key + ": " for key in parts), parts).compute()
    a.ask(backdrop, channel="B")
    a.declarations("--tw-backdrop-blur:blur(8px)", parts[:1]).compute()
    a.ask(backdrop, channel="B")
    a.emit()
    a = Case("rings")
    a.prepared([("--tw-ring-inset", ""), ("--tw-ring-offset-width", "0px"), ("--tw-ring-offset-color", "#fff"),
                ("--tw-ring-color", "rgb(59 130 246 / 0.5)"), ("--tw-shadow", "0 0 #0000"),
                ("--tw-ring-offset-shadow", "var(--tw-ring-inset) 0 0 0 var(--tw-ring-offset-width) var(--tw-ring-offset-color)"),
                ("--tw-ring-shadow", "var(--tw-ring-inset) 0 0 0 calc(3px + var(--tw-ring-offset-width)) var(--tw-ring-color)")]).compute()
    a.ask("var(--tw-ring-offset-shadow),var(--tw-ring-shadow),var(--tw-shadow)")
    a.emit()
    a = Case("text-consumers")
    transform = ("translate(var(--tw-translate-x),var(--tw-translate-y)) rotate(var(--tw-rotate)) "
                 "skewX(var(--tw-skew-x)) skewY(var(--tw-skew-y)) scaleX(var(--tw-scale-x)) scaleY(var(--tw-scale-y))")
    a.prepared([("--tw-translate-x", "-50%"), ("--tw-translate-y", "0"), ("--tw-rotate", "45deg"),
                ("--tw-skew-x", "0"), ("--tw-skew-y", "0"), ("--tw-scale-x", ".95"), ("--tw-scale-y", ".95"),
                ("--tw-transform", transform), ("--word", "'HOST'"), ("--text", "var(--word)"),
                ("--size", "20px"), ("--alias", "var(--size)"), ("--family", "'Open Sans', sans-serif"),
                ("--bg", "linear-gradient(135deg, #667eea 0%, #764ba2 100%)")]).compute()
    a.declarations("--size:90px;--word:'PSEUDO';content:var(--text);width:var(--alias);margin:var(--alias)",
                   ["--size", "--word"]).compute()
    for query in (transform, "var(--tw-transform)", "var(--text)", "var(--alias)", "var(--family)", "var(--bg)"):
        a.ask(query)
    a.emit()


def budgets():
    a = Case("root-budgets")
    a.prepared([("--z", "3px")]).compute()
    a.prepared([("--x", "var(--y,2px)"), ("--y", "1px")])
    a.sweep("--x", 700, root=True)
    a.sweep("--y", 150, root=True)
    a.compute()
    for text in ("var(--x)", "var(--missing,var(--z))", "var(--x)var(--z)"):
        a.sweep(text, 1100)
    a.emit()
    a = Case("extra-budgets")
    long = "--" + "m" * 253 + "🙂"
    a.prepared([("--a", "a"), ("--b", "zz"), ("--hex", "\\61"), ("--slash", "a\\"),
                ("--long", "z" * 300), ("--initial", ("ignored", True, None)), (long, "s")])
    a.sweep("--initial", 100, root=True)
    a.compute()
    for text, cap in [("var(--a)var(--b,%)", 950), ("var(--a)var(--long,%)", 5200),
                      ("var(--slash)var(--hex)", 1050), ("var(--missing,var(--a))", 1050),
                      (f"var({long})", 4200), ("var(--initial,ok)", 650), ("var(--initial)", 650),
                      ("", 8), ("url(a\\62 ) 'a\\31\r\n' +1.5e-2px", 650)]:
        a.sweep(text, cap)
    a.emit()
    a = Case("arithmetic")
    a.prepared([("--x", "ok")]).compute()
    for work in [0, 1, 5, 6, 7, 2**63 - 1, 2**63, FULL]:
        a.ask("", limits=(32, 65536, work))
        a.root("--x", limits=(32, 65536, work))
    for source in ("", "a", "var(--x)", "var(--x,var())", "var(--x, var())", "var(--x,[)"):
        a.ask(source)
    a.ask("var(--x)", limits=(32, 65536, 260))
    for source in ("🙂x", "🙂\0tail", "ab\0tail", "abc\0tail", "\0tail", "abc"):
        for work in [0, 1, 2, 3, 4, 5, 6, 7, 20, FULL]:
            a.ask(source, limits=(32, 65536, work))
    a.emit()
    a = Case("limits")
    a.prepared([("--a", "var(--b)"), ("--b", "abc"), ("--outer", "var(--middle,ok)"),
                ("--middle", "var(--leaf)"), ("--leaf", "long"), ("--empty", "var(--missing,)")])
    for d in [-2147483648, -1, 0, 1, 2, 3, 2147483647]:
        for z in [-2147483648, -1, 0, 1, 2, 3, 4, 2147483647]:
            for key in ("--a", "--b", "--outer", "--empty"):
                a.root(key, limits=(d, z, FULL))
    a.compute()
    a.prepared([("--alias", "var(--a)")])
    for d in [-1, 0, 1, 2, 3]:
        for z in [-1, 0, 1, 2, 3, 4]:
            a.root("--alias", 1, (d, z, FULL))
            for text in ["", "a", "var(--a)", "var(--missing,var(--a))", "var(--empty,wrong)"]:
                a.ask(text, limits=(d, z, FULL))
    a.emit()
    a = Case("expansion")
    a.prepared([("--a", "a"), ("--b", "zz"), ("--hex", "\\61"), ("--slash", "a\\")]).compute()
    for length in range(9):
        for text in ["var(--a)var(--b)", "var(--a)var(--b,%)", "var(--hex)", "var(--slash)"]:
            a.ask(text, limits=(32, length, FULL))
        for key in ("--hex", "--slash"):
            a.root(key, limits=(32, length, FULL))
    a.emit()
    a = Case("block-sizes")
    long = "--" + "j" * 300
    a.prepared([(long, "a"), ("--empty", "")] + [(f"--s{n}", "x" * n) for n in [255, 256, 257]]).compute()
    a.ask(f"var({long})", limits=(2, 1, DEFAULT[2]))
    for n in [255, 256, 257]:
        for size in [n - 1, n, n + 1]:
            a.ask(f"var(--s{n})", limits=(32, size, DEFAULT[2]))
    a.emit()
    for depth in (128, 130):
        a = Case(f"depth-{depth}")
        if depth == 128:
            pairs = [("--deep0", "end")] + [(f"--deep{i}", f"var(--deep{i - 1})") for i in range(1, depth)]
            key = "--deep127"
        else:
            pairs = [("--d130", "leaf")] + [(f"--d{i}", f"var(--d{i + 1})") for i in range(1, depth)]
            key = "--d1"
        a.prepared(pairs)
        for d in [depth - 1, depth]:
            a.root(key, limits=(d, 65536, DEFAULT[2]))
        a.compute(limits=(depth, 65536, DEFAULT[2]))
        a.ask(f"var({key})", limits=(1, 65536, DEFAULT[2]))
        a.ask(f"var({key})", limits=(0, 65536, DEFAULT[2]))
        a.emit()


def levels():
    for n in [0, 1, 2, 5, 33]:
        a = Case(f"levels-{n}")
        if n:
            a.prepared([("--a", ("N", False, "B")), ("--bb", ("old", True, None)), ("--é", "E"),
                        ("--cut", "q" * 1300), ("--end", "first")]).compute(limits=(32, 65536, 1024))
            for i in range(1, n):
                if i == n - 1:
                    a.declarations("--a:inherit;--bb:unset;--end:last", ["--end"]).compute()
                elif i % 2:
                    a.declarations("--a:inherit;--bb:unset", []).compute()
                else:
                    a.prepared([]).compute()
        names = ["--a", "--bb", "--é", "--cut", "--end", "--z"]
        a.prepared([(f"--ref{i}", f"var({name},alt)") for i, name in enumerate(names)])
        for ch in ("N", "B"):
            for i, key in enumerate(names):
                a.read("L", key, channel=ch)
                a.read("K", key, channel=ch)
                for depth in [0, 1, 32]:
                    for fallback in ["", ",alt"]:
                        a.ask(f"var({key}{fallback})", channel=ch, limits=(depth, 65536, FULL))
                    a.root(f"--ref{i}", a.v, (depth, 65536, FULL), channel=ch)
                if n <= 2 and key != "--cut":
                    a.sweep(f"var({key},alt)", 650, channel=ch)
                    a.sweep(f"--ref{i}", 800, root=True, channel=ch)
        a.emit()


def randomized():
    rng = random.Random(SEED)
    options = ["", "a", "ü🙂", "url(a b)", "'var(--bad)'", "10px", "/*c*/", "var(--u,)",
               "var(--b)", "var(--z,red)", "var(--a)var(--a)", "var(--a,var(--b))",
               "var(--d, %)", "var(--a,[)", "var(--c)", "v\\61r(--b)"]
    for i in range(4000):
        a = Case(f"random-{i}")
        for j in range(rng.randint(1, 5)):
            if (i + j) % 5 == 0:
                a.declarations(f"--\\78 {i}:é{i};--a:a/**/b;--b:var(--a);--c:initial",
                               [f"--x{i}", "--a", "--b", "--c"], rng.choice("DI"))
            else:
                names = ["--a", "--b", "--c", "--d"]
                rng.shuffle(names)
                values = [(k, (rng.choice(options), rng.randrange(11) == 0,
                               rng.choice(options) if rng.randrange(4) == 0 else None)) for k in names]
                values.append((f"--x{i}", f"ü{i}"))
                a.prepared(values)
            limits = (rng.choice([0, 1, 2, 5, 32]), rng.choice([0, 1, 4, 12, 65536]),
                      rng.choice([0, 7, 260, 435, 1200, *[DEFAULT[2]] * 3]))
            a.compute(limits=DEFAULT if j == 0 and i % 5 == 0 else limits)
        target = rng.randint(0, a.v)
        q = rng.choice(["var(--a)", "var(--b,blue)", "var(--c)", f"var(--\\78 {i})",
                        "var(--d)var(--d)", "var(--a, var(--b))", "url(var--a)", "var(--a,)"])
        at = rng.randrange(len(q) + 1)
        mutation = q[:at] + rng.choice(["(", ")", "{", "]", ",", "'", "/*", "🙂", "ü", "\\"]) + q[at:]
        for channel in ("N", "B"):
            a.ask("var(--a)", 1, channel)
            a.ask(q, target, channel, limits=(rng.randrange(7), rng.choice([0, 1, 8, 65536]),
                                             rng.choice([0, 5, 260, 540, 1150, FULL])))
        a.ask(mutation, op="X")
        a.ask(rng.choice(options), channel=rng.choice("NB"))
        a.exact("var(--missing,recovered)", "recovered")
        a.emit()


def large():
    a = Case("scope-load")
    limits = (1, 65536, FULL)
    a.prepared([]).compute()
    for v in [0, 1]:
        a.ask("var(--base,missing)", v, limits=limits)
    base = a.prepared([("--base", ("old", False, "raw"))]).compute(0)
    a.v += 1
    mid = a.v
    a.add("H", mid, base, 50000)
    sibling = a.prepared([("--branch", "sibling")]).compute(mid)
    a.v += 1
    tip = a.v
    a.add("H", tip, mid, 50000)
    for ch in ("N", "B"):
        for key in ("--base", "--missing"):
            a.read("L", key, channel=ch)
            a.read("K", key, channel=ch)
            a.ask(f"var({key},none)", channel=ch, limits=limits)
            for work in range(400001, 400009):
                a.ask(f"var({key},none)", channel=ch, limits=(1, 65536, work))
    fresh = a.prepared([("--base", "new")]).compute()
    leaf = a.prepared([]).compute()
    a.exact("var(--base)", "new", leaf)
    a.exact("var(--base)", "old", tip)
    for v in (leaf, fresh, tip, mid, base):
        a.add("F", v)
    a.exact("var(--base)", "old", sibling)
    a.exact("var(--base)", "raw", sibling, "B")
    a.exact("var(--branch)", "sibling", sibling)
    a.add("F", sibling)
    a.emit()

    a = Case("many-load")
    a.add("G", "many", 5000)
    p = a.compute()
    for value in ("left", "right"):
        a.prepared([("--independent0", value)]).compute(p)
    for v in [1, 2, 3]:
        for k in ["--independent0", "--independent4999", "--over"]:
            a.read("K", k, v)
    a.emit()

    a = Case("linear-load")
    a.add("G", "linear", 10000)
    for d, w in ((10000, 16777216), (9999, 16777216), (10000, DEFAULT[2])):
        a.root("--deep9999", limits=(d, 65536, w))
    a.emit()
    for n in (2048, 4096, 8192):
        a = Case(f"repeat-{n}")
        a.add("G", "repeat", n)
        a.root("--k0", limits=(4097, 65536, 16777216))
        a.emit()
    for n in (1, 2):
        a = Case(f"serial-{n}")
        a.add("G", "serial", n)
        a.root(f"--r{n}", limits=(2, 65536, 16777216))
        a.emit()
    for route in range(4):
        a = Case(f"keys-{route}")
        a.add("G", "keys", route)
        a.compute(limits=(32, 65536, FULL))
        a.emit()
    a = Case("portion")
    a.add("G", "portion", 24)
    a.compute()
    a.prepared([])
    a.read("K", "--" + "p" * 22)
    a.emit()
    for split in (0, 1):
        a = Case(f"double-{split}")
        pairs = [("--a0", "")]
        pairs.extend((f"--a{i}", f"var(--a{i - 1})" * 2) for i in range(1, 21))
        if split:
            pairs.append(("--unrelated", ("x", False, "y")))
        p = a.prepared(pairs).compute()
        a.read("K", "--a3")
        a.read("K", "--a20")
        a.ask("var(--a20,outer)")
        a.prepared([("--alias", "var(--a20,outer)")]).compute()
        a.prepared([]).compute()
        a.ask("var(--alias,outer)")
        a.prepared([("--a20", "fixed")]).compute(p)
        a.exact("var(--a20,outer)", "fixed")
        a.ask("var(--a20,outer)", p, "B")
        a.emit()
    a = Case("large-consumers")
    a.prepared([("--a", "a"), ("--b", "b")]).compute()
    for kind, n, limits in [
            ("blocks", 20000, (1, 65536, 16777216)), ("broken", 20000, (1, 65536, 16777216)),
            ("fallback", 10000, (10000, 65536, DEFAULT[2])), ("early", 16777216, DEFAULT),
            ("early", 16777216, (32, 65536, 1)), ("plain", 200000, DEFAULT),
            ("escape1", 45000, DEFAULT), ("escape3", 45000, DEFAULT), ("escape4", 45000, DEFAULT),
            ("token", 1048576, (32, 65536, 3)), ("plain", 200000, (1, 1, 1))]:
        a.add("T", 1, "N", kind, n, *limits)
    for kind in ("ascii", "multibyte", "barrier", "hex", "slash", "cr"):
        for n in [65535, 65536, 65537]:
            a.add("T", 1, "N", kind, n, *DEFAULT)
        a.add("T", 1, "N", kind, 65537, 32, 65537, 16777216)
    a.emit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--aether")
    args = parser.parse_args()
    args.aether = aether_path(args.aether, "native/tests/test_inherited_custom_properties.cpp")
    control()
    boundaries()
    identity()
    inheritance(args.aether / "native/tests")
    semantics()
    budgets()
    levels()
    if args.stress:
        randomized()
        large()
