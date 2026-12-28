"""Casos de cascada. Las posiciones y los destinos son datos del consumidor."""
import argparse
import ast
from itertools import permutations, product
import random
import re
from media_cases import encode, env, pattern
from ui_paths import aether_path, verify_aether

MAX = 2147483647
MIN = -2147483648
DEFAULT = (32, 65536, 1048576)
HTML = ("<body><div id='parent'><div id='target' class='a b'><span id='child'></span></div>"
        "<div id='sib'></div></div></body>")
TREE = ("<body><div id='ancestor'><div id='middle'><div id='child'><i id='grandchild'></i></div>"
        "<span id='sibling'></span></div></div></body>")


class Case:
    """Cada espacio de índices crece de forma contigua. D invalida los nodos."""
    count = 0

    def __init__(self, label, html=HTML, ids=("target",), windows=(env(),)):
        self.label, self.ops = label, []
        self.gen = -1
        self.g = self.v = self.q = self.k = 0
        if html is not None:
            self.doc(html, ids)
        for i, window in enumerate(windows):
            self.add("E", i, window)

    def add(self, *args):
        self.ops.append(" ".join(map(str, args)))

    def doc(self, html, ids):
        self.gen += 1
        self.add("D", self.gen, encode(html))
        for i, name in enumerate(ids):
            self.add("B", self.gen, i, encode(name))

    def attr(self, value, name="style", node=0):
        self.add("A", self.gen, node, encode(name), encode(value))

    def group(self, selector, body, layer=2, order=None, conditions=(), flip=-1):
        self.add("G", self.g, layer, self.g + 1 if order is None else order, flip,
                 encode(selector), encode(body), *map(encode, conditions))
        self.g += 1
        return self.g - 1

    def version(self, groups=None):
        self.add("V", self.v, *(range(self.g) if groups is None else groups))
        self.v += 1
        return self.v - 1

    def query(self, node=0, target=0, window=0, version=None):
        self.add("Q", self.q, self.v-1 if version is None else version, self.gen, node, target, window)
        self.q += 1
        return self.q - 1

    def compute(self, query=None, parent=-1, limits=DEFAULT):
        self.add("K", self.k, self.q-1 if query is None else query, parent, *limits)
        self.k += 1
        return self.k - 1

    def read(self, name, scope=None, text=None, limits=DEFAULT):
        self.add("T", self.k-1 if scope is None else scope, encode(name),
                 encode(text if text is not None else f"var({name},7px)"), *limits)

    def emit(self):
        i = Case.count
        print(i, 0, "C", self.label, len(self.ops))
        for j, op in enumerate(self.ops, 1):
            print(i, j, op)
        Case.count += 1


def priorities(stress):
    c = Case("priorities", None, windows=())
    triples = [(0, 0, 0), (0, 0, 1), (0, 1, 0), (1, 0, 0)]
    pool = [(a, b, k, *s, u, v) for a, b, k, s, u, v in
            product(range(2), range(2), range(3), triples, range(2), range(2))]
    for i, p in enumerate(pool):
        c.add("P", i, *p)
    c.add("M")
    early = (0, 0, 0, 0, 0, 0, MAX-2, MAX-1)
    late = (0, 0, 0, 0, 0, 0, MAX-1, 0)
    for x, y in [(early, late), ((1, *early[1:]), late), ((1, *early[1:]), (0, 1, *late[2:])),
                 ((0, 1, *early[2:]), (0, 0, 2, *late[3:])),
                 ((0, 0, 2, *early[3:]), (0, 0, 1, 1, 0, 0, MAX-1, 0)),
                 ((0, 0, 0, 1, 0, 0, MAX-2, MAX-1), (0, 0, 0, 0, 100, 100, MAX-1, MAX-1)),
                 ((0, 0, 0, 0, 1, 0, MAX-2, MAX-1), (0, 0, 0, 0, 0, 100, MAX-1, MAX-1)),
                 ((0, 0, 0, 0, 0, 1, MAX-2, MAX-1), late), (early, (*early[:-1], MAX)),
                 (early, early)]:
        c.add("P", len(pool), *x)
        c.add("P", len(pool)+1, *y)
        pool.extend([x, y])
        c.add("F", len(pool)-2, len(pool)-1)
        c.add("F", len(pool)-1, len(pool)-2)
    for k in range(3, 8):
        lo, hi = [0, 0, 0] + [MAX]*5, [0, 0, 0] + [MIN]*5
        hi[3:k], lo[k], hi[k] = lo[3:k], MIN, MAX
        for p in (lo, hi):
            c.add("P", len(pool), *p)
            pool.append(p)
        c.add("F", len(pool)-2, len(pool)-1, len(pool)-2)
        c.add("F", len(pool)-1, len(pool)-2, len(pool)-1)
    for seq in ([], [0], [1]*8, [1, 3, 3, 0, 4, 1, 4]):
        c.add("F", *seq)
    for perm in permutations(range(6)):
        c.add("F", *(i * 31 for i in perm))
        c.add("F", *(min(i, 4) * 31 for i in perm))
    if stress:
        rng = random.Random(120037)
        c.add("P", len(pool), 1, 1, 2, MAX, MAX, MAX, MAX, MAX)
        for j in range(10000):
            seq = [rng.randrange(len(pool)) for _ in range(rng.randrange(33))]
            if j % 2 and len(seq) >= 2:
                seq[0] = seq[-1] = len(pool)
            c.add("F", *seq)
    c.emit()


