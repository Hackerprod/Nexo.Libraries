"""Valores compartidos por las tres entradas de color. AetherUI decide el resultado.

Cada línea contiene un identificador, la operación y el texto en hexadecimal
UTF-8. El marcador _ representa el texto vacío.
"""
import argparse
import math
import random
import struct
from decimal import Decimal, localcontext
from itertools import product


def emit(case, op, source):
    print(case, op, source.encode().hex() or "_")


def sample(case, source):
    for op in ("rgba", "strict", "color"):
        emit(f"{case}-{op}", op, source)


def series(group, sources):
    for i, source in enumerate(sources):
        sample(f"{group}-{i}", source)


def named():
    # Lista independiente de native/tests/test_named_colors.cpp, sin los RGB.
    names = """
        aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue
        blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk
        crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki
        darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
        darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue
        dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite
        gold goldenrod gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki
        lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
        lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen
        lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen
        magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen
        mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
        mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
        palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
        powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown
        seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen
        steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow
        yellowgreen
    """.split()
    if len(names) != 148 or names != sorted(set(names)):
        raise ValueError("Revisar los 148 nombres de la referencia independiente")
    for name in [*names, "transparent"]:
        mixed = "".join(c if i % 2 else c.upper() for i, c in enumerate(name))
        series(name, (name, name.upper(), mixed))

    series("name", [
        "", " ", "\t", "madeupcolor", "rebeccapurpl", "rebeccapurple1", "xrebeccapurple",
        "redblue", "rebecca purple", "rebecca-purple", "'rebeccapurple'", '"rebeccapurple"',
        r"\72 ebeccapurple", "rebecca/**/purple", "/**/red", "red/**/", "red;", "red!",
        "lightslateblue", "violetred", "CanvasText", "ButtonText", "currentColor", "CURRENTCOLOR",
        "inherit", "initial", "unset", "revert", "revert-layer", "none", "transparent1",
        "\u00a0red", "red\u00a0", "réd", "İNDIGO", "rebeccapurplé", "invalid",
    ])
    for name in ("red", "rebeccapurple"):
        series("prefix-" + name, (prefix + name for prefix in
               (" ", "\t", " \t\t ", "\n", "\r", "\f", "\v", " \t\n", " " * 128)))
        series("suffix-" + name, (name + suffix for suffix in " \t\n\r\f\v"))
        series("padded-" + name, (name.ljust(n, "x") for n in (127, 128, 256)))


