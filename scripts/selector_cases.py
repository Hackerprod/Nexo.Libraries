"""Fuentes comunes, sin resultados precalculados. Cada una pasa por los cuatro modos."""
import argparse
import itertools
import random
import re
from pathlib import Path

LOGICAL = ("is", "where", "not", "has")
OPERATORS = ("=", "~=", "|=", "^=", "$=", "*=")
SPACE = (" ", "\t", "\n", "\r", "\f", "\r\n")
NEWLINE = SPACE[2:]
PSEUDOS = ("hover active focus invalid disabled checked focus-within read-only selected expanded enabled "
           "read-write root empty first-child first-of-type last-child only-child").split()


def emit(label, source):
    print(label, source.encode().hex() or "_")


def series(prefix, sources):
    for i, source in enumerate(sources):
        emit(f"{prefix}-{i}", source)


def table(path, declaration, size):
    text = path.read_text()
    body = text.split(declaration + " = {", 1)[1].split("};", 1)[0]
    names = re.findall(r'"([-a-z0-9]+)"', body)
    if len(names) != size or len(set(names)) != size:
        raise SystemExit(f"Revisar {declaration} en {path}")
    return names


def fixtures(aether):
    css = aether / "examples/dotnet/RegistrationApp/Views/RegistrationView.view.css"
    headers = re.findall(r"^([^{}\n]+)\{[ \t]*$", css.read_text(), re.M)
    if len(headers) != 11 or not all(h.endswith(" ") for h in headers):
        raise SystemExit("Revisar los preámbulos de RegistrationView")
    series("registration", headers)
    emit("control-tree", "a>b#x#y.c[TYPE='MiXeD' s]:nth-child(-2n+3):is()")
    emit("control-scroll", "div::-webkit-scrollbar:vertical")
    emit("metadata-1", "article#A#B.card[TYPE='CHECKBOX' s]:is(.x,#top):where(:hover) > LI.item:first-child::before")
    emit("metadata-2", ".box:is(#a,:bad):where([title]):has(ul > li:hover)")
    series("basic", [
        "", " ", "/**/", "\t\n\f\r", "\v", "\xa0", "  /* , */ A\r\n/*]*/", "a,?", "::placeholder",
        ":is()", "a,:has(> x)", "a,:has(> :bad)", "a,:not(:focus-visible)", "a,:not(:is(:focus-visible))",
        "foo:lang(])", "foo:lang([))", "a b>c+d~e", "A > /**/ B + C~D E", "*", "* *", r"\*", "**",
        "*x", "*#id.c", "a .b*c", ">a", "+a", "~a", "a>", "a + /**/", "a>+b", "a++b", "a~ ~b",
        "a > *", "a/*no*/b", ".a/**/.b", ".a/**/ .b", ".a/**/b", ".a, .a,.a", "a,[", "a,[x=",
        "a,b)", "a,b:is(", "input::placeholder,textarea::placeholder", "*,::after,::before,::backdrop,::file-selector-button",
        "\0", "\0a", "a\0", "a\0,x", "a,?\0b", "a:x\0)", "a\0\0", "a\\\0z", ":is(a\0)", "[x='\0']",
        "div, :bogus", "div:nth-child(2n)", "div:nth-child(3n+1)", "div:nth-child(4n)", "div:nth-child(-n+3)",
        "div:nth-child(0)", r"div:\6e th-child(2n)", ".a:is(.b,:nth-child(2n))", "div:nth-child(2n) garbage!",
        "div::first-letter,span:first-letter", "section > .host::first-letter,span:first-letter",
        "div:first-letter(1)", "div::first-letter()", r"div::first-\6c etter", "div:where(.x,::first-letter)",
        "div:is(::first-letter)", "div:has(::first-letter)", "div:not(:first-letter)", "section > div::first-letter",
    ])


