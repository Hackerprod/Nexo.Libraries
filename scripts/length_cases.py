"""Catálogo común de longitudes. El único oráculo es css_length.cpp.

Cada fila contiene id, operación, anidamiento, valor de unidad y texto UTF-8
en hexadecimal. El marcador _ representa el texto vacío.
"""
import argparse
import math
import random
import sys
from decimal import Decimal, localcontext


UNITS = ["px", "em", "rem", *(p + u for p in ("", "d", "s", "l")
                             for u in ("vw", "vh", "vmin", "vmax"))]


def emit(case, op, source, nested=0, value="0"):
    print(case, op, nested, value, source.encode().hex() or "_")


def sample(case, source):
    """Las dos entradas de longitud sin anidamiento siempre reciben el mismo texto."""
    emit(case + "-literal", "literal", source)
    emit(case + "-length", "length", source)
    for mode in (0, 1):
        emit(f"{case}-with{mode}", "with", source, mode)
        emit(f"{case}-calc{mode}", "calc", source, mode)


def series(group, sources):
    for i, source in enumerate(sources):
        sample(f"{group}-{i}", source)


def upstream():
    # test_css_calc.cpp. Se compara el analizador, sin los límites de width o line-height.
    sample("half", "calc(50% - 8px)")
    series("dimensional", [
        "10px", "0", "calc(10px + 0px)", "calc(0px + 10px)", "calc(10px * 0)",
        "calc(0 * 10px)", "calc(10px / 2)", "calc((1 - 1) * 10px)", "calc(10px + 0)",
        "calc(0 + 10px)", "calc(10px - 0)", "calc(0 - 10px)", "calc(0)", "calc(1 - 1)",
        "calc(10px + (2 - 2))", "calc(10px + 1)", "calc(0px)", "calc(10px - 10px)",
        "calc((10px + 2em) * 2 / 4)", "calc(100% / 3)", "calc(-4px + (3 * 2em))",
        "calc(10px * 2px)", "calc(10px / 0)", "calc(10px / 2px)", "calc(10px+2px)", "calc(2)",
    ])
    series("range", ["-1e-46" + u for u in ("px", "%", "em", "rem", "vw", "vh", "")])
    series("scanner", [
        "1PX", "1pX", "1Em", "1REM", "1vW", "1VH", "1%", "+1px", "-1px", ".5px",
        "1e2px", "1E+2PX", "1e-2px", "0e-400", "calc(+1PX)", "calc(-1pX)",
        "calc(2 * -1PX)", "calc(1Em + 1REM + 1vW + 1VH)", "calc(50% - 50%)", "calc(0 * 50%)",
        "0x10px", "0x1p3px", "1.px", "1.", "1 px", "1e+px", "--1px", "+ +1px", "- -1px",
        "1e400", "1e-400", "1e400px", "1e40px", "calc(--1px)", "calc(+ +1px)", "calc(- -1px)",
        "calc(-(1px))", "calc(0x10px)", "calc(0x1p3px)", "calc(1.px)", "calc(1 px)",
        "calc(1e-400 * 1px)", "calc((1e-300 * 1e-300) * 1px)", "calc((1e-300 / 1e300) * 1px)",
        "calc((1e300 * 1e300) * 1px)", "calc(1e30px * 1e30)", "calc(1px / 1e-300)",
        "100", "1e-46", "16777217px", "calc((16777217 - 16777216) * 1px)",
        "calc((1e-30 * 1e-30) * 1e30 * 1e30 * 1px)", "calc(1e-46 * 1e30 * 1e16 * 1px)",
        "calc(1e-30px / 1e-40)", "calc((0 * 1e-300) * 1px)", "0px", "-0px", "+0px", "2px", "2",
    ])

    # test_css_calc_trivia.cpp
    series("trivia", [
        "calc(2 * 1px)", "calc(1px +/**/2*1px)", "calc(1px + 2*1px)",
        "calc(1px /**/+/**/2*1px)", "calc(1px /**/+ /**/2*1px)", "calc(1px/**/+ 2px)",
        "calc(3px /**/-/**/2px)", "calc(3px/**/- 2px)", "calc(3px /**/- /**/2px)",
        "calc(1px/* \t\r\n\f */+ 2px)", "calc(1px +/* \t\r\n\f */2px)",
        *(f"calc(1px{space}/**/+/**/{space}2px)" for space in ("\t", "\n", "\r", "\f", "\r\n")),
        "calc(2/**/ */**/1px)", "calc(6px/**/" "/" "/**/2)",
        "calc((/**/1px /**/+ /**/2px/**/)/**/ */**/2)", "/**/calc(/**/2px/**/)/**/",
        "calc(1/**/px)", "1/**/px", "2/**/%", "calc/**/(10px)", "calc /**/(10px)",
        "calc(1px)/*", "calc(1px /*)", "calc(1px + /*)", "calc(1px / /*)",
        "calc(1px/**/2px)", "calc(1px/**/+/**/2px)", "calc(3px/**/-/**/2px)",
    ])

    # test_css_numeric_conversion.cpp, lengths()
    sample("round", "1.0000000596046448px")
    series("numeric", [
        "0", "-0", "0e-9999", "-0e-9999", "1e-46", "1e-300", "1e100", "1.7976931348623157e308",
        "2.2250738585072014e-308", "2.225073858507201e-308", "4.9406564584124654e-324",
        "1e-400", "1.7976931348623159e308", "340282346638528859811704183484516925441px",
        "3.4028235e38px", "-3.4028235e38px", "1e100px", "1e-400px",
        "calc(1e-300 * 1e-100 * 1px)", "calc(1e-300 / 1e100 * 1px)", "calc(1px / 0)",
        "calc(1px / 1px)", "calc(1px * 1px)", "calc(1e308 * 10 * 1px)", "1,5px", "0x10px",
        "NaNpx", "Infinitypx", "1.px", "1e+px", "1.5 px", "1/**/.5px",
        "calc((16777217 - 16777216) * 1px)", "calc(1e100 * 1e-100 * 1px)",
        "calc(1e-46 * 1e30 * 1e16 * 1px)", "calc(1e-30px / 1e-40)",
        "calc((1e100 - 1e100) * 1px)", "calc(0 * 1e-300 * 1px)", "1e-46px", "1e-300px", "1.5",
        "1e999", "bogus", "calc(1.5px + bogus)", "calc(1e999)", "1.5px",
    ])

    # test_viewport_units.cpp, flat_units()
    series("viewport", [
        "100dvh", "100svh", "100lvh", "100DVH", "100Svh", "50dvw", "50svw", "50lvw",
        "10vmin", "10VMAX", "10dvmin", "10svmax", "10lvmin", "10vmax", "0vmin", "-0vh",
        "-10vmin", "calc(100dvh - 21rem)", "calc(50vmin + 1px)", "calc(1vmax)",
        "10vm", "10dvx", "10dvhh", "1 dvh", "10d", "10lem", "10dpx", "dvh",
    ])

    # test_length_locale.cpp y test_length_locale_threads.cpp, entradas directas
    series("locale", [
        "1.5px", "auto", "0", "-0", "+.5px", "1.5e2px",
        "calc(1.5px + 2.5% + 3.5em + 4.5rem + 5.5vw + 6.5vh)",
        "calc((16777217 - 16777216) * 1px)", "calc(1e100 * 1e-100 * 1px)",
        "1e-46px", "1e-300px", "1e-400px", "3.4028235e38px", "1,5px", "1/**/.5px",
        "1.5 px", "NaNpx", "0x1p0px", "calc(1px / 0)",
        *(n + u for u in ("px", "%", "em", "rem", "vw", "vh") for n in ("1.5", "-.5", "1.25e1")),
        "2.5%", "+.25rem", "1.25vw", "2.75vh", "15px", "-0px",
        "calc(1.5px + 2.5% + .25em + .5rem + 1.25vw + 2.75vh)",
        "calc(1e-46 * 1e30 * 1e16 * 1px)",
    ])

    # test_tailwind_var_chains.cpp, C6 y C7
    series("nested", [
        "calc(1px * calc(1 - 0))", "calc(2px * calc(2))", "calc(2px * calc(3))",
        "calc(1px * calc(2))", "calc(10px * calc(2))", "calc(3px * calc(2))",
        "calc(1px * calc(5))", "calc(1px * (2))",
    ])


