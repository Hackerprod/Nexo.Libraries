"""Contraste por lotes. Desde Nexo.Regex se ejecuta con --seed 20261228."""
import argparse
import json
import random
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "tests/.work"
GENERATOR = 2

# Casos de contrato fijados antes del sorteo. Cada respuesta contiene
# existencia, coincidencia completa, grupos y pares de bytes en orden.
YES = [True, True, 0, [0, 1]]
NO = [False, False, 0, []]
CONTROLS = [
    ("a$", "a\n", NO, {"python": [True, False, 0, [0, 1]]}, "dólar ante LF"),
    (r"\s", "\v", NO, {"python": YES, "pcre2": YES}, "tabulación vertical"),
    (r"\B", "", [True, True, 0, [0, 0]],
     {"python": NO if sys.version_info < (3, 14) else [True, True, 0, [0, 0]]}, "borde sobre vacío"),
    ("a*", "ab", [True, False, 0, [0, 1, 2, 2]], {}, "vacío adyacente"),
    ("", "ñ🙂", [True, False, 0, [0, 0, 2, 2, 6, 6]], {}, "avance por escalar"),
    ("(a?)*", "", [True, True, 1, [0, 0, 0, 0]], {}, "participación vacía"),
    ("(a?)*?", "", [True, True, 1, [0, 0, -1, -1]], {}, "ausencia perezosa"),
    ("(a(b)?)+", "aba", [True, True, 2, [0, 3, 2, 3, 1, 2]], {}, "última participación"),
]
for repeat in ["+", "{1,}", "*"]:
    CONTROLS.append(("(a?)" + repeat, "a", [True, True, 1, [0, 1, 0, 1]],
                     dict.fromkeys(["pcre2", "python"], [True, True, 1, [0, 1, 1, 1]]),
                     "captura final anulable"))

ATOMS = ["a", "b", "ab", "3", " ", ".", r"\.", r"\d", r"\D", r"\w", r"\W", r"\s", r"\S",
         "[a-c]", "[^a-c]", "[ab3-]", "[A-Za-z0-9_]", r"[\d_]", r"\n", r"\x00"]
UNICODE = ["ñ", "🙂", "漢", "[ñ漢]", "[^ñ]", "[é-ê]", "\u0301"]
BAD = [("[", "Syntax"), ("(", "Syntax"), (")", "Syntax"), (r"\q", "BadEscape"),
       (r"\1", "Unsupported"), ("\\", "BadEscape"), ("[z-a]", "BadRange"),
       (r"[\d-a]", "BadRange"), ("a{4,2}", "BadRepeat"), ("a{1", "BadRepeat"),
       ("a**", "BadRepeat"), ("(?=a)", "Unsupported"), ("(?P<0>x)", "BadGroup"),
       (r"\x{d800}", "BadEscape"), ("a{1001}", "RepeatLimit"), ("[a&&b]", "Unsupported")]


def tree(rng, atoms, depth=4, repeated=False):
    """Devuelve expresión, número de capturas y nulabilidad.

    Las repeticiones de cuerpos anulables tienen oráculos propios en
    CONTROLS. Las de árboles aleatorios usan el subconjunto compartido.
    """
    if not depth or rng.random() < 0.30:
        return rng.choice(atoms), 0, False
    op = rng.choice(["group", "flags", "alt", "seq", "repeat", "repeat"])
    a, n, nullable = tree(rng, atoms, depth - 1, repeated or op == "repeat")
    if op == "group":
        return "(" + a + ")", n + 1, nullable
    if op == "flags":
        return "(?" + rng.choice("is") + ":" + a + ")", n, nullable
    if op in ("seq", "alt"):
        b, m, empty_b = tree(rng, atoms, depth - 1, repeated)
        if op == "seq":
            return a + b, n + m, nullable and empty_b
        return "(?:" + a + "|" + b + ")", n + m, nullable or empty_b
    if repeated or nullable:
        return "(?:" + a + ")", n, nullable
    lo = rng.randint(0, 4)
    hi = rng.randint(lo, 4)
    quant, minimum = rng.choice([("*", 0), ("+", 1), ("?", 0), (f"{{{lo}}}", lo),
                                 (f"{{{lo},{hi}}}", lo), (f"{{{lo},}}", lo)])
    lazy = "?" if rng.randrange(2) else ""
    return "(?:" + a + ")" + quant + lazy, n, minimum == 0