def lexical():
    forms = ["{}", "#{}", ".{}", "[{}]", "[x={}]"]
    # Inicios y continuaciones en las cinco posiciones de identificador.
    for i, form in enumerate(forms):
        series(f"initial-{i}", (form.format(chr(c) + "a") for c in range(128)))
        series(f"inside-{i}", (form.format("b" + chr(c) + "c") for c in range(128)))
        series(f"name-{i}", (form.format(name) for name in [
            "a", "a1", "_", "_1", "-a", "-_", "--", "--1", "é", "e\u0301", "😀", "-é", "\xa0",
            "ΔELTA", "İI", "东京", "0", "123", "1e3", "1px", "-0", "-1", "-1e3", "-1px", "-", "+1", ".5",
            "-.5", "-->", "-->a", "--/**/>a", "a-->b", r"-\->a", r"\31 23", r"\00003123", r"-\31 23",
            r"\2d ", r"\-", r"\#\.\,\*\>", r"\😀", "\\", "-\\", "\\a\vB", "\\61\r\nb",
        ]))
    series("scalar", (f"#\\{code} X.\\{code} Y[x='\\{code} Z']" for code in [
        "0", "1", "A", "41", "041", "0041", "00041", "000041", "0000412", "000000", "7f", "80",
        "7ff", "800", "d7ff", "D800", "dfff", "e000", "ffff", "10000", "10ffff", "110000", "ffffff", "1F601",
    ]))
    series("delimiter", [r".a\,b,.safe", r"#a\2c b,.safe", r".p\)q", r".p\(q", ".bad),.safe", ".bad],.ok",
                         ":is(.bad],.safe)", ":is(.a]", ":is([data-x=a).safe)", ":not(.bad],.safe)",
                         ":is(.bad},.safe)", ":is([)],.safe)", ":is({]},.safe)", "foo:lang({[()]}),b",
                         "foo:lang([a,b]),c", "foo:lang((,x)", "foo:lang(x[),b", "a,(,b", "a,{,b", "a,[,b",
                         r":is(.a\),#x)", r"[x='/* , */(]']", r"[x='::before']", r".literal\:\:before"])
    series("parity", ("a" + "\\" * n + token + ".x,.safe" for n in range(1, 9) for token in ",>()[]{}"))
    for i, newline in enumerate(NEWLINE):
        series(f"newline-{i}", [
            "#a\\" + newline, "#a\\" + newline + "b", "[x='a\\" + newline + "b']", "[x='a" + newline + "b']",
            ':is([x="bad' + newline + "],.safe)", ':not([x="bad' + newline + "],.safe)",
            ".outer:has(#bad:hover\\" + newline + "x,.safe)", ":where(.bad\\" + newline + "x,.safe)",
        ])
    series("spaces", ("#\\31" + ws + "23" for ws in (*SPACE, "\v", "\xa0")))
    series("relations", (f"#p#p/**/{rel}/**/{subject}" for rel in (" ", ">", "+", "~")
                         for subject in ("*", "#x#y", ".a", "div", ":is(#a)", "a::after")))
    comments = ["/**/", "/**//**/", "/* , ] ) { */", "/*a\n\r\t\f*/", "/* nested /* */"]
    for i, comment in enumerate(comments):
        series(f"comments-{i}", (pattern.replace("@", comment) for pattern in [
            "@.a@", ".a@.b", ".@a", "#@a", "#a@#b", ":@hover", ":@:@after", ":is@(.x)", ":@is(.x@,@.y)",
            ".a@b", "a@b", "[x@=a@i]", "[x~@=y]", "[x='a@b']", r".\31@.x", r".\31@2", r".a\/\*x@",
            ".card@oops */.active", ":is(.a@.b,.safe)", ":not(.a@b,.ok)", ":is(:has(.a@b),.ok)"]))
        series(f"comment-space-{i}", (".a" + x + ".b" for ws in SPACE
                                      for x in (ws + comment, comment + ws, comment + ws + comment)))
    series("open-comment", (prefix + comment for prefix in ("", ".card", ".card::before", "[x=a]", ".", "#", ":", "[x=a")
                            for comment in ("/*", "/*/", "/**", '/* , ) ] " ', "/* nested /*")))


