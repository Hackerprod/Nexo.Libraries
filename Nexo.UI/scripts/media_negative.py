"""Fallos aislados y compartidos. Un aborto o un error interno nunca es un rechazo válido."""
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import Comparison
import media_compare as schema
from variable_compare import check_section

TESTS = Path(__file__).resolve().parents[1] / "tests"
VALID = ("m-one S 1 1 1 Q\n"
         "m-one E 0 4089000000000000 4082c00000000000 3ff0000000000000 4030000000000000 0 0 0\n"
         "m-one Q 0 616c6c\nm-one L 1 not 0 - 1\n")
ANSWER = ("m-one S 1 1 1 Q\nm-one Q 0 3 1 1 0 3 0\nm-one M 0 0 T 1 0\n"
          "m-one L 1 not 0 - 1\nm-one M 1 0 F 0 1\n")
VARIABLE = "bad 0 B 1\nbad 1 Q 0 N _ 32 65536 18446744073709551615\n"
TERMINAL = "bad 1 Q 0 N - 18446744073709551615 1 V _ 0 18446744073709551609\n"
SEAM = VARIABLE + "@media\n" + VALID


def malformed():
    trials = ["", VALID + VALID, VALID.replace("m-one", "bad"), VALID.replace("m-one", "m-aa_"),
              VALID.replace("m-one", "m-" + "x"*47), VALID.replace(" S ", "  S "),
              VALID.replace("m-one Q", "m-other Q"), VALID.replace("Q 0", "Q 1"),
              VALID.replace("E 0", "E 00"), VALID.replace("L 1", "L 2"),
              VALID.replace("not 0", "not 1"), VALID.replace("not 0", "not -1"),
              VALID.replace("not 0 -", "and 0 1"), VALID.replace("not 0 -", "or 0 -"),
              VALID.replace("not 0 -", "bogus 0 -"), VALID.replace("not 0 - 1", "not 0 - 10001"),
              VALID.replace("S 1 1 1", "S 1 0 1"), VALID.replace("S 1 1 1", "S 0 1 1"),
              VALID.replace("S 1 1 1", "S 1 33 1"), VALID.replace("S 1 1 1", "S 97 1 1"),
              VALID.replace("S 1 1 1", "S 1 1 49"), VALID.replace("S 1", "S " + "9"*35),
              VALID.replace(" S ", " E "), VALID.rsplit("\n", 2)[0] + "\n", VALID + "@media\n"]
    for value in ("2147483648", "-2147483649", "-0", "+1", "01", "1e2"):
        trials.append(VALID.replace(" 0 0 0\n", f" {value} 0 0\n"))
    for bits in ("408900000000000", "40890000000000000", "408900000000000g", "400000000000000B",
                 "7ff8000000000001", "fff8000000000000", "7ff0000000000001",
                 "7fefffffffffffff", "0000000000000001", "3ff0000000000001"):
        trials.append(VALID.replace("4089000000000000", bits))
    for value in ("616C6c", "1g", "a", "80", "c080", "eda080", "f4908080", "c2", "61"*65538,
                  "and 10001", "or 0", "wrong 20000", "tail 16777218", "space -1", "multi 65538",
                  "ascii-r 65536", "name 2147483648", "deep 010000", "fold 99999999999999999999"):
        trials.append(VALID.replace("616c6c", value))
    trials += [VALID.replace("1 1 1 Q", "1 2 1 Q").replace("Q 0 616c6c", "Q 0 and 10000\nm-one Q 1 or 20000")
               .replace("L 1", "L 2"), VALID.replace("616c6c", "space 16777217").replace("not 0", "not 1")]
    if len(set(trials)) != len(trials):
        raise SystemExit("Controles de entrada duplicados")
    return trials