def legacy():
    # Casos directos y productos de test_rgb_tokens.cpp.
    series("rgb-tokens", [
        "rgb(255,0,127.5)", "rgba(+255,-0,1.275e2,+.5)", "rgb(+1e2%,0%,50%)",
        "rgba(100%,0%,50%,.5)", "rgba(255,0,127.5,50%)", "RgBa(/**/255/**/,\t0\n,127.5\f,/**/.5/**/)",
        "rgb(999,-999,255)", "rgba(200%,-100%,50%,200%)", "rgba(0,0,0,-2)", "#1234",
        "rgb()", "rgb(1,2)", "rgb(1,2,3,4)", "rgba(1,2,3)", "rgba(1,2,3,4,5)", "rgb(1,2,3,)",
        "rgb(,1,2)", "rgb(1,,2)", "rgb(1,2,3))", "rgb(1,2,3) junk", "rgb/**/(1,2,3)",
        "rgb(1,2,3/*)", "rgba(1,2,3,.5/*)", "rgb(1,2,[3)", "rgb(1,2,3) ", "rgb(1,2,\v3)",
        "rgb(1,2,\u00a03)", "rgb(1 2 3)", "rgb(1 2 3 / .5)", "rgb(" + "0" * 32 + "255,0,0)",
    ])
    for mask in range(1, 7):
        channels = ",".join("0%" if mask & (1 << i) else "0" for i in range(3))
        sample(f"mixed-rgb-{mask}", f"rgb({channels})")
        sample(f"mixed-rgba-{mask}", f"rgba({channels},50%)")
    invalid = [
        "0x10", "+0X1p2", "-0x1.8p+2", "1px", "1deg", "1e", "1e+", "1e-", "1.", "nan", "NaN(1)",
        "inf", "infinity", "'1'", '"1"', "calc(1)", "var(--n)", "none", "10/**/%", "1/**/2", "1 2",
        "1+2", "1%2", "1/", "1#x", "(1)", "[1]", "{1}", r"1\31", "1/*", "", "/**/", "+", ".",
        "1%%", "1%px", "1e999", "-1e999", "3.4028236e38", "-3.4028236e38",
    ]
    for i, token in enumerate(invalid):
        for j in range(4):
            channels = ["1", "2", "3", ".5"]
            channels[j] = token
            sample(f"token-{i}-{j}", "rgba(" + ",".join(channels) + ")")

    # test_css_component_consumers.cpp y test_rgb_locale.cpp
    series("components", [
        "rgb(10/**/,20,30)", "rgb(10/**/%,20,30)", "rgb(1/**/2,20,30)", "rgba(127.5,0,255,.5)",
        "rgba(12.5,25.5,255,.25)", "rgba(50%,25%,0%,50%)", "rgb(1,2%,3)", "rgb(0x10,2,3)",
        "rgba(1,2,3,0x1p-1)", "rgb(1.,2,3)", "rgb(1,2,3/*)", "rgba(1,2,3,0,5)", "rgba(1,2,3,50%)",
        "rgba(10%,20%,30%,.5)", "INDIGO", "LIME", "ReBeccAPuRple", "LIGHTSLATEGRAY", "notacolor",
    ])
    # tests/isolated_capture/h5_rgba_tests.cpp. Solo se consulta el color.
    series("strict", [
        "rgba(0,0,0,0)", "rgba(0,0,0,.07)", "rgba(0,0,0,.08)", "rgba(255,255,255,1)",
        "rgba(100%,0%,50%,7%)", " RGBA(300,-1,0,2) ", "rgba(0,0,0,1e-40)", "rgba(0,/**/0,0,.08)",
        "rgba(1,2,3)", "rgba(1,2,3,)", "rgba(1 2 3 / 1)", "rgba(1%,2,3,1)", "rgba(1,2,3,1) tail",
        "rgba(1e999,2,3,1)", "rgba(1,2,3,1e99)", "rgba(NaN,2,3,1)", "rgba(calc(1),2,3,1)",
        "rgba(1,2,3,1))", "rgba(1,2,3,1", "rgba(1,2,3,1,2)", "rgb(1,2,3)", r"r\67 ba(1,2,3,1)",
        "rgba(1,2,3,1)\0x", "rgba(0,0,0,.07) garbage", "rgba(0,0,0,.1)", "rgba(0,0,0,1e999)",
        "rgba(123.456789,234.56789,123.45678,0.123456789)",
    ])


