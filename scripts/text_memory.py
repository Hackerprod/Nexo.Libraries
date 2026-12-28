"""Comparar bytes, capacidad, identidad y liberación de los lectores de texto."""
from collections import Counter
from dataclasses import dataclass
import argparse
import json
import os
from pathlib import Path
import subprocess

from text_probe import instrument

ROOT = Path(__file__).resolve().parents[1]
MIB = 1 << 20
LITERALS = {"text", "comment", "value", "update"}
REUSE = {"once", "same", "separate", "distinct"}
SELECTED = {"rich": 2, "type": 10, "id": 11, "class": 12, "attr-name": 13, "attr-value": 14, "anchor": 15}
GROWTH = {"entity", "cr", "only-cr", "title", "pre", "textarea"}
# Bytes de entrada y salida de los ejemplos adicionales de HTML.
HTML = {"unknown": (30, 30), "entity": (30, 26), "cr": (28, 27), "only-cr": (96, 64),
        "attr": (47, 24), "remark": (31, 24), "style": (44, 29), "script": (46, 29),
        "title": (44, 25), "textarea": (50, 24), "pre": (40, 24), "neighbor": (MIB + 31, 24)}
# Bytes de la fuente, acceso aislado y longitudes de los campos del bloque.
FIELDS = {"name": (26, 10, [24, 1]), "value": (26, 11, [1, 24]), "both": (49, 11, [24, 24]),
          "upper": (49, 10, [24, 24]), "escaped": (49, 10, [25, 8]), "custom": (55, 10, [24, 24]),
          "clean": (70, 11, [24, 32, 32]), "raw": (70, 12, [24, 32, 32]), "content": (53, 11, [7, 32]),
          "webkit": (69, 11, [23, 32]), "backdrop": (61, 11, [15, 32])}
PIECES = {"fold": (24, 24), "decode-escape": (28, 25), "single-escape": (28, 25),
          "single-space": (35, 24), "strip-space": (35, 24), "strip-annotation": (37, 24),
          "strip-end": (37, 26), "strip-hex": (39, 28), "strip-open": (26, 26), "strip-lex": (26, 26),
          "decode-bad": (25, None), "single-bad": (25, None), "strip-bad": (25, 25),
          "decode-nul": (26, None), "single-nul": (26, None), "strip-nul": (26, 26)}
for operation in ("comma", "slash"):
    PIECES.update({f"{operation}-{kind}": pair for kind, pair in
                   {"nul": (26, 26), "parts": (32, 24), "large": (MIB + 25, 24), "late": (27, None)}.items()})


def catalogue():
    """Reconstruir los casos sin ejecutar el generador de Nexo."""
    for n in (0, 1, 22, 23, 24, 25, 4096):
        for wide in (False, True) if n >= 22 else (False,):
            for shape in range(7):
                routes = LITERALS | {"tag", "key", "parse-plain", "replace-plain", "block-value"}
                if n:
                    routes |= {"block-both", "source"}
                if shape != 6:
                    routes |= {"strip", "comma", "slash", "quoted"}
                    if n:
                        routes |= {"single", "decode", "url"}
                for route in routes:
                    yield (route, n, wide, shape)
    yield ("invalid", 24, False, 1)
    for route in REUSE:
        yield (route, MIB if route in {"same", "separate"} else 24, False, int(route == "once"))
    for route in HTML:
        for mode in ("parse", "replace"):
            yield (mode + "-" + route, 24, True, 1)
    for route in SELECTED:
        yield (route, 24, True, 1)
    for mode in ("block", "inline", "html"):
        for field in FIELDS:
            if mode != "block" or field not in {"both", "value"}:
                for shape in (1, 3):
                    yield (mode + "-" + field, 24, False, shape)
        for field in ("key", "clean", "raw"):
            yield (mode + "-huge-" + field, 24, False, 0)
    for route in PIECES:
        yield (route, 24, False, 1)