def attributes(native):
    legacy = table(native / "attribute_value_policy.h", "names", 46)
    ordinary = ("id class data-x title name value href src style role aria-label aria-checked autocomplete "
                "contenteditable draggable spellcheck translate crossorigin loading decoding hidden tabindex").split()
    series("html-policy", (f"[{name.upper()}][{name}=MiXeD][{name}=MiXeD i][{name}=MiXeD s]"
                           for name in legacy + ordinary))
    series("attr-identity", (f'[{name}{op}"Value"{flag}]' for name in (
        "data-x", "DATA-X", "DaTa-X", r"\44 ATA-\58 ", r"\000044ATA-X", "TyPe", r"\54 YPE", r"\000054YPE")
        for op in OPERATORS for flag in ("", " i", " I", " s", " S")))
    series("attr-trivia", (f"[/**/x/**/{op}/**/a/**/i]" for op in OPERATORS))
    series("attr-broken", (f"[x{op[0]}/**/=a]" for op in OPERATORS[1:]))
    series("attr-values", (f"[{name}{op}{value}{flag}]" for name in ("x", "type") for op in OPERATORS
                           for value in ("123", r"\31 23", '""', "''", "'a b'", '"a,)]{"', "ä", "a\xa0B", r"a\20 b")
                           for flag in ("", " i", " s")))
    series("attr-flags", (f"[x={value}{flag}]" for value in ("a", '"a"', "'a'") for flag in (
        "i", "s", "iS", " I", " S", r" \69", r" \49", r" \73", r" \53", " ii", " s s", " i s", " q", " 9",
        " -", " -->", r" \31", " /**/ i /**/", "/**/i", " \v", "\xa0i")))
    series("attr-other", [
        "[x]", "[x='']", "[x=ai]", "[x=a/**/i]", "[x i]", "[]", "[1]", "[x=]", "[x==a]", "[x?=y]",
        "[x='", '[x="a\\', "[x='a]", "[type=x", "[type=x i", r"[type=x \\]", "[type=MiXeD i][data-x]",
        "[ns|DATA-X]", "[*|DATA-X]", "[|DATA-X]", "[DATA:X]", r"[DATA\:X=Value]", r"[DATA\.X=Value]",
        r"[DATA-\1 X=Value]", r"[\G\H-X=Value]", "[DATA-é='é']", "[DATA-Ä='ÄValue']", "[a=Í i][b=Σ i]",
        r"[x='a\'b']", r'[x="a\"b"]', r'[x="a/**/b*/,[\]\"c"]', "#TaRget.Kept[DATA-X]", "[x='a\vb']",
        "[x='a\u00a0b']", "[x~=' a\tb ']", "a[TYPE='MiXeD'] > div[data-x]::after", ":has([TYPE=mixed])",
    ])
    series("attr-long", (f"[type{op}'{'A' * 1024}']" for op in OPERATORS))


def spellings(name):
    yield name
    yield name.upper()
    yield "".join(c.upper() if i % 2 == 0 else c for i, c in enumerate(name))
    yield f"\\{ord(name[0]):x} " + name[1:]
    yield f"\\{ord(name[0].upper()):06X}" + name[1:]
    yield "".join(c if i % 2 == 0 else f"\\{ord(c.upper()):x} " for i, c in enumerate(name))
    for i, c in enumerate(name.upper()):
        if "G" <= c <= "Z":
            yield name[:i] + "\\" + c + name[i + 1:]
            break
    for ws in SPACE:
        yield f"\\{ord(name[0].upper()):x}" + ws + name[1:].upper()


def pseudos():
    for name in [*PSEUDOS, "nth-child", *LOGICAL]:
        args = "(2N+1)" if name == "nth-child" else "(.Item,#X)" if name in LOGICAL else ""
        series("pseudo-" + name, (".Item:" + n + args for n in spellings(name)))
        series("wrong-" + name, (f":{n}{tail}" for n in (name, name.upper())
                                 for tail in (("", "(.Item", "/**/(.Item)") if args else ("()", "(.x)", "-extra"))))
    series("nth", (f":nth-child({n})" for n in [
        "odd", "eVeN", "/**/Odd/**/", "n", "N", "+n", "-N", "n-1", "n + 02", "2N-1", "+2n + 0", "-0n-0",
        "n/**/+/**/1", "+/**/n-/**/1", "+/**//**/N", "2n/**/+1", "2n+/**/1", "n-/**/1", "/**/+2/**/",
        "o/**/dd", "2/**/n", "1/**/2", "+/**/2", "-/**/n", "2n/**/1", "n-/**/+1", "+/**/ n", "+ /**/n",
        "n-/**/-1", "n/**/++1", "n/**/+-1", "n/**/-+1", "n/**/--1", "2.0n/**/+1", "2e0n/**/+1",
        r"\6e/**/+1", "2n/**/+1 of .item", "n+1/**/2", "odd/**/even", "/**/", "+/**/-n", "2 n", "+ n",
        "2\tN", "- 2", "2 n+3", "n 3", "n +", "n++", "-+1", "+-n", "", "  ", "1.5", "N\x0b+1", "n\xa0+1",
    ]))
    series("nth-limit", (f"div:nth-child({form.format(n)})" for n in (
        "0", "+00000001", "2147483647", "2147483648", "-2147483648", "-2147483649",
        "+2147483647", "+2147483648", "000000002147483647", "000000002147483648",
        "-000000002147483648", "-000000002147483649") for form in ("{}", "{}n+1", "n{}", "n+{}", "n-/**/{}")))
    series("nth-of", (f".a,x:{name}({body})"
                      for name in ("nth-child", "nth-last-child", "nth-of-type", "nth-last-of-type")
                      for body in ("", "2n", "3N-1", "oDd", "odd of .x", "even OF ?", "n\toF\n::bad",
                                   "1 of ", " of .a", "bad of .x", "2n of /**/", "2n of ? /**/", "n of x of .x",
                                   "n/**/of .x", "n of/**/.x", "n /* of */", "n of [x", "n of ,,")))


