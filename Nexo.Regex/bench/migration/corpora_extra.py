"""Reconstrucción publicada de pruebas suplementarias. Las semillas no identifican una serie anterior."""
import itertools
import random
import sys

from sources import PACKAGE

sys.path.insert(0, str(PACKAGE / "tests"))
import differential

SIZES = {
    "nullable": 47520, "trees": 50000, "mixed": 100000, "operators": 800, "literals": 60,
    "single": 17920, "runs": 17920, "dispatch": 17920, "combinations": 20000,
}


def nullable():
    bodies = ["", "a?", "a??", "a*", "a*?", "a|", "|a", "(a)?", "(a?)", "(a*)", "(a|)",
              "(|a)", "(?:a?|b)", "a?b?", "(a)?(b?)", "(?:a+)?", "(a?)*", "(a?)+", "(a|b?)*",
              "(?:(a)|(b))?", r"\b", r"\B", "^|a", "$|b"]
    repeats = [q + lazy for q in ("*", "+", "?", "{0}", "{1}", "{2}", "{0,2}", "{1,2}",
                                  "{0,}", "{1,}", "{2,}") for lazy in ("", "?")]
    suffixes = ["", "a", "(b)?", "a|b", "$", r"\b"]
    texts = ["", "a", "b", "aa", "ab", "ba", "aaa", "aba", "a\n", "ñ", "añ", "a🙂b",
             "\x00a", "漢a", "a\u0301"]
    for body, q, suffix, s in itertools.product(bodies, repeats, suffixes, texts):
        yield "(" + body + ")" + q + suffix, s, None


def trees():
    r = random.Random(741001)
    letters = "aabc3\x00\n\x0b _ñ漢🙂\u0301\U0010ffff"
    for i in range(50000):
        p, _, _ = differential.tree(r, differential.ATOMS + differential.UNICODE)
        start = r.choice(["", "^", r"\b", r"\B", r"\A"]) if i % 5 == 0 else ""
        end = r.choice(["", "$", r"\b", r"\z"]) if i % 7 == 0 else ""
        s = "".join(r.choices(letters, k=r.randrange(2, 15)))
        yield start + "(?:" + p + ")" + end, s, None


def mixed():
    r = random.Random(120309)
    tokens = ["(", ")", "()", "(?:", "(?P<g>", "(?i:", "(?m)", "(?", "(?=", "|", "[",
              "]", "[a-z", "[^", "&&", "||", "--", "~~", "[a]", r"\B", r"\d", "\\", r"\1",
              r"\x", r"\x{10ffff}", r"\x{D800}", r"\p{Alphabetic}", "a", "b", "?", "+", "*",
              "{", "}", "{0}", "{1,}", "{1001}", "\n", "ñ", "漢", "\x00", "🙂"]
    for _ in range(100000):
        yield "".join(r.choices(tokens, k=r.randint(1, 18))), "", "compile"


def operators():
    prefixes = ["[", "[^", "[a", "[a-z", "[^a-z", "[ñ", "[漢-龍", r"[\d", "ñ[", "(?i)[a-z",
                "[🙂", "[^🙂", "🙂a[", "🙂[a-z", r"[\x20", "[^A-Z", r"[a\|", "a[^0-9",
                "(?:a)[a-z", "[a-zA-Z"]
    suffixes = ["b]", "]", "||]", "&&]", "--]", "~~]", "漢]", "🙂]", "0-9]", r"\d]"]
    for left, ch, right in itertools.product(prefixes, "|&~-", suffixes):
        yield left + ch * 2 + right, ch, len(left.encode())


def literals():
    for ch in "|&~-":
        forms = [ch, "\\" + ch, rf"\x{ord(ch):02X}", rf"\x{{{ord(ch):x}}}"]
        for a, b in itertools.product(forms, repeat=2):
            if (a, b) != (ch, ch):
                yield "[" + a + b + "]", ch, None


def by_byte(value):
    b = rf"\x{value:02x}"
    c = rf"\x{(value + 1) % 128:02x}"
    texts = ["", "a", "ñ漢🙂", "\x00x\u0301", "a@a🙂", "a\nb", " b🙂 ", "🙂@",
             *[(s + "aX@🙂a🙂bXaY").translate({88: value, 89: (value + 1) % 128})
               for s in ("X", "XX", "XYZ", "aaXbb", "ñ漢XX🙂X", "abYXXa")]]
    # Usar escapes incluso para los metacaracteres y NUL.
    single = [b+"a", b+r"\b", r"\B"+b, "^"+b, b+r"\z", "("+b+")", b+"|"+b+"a",
              "(?i:"+b+")", "(?:a?){0}"+b, "(?:"+b+")?b"]
    runs = ["["+c+"]+"+b, "[^"+b+"]+"+b, "[a-z]+"+b, "[a-z]+?"+b, "[a🙂]+"+b,
            "[^ ]+ "+b, "[a-b]+("+b+")", "[0-9]+"+b+b, "(?i:[a-z]+)"+b, "[a-z]+(?:"+b+"|b)"]
    dispatch = [b+"|"+c, "("+b+")|("+c+")", b+"|"+b+"b|"+c, "(?i:"+b+")|"+c,
                "a|"+b+"|", "(?:"+b+"|"+c+")?", "(a)|"+b+"|🙂", "(?s).|"+b,
                b+"a|"+b+"b", "^"+b+"|"+c+"$"]
    return texts, dict(single=single, runs=runs, dispatch=dispatch)


def prefix(family):
    for i in range(128):
        texts, patterns = by_byte(i)
        for pattern, s in itertools.product(patterns[family], texts):
            yield pattern, s, None


def combinations():
    r = random.Random(740110)
    pool = [by_byte(i)[1] for i in range(128)]
    for _ in range(20000):
        def part():
            return "(?:" + r.choice(r.choice(pool)[r.choice(["single", "runs", "dispatch"])]) + ")"
        p = part() + r.choice(["", "?", "|", "(a?)"]) + part()
        s = "".join(r.choices("aAxyZ3 9@🙂🙂漢ñ\0\t\n\r\u0301", k=r.randrange(4, 22)))
        yield p, s, None


def family(name):
    makers = dict(nullable=nullable, trees=trees, mixed=mixed, operators=operators, literals=literals,
                  combinations=combinations)
    return makers[name]() if name in makers else prefix(name)