def grammar():
    for unit in UNITS:
        emit(f"unit-{unit}", "unit", unit, value="-2.5")
        emit(f"unit-upper-{unit}", "unit", unit.upper(), value="-0")
        sample(f"bare-{unit}", " +.25E+1" + unit.upper() + "\r\n")
        sample(f"in-calc-{unit}", "CaLc(0" + unit + ")")
    for i, ident in enumerate(["", " ", " px", "px ", "%", "auto", "linear", "dpx", "sem",
                               "lrem", "dsvh", "xvmin", "vmaxx", "px\0x", "é", "px/**/", "p" * 128]):
        emit(f"bad-unit-{i}", "unit", ident, value="1.25")
    series("syntax", [
        "", " ", "\t\n\r\f ", "\t auto\f", "AUTO", "Auto", "auto /**/", "/**/auto", "a uto",
        "\v1px", "\u00a01px", "2em\u2003", "\ufeff0", "πpx", "１px", "1рx", "1\u0301px",
        "1px\0x", "\0auto", "auto\0!", "1.5\0px", "1em\0", "calc(1px)\0)", "calc(1\0px)",
        "calc(1px /*\0*/)", "calc(1px + 1px)\0ſ", "1px/**/", "/**/1px", "1/**/%", "+/**/1px",
        ".", "+.", ".5", "-.01em", ".5E-2Em", "1e", "1E-", "1E+em", "1emm", "1e1e2",
        "1em2", "1..2", "0x10", "0X1.1p1", "Infinity", "nan", "+Inf", "1%%", "1px%", "2%px",
        "calc", "calc (1px)", "calc()", "calc(())", "calc(auto)", "calc(+)", "calc(+(1px))",
        "calc(+calc(1px))", "calc(calc (2px))", "calc(1px))", "calc(1px)calc(2px)", "calc(1px)é",
        "var(--w)", "min(1px, 2px)", "calc(var(--x))", "calc(2px + -3px)", "calc(2px - +3px)",
        "calc(2px + - 3px)", "calc(1px -2px)", "calc(1px+ 2px)", "calc(1px\v+ 2px)",
        "calc(1px +\u00a02px)", "calc(1px /**/+ /**/2px)", "calc(2*1px /**/+ /**/2px)",
        "calc(2*1px/**/+ 2px)", "calc(1px/*/*/ + 2px)", "calc(1px/* aa /* */ */)",
        "/*π*/cAlC(/*å*/2px)/**/ \n", "calc(1px//2)", "calc(1px / /**/ -2)", "calc(1px/**/)",
        "calc((2px * 2) + 1em / 2)", "calc((-0.20362449200475652rem * -8.707016716464974) + 268vw / 8)",
        "calc(2 * (1px + 2em) - calc(2px))", "calc((1px)/**/+ 2px)", "calc((1px) /**/+ 2px)",
    ])
    full = "calc((1px + 2em) / -2.5e-2 /* text */)"
    series("truncated", (full[:i] for i in range(len(full))))


