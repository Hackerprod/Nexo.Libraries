"""Controles del esquema por flujo y rechazos reales de los tres lectores."""
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import Comparison
import variable_compare as schema

BAD_WORK = ("18446744073709551616", "1" * 21, "", "-1", "-0", "+1", "00", "01", "0x10",
            "0b1", " ", " 1", "1 ", "1 2", "1.5", "1e2", "1u64", "١", "１２")


class Probe(Comparison):
    def report(self, message):
        pass


def run(root, catalog, expected, direct, compiled):
    for filename, text in [("variables-input", catalog), ("expected", expected), ("run", direct), ("build", compiled)]:
        (root / filename).write_text(text)
    with ExitStack() as files:
        c = Probe(root, files)
        schema.compare(c)
        c.finish()


def change(sample, prefix, col, value):
    lines = sample.splitlines(keepends=True)
    index, = [i for i, line in enumerate(lines) if line.startswith(prefix + " ")]
    fields = lines[index].split()
    if fields[col] == value:
        raise SystemExit("La mutación no altera la muestra")
    fields[col] = value
    lines[index] = " ".join(fields) + "\n"
    return "".join(lines)


def consistency(root, base):
    # Reordenar proyecciones reales ya cotejadas. La muestra contiene una
    # publicación simple, dos barridos de raíz, su C y tres de consumidor.
    def group(path):
        operations = {}
        with path.open() as stream:
            for line in stream:
                if line.startswith("root-budgets "):
                    _, ordinal, body = line.rstrip("\n").split(" ", 2)
                    operations.setdefault(int(ordinal), []).append(body)
                elif operations:
                    break
        if len(operations) != 10:
            raise SystemExit("Falta la muestra root-budgets")
        return operations

    source = group(base / "variable-budgets-input")
    rows = group(base / "variable-budgets-output")

    # Una segunda publicación bajo el mismo padre debe conservar la raíz.
    source["branch"] = [source[2][0].replace("C 1 ", "C 2 ")]
    rows["branch"] = [line.replace(" 1 ", " 2 ", 1) for line in rows[2]]

    def projection(tag, index, prefix, header, version, work):
        # R y Q conservan el mismo resultado que la fila original de C, Y o Z.
        fields, = [row.split() for row in rows[index] if row.startswith(prefix + " ")]
        fields[0], fields[1], fields[4] = header[0], str(version), str(work)
        source[tag] = [header]
        rows[tag] = [header, " ".join(fields)]

    projection("root", 2, "R 1 N 2d2d7a -", "R 0 N 2d2d7a 32 65536 1048576", 0, 1048576)
    projection("consumer", 7, "Z 2 N - 1048576", "Q 2 N 766172282d2d7829 32 65536 1048576", 2, 1048576)
    projection("r6", 4, "Y 1 N 2d2d78 6", "R 1 N 2d2d78 32 65536 6", 1, 6)
    projection("q6", 7, "Z 2 N - 6", "Q 2 N 766172282d2d7829 32 65536 6", 2, 6)
    total = 0

    def check(sequence, mutate):
        nonlocal total

        def compose(parts):
            result = [f"d 0 B {len(sequence)}\n"]
            for ordinal, key in enumerate(sequence, 1):
                result.extend(f"d {ordinal} {line}\n" for line in parts[key])
            return "".join(result)

        inputs, valid = compose(source), "@variables\n" + compose(rows)
        run(root, inputs, valid, valid, valid)
        catalog, broken = mutate(inputs, valid)
        if broken == valid:
            raise SystemExit(f"Control de coherencia sin alteración en {sequence}")
        try:
            run(root, catalog, broken, broken, broken)
        except SystemExit as error:
            if not str(error).startswith("etapa 10,"):
                raise
            total += 1
        else:
            raise SystemExit(f"Incoherencia de respuestas aceptada en {sequence}")

    def output(prefix, column, value):
        return lambda inputs, valid: (inputs, change(valid, prefix, column, value))

    def both(prefix, column, value):
        return lambda inputs, valid: (change(inputs, prefix, column, value), change(valid, prefix, column, value))

    # Antes y después de la publicación, misma raíz repetida y consumidor
    # reiterado incluso tras cambiar de lote. Cambiar también el saldo solo.
    for sequence, ordinal in [([1, "root", 2], 2), ([1, 2, "root"], 3), ([1, "root", "root"], 3)]:
        for column, replacement in [(9, "347078"), (11, "0")]:
            check(sequence, output(f"d {ordinal} R 0 N 2d2d7a 1048576", column, replacement))
    for sequence in ([1, 2, 3, 6, "consumer", 1, "consumer"], [1, 2, 3, 6, 7, 1, "consumer"]):
        for column, replacement in [(9, "347078"), (11, "0")]:
            check(sequence, output("d 7 Q 2 N - 1048576", column, replacement))
    check([1, 2, 3, 4, "r6"], output("d 5 R 1 N 2d2d78 6", 11, "0"))
    check([1, 2, 3, 6, 7, "q6"], output("d 6 Q 2 N - 6", 11, "1"))
    for depth in ("0", "-1"):
        check([1, 2], both("d 2 C", 5, depth))
    check([1, 2], both("d 1 P", 6, "1"))
    check([1, 2], lambda i, v: (i, v.replace(" B 2d2d7a - 1 V 337078 ", " B 2d2d7a - 1 V 347078 ")))
    check([1, 2, "branch"], lambda i, v: (i, v.replace(" 2d2d7a - 1 V 337078 ", " 2d2d7a - 1 V 347078 ", 6)))
    check([1, 2, 3, 4, 5, 6], lambda i, v: (i, v.replace(" 2d2d78 - 1 V 317078 ", " 2d2d78 - 1 V 347078 ")))
    return total