def modern():
    # test_color_modern.cpp, incluidos el caso legado y los formatos inválidos.
    series("modern", [
        "rgb(59 130 246)", "rgb(59 130 246/1)", "rgb(59 130 246 / 1)", "rgb(59 130 246/.5)",
        "rgb(10 10 10 / 50%)", "rgb(34 34 34/1)", "rgba(10,10,10,50%)", "hsla(0,0%,4%,.6)",
        "hsl(0 0% 4% / .6)", "hsl(0 0% 4% / 60%)", "hsl(0,0%,4%,.6)", "hsl(120 100% 50%)",
        "hsl(0,0%,4%)", "hsl(210 40% 98%)", "hsl(222.2 47.4% 11.2%)", "hsl(0 0% 100% / 5%)",
        "hsl(0,0%,100%,.05)", "hsla(120 100% 50%)", "hsla(120,100%,50%)", "hsl(120,100%,50%,.5)",
        "HSL(120DEG 100% 50%)", "hsl(120deg,100%,50%)", "hsl(0.5turn 100% 50%)",
        "hsl(200grad 100% 50%)", "hsl(3.14159rad 100% 50%)", "hsl(-120 100% 50%)",
        "hsl(480 100% 50%)", "hsl(360 100% 50%)", "hsl(1e1 100% 50%)", "hsl(-0.25turn 100% 50%)",
        "hsl(1e38turn 100% 50%)", "hsl(3e38grad 100% 50%)", "hsl(120 150% 50%)",
        "hsl(120 -10% 50%)", "hsl(120 100% 150%)", "hsl(120 100 50)", "hsl(120 100 50%)",
        "hsl(none 100% 50%)", "hsl(120 none 50%)", "hsl(120 100% none)", "rgb(none none none)",
        "rgb(none 0 0)", "rgb(0 0 0 / none)", "rgb(10% 20% 30%)", "rgb(10 20% 30)",
        "rgb(50% 50 0)", "rgb(300 -5 127.5)", "rgb(1 2 3 / 150%)", "rgb(1 2 3 / -1)",
        "rgb(0 0 0 / 50.5%)", "RGB(1 2 3)", "Rgb(1 2 3)", "rgb( 1  2  3 )", "rgb(1 2 3/ .5)",
        "rgb(1 2 3 /.5)", "rgb(1e1 0 0)", "rgb(.5 0 0)", "rgba(1 2 3 / .5)", "rgb(1/**/2 3)",
        "rgb(1 2 3 /*x*/ / .5)", "rgb(+1 -0 3)", "rgb(0 0 255 / 4%/**/)", "#abc", "#abcd",
        "#aabbccdd", "#ABCDEF", "#abcde", "#ggg", "#", "transparent", "TRANSPARENT",
        "rgb(1 2 3 /)", "rgb(1 2 3 / )", "rgb(1 2 3 4)", "rgb(1 2)", "rgb(1, 2, 3 / .5)",
        "rgb(1 2, 3)", "rgb(1, 2 3)", "rgb(1 2 3 / .5 .5)", "rgb(1 2 3 / / .5)", "rgb(/ .5)",
        "rgb(1 2 3/)", "rgb(10, 20%, 30)", "rgb(none, 0, 0)", "rgb(1,2,3,none)", "rgb(1 2 3px)",
        "rgb(1deg 2 3)", "rgb(1 2 3 / 1deg)", "rgb(calc(1) 2 3)", "rgb(1 2 3 / var(--x))",
        "rgb(var(--x) 2 3)", "rgb(10/**/% 20% 30%)", "rgb(10 % 20% 30%)", "rgb(1 2 3/*x*/.5)",
        "rgb (1 2 3)", "rgb(/ 1 2 3)", "rgb(1 / 2 3 4)", "rgb(1 2 / 3)", "rgb()", "rgb( )",
        "rgb('1' 2 3)", "rgb(1 2 3 / 'a')", "rgb(red 2 3)", "rgb(0x10 2 3)", "rgb(1e 2 3)",
        "rgb(nan 0 0)", "rgb(1 2 3) junk", "rgb(1 2 3) ", "rgb(1 2 3", "rgb(1 2 3))",
        "rgb(1 2 3/*)", "rgb(1 2 [3)", "rgba(1 2 3 / .5 junk)", "rgb(1 2 3 / 1 2)",
        "rgb(1 2 3 / none none)", "rgb(1 2 3 / 1%%)", "rgb(1 2 3 / 1px)", "hsl(120px 1% 1%)",
        "hsl(120, 100, 50)", "hsl(120, 100%, 50)", "hsl(120, 100%)", "hsl(120 100%)",
        "hsl(120 100% 50% /)", "hsl(120, 100%, 50% / .5)", "hsl(1deg 2deg 3%)", "hsl()",
        "hsl(1e999 0% 0%)", "rgb(1e999 0 0)", "hsl(nan 0% 0%)", "hsl(0 0% 0% 0 0)",
        "hsla(1,2%,3%,.5,.6)", "hsl(120,100%,50%,none)", "hsl(none,100%,50%)",
        "hsl(120, 100%, 50%,)", "hsl(,100%,50%)", "hsl(120,,100%,50%)", "hsl(10% 20% 30%)",
        "hsl(120 100% 50%) junk", "hsl(120 100% 50%", "hsl(120 100% 50%))", "hsl(oops)",
        "hsl(120 100% 50% / 1deg)", "hsl(1 DEG 100% 50%)", "hsl(1foo 100% 50%)",
        "hsl(1 2% 3% 0.5)", "hsla()", "hsl (120 100% 50%)",
    ])