def basic(source):
    # El texto de la matriz original usa solo estas reglas literales simples.
    section = source.split("void basic_and_priorities() {")[1].split("void consumers()")[0]
    def check(first, second="", expected=".8", la=2, lb=2, inline="", classes="a b"):
        nonlocal count
        # El sufijo identifica un literal de control del original.
        c = Case(f"basic-{count}-{expected[-1]}")
        c.attr(classes, "class")
        c.attr(inline)
        order = 1
        for sheet, layer in ((first, la), (second, lb)):
            for sel, body in re.findall(r"([^{}]+)\{([^{}]+)\}", sheet):
                c.group(sel, body.replace("opacity:", "--op:"), layer, order)
                order += sel.count(",") + 1
        c.version()
        c.query()
        c.compute()
        c.read("--op")
        c.emit()
        count += 1

    count = 0
    for line in section.splitlines():
        if line.startswith("    opacity("):
            text = line.split("(", 1)[1].rsplit(")", 1)[0].replace("nullptr", '""')
            _, a, b, v, *rest = ast.literal_eval(re.sub(r"(\.\d)f\b", r"\1", text))
            la, lb = rest[:2] or (2, 2)
            inline = rest[2] if len(rest) == 3 else ""
            check(a, b, str(v), la, lb, inline.replace("opacity:", "--op:"))
    a, b = ".a{opacity:.4}", ".a{opacity:.8}"
    for n in (0, 1, 23):
        noise = "".join(f".never{i}{{opacity:.1}}" for i in range(n))
        check(noise + a + noise + ".a{opacity:.6}" + noise, noise + b + noise)
    for classes in ["a b", "b a", "a a b b", "b\t a\n b"]:
        check(".b{opacity:.4}", b, classes=classes)
    for selectors in (".a,.b", ".b,.a", ".a,.a,.b"):
        check(selectors + "{opacity:.4}", b)
        check(selectors + "{opacity:.4}" + b)
    for _ in range(3):
        check(a + ".a{opacity:.6}", b)
    assert count == 38


def markers(native):
    matrix = (native / "test_important.cpp").read_text().split("void lexical_matrix()")[1].split("};")[0]
    pairs = re.findall(r'\{"[^"]+", ("(?:[^"\\]|\\.)*"), (true|false)\}', matrix)
    assert len(pairs) == 59 and sum(v == "true" for _, v in pairs) == 28
    for i, (marker, flag) in enumerate(pairs):
        value = ast.literal_eval("b" + marker).decode()
        body = "--size:37px" + value + ";--size:91px;width:var(--size)"
        for inline in (0, 1):
            c = Case(f"marker-{i}-{inline}-{int(flag == 'true')}")
            if inline:
                c.attr(body)
            else:
                c.group(".a", body)
            c.version()
            c.query()
            c.compute()
            c.read("--size", text="var(--size)")
            c.emit()


