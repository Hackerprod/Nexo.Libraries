"""Catálogo HTML común. Cada operación va seguida de ? y consultas de ID."""
import argparse
import random
import re
from ui_paths import aether_path


def hex_text(value):
    data = value if isinstance(value, bytes) else value.encode()
    data.decode("utf-8")
    return data.hex() or "_"


def emit(case, op, *args, queries=()):
    ids = dict.fromkeys((*queries, "absent"))
    print(case, op, *(x if isinstance(x, int) else hex_text(x) for x in args),
          "?", *(hex_text(x) for x in ids))


def parse(case, source, *queries):
    emit(case, "parse", source, queries=queries)


def documents():
    parse("control-html", "<div ID=win id=lost>&amp;<!--&amp;--></div><script>&amp;</script>",
          "win", "lost")
    for i, source in enumerate([
        "", " ", "\n\r\t\v\f\u00a0", "\ufeff", "\ufeff<!doctype html><html><body/>",
        "a\rb\r\nc\r\r\nd\r", "\r&#10;A&#13;\nB", "A\r<x/>\nB\r<!--c-->\nC",
        "Café Cafe\u0301 😃 東京 Δ 가나다 العربية", "a<!>b<?x?>c</>d</unknown>e",
        "<!--a--><!--b--><!x '>'>t<?x '?>'?>", "<?><body>", "<!x", "<?", "<",
        "text<!--lead--><div><body id=first></div><HTML id=two><body id=next />",
        "<body id=outer><html id=inner></body><!--x--><HTML id=direct><body id=tail>",
        "<div id=''><body id=dup /><p id=dup><x id=dup></x><x ID=DuP>",
        "<x id='A&amp;B'/><y id='&#x1F600;'/><z id='&#65;'/>",
        "<input id=field required disabled=false checked type=Radio tabindex='0'>",
    ]):
        parse(f"doc-{i}", source, "", "first", "dup", "DuP", "A&B", "A", "😀")
    for i, prefix in enumerate(["", "a", "Á\r", "<x", "<x id=before", "<x y='", '<x y="a>',
                                "<x id=before>x</x y='>", "<!--a--", "<?pi", "<!x", "&#65",
                                "<pre>", "<listing></>", "<title>", "<textarea>", "<script>", "<style>"]):
        parse(f"nul-{i}", prefix + "\0\r\n<b id=after>", "before", "after", "before\0x")


def references(aether):
    # Solo las claves vienen de la cabecera nativa. La API C da el resultado.
    header = (aether / "native/src/abi/aether_abi.h").read_text()
    body = header.split("html_entities[] = {", 1)[1].split("};", 1)[0]
    names = re.findall(r'\{\s*"([a-zA-Z0-9]+)"\s*,', body)
    if len(names) != 251 or len(set(names)) != 251 or max(map(len, names)) != 8:
        raise SystemExit("Revisar html_entities de AetherUI")
    named = "".join(f"&{name};" for name in names)
    prefix = " ".join(f"&{n[:-1]}; &{n} &{n}Z;" for n in names)
    unusual = ("&amp; &AMP; &apos; &sube; &Tab; &NewLine; &amp &; & &a; &Á; &&amp; "
               "&#; &#x; &#X; &#-1; &#+1; &# 65; &#x 41; &#65tail; &#x41B; &amp;#65; "
               "&amp;lt; &lt;x id=phantom&gt; &lt;/title&gt; &lt;/textarea&gt; &")
    points = [0, 1, 8, 9, 10, 11, 12, 13, 31, 32, 34, 38, 39, 47, 60, 62, 126, 127,
              *range(128, 160), 160, 2047, 2048, 55295, 55296, 56319, 56320, 57343,
              57344, 64976, 65007, 65533, 65534, 65535, 65536, 1114110, 1114111, 1114112,
              2**32, 2**64 + 65, 10**120]
    numeric = "".join(f"&#{n};|&#x{n:x};|&#X{n:X}|&#000{n}|&#x000{n:x}|" for n in points)
    literal = "".join(map(chr, [x for x in points if 0 < x <= 1114111 and not 55296 <= x <= 57343]))
    for label, payload in [("named", named), ("prefix", prefix), ("strange", unusual),
                           ("numeric", numeric), ("literal", literal)]:
        parse(f"refs-{label}", f"<p>{payload}</p><title>{payload}</title><textarea>{payload}</textarea>"
              f"<!--{payload}--><script>{payload}</script><style>{payload}</style>", "phantom")
        if label != "literal":
            parse(f"ref-attrs-{label}", f"<a id=target x='{payload}' y=\"{payload}\"/>", "target", "phantom")
    parse("refs-structure", "<x id='a&#32;b' c=&#34;&#39;&#47;&#62;&#32;disabled>&lt;i id=phantom&gt;",
          "a b", "phantom")