def specification(route, n):
    """Entrada, observaciones con contenedor vivo y acceso que le sobrevive."""
    if route in REUSE or route == "invalid":
        return n, {}, None
    if route == "source":
        return n, {2: n, 8: n}, 2
    if route in SELECTED:
        size = MIB + 148 if route == "type" else 152
        return size, {2: size, 10: 25, 11: 24, 12: 24, 13: 24, 14: 24, 15: 24}, SELECTED[route]
    prefix, _, field = route.partition("-")
    if prefix in {"block", "inline", "html"}:
        if field == "both":
            size, keep, parts = 2 * n + 1, 11, [n, n]
        elif field == "value":
            size, keep, parts = (2 + n, 11, [1, n]) if n else (4, 11, [3, 0])
        elif field.startswith("huge-"):
            size, keep, parts = MIB + 75, {"huge-key": 10, "huge-clean": 11, "huge-raw": 12}[field], [24, 32, 32]
        else:
            size, keep, parts = FIELDS[field]
        return size, dict(enumerate(parts, 10)), keep
    if prefix in {"parse", "replace"}:
        if not n:
            return 0, {}, None
        size, out = (n, n) if field == "plain" else HTML[field]
        return size, ({8: MIB, 2: out} if field == "neighbor" else {2: out}), 2
    if route in PIECES:
        size, out = PIECES[route]
        if out is None:
            return size, {}, None
        if field == "parts":
            return size, {10: 0, 11: n, 12: 0, 13: 4, 14: 0}, 11
        return size, ({8: MIB, 2: out} if field == "large" else {2: out}), 2
    return n + {"quoted": 2, "url": 5}.get(route, 0), {2: n}, 2


def layout(route, n, wide, shape):
    size, fields, keep = specification(route, n)
    if 1 <= shape <= 5:
        yield f"S 0 {size + MIB + int(shape == 3)}"
    yield f"S 1 {size + (MIB + 1 if shape == 6 else 0)}"
    yield "P 1"
    if route.startswith(("inline-", "html-")):
        yield f"S 7 {size}"
    if route in REUSE:
        yield f"S 9 {n}"
        for i in range(32):
            yield f"S {100+i} {n}"
            yield f"S {200+i} {n}"
    yield "P 2"
    if route in REUSE:
        for i in range(32):
            yield f"S {300+i} {n}"
    for tag, count in fields.items():
        yield f"S {tag} {count}"
    yield "P 3"
    if keep is not None:
        yield f"S 3 {fields[keep]}"
    yield "P 4"


def old_failure(route, n, wide, shape):
    """Predicción independiente para 9f4922c6. Incluye vínculos de capacidad exacta."""
    reduced = shape in (1, 5)
    if route in LITERALS:
        return shape == 6 and n > 23
    if route.startswith(("parse-", "replace-")):
        return route.endswith(("plain", "unknown")) and (reduced or shape == 0) and n > 23
    if route in SELECTED or route == "source":
        return (reduced or shape == 0) and n > 23
    if route.startswith(("block-", "inline-", "html-")):
        return n > 23 and not route.endswith("escaped")
    if route in PIECES:
        return PIECES[route][1] is not None and route not in {"fold", "decode-escape", "single-escape"}
    return route in {"single", "decode", "strip", "comma", "slash"} and (n > 23 or reduced and (n or route != "strip"))


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read_output(data):
    expected = Counter(catalogue())
    check(len(expected) == 1527 and set(expected.values()) == {1}, "Catálogo incorrecto")
    lines = iter(data.decode().splitlines())
    cases = []
    modes = 0
    for line in lines:
        if line == "M 3 65536 32":
            modes += 1
            continue
        if line == "FIN":
            check(next(lines, None) is None and modes == 1 and not expected,
                  f"Salida incompleta o sobrante, faltan {list(expected)[:3]}")
            return cases
        marker, path, n, wide, shape = line.split()
        case = path, int(n), wide == "true", int(shape)
        check(marker == "T" and wide in {"true", "false"} and expected[case] == 1,
              f"Caso inesperado o duplicado {line}")
        del expected[case]
        for row in layout(*case):
            actual = next(lines, None)
            check(actual == row, f"{case} esperaba {row}, recibió {actual}")
        cases.append(case)
    raise ValueError("Falta el final de la salida")