def groups(native):
    src = (native / "test_custom_property_case.cpp").read_text().splitlines()
    dup = [ast.literal_eval(re.findall(r'"[^"]*"', src[n-1])[1])
           for n in (115, 116, 147, 148, 149, 150)]
    bodies = dup + [
        "--empty:! important;--empty:91px;--x:!important!important;--q:'!important';"
        "--url:url(!important);--a:var(--empty,!important);--b:var(--x);color:var(--x)",
        r"\2d\2d Brand:A;-\2d brand:B;--:ordinary;--\0:X;--�:z;--\!:wow;--\):ok;--😃:a;--É:b;--é:c;"
        r"--é:d;--x\ :yes;--escaped:var(--\e9);--v:var(--\!)",
        "unknown:skip;bad;COLOR:One!important;--Mix:1/**/2 !important;content:'Hi'!important;"
        "color:var();box:var();box:var(--n)!important;backdrop-filter:x/**/y;"
        "-webkit-backdrop-filter:y/**/z!important;box:plain;--Empty:;color:Last",
        "q:unknown;no-colon;color:;box:var();--A:;--B:var();--C:var(--x",
        "--one:ok;--x:old;--x:var(--x)!important;--ok:var(--x,7px);--z:var(--x);content:var(--z)",
        "--x:a;--x:var(--missing);--independent:1;--y:var(--x,ok)",
        "--a:calc(1px/**/+/**/2px);--b:var(--a);backdrop-filter:var(--b);-webkit-backdrop-filter:var(--b)",
        "--x:valid;--x:;--y:A/**/B;--y:C;--z:var(--x,7px);--a:initial/**/;--sub:var(--a)",
        "--x:1234;--alias:var(--x);--v:var(--missing,var(--alias));--independent:1",
        "--x:old;--x:var(--x;--z:ignored"
    ]
    for i, body in enumerate(bodies):
        c = Case(f"body-{i}")
        c.group("div,div::before", body)
        c.version()
        for target in (0, 1):
            c.query(target=target)
            c.compute()
            for name in ("--Brand", "--brand", "--j", "--x", "--a", "--b", "--alias", "--empty",
                         "--z", "--independent", "--É", "--é", "--é", "--!", "--x "):
                c.read(name, text=r"var(--\6A)" if name == "--j" else None)
        for limits in [(32, 2, 1048576), (1, 65536, 0), (32, 65536, 18446744073709551615)]:
            c.compute(0, limits=limits)
            c.read("--x", limits=limits)
            c.read("--alias")
            c.read("--independent")
        c.emit()
    for a, b, important in product(range(3), range(3), ("", "!important")):
        c = Case(f"layer-{a}-{b}-{int(bool(important))}")
        c.group("#target", "--op:A" + important, a, 0)
        c.group(".a", "--op:B" + important, b, MAX-1)
        c.version()
        c.query()
        c.version([1, 0])
        c.query()
        c.emit()
    for a, b in product(("", "!important"), repeat=2):
        c = Case(f"inline-{int(bool(a))}-{int(bool(b))}")
        c.group("#target", "--op:A" + a)
        c.attr("--op:B" + b)
        c.version()
        c.query()
        c.emit()
    c = Case("invalid")
    c.add("X", encode("div,:bad"))
    c.group("div", "--x:good", order=0)
    c.group("div:nth-last-child(1)", "--x:none", order=1)
    c.version()
    c.query()
    for order in (-1, MIN, MAX, 0, 9):
        g = c.group("div:nth-last-child(1)", "color:red;--x:bad", 1, order, flip=1)
        c.version([0, g])
    c.version([0, c.group(".a", "color:x", order=23, flip=0)])
    c.version([0, 0])
    c.version([0, c.group(".b", "--x:bad", 0, order=0)])
    c.query(version=0)
    c.add("R", 0)
    c.emit()