def arithmetic():
    series("arithmetic", [
        "calc(12px / 3 / 2)", "calc(12px / (3 / 2))", "calc(12px / 3 * 2)",
        "calc(2 + 3 * 4 - 5 / 2)", "calc(8px - 4px - 2px)", "calc(8px - (4px - 2px))",
        "calc(2px + 3 * 4em - 5vw / 2)", "calc(0 + 0px)", "calc(0px * 0px)",
        "calc(0 / 1px)", "calc(0px / -0)", "calc(0 / -0)", "calc(1rem / (2 - 2))",
        "calc(0px + 1%)", "calc((1px + 2% + 3em + 4rem + 5vw + 6vh) * -2 / 3)",
        "calc(-2 * (1px + 2% + 3em + 4rem + 5vw + 6vh))", "calc(-0px)", "calc(-0)",
        "calc(-0 - 0)", "calc(-0px - 0px)", "calc(-0px + -0px)", "calc(0px / -3)",
        "calc(-2 * -0px)", "calc(-0 * 1px)", "calc(1px * -0)", "calc(1 / -1e308)",
        "calc(1e-300 * 1e-10)", "calc(1e-300 / 1e10)", "calc(1e-300 * 1e-300)",
        "calc(1e-300 / 1e300)", "calc(1e-300 * 0)", "calc(0 / -1e-300)",
        "calc(1e-40px / -1e40)", "calc(1e-46px * 1e46)", "calc(1e-46 * 1e46px)",
        "calc(3px / 2.9999987483029824)",  # Difiere de multiplicar por el recíproco.
        "calc(16777216px + 1px - 16777216px)", "calc((16777216 + 1 - 16777216) * 1px)",
        "calc(16777217px / 3 * 3)", "calc(1px / 1e100 * 1e100)", "calc(1e100 * 1px / 1e100)",
        "calc(1e308 + 1e308 - 1e308)", "calc(1e308 / 1e-300 * 0)",
        "calc(3e38px + 3e38px - 3e38px)", "calc(3e38rem * 2 / 2)", "calc(3e38vh / 0.5 * 0)",
        "calc(0px * 1e308)", "calc(-0em / 1e-300)", "calc(1e300 * 1e-300 * 2px)",
    ])


