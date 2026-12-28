"""Producto de prefijos, alternativas y textos cortos. Complementa la semilla fija."""
import hashlib
import itertools
import json
import re

import differential as diff


FAMILIES = {
    "byte": [
        "ab", r"\x00b", r"a\b", r"\Ba", r"\ba", "^a", r"a\z", "a|ab", "ab|a",
        "(a)b", "(?:b){0}a", "a(?:b|A)", "(?m)^a", "(?:a?){1,2}b", "a?b",
    ],
    "class": [
        "[ab]+@", "[ab]+@b", "[^ ]+ ", "[^@]+@", "[a-z]+b", "[a-z]+?b", "[a-z]+@@",
        "[abñ]+@", "[ab🙂]+@", r"[\x00b]+@", "[ab]+(b)", "(?i)[a-z]+@", "[a]+ñ",
        "[ab]+(?:@|B)", "[ab]+(?i:@)", "[ab]+@(?:[ab]+@)?",
    ],
    "alternatives": [
        "a|b", "a(b)|b(a)", "a|ba|b", "a|b|a", "aB|ab|A", "a(b|a)|b(a|b)", "(?i)ab|A|b",
        "(?i)a|(?-i:A)", "(?i)A|a|B", "(?i:a)|b", "(?i:a)|A", "a|ñ", r"\x00a|B",
        "a|🙂", "^a|b", "a|b$", "(a)|b", "(?:a|b)?", "a|b|", "(?s).|a",
    ],
}
ALPHABET = "aAbB@ñ🙂\x00 "
EXTRAS = ["aab!bb@", "ñaba@a", "aañ🙂 ", "ab@aa@", "ñañañ", "aaBaa@", "aabbbb",
          "a\x00bb@b", "axb🙂@ab@", "a🙂 \x00ñ ", "🙂a🙂a", "b@aa@@"]


def corpus():
    return ["".join(x) for n in range(4) for x in itertools.product(ALPHABET, repeat=n)] + EXTRAS


def check():
    diff.WORK.mkdir(exist_ok=True)
    diff.build()
    texts = corpus()
    records = []
    findings = []
    for family, patterns in FAMILIES.items():
        for pattern in patterns:
            groups = re.compile(pattern.replace(r"\z", r"\Z"), re.ASCII).groups
            template = "|$0" + "".join("|$" + str(k) for k in range(1, groups + 1))
            jobs = [dict(pattern=pattern, text=s, template=template) for s in texts]
            data = diff.wire(jobs)
            oracle = diff.run([diff.WORK / "oracle", "re2"], data, len(jobs))
            expected = [diff.decorate(job, value) for job, value in zip(jobs, oracle, strict=True)]
            if any(r is None for r in expected):
                raise RuntimeError("RE2 rechazó " + pattern)
            for engine in ("probe", "probe-general"):
                values = diff.run([diff.WORK / engine], data, len(jobs))
                for job, actual, want in zip(jobs, values, expected, strict=True):
                    if len(actual) == 6:
                        actual[-2:] = [bytes(b).decode() for b in actual[-2:]]
                    if actual != want:
                        findings.append(dict(**job, engine=engine, expected=want, actual=actual))
            digest = hashlib.sha256(json.dumps(expected, separators=(",", ":")).encode()).hexdigest()
            records.append(dict(family=family, pattern=pattern, texts=len(jobs), sha256=digest))
    diff.save("prefixes.jsonl", records)
    diff.save("prefix-divergences.jsonl", findings)
    print(len(records), "patrones ×", len(texts), "textos =", len(records) * len(texts), "parejas")
    if findings:
        print(findings[0])
        raise SystemExit(1)


if __name__ == "__main__":
    check()