def content():
    for target, pseudo in enumerate(("before", "after"), 1):
        for mode in range(4):
            c = Case(f"content-{target}-{mode}")
            c.group(".never", "opacity:.1")
            selector = ".a::" + pseudo
            c.group(selector, "content:'old'" + ("!important" if mode in (1, 3) else "") + ";opacity:.4")
            c.group(selector, "--word:'new';content:" + ("var(--word)" if mode == 2 else "'new'")
                    + ("!important" if mode == 1 else "") + ";opacity:.8")
            c.version()
            c.compute(c.query(target=target))
            c.version([0, 1])
            c.compute(c.query(target=target))
            c.add("R", 0)
            c.emit()
    c = Case("mixed", "<p id=target class=a style='--value:&quot;HOST&quot;!important'><i></i></p>")
    c.group("p,p::before,p::after", "--x:all;content:'all'")
    c.group("p:has(i)::before", "--x:b;--value:'local';content:var(--value)")
    c.group("[style]::after", "--x:a;content:var(--value)")
    c.group("#target::first-letter,#target::-webkit-scrollbar,#target::-webkit-scrollbar:vertical,"
            "#target::-webkit-scrollbar:horizontal", "--x:bad!important;content:'bad'!important")
    c.group("p::before", "content:var(--missing)!important")
    c.group("p::after", "content:none!important")
    for order in ([0, 1, 2, 3], range(6), [3]):
        c.version(order)
        host = c.compute(c.query())
        for target in (1, 2):
            c.compute(c.query(target=target), host)
            c.read("--value")
            c.read("--x")
    c.emit()


def ancestry(native):
    source = (native / "test_inherited_custom_properties.cpp").read_text()
    initial = re.findall(r'^  \{"(?:CONTROL|FAIL) [^"]*","([^"]*)","([^"]*)",(\d+)\}', source, re.M)
    more = re.findall(r'^  \{"([^"]*)","([^"]*)",(\d+),"[^"]*"\}', source, re.M)
    assert (len(initial), len(more)) == (10, 11)
    for i, (p, child, value) in enumerate(initial + more):
        c = Case(f"inherited-{i}-{value}", ids=("parent", "target"))
        c.group("#parent", p)
        c.group("#target", child)
        c.version()
        root = c.compute(c.query())
        c.compute(c.query(1), root)
        consumer = child.split("width:")[1]
        c.read(consumer.split("(", 1)[1].split(",")[0], text=consumer)
        c.emit()
    for i, perm in enumerate(permutations(["--a:var(--b) var(--c);", "--b:var(--a);",
                                           "--c:var(--d,33px);", "--d:var(--a,44px);"])):
        c = Case(f"cycle-{i}")
        c.group("#target", "--a:1;--c:2;" + "".join(perm) + "--independent:17px")
        c.version()
        c.compute(c.query())
        for name in ("--c", "--d", "--independent"):
            c.read(name)
        c.emit()
    c = Case("family", TREE, ("ancestor", "middle", "child", "grandchild", "sibling"),
             (env(), env(1000)))
    c.group("#ancestor", "--Brand:37px;--brand:23px;--base:20px!important;--alias:var(--base)")
    c.group("#child,#grandchild", "width:var(--Brand,11px);height:var(--brand)")
    c.group("#ancestor:hover", "--Brand:59px")
    c.group("#ancestor", "--Brand:59px", conditions=["(min-width:900px)"])
    c.group("#ancestor", "--Brand:71px;--brand:23px")
    c.group("#ancestor", r"--\6a:37px;--J:23px")
    c.group("#child", "--j:59px")
    c.group("#child,#grandchild", r"width:var(--\6A);height:var(--J)")
    def walk(window=0):
        parent = -1
        for node in range(5):
            if node == 4:
                parent = middle
            parent = c.compute(c.query(node, window=window), parent)
            if node == 1:
                middle = parent
            if node >= 2:
                for k in ("--Brand", "--brand", "--j", "--J", "--alias", "--base"):
                    c.read(k)
    c.version([0, 1])
    walk()
    for body in ["--Brand:59px", "--brand:29px", *(f"--Brand:{w};--brand:29px" for w in
                    ("inherit", "unset", "initial", "revert", "revert-layer")), "--base:90px",
                 "--base:90px;--alias:var(--base)", "--alias:var(--base);--base:90px", ""]:
        c.attr(body, node=2)
        walk()
    c.version([1])
    for num in [37, 59, 37, 59, 37, 59, 37, 59, 37, 37, 0, 37, 59]:
        c.attr((f"--Brand:{num}px;" if num else "") + "--brand:23px")
        walk()
    c.attr("--Brand:59px;--brand:23px;width:123px")
    c.attr("width:var(--Brand);height:var(--brand);padding:2px", node=2)
    walk()
    c.attr("")
    c.attr("", node=2)
    c.version([0, 1, 2])
    for state in [1, 0, 1, 0]:
        c.add("S", 0, 0, state)
        walk()
    c.version([0, 1, 3])
    for e in [0, 1, 0]:
        walk(e)
    c.version([1, 4])
    walk()
    c.attr("--Brand:59px")
    walk()
    c.attr("")
    c.version([5, 6, 7])
    walk()
    c.version([7])
    for spelling in ("--j:37px", r"--\6A:37px", r"--\6a:59px", "--j:37px"):
        c.attr(spelling + ";--J:23px")
        walk()
    c.add("R", 0)
    c.read("--alias", 3)
    c.emit()
    c = Case("channels", ids=("target", "child"))
    c.group(".a", "--a:calc(1px/**/+/**/2px);--b:var(--a)")
    c.group("div", "--a:calc(3px + 1px)!important")
    c.group("#target", "--a:calc(4px/**/+/**/3px)!important")
    c.group("#child", "--a:child;--c:var(--a);--d:initial/**/")
    for groups in ([0, 3], [0, 1, 3], [0, 2, 1, 3], [3, 1, 2, 0]):
        c.version(groups)
        for attr in ("", "--a:A/**/B!important", "--a:C!important"):
            c.attr(attr)
            p = c.compute(c.query())
            for k in ("--a", "--b"):
                c.read(k)
            c.compute(c.query(1), p)
            for k in ("--a", "--b", "--c", "--d"):
                c.read(k)
    c.emit()