def style():
    # Valores aislados de las pruebas de runtime de RGB, nombres y sintaxis moderna,
    # test_current_color, test_shadow_symbols y test_background_current_color.
    sample("symbol", "CuRrEnTcOlOr")
    sample("same-context", "#12345680")
    sample("zero-alpha", "#f000")
    series("style", [
        "#fe437600", "#2468ac", "rgb(+1e2,50,0)", "#643200", "rgb(100%,0%,0%)", "#ff0000",
        "rgba(100%,0%,0%,.5)", "rgba(255,0,0,.5)", "rgba(255,0,0,50%)", "rgb(/**/100/**/, 50/**/,0/**/)",
        "rgb(var(--r),var(--g),var(--b))", "var(--missing, rgb(100%,0%,0%))", "#663399",
        "#fafad2", "#4b0082", "#ffefd5", "#778899", "#ff7f50", "#ff6347", "#daa520",
        "#708090", "#d3d3d3", "rgb(255 0 0)", "rgb(255 0 0 / 50%)", "rgb(255 0 0/.25)",
        "rgba(255 0 0 / .5)", "rgba(10.2,10.2,10.2,.6)", "hsl(120 100% 50% / 25%)",
        "hsl(0 0% 0% / .5)", "rgb(255 255 255 / 5%)", "rgb(0 0 0/var(--x,.25))", "#123456",
        "#abcdef", "#224466", "#446688", "#112233", "rgba(0,255,0,0.5)", "#00ff00", "#111111",
        "#222222", "rgba(20,40,60,.25)", "nonsense", "var(--b)", "var(--missing,currentColor)",
    ])


def boundaries():
    for width in (3, 4, 6, 8):
        digits = "fAb01cD0"[:width]
        sample(f"hex-{width}", "#" + digits)
        series(f"hex-{width}-bad", ("#" + digits[:i] + "g" + digits[i + 1:] for i in range(width)))
    series("hex-length", ("#" + "f" * i for i in range(11)))
    series("unknown", ["lab(1 2 3)", "color(srgb 1 0 0)", "hwb(1 2% 3%)", "rgbx(1 2 3)",
                       "rgb(1 2 3)/**/", "hsla(0,0%,0%,.1)/**/", "#abc\u200d", "rKb(1 2 3)"])
    for i, value in enumerate(("currentColor", "red", "#123", "rgba(1,2,3,1)", "hsl(1 2 3)")):
        series(f"trim-{i}", (pattern.replace("X", value) for pattern in
               ("\0X", "X\0junk", " X \0junk", "\rX\n", "\fX", "X\f", "\vX", "\t X \n",
                "/**/X/**/", "/*é*/\fX/*)*/", "X/**/tail", "/*X", "X/*", "X\r\n\t\0")))
        series(f"nul-{i}", (value[:j] + "\0" + value[j:] for j in range(1, len(value))))
    comment = "/*" + "é" * 16384 + "*/"
    series("long", [
        " " * 16384 + "red", "\t" * 16384 + "currentcolor" + "\n" * 16384,
        comment + "rgba(1,2,3,1)" + comment, comment + "rgba(1,2,3,1)" + comment[:-1],
        "rgba(" + "0" * 16384 + ",0,0,0)", "rgba(" + comment + "1,2,3,1)",
    ])
    for size in (127, 128):
        for i, text in enumerate(("rgb({}0,0,0)", "rgb({}0 0 0)", "rgba({}1,2,3,1)",
                                  "rgba(/*é*/{}1,2,3,1)")):
            padded = text.format(" " * (size - len(text.format("").encode())))
            series(f"limit-{size}-{i}", (padded, " \t" + padded, "\n" + padded + " ",
                                        "/**/" + padded + "/*x*/", padded + "\0ignore"))
    for size in (31, 32):
        for i, token in enumerate(("1".rjust(size, "0"), "+." + "0" * (size - 6) + "1e+2")):
            series(f"percent-{size}-{i}", [
                f"rgb({token}%,0%,0%)", f"rgba(0,0,0,{token}%)", f"rgb(1 {token}% 0)",
                f"hsla(0,{token}%,0%,1)", f"hsl(0 1 {token}% / 1)", f"hsl(0 1 2 / {token}%)",
                f"rgba(0,0,0,{token})",
            ])