def check(root, catalog, sample):
    run(root, catalog, sample, sample, sample)
    total = 0

    def reject(label, inputs=catalog, expected=sample, direct=sample, compiled=sample, mode=None):
        nonlocal total
        try:
            run(root, inputs, expected, direct, compiled)
        except SystemExit as e:
            message = str(e)
            if mode and not message.startswith(f"etapa 10, {mode}, caso "):
                raise
            if not message.startswith(("etapa 10,", "Catálogo de variables")):
                raise
            total += 1
        else:
            raise SystemExit(f"Copia inválida de variables aceptada, {label}")

    def together(label, broken, inputs=catalog):
        reject(label, inputs, broken, broken, broken)

    for altered in ("", catalog[:-1], catalog + catalog, catalog + "sobrante\n",
                    catalog.split("\n", 1)[1], catalog.replace(" 1 P ", "  1 P ", 1)):
        reject("estructura de entrada", altered)
    for prefix, col, value in [
        ("0 B", 3, "2049"), ("0 B", 3, "15"), ("0 B", 3, "17"),
        ("1 P", 1, "0"), ("1 P", 2, "nada"), ("1 P", 3, "513"), ("1 P", 3, "5"),
        ("1 P", 4, "ff"), ("1 P", 4, "2D2D78"), ("1 P", 4, "2"), ("1 P", 4, "zz"),
        ("1 P", 5, "c0af"), ("1 P", 6, "2"), ("1 P", 7, "eda080"),
        ("2 C", 3, "0"), ("2 C", 4, "1"), ("2 C", 4, "6"), ("2 C", 4, "-1"),
        ("2 C", 5, "-2147483649"), ("2 C", 6, "2147483648"), ("2 C", 7, "00"),
        ("3 Q", 3, "2"), ("3 Q", 4, "X"), ("3 Q", 5, "f4908080"),
        ("10 C", 3, "1"), ("10 C", 4, "3"), ("10 C", 5, "+0"),
        ("16 Z", 8, "18446744073709551615"), ("16 Z", 9, "8193"),
        ("16 Z", 9, "0"), ("16 Z", 9, "5"), ("16 Z", 9, "18446744073709551615")
    ]:
        p = "var-check " + prefix
        inputs = change(catalog, p, col, value)
        # Reflejar la operación alterada en todas las cabeceras para exigir
        # también rechazos de tipos y del grafo, no solo de bytes distintos.
        before, = [line for line in catalog.splitlines() if line.startswith(p + " ")]
        after = inputs.splitlines()[catalog.splitlines().index(before)]
        together(prefix, sample.replace(before, after, 1), inputs)

    for prefix, col, value in [
        ("0 B", 3, "17"), ("2 C", 1, "3"), ("2 C", 3, "0"), ("2 C", 4, "2"), ("2 C", 8, "5"),
        ("2 R 1 N 2d2d78", 5, "2d2d65"), ("2 L 1 N 2d2d78", 11, "1048505"),
        ("2 K 1 N 2d2d78", 9, "3131"), ("2 K 1 N 2d2d78", 9, "80"),
        ("3 Q 1 N -", 7, "0"), ("3 Q 1 N -", 9, "AA"), ("3 Q 1 N -", 9, "0"),
        ("3 Q 1 N -", 9, "ff"), ("3 Q 1 N -", 9, "ff00"), ("3 Q 1 N -", 11, "1048577"),
        ("5 Q 1 N -", 2, "R"), ("5 Q 1 N -", 11, "-"), ("5 Q 1 N -", 8, "unknown"),
        ("6 Q 1 N -", 9, "01"), ("6 Q 1 N -", 10, "1"), ("7 Q 1 N -", 8, "I"),
        ("7 Q 1 N -", 10, "0"), ("7 Q 1 N -", 11, "261"), ("8 Q 1 N -", 9, "-"),
        ("11 K 2 N 2d2d78 -", 9, "3131"), ("11 K 2 N 2d2d78 -", 11, "0"),
        ("12 L 2 N 2d2d78 -", 7, "1"), ("12 L 2 N 2d2d78 -", 9, "_"),
        ("12 L 2 N 2d2d78 -", 11, "0"), ("13 K 1 B 2d2d78 -", 4, "N"),
        ("16 Z 2 N _", 10, "7"), ("16 Z 2 N _", 10, "18446744073709551615"),
        ("16 Z 2 N - 6", 11, "1"), ("16 Z 2 N - 7", 6, "6"),
    ]:
        together(prefix, change(sample, "var-check " + prefix, col, value))

    for work in BAD_WORK:
        bad = change(catalog, "var-check 15 Q", 8, work)
        together("trabajo no canónico", change(sample, "var-check 15 Q 2 N _", 8, work), bad)
        together("saldo no canónico", change(sample, "var-check 15 Q 2 N -", 11, work))

    # La espera del cierre no debe depender de una longitud impresa.
    rows = sample.splitlines(keepends=True)
    for label, altered in [
        ("sin sección", sample.removeprefix("@variables\n")), ("sección vacía", "@variables\n"),
        ("truncado", sample[:-9]), ("sin salto final", sample[:-1]), ("extra", sample + "más\n"),
        ("ausente", "".join(rows[:4] + rows[5:])), ("repetida", "".join(rows[:5] + rows[4:])),
        ("intercambio", "".join(rows[:4] + rows[5:6] + rows[4:5] + rows[6:])),
        ("espacios", sample.replace(" 1 P ", "  1 P ", 1)),
        ("saldo imposible", change(sample, "var-check 7 Q 1 N -", 11, "9" * 500)),
        ("identificador", change(sample, "var-check 10 C", 0, "other")),
        ("cabecera ajena", change(sample, "var-check 10 C", 2, "P")),
    ]:
        reject(label, direct=altered, mode="run")
        reject(label, compiled=altered, mode="build")
        together(label, altered)

    # Incluso si las tres copias coinciden, L y K tienen que conservar el
    # terminal de la raíz y los límites que la produjeron.
    invalid = sample
    for role in "RLK":
        invalid = change(invalid, f"var-check 2 {role} 1 N 2d2d78", 9, "61" * 65537)
    together("texto de raíz por encima del límite", invalid)
    for body in ["", catalog, "@variables\n", "@variables\n" + catalog[:-1],
                 "@variables\n" + catalog + "extra\n", "@variables\n" + catalog + "@variables\n"]:
        (root / "input").write_text(body)
        (root / "variables-input").write_text(catalog)
        try:
            schema.check_section(root)
        except SystemExit:
            total += 1
        else:
            raise SystemExit("Sección de variables dañada y no detectada")
    total += consistency(root, root.parent)
    print(f"Etapa 10, {total} copias inválidas rechazadas")