def activity():
    outer = "(min-width:600px)"
    inner = "(max-width:900px)"
    c = Case("round", windows=tuple(env(w) for w in (500, 800, 1000)))
    for body, conditions in [(".4", ()), (".8", (outer,)), (".6", (outer,)), (".8", (outer, inner))]:
        c.group(".a", "--op:" + body, conditions=conditions)
    for indices, widths in [([0, 1], (0, 1, 0, 1)), ([0, 2, 3], (0, 1, 2, 1, 0))]:
        c.version(indices)
        for e in widths:
            c.query(window=e)
    c.emit()
    for name, specs in [
        ("metadata", [(".a,.b", 1, 41, ".4", ()), (".c", 1, 43, ".6", (outer,)),
                      (".d", 1, 44, ".8", ()), (".next", 2, 45, ".9", ())]),
        ("nested", [(".a", 1, 41, ".4", (outer,)), (".b,.c", 1, 42, ".8", (outer, inner))]),
        ("folded", [(".a", 1, 1, ".4", (outer,)), (".b", 1, 2, ".8", (outer, "print")),
                    (".c", 1, 3, ".6", (outer,))]),
        ("indexed", [(".a,.b", 2, 1, ".1", ()), ("div::before", 2, 3, ".2", ()),
                     (".b::before,#target::after", 2, 4, ".3", (outer,)), ("#target", 2, 6, ".4", ())])]:
        c = Case("sheet-" + name, windows=tuple(env(w) for w in (500, 800, 1000)))
        c.attr("b\t a\n b c d next", "class")
        for sel, layer, order, literal, cond in specs:
            c.group(sel, f"opacity:{literal};--op:{literal};content:'{literal}'", layer, order, cond)
        c.add("I")
        for permutation in (range(c.g), reversed(range(c.g))):
            c.version(permutation)
            for e in range(3):
                for target in range(3):
                    c.query(target=target, window=e)
        c.emit()
    c = Case("mutation", ids=("parent", "target", "child", "sib"))
    for i, s in enumerate(["#target,.a", "#absent,.a", ":where(#target)", ":is(#target,.a)",
                           ":not(.miss)", "#target#target", "#target:has(> span)", ":hover",
                           "[data-k]", "#sib > .a", "div + div", ".a,.a,.b"]):
        c.group(s, f"--branch:{i};--v{i}:yes", order=10*i)
    c.version()
    c.query(1)
    for args in [(1, "class", "b a a"), (1, "id", "other"), (1, "data-k", "on"), (1, "style", "--i:A")]:
        c.attr(args[2], args[1], args[0])
        c.query(1)
    c.add("S", 0, 1, 1)
    c.query(1)
    for parent, child, append in [(0, 1, 0), (3, 1, 1), (3, 1, 0), (0, 1, 1), (1, 2, 0)]:
        c.add("J", 0, parent, child, append)
        c.query(1)
    c.attr("target", "id", 1)
    c.query(1)
    c.version(range(c.g-1))
    c.query(1)
    c.group(".a,.a,.b", "--branch:new", order=MAX-1)
    c.version([*range(c.g-2), c.g-1])
    c.query(1)
    c.add("R", 0)
    c.doc("<div id='target' style='--i:47&#112;x'></div>", ("target", ""))
    c.add("Z", 0, 1)
    c.query()
    c.query(1)
    c.add("R", 0)
    c.emit()
    c = Case("environment", windows=(env(), env(dpi=2), env(scheme=1, pointer=2, motion=1),
             env(-0., pattern(1), float("inf"), float("nan"), MIN, 12, MAX), env(0., -float("inf"))))
    for i, cond in enumerate([("print",), ("(width:var(--p,800px))", outer), ("print", "(width:50%)"),
                              ("(width:50%),screen",), ("(min-width:650px",), ("(prefers-color-scheme:dark)",),
                              ("(pointer:fine)",), ("(prefers-reduced-motion:reduce)",)]):
        c.group(".a", f"--a{i}:true;--base:{i}!important", conditions=cond)
    c.version()
    for e in (0, 1, 2, 3, 4, 0):
        for g in range(c.g):
            c.add("Y", g, e)
        c.query(window=e)
    c.emit()
    for extra in (0, 1):
        for i, body in enumerate(["A/**/B", "", "initial", "A/**/B"]):
            c = Case(f"conditional-{extra}-{i}", ids=("target", "child"), windows=(env(320), env()))
            if extra:
                c.group("div", "--p:old")
            c.group("#target", "--p:" + body, conditions=["(min-width:700px)"])
            c.group("#child", "--p:inherit;--alias:var(--p,7px)")
            for cond in ["(width:var(--p,800px))", "not (width:var(--p,800px))"]:
                c.group("#target", "--p:absent!important", conditions=[cond])
            c.group("#target", "--use:active", conditions=["screen, (width:var(--p,800px))"])
            c.version()
            for window in [0, 1, 0]:
                zero = i == 3 and (window or not extra)
                parent = c.compute(c.query(window=window), limits=(32, 65536, 0) if zero else DEFAULT)
                c.read("--p")
                c.compute(c.query(1, window=window), parent)
                c.read("--p")
                c.read("--alias")
            c.add("R", 0)
            c.read("--alias", 1)
            c.emit()