def prelude(native):
    parser = native / "selector_parser.cpp"
    for family, size, prefix, body in [
        ("Classes", 44, ":", ""), ("ClassFunctions", 7, ":", "()"),
        ("Elements", 16, "::", ""), ("ElementFunctions", 9, "::", "()"),
    ]:
        names = table(parser, "kIgnorablePseudo" + family + "[]", size)
        for i, name in enumerate(names):
            token = prefix + name + body
            series(f"omit-{family}-{i}", [
                token, ".a,.b" + token.upper(), ".a,.b" + token + "?", f":not({token})", f":has({token})",
                f":is({token},.safe)", f":where({token})", prefix + name + ("" if body else "(x)"),
                ".a,.b" + prefix + name + ("([,x])" if body else ":hover"), prefix + name + "(a[,)",
            ])
    actions = table(parser, "kUserActionAfterElement[]", 19)
    series("action", (f".a,.b{element}:{action}{suffix}" for element in (
        "::-webkit-x", "::file-selector-button", "::part(x)", "::placeholder", "::after")
        for action in actions for suffix in ("", "()", ":hover:active")))
    series("scroll", ("a,div.pane::-webkit-scrollbar" + tail for tail in [
        "", " ", "()", "::before", ".x", "[x]", "#id", " .x", ":hover", ":vertical", ":horizontal",
        ":Vertical ", ":horizontal/**/", ":vertical/**/", ":vertical:hover", ":horizontal:vertical", ":hover:vertical",
        "/**/:vertical", ":/**/vertical", ": vertical", " :vertical", ":vertical()", ":vertical/**/()", ":other",
        r":\76 ertical", r":horizonta\6c", "-thumb", "-track", "-corner:hover",
    ]))
    series("foreign", (".a,.b" + name for name in [
        "::-moz-placeholder", ":-ms-input-placeholder", "::-moz-selection", "::-ms-clear", "::-moz-range-thumb",
        "::-moz-focus-inner", ":-moz-focusring", ":-moz-any(.x)", ":unknown", "::unknown", "::-webkit-foo(x)",
        ":matches(.x)", ":any(.x)", "::selection:not(.x)", "::-webkit-foo:first-child", "::-webkit-foo .x",
        "::file-selector-button:first-child", ":focus-visible::-moz-x", ":heading", ":has-slotted", ":first",
        ":closed", ":local-link", ":blank", ":target-within", ":current(.x)", "::mark", "::cue-region",
        "::-moz-anything", ":-webkit-autofill-strong-password", "::-webkit-", "::-webkit", "::-WEBKIT-foo",
        "::-webkit-x#i", "::-webkit-x:active.x", "::-webkit-x:active[x]", "::-webkit-x:hover::after", "::cue",
        "::cue()", "::cue([a])", "::cue(:hover)", "::cue:hover", "::cue():active", "::part(x):active .a",
    ]))
    series("elements", (f"div{prefix}{spelling}{tail}" for name in ("before", "after", "first-letter", "first-line")
                        for prefix in (":", "::") for spelling in spellings(name)
                        for tail in ("", "/**/", ":hover", ".a", "[x]", "#i", " > x", "::after", "()")))