def readers(reference, binary):
    direct = ["nexo", "run", "--no-hot", "main.n", "--"]
    programs = [("original", [reference]), ("run", direct + ["--media"]), ("build", [binary, "--media"])]
    trials = malformed()
    for label, cmd in programs:
        for i, source in enumerate([VALID, *trials]):
            run = subprocess.run(cmd, cwd=TESTS, input=source.encode(), capture_output=True)
            if not i:
                ok = not run.returncode and run.stdout == ANSWER.encode() and not run.stderr
            elif label == "original":
                ok = run.returncode == 2 and run.stderr.startswith(b"Medios: ")
            else:
                ok = run.returncode == 1 and run.stderr == b"error: 11\n"
            if not ok:
                raise SystemExit(f"Respuesta inesperada de {label} en el control {i}, "
                                 f"estado {run.returncode}, {run.stderr[:200]!r}")
        print(f"Etapa 11, lector {label}, {len(trials)} catálogos inválidos rechazados")
    errors = [
        ("--variables", "", 1), ("--variables", SEAM, 1), ("--variables", VARIABLE + "@media\n", 1),
        ("--variables", VARIABLE.splitlines()[0]+"\n", 1), ("--variables", VARIABLE + VALID, 1),
        ("--variables-media", "@media\n" + VALID, 1), ("--variables-media", VARIABLE, 1),
        ("--variables-media", VARIABLE + "@media\n", 11), ("--variables-media", VARIABLE + VALID, 1),
        ("--variables-media", VARIABLE + "@media\n@media\n" + VALID, 11),
        ("--variables-media", VARIABLE.splitlines()[0] + "\n@media\n" + VALID, 1),
        ("--variables-media", SEAM + "@media\n", 11)]
    for label, cmd in [("run", direct), ("build", [binary])]:
        for mode, source, output in [("--variables", VARIABLE, VARIABLE + TERMINAL),
                                     ("--variables-media", SEAM, VARIABLE + TERMINAL + ANSWER), *errors]:
            run = subprocess.run(cmd + [mode], cwd=TESTS, input=source.encode(), capture_output=True)
            if isinstance(output, int):
                ok = run.returncode == 1 and run.stderr == f"error: {output}\n".encode()
            else:
                ok = not run.returncode and run.stdout == output.encode() and not run.stderr
            if not ok:
                raise SystemExit(f"Empalme {label} {mode}, respuesta inesperada {run.stderr!r} con {source!r}")
        print(f"Etapa 11, lector {label}, 2 empalmes correctos y {len(errors)} inválidos rechazados")


def verify(root, catalog, oracle, run, build):
    for key, value in zip(("media-input", "expected", "run", "build"), (catalog, oracle, run, build)):
        (root/key).write_bytes(value.encode())
    with ExitStack() as files:
        c = Comparison(root, files)
        schema.compare(c, complete=False)
        c.finish()


def alter(source, start, column, value):
    rows = source.splitlines(keepends=True)
    i, = [i for i, line in enumerate(rows) if line.startswith(start + " ")]
    fields = rows[i].split()
    if fields[column] == value:
        raise SystemExit(f"Control idéntico en {start}")
    fields[column] = value
    rows[i] = " ".join(fields) + "\n"
    return "".join(rows)