def audits():
    """El arnés del motor consume también estos escenarios y sus resultados."""
    for i in range(16):
        c = Case(f"audit-{i}", "<body><div id='p' class='a'><div id='c'></div></div></body>",
                 ("p", "c"), (env(500), env()))
        alt = "-webkit-backdrop-filter" if i%2 else "backdrop-filter"
        c.group("#p", "--audit-p:1;--v:10px;--alias:var(--v);--filter:blur(2px/**/);"
                "width:var(--v);" + alt + ":var(--filter)", 0, 1)
        c.group("#c", "--audit-c:1;--v:90px;width:var(--alias,7px);" + alt + ":var(--filter)", 0, 2)
        c.group("div,.a", "--v:20px;--v:21px" + ("!important" if i in (0, 1, 13, 14) else ""), 1, 3)
        choice = ["--v:30px", "--v:31px!important", "--v:32px;--v:33px", "--v:34px",
                  "--v:35px", "--v:36px", "--v:37px", "--v:38px",
                  "--v:39px", "--v:40px", "--v:41px;--alias:var(--v)",
                  "--v:var(--v)", "--v:43px;--filter:blur(4px/**/)",
                  "--v:44px!important", "--v:45px!important", "--v:46px;--v:47px!important"][i]
        sel = [".a", ".a", ".a", ".a", "div", "#p,.a", ".a:hover", "#p"][i%8]
        cond = ["(min-width:700px)"] if i in (7, 8) else []
        c.group(sel, choice, 1 if i in (3, 4, 5) else 2, 5, cond)
        if i in (9, 13, 14):
            c.attr("--v:60px" + ("!important" if i == 14 else ""))
        if i == 10:
            c.group("#c", "--v:81px", order=7)
        c.version()
        for n in range(2):
            if i in (6, 14):
                c.add("S", 0, 0, n)
            p = c.compute(c.query(window=n))
            for key in ("--audit-p", "--v", "--alias", "--filter"):
                c.read(key, text=f"var({key})")
            c.compute(c.query(1, window=n), p)
            for key in ("--audit-c", "--v", "--alias", "--filter"):
                c.read(key, text="var(--alias,7px)" if key == "--alias" else f"var({key})")
        yield c