def lists():
    bad = ["", " ", "\t\r\n\f", "/**/", " /* , ) ] { */ ", ",", ",,", ":unknown", ":unknown,:nth-child(bogus)",
           "#ghost:hover:unknown", "[x=]", ".bad >", "> .child", "+ .child", "~ .child", ":hover()", ":not()",
           ":has()", ":unknown(a,b)", ":not(.safe,:unknown)", ":has(.ready,:unknown)", "]",
           "#ghost[data-x=yes]:first-child:hover:unknown", ".ancestor > #ghost:hover:unknown", ":has(#ghost:hover,:unknown)",
           ".bad\\\n", ".bad\\\r\n", '[x="bad\n]', ".123", "#123:hover", "#bad:hover/**/name", "#/**/bad",
           ":is/**/(#bad:hover)", "[x~/**/=a]", "#a#b#", "#a##b", "#a#/**/b"]
    series("top", (part.replace("@", error) for error in bad for part in ("@", "@,.ready", ".safe,@,.other", ".safe,@")))
    series("logical", (f".card:{name}({part.replace('@', error)})" for name in LOGICAL for error in bad
                       for part in ("@", "@,.ready,.other", ".ready,@,.other", ".ready,.other,@")))
    series("cross", (f":{outer}(:{inner}({body}),.safe)" for outer in LOGICAL for inner in LOGICAL
                     for body in ("", "?,b", ":focus-visible", "a, > b", "#x:hover:unknown", "::before", ":has(::after)")))
    series("protected", (f":{name}({branch},.safe)" for name in LOGICAL for branch in (
        '[x="a,b)"]', r".comma\,name", r"#comma\,name", r".paren\)name", r".paren\(name",
        ".a/* , ) ] { */.b", ":is(.a,.b)", ":not(.a,.b)", ":has(.a,.b)", '[data-x="::before"]', r".literal\:\:before")))
    series("relative", (f"a,:has({part.replace('@', op)})" for op in (">", "+", "~") for part in (
        "@ x", "a, /**/@ b", "a,@ b,c", "@ x, + .y, ~ #z", " /**/ @ /**/ b", "@", "@/**/", "@>x",
        "@ > x", "@ x, @ ?", "@ x,,b", "@ x,[x=]", "@ :is(:bad)", "@ :not(:bad)", "@ :has(@ .x)",
        "@ x,:focus-visible", "@ :has(a),.ok", "@ .a,@ :bad")))
    series("has-element", (f".card:{fn}({pattern.replace('@', prefix + pe)})"
                           for fn in ("has", r"\000048AS", "not")
                           for pe in ("::before", "::after", "::BeFoRe", r"::b\65 fore", ":/**/:/**/before")
                           for prefix in ("", "*", "span", "#bad[data-x]:hover:first-child", ".p > .leaf", ".p + .leaf", ".p ~ .leaf")
                           for pattern in ("@", ".ready,@,.other", ":is(@)", ":where(.ready,@)", ":not(:is(@))")))
    series("context", [
        ":has(:is(::before))", ":is(::before)", ":has(:is(::before))::after", ":has(:not(::before))", "::before",
        ":is(:has(::before),::after)", ":has(:is(:has(::before),::after))", ":has(:has(:is(::before)))",
        ":has(.ready):not(::after)", ":not(:focus-visible,:unknown)", ":not(:has(> .x))", ":has(:focus-visible)",
        ":not(.x,:focus-visible)", ":has(:is(> a))", ":has(:is(:has(> b)))", ":has(:where(:has(> b)))",
        ":has(:is(:has(::before))):is(::after)", ":is(:not(.safe,.123),.safe)", ".a,.b:is(::-webkit-scrollbar)",
        ":is(:where())", ":is(#ghost:is())", ":is(:hover:is())", ":has(:is())", ":not(:where())", ":has(::before)",
        "::before", ":has(:is(::before))", ":is(::before)",
    ])