SPECIAL = ("style", "script", "title", "textarea")
BOUNDARIES = [*map(chr, range(128)), "\u00a0", "\x85", "é", "東京", "😃"]


def boundaries():
    for i, b in enumerate(BOUNDARIES):
        # test_html_tag_open, tag_names, attribute_value_whitespace y end_tag_suffix.
        parse(f"open-{i}", f"A<{b}tag id=t>X<span id=after>B</span>", "t", "after")
        parse(f"name-{i}", f"<pre{b}id=t>\nA</pre><x{b}id=u>", "t", "u")
        parse(f"value-{i}", f"<input id=t a={b}x b=y{b}disabled c=z>", "t")
        parse(f"close-{i}", f"<div>A</div{b} x='a>b'><p id=after>tail</p>", "after")
        for tag in SPECIAL:
            parse(f"{tag}-close-{i}", f"<p><{tag}>A&amp;</{tag.upper()}{b} x='a>b'>"
                  f"<i id=after>B</i></{tag}><b id=tail></p>", "after", "tail")


def tags():
    voids = "area base br col embed hr img input link meta param source track wbr".split()
    parse("voids", "<BODY>" + "".join(f"<{name.upper()} id={name}>" for name in voids)
          + "<X-SeLf id=self /><SPAN id=after></sPaN></body>", *voids, "self", "after")
    for i, tag in enumerate(["X-Custom", "A_B:C.D9", "ABCDEFghijkLMNOPQRSTUVWXYZ", "X" + "A" * 8192 + "Z"]):
        parse(f"tag-{i}", f"<{tag} id=t>TEXT</{tag.lower()}><y/>", "t")
    for i, source in enumerate([
        "A < 2 <span id=after>B</span>C", "<<<span id=after>B</span>", "<<?probe?><span id=after>",
        "<x>A<</x><span id=after>", "<!-- <2> --><span id=after>", "<!x><!><span id=after>",
        "<x = #a ?b %c+foo=1 9 3.1 _ : . ->", "<x </a>t<z/>", "<x a=b/><y id=after>",
        "<div id=outer><DIV id=inner></dIv></UNKNOWN><SpAn id=inside></SPAN></DIV><P id=after>",
        "<body><x-host><x-inner></x-stray><span id=after></x-inner></x-host></body>",
        "<x><x><y><x></y><t/></x><u/></x><v/>", "<x>A</missing>B</></ >C</X><p id=after>",
        "<div><img></img><x/></x><p id=after>", "<div><x-inner></div></x-inner><span id=after>",
        "<DiV><x-inner></dIv><span id=after>", "<div></div-extra></di></1div></.div></div><i/>",
        "<DIV id=AbC ID=Other DATA-X='UP&amp;' data-x=Down title='CAFÉ'>T</DIV><span id=abc>",
        "<div ID=TaRget id=Discard CLASS=Kept class=Lost STYLE='width:37px' style='width:91px' "
        "DISABLED disabled=false REQUIRED='' required=x>",
        "<input id='t' data-route=x\vdisabled>", "<input id=\vkey\v class=one\vtwo data-v=\vvalue\v>",
        "<div a='x\\' b=y>", "<div a=\\\"x b='y\\' c=d>",
    ]):
        parse(f"tag-edges-{i}", source, "after", "inner", "inside", "AbC", "abc", "TaRget", "\vkey\v")
    # test_html_attribute_case y duplicate_attributes. Consumir el duplicado entero.
    for i, name in enumerate(["id", "class", "style", "disabled", "data-x", "a-b_c.d:e9"]):
        for j, source in enumerate(["", "=''", "=First", "='A&amp;B'", '="Kept > <b id=literal>"', "=a/b/"]):
            for q, quote in enumerate(["'", '"']):
                parse(f"duplicate-{i}-{j}-{q}", f"<div {name}{source} {name.upper()}={quote}"
                      f"Discard > <b id=phantom>&amp;{quote} title=kept><i id=child>real</i></div>",
                      "First", "A&B", "phantom", "child")
    # test_html_unquoted_attributes y attribute_value_whitespace.
    values = ["logo.svg", "logo.svg/", "logo.svg /", "logo.svg/ ", "logo.svg / ", "/", " /", "/ ", "//",
              " / /", '"logo.svg"/', "'logo.svg/'/", "", " ", "https://example.test:8443/a/b?q=1&amp;x=2#frag",
              "//example.test/a/b", "/café/東京", "/a&#47;b", "/a&#x2F;b", "/a&gt;/b", "/a&#32;disabled",
              "/a&quot;b/c", "/a&amp;gt;/b", "\va", "a\vb", "a\v", "\v", "\v\va\v\vb\v\v",
              '\v"a"', "\v'a'", '\v"a', "\v'a", "\v\x60a\x60", "\v=a=b", "\v/a/", "'\va\v'", '"\va\v"',
              "a&#11;b", "&#xB;a", "a&amp;#11;b", "a&#13;b", "a&#xD;b", "'a\rb'", '"a\r\nb"',
              "\vñ☃", "a\u00a0b", "a\x85b", "a" * 4096 + "\vdisabled", "''", '""']
    for i, value in enumerate(values):
        parse(f"path-{i}", f"<div id=t src={value}><span id=child></span></div>", "t", "child")
    for i, space in enumerate([" ", "\t", "\n", "\r", "\r\n", "\f", "\v"]):
        parse(f"space-{i}", f"<input x={space}\va y=b\v{space}disabled z{space}={space}'ok'>")
        parse(f"legacy-close-{i}", f"<div>A</{space}div x='a>b'><p id=after>tail</p>", "after")