def syntax():
    series("adjacent", [
        "rgb(1+2+3)", "rgb(1.2.3.4)", "rgb(10%20%30%)", "rgb(1-2-3)", "rgb(none-1 2)",
        "rgb(none+1 2)", "rgb(none.1.2)", "rgb(none2 3)", "rgb(1none 2)", "rgb(1%none 3)",
        "rgb(1e+2-3+4)", "rgb(1/**/2 3)", "rgba(1/**/,2,3,0/**/)", "rgb(1/*,)(/*/2 3)",
        "rgb(1/*,*/2/*)*/3/*//*/ / .5)", "rgba(1,/*)*/2,3,/*,*/1)", "rgb(1/**/2/**/3/none)",
        "rgb(1/**/2/**/3)", "hsl(0 30%,50%)", "hsla(0 30% 50%,0.9)", "hsl(0, 30% 50%)",
        "hsl(1deg-20% 2%)", "hsl(1deg+20% 2%)", "hsl(1deg.2.3)", "hsl(1deg2 3)",
        "hsl(1deg_ 2 3)", "hsl(1déG 2 3)", r"hsl(1d\65g 2 3)", r"rgb(n\6f ne 2 3)",
        "hsl(1 2% 3%, none)", "hsl(1 2%, 3% .4)", "hsl(1 2%,3%,4)", "hsl(1,2%,3%,4)",
        "hsla(1,2%,3%)", "hsla(1,2%,3%,4)", "hsla(1,2%,3%/4)", "HSLA(1 2 3/NoNe)",
    ])
    for name in ("rgb", "rgba", "hsl", "hsla"):
        for i, separator in enumerate((" ", ",", "/")):
            for count in range(7):
                values = ["0", "2%", "3%", "4", "5", "6"]
                sample(f"arity-{name}-{i}-{count}", name + "(" + separator.join(values[:count]) + ")")
        for i, seps in enumerate(product((" ", ",", "/"), repeat=3)):
            a, b, c = seps
            sample(f"seps-{name}-{i}", f"{name}(0{a}2%{b}3%{c}.4)")
        for i, token in enumerate(["10", "0%", "2deg", "NoNe", "-", "(1)", "1e+", "var(--a)", "3px"]):
            for j in range(4):
                parts = ["1", "2%", "3%", ".5"]
                parts[j] = token
                a, b, c, d = parts
                sample(f"slot-{name}-{i}-{j}", f"{name}({a} {b} {c}/{d})")
        source = f"{name}(1,2%,3%,4)"
        series(f"incomplete-{name}", (source[:i] for i in range(1, len(source))))


def as_float(bits):
    return struct.unpack("!f", struct.pack("!I", bits))[0]


def rounding(label, bits):
    """Punto medio de dos F32 consecutivos y un decimal a cada lado, sin pasar por F64."""
    with localcontext() as ctx:
        ctx.prec = 200
        low = Decimal.from_float(as_float(bits))
        high = Decimal(2) ** 128 if bits == 0x7f7fffff else Decimal.from_float(as_float(bits + 1))
        mid = (low + high) / 2
        exponent = min(mid.as_tuple().exponent, mid.adjusted() - 32)
        coefficient = int(mid.scaleb(-exponent))
        for side in (-1, 0, 1):
            number = f"{coefficient + side}e{exponent}"
            rgb = f"rgb({number}+0+0)"
            if len(rgb) > 127:
                raise ValueError("El empate debe caber en una función RGB")
            sample(f"{label}-{side}-red", rgb)
            # Cerca del mínimo normal caben todas las cifras como rojo, pero
            # no siempre como alfa. Conservar vecinos a ambos lados del umbral.
            if len(number) > 116:
                if not side:
                    continue
                number = f"{mid + side * Decimal(1).scaleb(mid.adjusted() - 30):.32e}"
            sample(f"{label}-{side}-alpha", f"rgb(0 0 0/{number})")