def randomized():
    rng = random.Random(120031)
    pool = ["#target", ".a", "div", "span", ".a,.b", ".a,#absent", "div:hover", "div:has(span)",
            ".b::before", "div::after", ".a,#target::before", "#target::after,.b::before"]
    values = ["A", "B", "initial", "unset", "inherit", "A/**/B", "var(--x)", "var(--y)", "var(--z,7px)", ""]
    seen = set()
    for i in range(4000):
        c = Case(f"random-{i}", windows=(env(320), env(900)))
        for j in range(rng.randint(1, 12)):
            name = rng.choice(["--x", "--y", "--z"])
            body = f"color:red;{name}:{i}-{j};--x:{rng.choice(values)};{name}:{rng.choice(values)}"
            if rng.randrange(3) == 0:
                body += "!important"
            if rng.randrange(2):
                body += ";content:'old';content:var(--x)"
            conditions = rng.choice([[], [], ["(min-width:700px)"], ["print"], ["(width:50%),screen"],
                                     ["screen", "(max-width:600px)"]])
            c.group(rng.choice(pool), body, rng.randrange(3), MAX - 2 - 13*j, conditions)
        assert tuple(c.ops) not in seen
        seen.add(tuple(c.ops))
        c.version()
        c.query()
        c.compute(limits=(32, 65536, 0) if i%13 == 0 else DEFAULT)
        c.read("--x")
        c.add("S", 0, 0, 1)
        if i % 3 == 0:
            c.attr("--x:attr!important")
        c.query(window=1)
        parent = c.compute()
        c.read("--x")
        c.version(reversed(range(c.g)))
        c.query(target=1+i%2, window=1)
        c.compute(parent=parent)
        c.read("--x")
        if i % 8 == 0:
            c.query(window=1)
        c.emit()


def loads():
    c = Case("loads", None, windows=())
    for n in (10000, 20000):
        c.add("L", "groups", n)
    for name in ("cross", "branches", "true", "false", "unknown", "first", "last", "chain"):
        c.add("L", name, 32 if name == "cross" else 5000 if name in ("first", "last") else 10000)
    for n in (-1, 0, 1):
        c.add("L", "bytes", 16777216+n)
        c.add("L", "segments", 65536+n)
    for name in ("both", "retained", "expanded-bytes", "expanded-box", "nul"):
        c.add("L", name, {"expanded-box": 32768, "both": 16777217, "nul": 1}.get(name, 16777216))
    c.emit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aether")
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--loads", action="store_true")
    args = parser.parse_args()
    ref = aether_path(args.aether, "native/tests/test_stylesheet_source_order.cpp")
    verify_aether(ref)
    native = ref / "native/tests"
    for file in ("stylesheet_source_order_compiler", "important", "custom_property_case", "inherited_custom_properties"):
        if not (native / f"test_{file}.cpp").is_file():
            raise SystemExit(f"Falta el original {file}")
    if not (args.audit or args.loads):
        priorities(args.stress)
        basic((native / "test_stylesheet_source_order.cpp").read_text())
        markers(native)
        groups(native)
        content()
        ancestry(native)
        activity()
    if not args.loads:
        for case in audits():
            case.emit()
    if args.stress:
        randomized()
    if args.stress or args.loads:
        loads()
    verify_aether(ref)