def case(pattern, text, groups, kind, rng, **extras):
    ref = str(rng.randint(0, groups))
    template = rng.choice(["$$", "_$0", "é\\$0", "$$" + ref, "[$" + "{" + ref + "}2]",
                           "$" + ref + ":$0", "", "$0$$$0"])
    return dict(pattern=pattern, text=text, template=template, kind=kind, **extras)


def regressions():
    """Las familias dirigidas se añaden al final para conservar los ID del sorteo."""
    def rejected(prefix, operator, suffix):
        return dict(pattern=prefix + operator + suffix, text=operator[0], template="$0",
                    kind="operator", error="Unsupported", offset=len(prefix.encode()))

    def literal(p, symbol):
        return dict(pattern=p, text=symbol, template="<$0>", kind="literal", defined=YES)

    yield rejected("[ñ", "||", "漢]")
    yield rejected("[a-z", "||", "A-Z]")
    for symbol in "|&~-":
        op = symbol * 2
        escaped = "\\" + symbol
        for prefix in ["[", "[^", "[a", "[a-z", "[^a-z", "[ñ", "[漢-龍", r"[\d", "ñ[", "(?i)[a-z"]:
            for suffix in ["b]", "]"]:
                yield rejected(prefix, op, suffix)
        yield literal("[a" + escaped * 2 + "b]", symbol)
        yield literal("[" + escaped + symbol + "]", symbol)
        yield literal("[" + symbol + escaped + "]", symbol)
        if symbol != "-":
            yield literal("[a" + symbol + "b]", symbol)
            yield rejected("[!-", op, "]")
    yield literal("[-a]", "-")
    yield literal("[a-z-]", "-")
    for scalar in "ñ漢🙂":
        doc = "a" + scalar
        end = len(doc.encode())
        cases = [
            (r"\B", doc, [True, False, 0, [end, end]]),
            (r"(\B)", doc, [True, False, 1, [end, end, end, end]]),
            (r"\B", doc + "b", NO),
            (r"(\b)|(\B)", doc, [True, False, 2, [0, 0, 0, 0, -1, -1, 1, 1, 1, 1, -1, -1,
                                                   end, end, -1, -1, end, end]]),
        ]
        for pattern, text, expected in cases:
            yield dict(pattern=pattern, text=text, template="-", kind="boundary", defined=expected)


def generate(seed):
    rng = random.Random(seed)
    jobs = []
    for i, (p, s, expected, _, _) in enumerate(CONTROLS):
        jobs.append(case(p, s, expected[2], "directed", rng, control=i))
    for i in range(12400):
        wide = i % 4 == 0
        atoms = ATOMS + UNICODE if wide else ATOMS
        p, n, _ = tree(rng, atoms)
        if i % 9 == 0:
            p = rng.choice(["^", r"\A", r"\b", ""]) + p + rng.choice(["$", r"\b", ""])
        alphabet = "aabbc3. _\t\nZ\x00"
        if wide:
            alphabet += "ñ漢🙂é\u0301"
        s = "".join(rng.choices(alphabet, k=rng.randint(0, 64)))
        if wide:
            s = "🙂" + s[1:]
        if s.endswith("\n") and p.endswith("$"):
            s = s[:-1] + "a"
        if i < 10000:
            jobs.append(case(p, s, n, "generated", rng))
        elif i < 12000:
            tail, code = rng.choice(BAD)
            jobs.append(case("(?:" + p + ")" + tail, s, n, "invalid", rng, error=code))
        else:
            tail = rng.choice(["|ab", "(?:b){0,3}?", "(c)?", "(?:ñ|b)", "a{2}"])
            jobs.append(case("(?:" + p + ")" + tail, s, n, "mutation", rng))
    jobs.extend(regressions())
    for i, job in enumerate(jobs):
        job.update(id=i, seed=seed, generator=GENERATOR)
    return jobs