def check_readers(reference, binary):
    programs = [("original", [reference]), ("run", ["nexo", "run", "--no-hot", "main.n", "--", "--variables"]),
                ("build", [binary, "--variables"])]
    inputs = [f"Q 0 N _ 32 65536 {field}" for field in BAD_WORK]
    inputs.extend(["Z 0 N _ 32 65536 1048576 8193", "Z 0 N _ 32 65536 1048576 0",
                   "Z 0 N _ 32 65536 1048576 5", "Z 0 N _ 32 65536 18446744073709551615 8",
                   "Z 0 N _ 32 65536 1048576 18446744073709551615",
                   "G keys 4", "G many 5001", "G portion 25", "G linear 10001", "G serial 3",
                   "G repeat 8193", "T 0 N early 16777217 32 65536 9", "T 0 N ascii 65538 32 65536 9"])
    for label, command in programs:
        for step, operation in enumerate(["Q 0 N _ 32 65536 18446744073709551615", *inputs]):
            catalog = "bad 0 B 1\nbad 1 " + operation + "\n"
            trial = subprocess.run(command, cwd=Path(__file__).resolve().parents[1] / "tests",
                                   input=catalog.encode(), capture_output=True)
            if step == 0:
                if trial.returncode or not trial.stdout.endswith(b" 1 V _ 0 18446744073709551609\n"):
                    raise SystemExit(f"El lector {label} no admite el presupuesto de control")
            elif trial.returncode != 1 or not trial.stdout.startswith(b"bad 0 B 1\n"):
                raise SystemExit(f"Rechazo incorrecto de {operation!r} en {label}: {trial.stderr!r}")
        print(f"Etapa 10, lector {label}, {len(BAD_WORK)} presupuestos y "
              f"{len(inputs) - len(BAD_WORK)} recetas inválidas rechazadas")


if __name__ == "__main__":
    if sys.argv[1] == "--readers":
        check_readers(*(str(Path(arg).resolve()) for arg in sys.argv[2:]))
    else:
        base = Path(sys.argv[1])
        with tempfile.TemporaryDirectory(dir=base) as temporary:
            check(Path(temporary), (base / "variable-sample-input").read_text(),
                  (base / "variable-sample-output").read_text())