def outputs(base, root):
    def select(name):
        with (base/name).open() as f:
            return "".join(r for r in f if r.startswith(("m-control ", "m-inherit-", "m-fixture-0 ")))
    inputs = select("media-input")
    sample = "@media\n" + select("expected")
    verify(root, inputs, sample, sample, sample)
    total = 0

    def reject(prefix, *args):
        nonlocal total
        try:
            verify(root, *args)
        except SystemExit as error:
            if not str(error.code).startswith(prefix):
                raise
            total += 1
        else:
            raise SystemExit(f"El control {total} no falló con {prefix!r}")

    for text in [*malformed(), VALID[:-1], VALID.replace("\n", "\r\n")]:
        list_of_inputs = root / "media-input"
        list_of_inputs.write_bytes(text.encode())
        try:
            list(schema.catalog(list_of_inputs))
        except SystemExit as error:
            if not str(error.code).startswith("Etapa 11, catálogo inválido"):
                raise
            total += 1
        else:
            raise SystemExit(f"Catálogo aceptado {text[:200]!r}")
    lines = sample.splitlines(keepends=True)
    malformed_rows = ["", "@media\n", "".join(lines[1:]), sample + lines[-1], sample[:-1],
                      sample.replace("@media\n", "@media\r\n"), "@media\n"+sample, sample[:100],
                      "".join(lines[:2] + lines[3:]), "".join(lines[:3] + lines[4:5] + lines[3:4] + lines[5:])]
    for (_, label, node), changes in schema.CONTROLS.items():
        for _, column, value in changes:
            malformed_rows.append(alter(sample, label+" "+node, column, value))
    for mode in ("run", "build"):
        for bad in malformed_rows:
            reject(f"etapa 11, {mode},", inputs, sample, bad if mode == "run" else sample,
                   sample if mode == "run" else bad)

    # La igualdad de bytes no basta para la referencia. Verificar dependencias.
    shared = [
        ("m-control Q 0", 3, "045"), ("m-control Q 0", 4, "2"), ("m-control Q 0", 6, "0"),
        ("m-control Q 0", 7, "0"), ("m-control Q 0", 8, "48"), ("m-control Q 0", 8, "9"*30),
        ("m-control Q 4", 4, "1"), ("m-control Q 4", 5, "1"), ("m-control Q 4", 6, "1"),
        ("m-control Q 4", 7, "6"), ("m-control Q 4", 3, "8"),
        ("m-control D 0 0", 4, "AUIMED001"), ("m-control D 0 0", 5, "00"), ("m-control D 0 0", 6, "79"),
        ("m-control D 0 1", 5, "FF"), ("m-control D 0 1", 6, "ff"), ("m-control D 0 1", 7, "6a"),
        ("m-control M 0 0", 6, "1"), ("m-control M 0 0", 4, "U"), ("m-control M 0 0", 5, "0"),
        ("m-control L 6", 4, "6"), ("m-control M 2 0", 3, "1"),
        ("m-inherit-1 V 1 1 N", 5, "0"), ("m-inherit-1 V 1 1 N", 6, "0"),
        ("m-inherit-1 I 1 1 N cv", 6, "0"), ("m-inherit-1 I 1 1 N cv", 9, "0"),
        ("m-inherit-1 I 1 1 B cv", 4, "N"), ("m-inherit-1 I 1 1 N ar", 8, "_"),
        ("m-inherit-1 I 3 1 N ra", 9, "0"), ("m-inherit-2 I 1 1 N av", 6, "0"),
        ("m-inherit-3 I 1 1 B pv", 7, "W"), ("m-inherit-4 I 1 1 N ra", 7, "I"),
        ("m-fixture-0 A 6 1", 4, "0"), ("m-fixture-0 A 1 0", 6, "10"),
    ]
    faults = [alter(sample, *fault) for fault in shared]
    faults += [sample.replace("m-control M 1 2 T 1 0", "m-control M 1 2 F 0 1"),
               sample.replace("m-control M 6 1 F 0 1", "m-control M 6 1 U 0 0")]
    for bad in faults:
        reject("Esquema de medios inválido,", inputs, bad, bad, bad)
    for bad in malformed_rows[:10]:
        reject(("etapa 11,", "Esquema de medios inválido,"), inputs, bad, bad, bad)

    (root/"variables-input").write_text(VARIABLE)
    (root/"media-input").write_text(VALID)
    complete = "@variables\n" + SEAM
    (root/"input").write_text(complete)
    check_section(root, combined=True)
    for bad in [SEAM, "@variables\n@media\n"+VALID, "@media\n"+complete, complete.replace("@media\n", ""),
                complete.replace("@media\n", "@media\n@media\n"), complete.replace("@media\n", "@variables\n"),
                complete.replace("@variables\n", "@variables\n@variables\n"), complete[:-1], complete[:-len(VALID)],
                complete.replace("\n@media", "@media"), complete + "@variables\n", complete.replace("@media\n", "@media\r\n")]:
        (root/"input").write_text(bad)
        try:
            check_section(root, combined=True)
        except SystemExit as error:
            if "@" not in str(error.code):
                raise
            total += 1
        else:
            raise SystemExit("Empalme inválido aceptado")
    print(f"Etapa 11, {total} copias inválidas rechazadas")


if __name__ == "__main__":
    if sys.argv[1] == "--readers":
        readers(*(str(Path(arg).resolve()) for arg in sys.argv[2:]))
    else:
        base = Path(sys.argv[1])
        with tempfile.TemporaryDirectory(dir=base) as temporary:
            outputs(base, Path(temporary))
