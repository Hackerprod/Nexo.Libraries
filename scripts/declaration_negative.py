"""Corromper el catálogo y los tres canales de una muestra de la etapa 9."""
from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile

from compare import Comparison, declaration_catalog


class Probe(Comparison):
    def report(self, message):
        pass


def run(root, inputs, expected, direct, compiled):
    for name, content in (("declarations-input", inputs), ("expected", expected),
                          ("run", direct), ("build", compiled)):
        (root / name).write_text(content)
    with ExitStack() as files:
        probe = Probe(root, files)
        probe.declarations(declaration_catalog(root / "declarations-input"))
        probe.finish()


def change(sample, prefix, column, replacement):
    lines = sample.splitlines(keepends=True)
    index, = [i for i, line in enumerate(lines) if line.startswith(prefix + " ")]
    row = lines[index].split()
    if row[column] == replacement:
        raise SystemExit(f"Revisar el control {prefix}, columna {column}")
    row[column] = replacement
    lines[index] = " ".join(row) + "\n"
    return "".join(lines)


def check(root, catalog, sample):
    run(root, catalog, sample, sample, sample)
    total = 0

    def reject(label, inputs=catalog, expected=sample, direct=sample, compiled=sample, mode=None):
        nonlocal total
        try:
            run(root, inputs, expected, direct, compiled)
        except SystemExit as error:
            message = str(error)
            if mode and not message.startswith(f"etapa 9, {mode}, caso "):
                raise
            if not message.startswith(("etapa 9,", "Catálogo de declaraciones",
                                       "Catálogo declarations-input", "No hay casos de declaraciones")):
                raise
            total += 1
        else:
            raise SystemExit(f"Copia inválida de declaraciones aceptada, {label}")

    reject("catálogo vacío", "")
    reject("catálogo truncado", catalog[:-1])
    for prefix, column, value in (
        ("decl-at", 0, "decl-check"), ("decl-at", 1, "invalid"), ("decl-at", 3, "1"),
        ("decl-at", 3, "4"), ("decl-at", 3, "-1"), ("decl-at", 3, "02"),
        ("decl-space", 2, "f"), ("decl-space", 2, "C389"), ("decl-space", 2, "zz"),
        ("decl-space", 2, "c0af"), ("decl-space", 2, "eda080"),
    ):
        reject("catálogo", change(catalog, prefix, column, value))

    # Estas filas son idénticas en las tres copias. Solo el esquema puede
    # detectar un índice imposible, un recuento excesivo o un texto inválido.
    for prefix, column, value in (
        ("decl-space C 0", 5, "2"), ("decl-space C 0", 6, "2"),
        ("decl-space C 0", 15, "50"), ("decl-space C 0", 16, "2"),
        ("decl-space C 0", 17, "c0af"), ("decl-space components", 3, "9223372036854775807"),
        ("decl-at at 0", 5, "1"), ("decl-at at 0", 6, "4"),
        ("decl-num T 0", 5, "-1"), ("decl-num T 0", 6, "55"),
        ("decl-num T 0", 7, "5"), ("decl-num T 0", 8, "256"),
        ("decl-num T 0", 7, "1"), ("decl-num T 0", 7, "3"),
        ("decl-num T 1", 3, "Kind.Other"), ("decl-space C 0", 3, "Kind.Other"),
        ("decl-at at 0", 3, "Kind.Other"), ("decl-bad T 2", 3, "Kind.Other"),
        ("decl-space C 1", 3, "Kind.Other"), ("decl-num T 2", 4, "Serialization.Comment"),
        ("decl-check D 0", 3, "0"), ("decl-check D 0", 3, "1"),
        ("decl-num T 0", 3, "Kind.Unknown"), ("decl-num T 0", 4, "Serialization.Unknown"),
        ("decl-num T 0", 12, "EscapeTail.Unknown"), ("decl-num T 0", 9, "1"),
        ("decl-num T 3", 5, "1"), ("decl-check block", 5, "999"),
        ("decl-check block", 7, "0"), ("decl-check D 0", 3, "3"),
        ("decl-check D 0", 4, "-1"), ("decl-check D 0", 5, "0"),
        ("decl-check D 0", 6, "9"), ("decl-check D 0", 7, "00"),
        ("decl-check D 0", 11, "0"), ("decl-check D 0", 9, "6162"),
        ("decl-empty inline", 2, "-"), ("decl-null decode", 2, "61" * 7),
        ("decl-null part slash 0", 4, "_"), ("decl-bad split comma", 4, "9"),
        ("decl-bad first comma", 3, "0"),
    ):
        broken = change(sample, prefix, column, value)
        reject(prefix, catalog, broken, broken, broken)

    for number in (b"1.2x", b"1E2x"):
        inputs = change(catalog, "decl-num", 2, (number + b" 'open").hex())
        valid = change(sample, "decl-num T 0", 7, "3")
        run(root, inputs, valid, valid, valid)
        broken = change(valid, "decl-num T 0", 7, "1")
        reject("prefijo numérico truncado", inputs, broken, broken, broken)

    lines = sample.splitlines(keepends=True)
    for label, broken in (
        ("ausente", sample.removeprefix("@declarations\n")),
        ("vacía", "@declarations\n"), ("truncada", sample[:-9]), ("sin salto final", sample[:-1]),
        ("fila sobrante", sample + "extra\n"),
        ("desorden", "".join([lines[0], lines[2], lines[1], *lines[3:]])),
        ("separadores", sample.replace(" D 0 ", " D  0 ", 1)),
        ("cantidad", change(sample, "decl-space components", 3, "999999")),
    ):
        reject(label, direct=broken, mode="run")
        reject(label, compiled=broken, mode="build")
        reject(label, catalog, broken, broken, broken)
    if total != 80:
        raise SystemExit(f"Revisar las {total} copias negativas de etapa 9")
    print(f"Etapa 9, {total} copias inválidas rechazadas")


if __name__ == "__main__":
    base = Path(sys.argv[1])
    with tempfile.TemporaryDirectory(dir=base) as temporary:
        check(Path(temporary), (base / "declaration-sample-input").read_text(),
              (base / "declaration-sample-output").read_text())