def suffixes():
    # Formas válidas, sufijos descartados y recuperación de test_html_end_tag_suffix.
    suffixes = [">", " >", "\t>", "\n>", "\f>", "\r>", "/>", " / >", "///>", " x>", " x y >", " x=y>",
                " x= >", ' x="a>b">', " x='a>b'>", " x = 'a>b' y = \"c>d\">", " x='a>b' y=z>",
                " x='a>b'y=\"c>d\">", " x='a>b'/>", " x='a>b'/ y=\"c>d\">", " /x='a>b'>", "/x='a>b'>",
                " =='a>b'>", ' =="a>b">', " 'x='a>b'>", ' "x="a>b">', " x\v='a>b'>", ' x\v="a>b">',
                " x='a\r\nb>c'>", " x='a\v>b'>", " x='&quot;>&#39;>&#x22;><b id=phantom>'>",
                ' x="&apos;>&#34;><b id=phantom>">', " x='</section><p id=phantom>fake</p>' id=phantom>",
                ' x="</body><p id=phantom>fake</p>" id=phantom>', " x'y>", ' x"y>', " '=a>", ' "=a>',
                ' ="a>', " ='a>", " x=a'b>", ' x=a"b>', " x=\x60a>", " x=a/b>", " x=a/b/>",
                " x=\v'a>", ' x=\v"a>', " x=&quot;a>", " x=&#34;a>", " x=&#x27;a>", " x=&#62;>",
                " x=&gt;>", " x=&#x3e;>", " x=&#32;y='a>", " x=a'b y=\"c>d\">", " x=a\"b y='c>d'>"]
    for i, suffix in enumerate(suffixes):
        for tag in ("div", "missing", *SPECIAL):
            opening = "div" if tag == "missing" else tag
            parse(f"suffix-{i}-{tag}", f"<section><{opening}>x&amp;</{tag}{suffix}"
                  "<i id=after>tail</i></section>", "after", "phantom")
    # Cortes reales en cada posición, incluidos los terminadores entre comillas.
    for tag in ("div", "input", "x-item", *SPECIAL):
        token = f"<{tag} id=ghost a='>' b=\"x\" a='><b id=phantom>' disabled />"
        for n in range(1, len(token) + 1):
            parse(f"start-eof-{tag}-{n}", "<x id=kept>" + token[:n], "kept", "ghost", "phantom")
        token = f"</{tag} x='>' y=\"a>b\"/u=v / >"
        for n in range(1, len(token) + 1):
            parse(f"end-eof-{tag}-{n}", f"<{tag}>X" + token[:n])
    for i, token in enumerate(["</", "</x", "</x+", "</x\v", "</x /", "</x x=&#62;", "</x x='&quot;>",
                               "<x a=\v\"a", "<x a='>", "<x a=first A='><b id=phantom>", "<x a=&#62;"]):
        parse(f"truncated-{i}", "<x id=kept />" + token, "phantom", "kept")