@dataclass(frozen=True)
class Text:
    n: int
    gen: int
    used: int = 0
    cap: int = 0
    offset: int = 0

    def exact(self):
        return not self.gen if self.n <= 23 else (self.gen and self.offset == 0 and self.used == self.cap == self.n)


def records(data, cases):
    lines = iter(data.decode().splitlines())
    generation = 0
    for case in cases:
        live, accesses, phases = set(), {}, {}
        for row in layout(*case):
            actual = next(lines, "")
            while actual.startswith("F "):
                marker, gen = actual.split()
                check(int(gen) in live, f"{case} liberación desconocida {gen}")
                live.remove(int(gen))
                actual = next(lines, "")
            if row.startswith("P "):
                check(actual == row, f"{case} fase {row}, recibió {actual}")
                phases[int(row[2:])] = live.copy()
                continue
            check(actual.startswith(row + " "), f"{case} acceso {row}, recibió {actual}")
            tag, n, gen, *detail = map(int, actual.split()[1:])
            check(len(detail) == (3 if gen else 0) and tag not in accesses, f"{case} descriptor inválido {actual}")
            value = Text(n, gen, *detail)
            accesses[tag] = value
            if gen:
                check(0 <= value.offset <= value.used - n and value.used <= value.cap, f"{case} límites {actual}")
                if gen not in live:
                    generation += 1
                    check(gen == generation, f"{case} generación reutilizada {actual}")
                    live.add(gen)
        check(not live, f"{case} búferes sin liberar {live}")
        yield case, accesses, phases
    check(next(lines, None) is None, "Registros sobrantes de la sonda")


def verify(case, a, phases):
    path, n, wide, shape = case
    _, fields, keep = specification(path, n)
    arg = a[1]
    failures = set()

    def require(ok, reason):
        if not ok:
            failures.add(reason)

    def ids(tags):
        return {a[t].gen for t in tags} - {0}

    check(phases[1] == ids([1]), f"{case} vida de la reserva antes de la lectura")
    if 1 <= shape <= 5:
        raw = a[0]
        check(raw.gen and raw.used == raw.n and raw.offset == 0 and raw.n >= MIB, f"{case} origen pequeño")
        if shape in (1, 5):
            check(arg.gen and arg.gen != raw.gen and arg.cap == MIB + arg.n and arg.used == arg.n and not arg.offset,
                  f"{case} falta la capacidad de Replace")
        elif arg.n <= 23:
            check(not arg.gen, f"{case} corte breve con búfer")
        else:
            check(arg == Text(arg.n, raw.gen, raw.used, raw.cap, {2: 0, 3: 1, 4: MIB}[shape]),
                  f"{case} corte largo incongruente")
    elif shape == 6:
        check(arg.gen and arg.cap > MIB and arg.used == arg.n, f"{case} falta la cola de NUL")
    else:
        check(arg.exact(), f"{case} control de entrada no compacto")
    if path in REUSE:
        actual = ids(range(100, 132))
        require(len(actual) == (32 if path == "distinct" else 1), "cantidad de respaldos")
        require(a[9].exact() and (a[9] == arg) == (path != "once"), "preparación manual")
        for i in range(32):
            require(a[100+i].exact() and (a[100+i] == a[9]) == (path != "distinct"), "procedencia manual")
            require(a[100+i] == a[200+i] == a[300+i], "copia manual")
        require(phases[2] == actual and not phases[3], "vida manual")
        return failures

    sharing = path in LITERALS and shape != 6
    require(phases[2] == (ids([1]) if sharing else set()), "vida del origen")
    if 7 in a:
        require(a[7] == arg if path.startswith("inline-") else a[7].exact() and a[7].gen != arg.gen, "atributo style")
    for index in fields:
        result = a[index]
        if sharing:
            require(result == arg, "copia manual")
            continue
        require(not result.gen or result.gen not in ids([1, 7] if 7 in a else [1]), "vínculo")
        if path.partition("-")[2] in GROWTH:
            require(result.gen and result.cap <= 2 * (result.n + 1), "crecimiento HTML")
        else:
            require(result.exact(), "capacidad")
    if path in SELECTED:
        require(a[11] == a[15], "anclaje")
    if keep is not None:
        require(a[keep] == a[3], "cambio de respaldo")
    require(phases[3] == (ids([keep]) if keep is not None else set()), "vida del contenedor")
    return failures