def timeout(*_):
    raise TimeoutError


def bounded_python(job):
    if "error" in job:
        return None
    signal.setitimer(signal.ITIMER_REAL, 1.0)
    try:
        return python_case(job)
    except TimeoutError:
        return {"status": "timeout", "seconds": 1}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def python_case(job):
    s = job["text"]
    try:
        p = re.compile(job["pattern"], re.ASCII)
    except re.error:
        return None
    prefix = [0]
    for c in s:
        prefix.append(prefix[-1] + len(c.encode()))
    pos, prev = 0, -1
    result = []
    while pos <= len(s):
        m = p.search(s, pos)
        if m is None:
            break
        start, end = m.span()
        if start != end or end != prev:
            for pair in m.regs:
                result.extend(-1 if x < 0 else prefix[x] for x in pair)
            prev = end
        pos = end + (start == end)
    return [bool(result), p.fullmatch(s) is not None, p.groups, result]


def decorate(job, actual):
    if actual is None:
        return None
    data = job["text"].encode()
    template = job["template"].encode()
    _, _, n, pairs = actual
    out = bytearray()
    literal = bytearray()
    prev = 0
    for i in range(0, len(pairs), 2 * (n + 1)):
        start, end = pairs[i:i+2]
        out += data[prev:start]
        literal += data[prev:start] + b"$1"
        prev = end

        def expand(m):
            if m[0] == b"$$":
                return b"$"
            index = int(m[1] or m[2])
            a, b = pairs[i+2*index:i+2*index+2]
            return b"" if a < 0 else data[a:b]

        out += re.sub(rb"\$(?:\$|([0-9]+)|\{([0-9]+)\})", expand, template)
    out += data[prev:]
    literal += data[prev:]
    return actual + [out.decode(), literal.decode()]


def wire(jobs):
    return "".join("\t".join(job[key].encode().hex() for key in ("pattern", "text", "template"))
                   + "\n" for job in jobs)


def run(args, data, size):
    proc = subprocess.run(args, input=data, text=True, stdout=subprocess.PIPE,
                          check=True, cwd=ROOT, timeout=180)
    rows = [json.loads(line) for line in proc.stdout.splitlines()]
    if len(rows) != size:
        raise RuntimeError(f"{args}: {len(rows)} de {size} respuestas")
    return rows


def build():
    flags = subprocess.check_output(["pkg-config", "--libs", "--cflags", "re2", "libpcre2-8"],
                                    text=True).split()
    subprocess.run(["g++", "-O3", "-std=c++17", "-Wall", "-Wextra", "tests/oracle.cc",
                    *flags, "-o", str(WORK / "oracle")], cwd=ROOT, check=True)
    subprocess.run(["nexo", "build", "--no-hot", "tests/probe.n", "-o", str(WORK / "probe")],
                   cwd=ROOT, check=True)
    # Copia privada del mismo paquete. El interruptor de depuración queda
    # fuera de la API del consumidor.
    general = WORK / "general"
    general.mkdir(exist_ok=True)
    for file in ["nexo.toml", "regex.n", "engine.n"]:
        shutil.copyfile(ROOT / file, general / file)
    shutil.copytree(ROOT / "engine", general / "engine", dirs_exist_ok=True)
    source = general / "engine.n"
    code = source.read_text()
    assert code.count("const Optimize: Bool = comptime true;") == 1
    code = code.replace("const Optimize: Bool = comptime true;", "const Optimize: Bool = comptime false;")
    source.write_text(code)
    shutil.copyfile(ROOT / "tests/probe.n", general / "probe.n")
    subprocess.run(["nexo", "build", "--no-hot", "probe.n", "-o", str(WORK / "probe-general")],
                   cwd=general, check=True)