def modes():
    for i, state in enumerate(["", "-", "text", "text-", "--", "--!", "a---!", "----", "a--!-",
                               "a--!x--", "a->x", "-x>", "--x>", "a<!--x", "a\r\n&amp;", "a--!->"]):
        for j, suffix in enumerate(["", ">tail<x/>", "-->tail"]):
            parse(f"comment-{i}-{j}", "<!--" + state + suffix)
    for tag in SPECIAL:
        for i, opening in enumerate([">", "/>", " />", "+foo>", "\v>", "\f>", "?id=t>", " a=x/>", " a=x />"]):
            parse(f"mode-open-{tag}-{i}", f"<p><{tag.upper()}{opening}\r\nA&amp;<i id=phantom>"
                  f"\r</{tag}><b id=tail>", "tail", "phantom")
        for i, inside in enumerate(["", "\n", "\r\n\n", "&#10;A", "&#13;\n", "<!--x--> &amp;",
                                    f"</{tag}x></{tag}+</{tag}", f"'</{tag}>'", f"&lt;/{tag}&gt;",
                                    "</", "<", f"</{tag}\v>", "</wrong>", "中\r\r\n"]):
            mixed = "".join(c.upper() if j % 2 else c for j, c in enumerate(tag))
            parse(f"mode-text-{tag}-{i}", f"<p><{tag}>{inside}</{mixed} x='>'><b id=tail>", "tail")
    # Barreras y repeticiones de test_html_pre_leading_lf.
    pre = ["\nA", "\r\nA", "\rA", "\n\nA", "&#10;A", "&#xA;A", "&#10A", "&#13;A", " \nA", "\t\nA",
           "A\nB", "<!--x-->\nA", "<span></span>\nA", "</aside>\nA", "</>\nA", "A</>\nB",
           "</></>&#10;A", "</><!--x-->\nA", "</ >\nA", "</\t>\nA", "<!DOCTYPE html>\nA", "<\nA",
           "&lt;\nA", "\n", "", "&unknown;\nA", "\n<span>A</span>", "<?x?>\nA", "\f\nA", "\v\nA",
           "\r&#13;A", "&#13;\r\nA", "&amp;#10;\nA", "&NewLine;\nA", "</> \nA", "</>&#13;\nA",
           "\n</>\nA", "\n<!X>\nA", "\né東\n", "\n<!---->\nA", "<listing>\nA</listing>\nB",
           "<pre>\nA</pre>\nB", "</>" * 64 + "&#10;A"]
    for tag in ["pre", "listing"]:
        for i, content in enumerate(pre):
            parse(f"{tag}-lf-{i}", f"<{tag.upper()} id=t>{content}</{tag}>\nB", "t")
        for i, suffix in enumerate(["/>", " />", " data-v=x />", " data-v=x/>", "\v>", "\f>", "+foo>"]):
            parse(f"{tag}-boundary-{i}", f"<{tag}{suffix}\nA</{tag}>")