def release_count(route, n, wide, shape):
    """Un respaldo por entrada o campo largo. Descontar alias deliberados."""
    size, fields, _ = specification(route, n)
    sources = {0: int(size > 23), 1: 2, 2: 1, 3: 1, 4: 1, 5: 2, 6: 1}[shape]
    if route in REUSE:
        return sources + {"distinct": 32, "once": 1}.get(route, 0)
    if route in LITERALS and shape != 6:
        return sources
    style = int(route.startswith("html-") and size > 23)
    return sources + style + sum(k > 23 for k in fields.values()) - int(route in SELECTED)


def analyse(out, trace, report, base=False):
    cases = read_output(out)
    errors = []
    total = Counter()
    with report.open("w") as log:
        for case, accesses, phases in records(trace, cases):
            failures = verify(case, accesses, phases)
            expected = bool(base and old_failure(*case))
            if bool(failures) != expected or failures - {"vida del origen", "vínculo", "capacidad"}:
                errors.append(f"{case} esperaba defecto={expected}, obtuvo {sorted(failures)}")
            released = len({s.gen for s in accesses.values()} - {0})
            if not base and released != release_count(*case):
                errors.append(f"{case} {released} liberaciones, se esperaban {release_count(*case)}")
            total.update(cases=1, accesses=len(accesses), released=released, defects=int(bool(failures)))
            log.write(json.dumps(dict(case=case, issues=sorted(failures), accesses=len(accesses),
                                      live=[sorted(g) for g in phases.values()], released=released)) + "\n")
    print("Base" if base else "Candidata", dict(total), flush=True)
    check(not errors, f"{len(errors)} casos inesperados, primeros cinco: {errors[:5]}")
    check(total == Counter(cases=1527, accesses=6527, released=2397 if base else 2879,
                           defects=485 if base else 0), f"Recuentos de memoria incorrectos {total}")
    return total


def build_probe(root, dest):
    """El consumidor es idéntico aunque se mida la etapa anterior."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "textmemory.n").write_bytes((ROOT / "tests/textmemory.n").read_bytes())
    (dest / "nexo.toml").write_text(
        '[package]\nname = "textmemory"\nversion = "0.1.0"\nroot = "textmemory.n"\n\n'
        '[dependencies]\nui = { path = ' + json.dumps(os.path.relpath(root, dest)) + ' }\n')
    subprocess.run(["nexo", "lock"], cwd=dest, check=True)
    subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "-o", "consumer.c"], cwd=dest, check=True)
    (dest / "observed.c").write_text(instrument((dest / "consumer.c").read_text()))
    subprocess.run([os.environ.get("CC", "gcc"), "-std=gnu11", "-O2", "-fno-strict-aliasing",
                    "-ffp-contract=off", "-pthread", "observed.c", "-lm", "-ldl", "-o", "observed"],
                   cwd=dest, check=True)


def execute(dest, name, command):
    with (dest / f"{name}.out").open("wb") as out, (dest / f"{name}.err").open("wb") as err:
        result = subprocess.run(command, cwd=dest, stdout=out, stderr=err)
    if result.returncode:
        print((dest / f"{name}.err").read_text()[-3000:])
        result.check_returncode()
    return (dest / f"{name}.out").read_bytes()


def run(root, dest, base):
    build_probe(root, dest)
    direct = execute(dest, "run", ["nexo", "run", "--no-hot"])
    subprocess.run(["nexo", "build", "--no-hot", "-o", "normal"], cwd=dest, check=True)
    normal = execute(dest, "build", ["./normal"])
    observed = execute(dest, "observed", ["./observed"])
    check(direct == normal == observed, "Salidas distintas entre run, build y la sonda")
    trace = (dest / "observed.err").read_bytes()
    return analyse(direct, trace, dest / "report.jsonl", base)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path, help="directorio temporal de la prueba")
    parser.add_argument("--base", type=Path, help="extracción de 9f4922c6 para caracterizar los defectos previos")
    args = parser.parse_args()
    run((args.base or ROOT).resolve(), args.dest.resolve(), bool(args.base))