def extremes():
    maximum = float.fromhex("0x1.fffffep127")
    for i, value in enumerate((maximum, math.nextafter(maximum, 0), math.nextafter(maximum, math.inf),
                               sys.float_info.max, math.nextafter(sys.float_info.max, 0), sys.float_info.min,
                               math.nextafter(sys.float_info.min, 0), math.nextafter(sys.float_info.min, 1),
                               math.ulp(0.0))):
        for sign in ("", "-"):
            n = f"{sign}{value:.17e}"
            series(f"limit{i}{sign}", (n, n + "px", f"calc({n} * 1px)"))
    series("small", ["1e-310", "-1e-310px", "2.2250738585072012e-308", "2.2250738585072013e-308"])
    with localcontext() as context:
        context.prec = 1100
        least = format(Decimal(2) ** -1074, "f")
        series("exact", [least, "-" + least + "px", least + "0000", least + "0" * 1500 + "1",
                         f"calc({least} * 1)", f"calc({least} / 2)", f"calc(0px / {least})"])
        for i in range(17):
            value = Decimal(2) ** -1022 - i * Decimal(2) ** -1078
            sample(f"threshold-{i}", format(value, "e"))
    # La longitud de la mantisa puede compensar un exponente grande.
    zeros = "0" * 4096
    series("large", ["1e" + "9" * 100, "-0e-" + "9" * 100, "1e-" + "9" * 100,
                     "1" + zeros + "e-4096px", "0." + zeros + "5e4096em",
                     "1" + zeros + "e-4406px", "2.2250738585072013e-" + zeros + "308"])
    series("long", ["calc(" + "1px + " * 2000 + "2px)", "calc(1px /*" + "x" * 16384 + "*/ + 2px)",
                    "calc(1px /*" + "*" * 16384, "calc(" + "(" * 96 + "1px" + ")" * 97,
                    "calc(" * 96 + "1em" + ")" * 96, "calc(" * 96 + "1em" + ")" * 95])


def stress():
    """Combina tokens, grupos y operadores, luego muta un límite al azar."""
    rng = random.Random(39173)
    tokens = ["0", "-0", "0.125", "-.5", "+2e-10", "1E+3", "16777217", "1e-46", "3e38"]
    for i in range(1000):
        def number():
            return rng.choice(tokens + [repr(rng.uniform(-20, 20))])

        def dimension():
            return number() + rng.choice(["px", "%", "em", "rem", "vw", "vh", "Dvh", "SVW"])

        def group():
            a, b = dimension(), number()
            product = rng.choice([f"{a} * {b}", f"{b}*{a}", f"{a}/{b}", f"{a}"])
            return rng.choice([product, f"({product})", f"cALc({product})"])

        gap = rng.choice([" ", "\t", " /**/", "/**/\r\n", "\f", "/* π */ "])
        expression = f"calc({group()}{gap}{rng.choice('+-')}{gap}{group()})"
        sample(f"mix-{i}", expression)
        pos = rng.randrange(len(expression) + 1)
        insert = rng.choice(["", "0", " ", "(", ")", "-", "+", "e", "/*", "/**/", "\0", "é", "px", "%"])
        sample(f"mutation-{i}", expression[:pos] + insert + expression[pos + 1:])
        sample(f"decimal-{i}", f"{number()}e{rng.randint(-350, 350)}{rng.choice(UNITS + ['', '%'])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true", help="añadir 18 000 consultas reproducibles")
    args = parser.parse_args()
    upstream()
    grammar()
    arithmetic()
    extremes()
    if args.stress:
        stress()