def edits():
    ids = ("", "same", "SAME", "changed", "old", "late", "manual", "same\0ignored")
    source = "<body><pre id=same>\nA</pre><i id=same>B</i></body>"
    for i, (op, *args) in enumerate([
        ("new",), ("state", 0, 4294967295), ("element", 0, "BODY"), ("set", 1, "id", "old"),
        ("text", 1, "\n\r&amp;"), ("comment", 1, "\r\n&#13;"), ("replace", source),
        ("state", 2, 2147483649), ("set", 2, "ID", "changed"), ("set", 2, "x", "a\r&amp;"),
        ("set", 2, "id", "same"), ("detach", 1, 2), ("append", 1, 2), ("append", 1, 4),
        ("text", 4, "\n\r&amp;"), ("append", 2, 6), ("element", 0, "INPUT"), ("set", 7, "ID", "manual"),
        ("comment", 7, "\r&amp;"), ("replace", source), ("replace", source), ("state", 0, 2147483653),
        ("detach", 1, 2), ("replace", "<body id=late><i id=old x='>"), ("replace", "<pre>"),
        ("replace", "\nA"), ("replace", ""), ("element", 0, "pre"), ("text", 1, "\n&#10;"),
        ("replace", "<x id=late />"), ("replace", ""), ("replace", ""),
    ]):
        emit(f"edit-{i}", op, *args, queries=ids)


def fixtures(aether):
    for name, path in [
        ("login-static", "native/examples/native_login_static/login.html"),
        ("login-live", "native/examples/native_login_interactive/login.html"),
        ("registration", "examples/dotnet/RegistrationApp/Views/RegistrationView.view.html"),
        ("dashboard", "bindings/dotnet/tests/AetherUI.Tests/Fixtures/glass_dashboard.html"),
    ]:
        parse(name, (aether / path).read_bytes(), "miFormulario", "nombre", "btnEnviar", "mensajeResultado")


def stress(aether):
    path = "bindings/dotnet/tools/AetherUI.Validator/Pages/flexbox_runtime_validation.html"
    parse("flex-fixture", (aether / path).read_bytes(), "formation", "FLEX-001", "FLEX-403")
    for i, value in enumerate(["&#" + "9" * 100000, "&#x" + "F" * 100000, "&#X" + "0" * 100000 + "1F600",
                               "&#" + "0" * 100000 + "65"]):
        parse(f"long-number-{i}", f"<p>{value};tail</p>")
    parse("long-comment", "<!--" + "-" * 100000 + "!>tail")
    for tag in SPECIAL:
        parse(f"false-end-{tag}", f"<{tag}>" + f"</{tag}+<<" * 4096 + f"</{tag}><b id=after>", "after")
    rng = random.Random(6062026)
    fragments = ["<p id=a ID=b>", "</p>", "</z>", "<x/>", "<input A a='b'>", "<b id=b>", "<x a=b/>",
                 "<x a=b />", "<pre>", "<listing>", "</>", "</>\n", "</ >\n", "<!--", "--!>", "---->",
                 "<!X>", "<?pi?>", "<", "<<", "</", ">", "+", "/", "=", "'", '"', "é", "東", "👋",
                 "A", "\0", "\v", "\f", "\r\r\n", "\u00a0", "&#10;", "&amp;", "&amp;lt;", "&#X1F600",
                 "&#00065", "&thetasym;", "&bogus;", "</x y='><b id=bad>'>", "</p x='>"]
    for tag in SPECIAL:
        fragments.extend([f"<{tag}>", f"<{tag}+>", f"<{tag}/>", f"</{tag}>", f"</{tag}",
                          f"</{tag}\v>", f"<</{tag} x='>'>", f"</{tag}x</{tag}>"])
    seen = set()
    while len(seen) < 3000:
        parts = rng.choices(fragments, k=rng.randint(1, 18))
        source = "".join(parts)
        source = "".join(c.swapcase() if c.isascii() and rng.randrange(5) == 0 else c for c in source)
        if rng.randrange(3) == 0:
            source = source[:rng.randrange(len(source) + 1)]
        # Dos sufijos distintos tras NUL ejercitan la misma fuente efectiva.
        prefix = source.partition("\0")[0]
        if prefix in seen:
            continue
        i = len(seen)
        seen.add(prefix)
        emit(f"fuzz-{i}", "parse" if i % 5 == 0 else "replace", source, queries=("a", "b", "bad"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aether")
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    args.aether = aether_path(args.aether, "native/src/abi/aether_abi.h")
    documents()
    references(args.aether)
    boundaries()
    tags()
    suffixes()
    modes()
    edits()
    fixtures(args.aether)
    if args.stress:
        stress(args.aether)