def precision():
    # Casos numéricos de test_rgb_tokens, test_css_numeric_conversion y test_rgb_locale.
    numbers = [
        "0", "+0", "-0", "-0.0", "+.5", "1e-40", "-1e-40", "1e-45", "-1e-45", "1e-999", "-1e-999",
        "3.4028234e38", "3.4028235e38", "-3.4028235e38", "3.4028236e38", "-3.4028236e38",
        "1e39", "-1e39", "1.0000000596046448", "340282346638528859811704183484516925441",
    ]
    for i, n in enumerate(numbers):
        series(f"range-{i}", [
            f"rgb({n},0,0)", f"rgb({n}%,0%,0%)", f"rgba(0,0,0,{n})", f"rgba(0,0,0,{n}%)",
            f"rgba(1,2,3,{n})", f"rgba(1,2,3,{n}%)", f"hsl({n} 10% 90%)", f"hsl(0 {n} 75%)",
        ])
    sample("round-alpha", "rgba(10,20,30,0.5000000298023224)")
    sample("tie-alpha", "rgba(10,20,30,0.5000000298023223876953125)")
    for bits in (0, 1, 2, 3, 255, 0x007ffffe, 0x007fffff, 0x00800000, 0x00800001,
                 0x3effffff, 0x3f000000, 0x3f000001, 0x3f800000, 0x7f7ffffe, 0x7f7fffff):
        rounding(f"round-{bits:08x}", bits)
    for i, unit in enumerate(("", "deg", "GrAd", "RAD", "turn")):
        series(f"wide-{i}", (f"hsl({x}{unit} 100% 50%)" for x in
               ("1e308", "-1e308", "1e38", "1e-999", "-1e-300", "1.7976931348623157e308",
                "1.7976931348623159e308", "1", "-1", "360", "-360", "720", "6.283185307179586")))
    for angle in range(-360, 721, 30):
        series(f"sector-{angle}", (f"hsl({angle + delta} 79.5% 62.5%)"
                                   for delta in (-0.0001, -0.00001, 0, 0.00001, 0.0001)))


def stress():
    rng = random.Random(48197)
    for i in range(2400):
        name = rng.choice(["rgb", "rgba", "hsl", "hsla"])
        hsl = name.startswith("h")
        comma = rng.choice([True, False])
        with_alpha = name == "rgba" if comma and not hsl else rng.choice([True, False])
        gap = rng.choice([" ", "\t", "/**/", "\r\n", "/*a,)/b*/", "\f"])
        percentage = rng.choice(["", "%"])
        values = []
        for j in range(4 if with_alpha else 3):
            if not comma and rng.randrange(8) == 0:
                token = "none"
            elif hsl and j == 0:
                token = f"{rng.uniform(-1e4, 1e4):.12g}" + rng.choice(["", "deg", "rad", "grad", "turn"])
            else:
                unit = rng.choice(["", "%"])
                if comma and j < 3:
                    unit = "%" if hsl else percentage
                scale = 100 if hsl or unit else 255
                if j == 3 and not unit:
                    scale = 1
                token = f"{rng.uniform(-0.1, 1.2) * scale:+.9g}" + unit
            values.append(token)
        if comma:
            body = ("," + gap).join(values)
        else:
            body = gap.join(values[:3]) + ("/" + values[-1] if with_alpha else "")
        source = f"{name}({body})"
        sample(f"generated-{i}", source)
        at = rng.randrange(len(source) + 1)
        change = rng.choice(["", ",", "none", "/**/", "/*", "%", "/", "\0", "é", "-", "1e", ")", "deg"])
        sample(f"mutation-{i}", source[:at] + change + source[at + rng.randrange(3):])
    for i in range(400):
        rounding(f"neighbor-{i}", rng.randrange(0x7f800000))
    for i in range(1800):
        unit = rng.choice(["", "deg", "RAD", "grad", "turn"])
        value = rng.uniform(-1, 1) * 10 ** rng.randrange(-320, 309)
        sample(f"angle-{i}", f"hsl({value:.17g}{unit} 74.63% 56.71% / .125)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    for i in range(4):
        for byte in range(256):
            rgba = bytearray([18, 52, 86, 128])
            rgba[i] = byte
            emit(f"bytes-{i}-{byte}", "bytes", "#" + rgba.hex())
    named()
    legacy()
    modern()
    style()
    boundaries()
    syntax()
    precision()
    if args.stress:
        stress()


if __name__ == "__main__":
    main()