def save(path, rows):
    with open(WORK / path, "w", encoding="utf-8") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False, separators=(",", ":")), file=f)


def check(seed):
    WORK.mkdir(exist_ok=True)
    jobs = generate(seed)
    save("inputs.jsonl", jobs)
    build()
    data = wire(jobs)
    results = {}
    for target in ("re2", "pcre2", "python", "probe", "probe-general"):
        print("Contraste", target, flush=True)
        if target == "python":
            values = run([sys.executable, str(Path(__file__).resolve()), "--python"],
                         (WORK / "inputs.jsonl").read_text(), len(jobs))
        else:
            cmd = [WORK / "oracle", target] if target in ("re2", "pcre2") else [WORK / target]
            values = run(cmd, data, len(jobs))
        results[target] = values

    errors = []
    limits = []
    differences = []
    answers = []
    for i, job in enumerate(jobs):
        invalid = "error" in job
        row = {name: values[i] for name, values in results.items()}
        for name in ["probe", "probe-general"]:
            v = row[name]
            if len(v) == 6:
                v[-2:] = [bytes(v[-2]).decode(), bytes(v[-1]).decode()]
        if not invalid:
            if isinstance(row["python"], dict):
                limits.append(dict(**job, engine="python", observed=row["python"]))
            if row["pcre2"] and len(row["pcre2"]) == 5:
                limits.append(dict(**job, engine="pcre2", observed=row["pcre2"].pop()))
            for name in ["re2", "pcre2", "python"]:
                if not isinstance(row[name], dict):
                    row[name] = decorate(job, row[name])
        answers.append(dict(id=i, **row))
        for name, value in row.items():
            if name == "python" and isinstance(value, dict):
                continue
            if invalid:
                if name not in ("probe", "probe-general"):
                    continue
                expected = ["Code." + job["error"], job.get("offset"), "Source.Pattern"]
                matches = (len(value) == 3 and expected[0] == value[0] and expected[2] == value[2]
                           and 0 <= value[1] <= len(job["pattern"].encode())
                           and ("offset" not in job or value[1] == job["offset"]))
            else:
                expected = decorate(job, job["defined"]) if "defined" in job else row["re2"]
                if "control" in job:
                    _, _, defined, others, reason = CONTROLS[job["control"]]
                    expected = decorate(job, others.get(name, defined))
                    if name in others:
                        differences.append(dict(**job, engine=name, reason=reason, expected=expected, actual=value))
                matches = expected is not None and expected == value
            if not matches:
                errors.append(dict(**job, engine=name, expected=expected, actual=value))
    save("reference-limits.jsonl", limits)
    save("answers.jsonl", answers)
    save("regressions.jsonl", (dict(**job, answers=answers[job["id"]]) for job in jobs
                              if job["kind"] in ("operator", "literal", "boundary")))
    save("dialects.jsonl", differences)
    save("divergences.jsonl", errors)
    invalid = sum("error" in job for job in jobs)
    counts = {kind: sum(job["kind"] == kind for job in jobs)
              for kind in sorted(set(job["kind"] for job in jobs))}
    summary = dict(seed=seed, generator=GENERATOR, cases=len(jobs), valid=len(jobs)-invalid,
                   invalid=invalid, valid_mutations=counts["mutation"], substitutions=len(jobs)-invalid,
                   families=counts,
                   reference_limits=len(limits), dialect_checks=len(differences), unexplained=len(errors))
    (WORK / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)
    if errors:
        print(json.dumps(errors[0], ensure_ascii=False))
        raise SystemExit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--python", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.python:
        signal.signal(signal.SIGALRM, timeout)
        for line in sys.stdin:
            print(json.dumps(bounded_python(json.loads(line))))
    else:
        check(args.seed)