def metadata():
    series("ids", [
        "#target#other", "#other#target", "#target#target#target", "#target#other#target", "#target#Target",
        "#é#é", r"#target#tar\67 et", r"#a\#b#a\23 b", r"#a\,b#a\2c b", r"#a\>b#a\3e b", r"#a\ b#a\20 b",
        "#a/* , ) #fake */#b", "#a#\\", '[data-x="#a#b"]', "div#target.item#target", "#target[data-x]#target",
        "#target:hover#target", "DIV#a.hot[data-x=ok]:hover#b#a", "#target#target::before", "#target#target::after",
        "#a" * 1024, "#a#b" * 512, ":is(#a,#a,#a)", ":where(#i.a:hover)", ":has(#id.a[x])",
        ":is(.a.b.c.d,#x,div.a + p.b)", ":not(#a#b,.a.b,div ul li)", ":where(#i:hover,.a[attr],li+li:first-child)",
        ":is(#x#y#z:hover + span:bad,.ok)", ":is(#ghost:is(),.safe)", ":is(#a,:bad):is(#b,.c)", ":where(:has(#x))",
        "#a:aether-unknown,.x,#a:hover,.x,.x", "#a,#b,.c,.d,e,f,*,#a", "*,x,x.y,x#a,x#a.b,x#a.b::before",
        "a#x.c>div#first.second#last.third", ".a#b>.c:nth-child(2n-1):is(#a,#b):where(:has(:hover))",
        ".a:not(:has(:is(#a,.b:active))),#b,.c", ".a:has(:is(#never::before,.ready))", ".a:has(:where(#never::before,.ready))",
    ])
    series("order", (f":{name}({','.join(branches)})" for name in LOGICAL
                     for branches in itertools.permutations(["#a#b", "div.e.f", "a b c"])))
    for depth in (1, 4, 16, 31, 32, 33, 48):
        for name in LOGICAL:
            emit(f"depth-{name}-{depth}", f":{name}(" * depth + "#x.y" + "/**/)" * depth)
        emit(f"depth-mixed-{depth}", "".join(f":{LOGICAL[i % 4]}(" for i in range(depth)) + ".x" + ")" * depth)
        emit(f"depth-failure-{depth}", ":is(" + ":not(" * depth + "?" + ")" * depth + ",.safe)")
        emit(f"depth-siblings-{depth}", ":is(" * (depth - 1) + ":not(a),:has(b),:where(*),:is(.x)" + ")" * (depth - 1))
    for size in (65535, 65536, 65537):
        emit(f"limit-{size}", "😀" + "a" * (size - 4))


def stress():
    rng = random.Random(0x5E1EC707)
    pick = rng.choice
    types = ("A", "span", "div", "é", "e\u0301", "東京", "*", r"\2A ", r"\31 a", "😀")
    suffixes = ("#id", "#a#b", ".c", "._", r".a\,x", r"#a\#b", ".😀", "[x]", "[x='a,b)']", "[TYPE=a i]",
                "[title='ß' S]", r"[d\41 ta=a\20 b]", ":hover", ":empty", ":nth-child(-2n+1)", ":first-of-type")
    trivia = ("", " ", "\r\n", "/**/", "/* , ) ] */", "/**/ ")
    mutations = ("?", "\\", "\0", "💡", ":", "/", "*", "()", ",", ":", "[", "{", "'", "\r", ")", "/*", ":bad")

    def branch(depth):
        head = pick(types) + "".join(pick(suffixes) for _ in range(rng.randrange(4)))
        if depth and rng.randrange(2):
            body = ",".join(branch(depth - 1) for _ in range(rng.randint(1, 2)))
            head += f":{pick(LOGICAL)}({body})"
        if rng.randrange(3) == 0:
            head += pick(trivia) + pick((">", "~", "+", " ")) + pick(trivia) + pick(types) + pick(suffixes)
        return head

    seen = set()
    while len(seen) < 3200:
        branches = [branch(3) for _ in range(rng.randint(2, 4))]
        source = ",".join(branches)
        at = rng.randrange(len(source) + 1)
        # Los índices de str cortan entre escalares UTF-8.
        for variant in (source, source[:at] + pick(mutations) + source[at:], source[:at],
                        ",".join(reversed(branches)), source[:at] + "\0" + source[at:]):
            if variant and len(variant.encode()) <= 1024 and variant not in seen:
                emit(f"random-{len(seen)}", variant)
                seen.add(variant)
                if len(seen) == 3200:
                    break
    emit("long-comment", ".card/*" + "x" * 200000 + "*/.active")
    emit("many-comments", ".card" + "/**/" * 10000 + ".active")
    series("digits", (f":nth-child({n})" for n in (
        "9" * 100000, "0" * 100000 + "2n-1", "n+" + "9" * 100000, "n-" + "0" * 100000 + "2147483648")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aether", type=Path, required=True)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    native = args.aether / "native/src/style_runtime"
    fixtures(args.aether)
    lexical()
    attributes(native)
    pseudos()
    prelude(native)
    lists()
    metadata()
    if args.stress:
        stress()
