"""Errores de transporte, de lectura y de resultados con causas independientes."""
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import tempfile

import cascade_compare as schema
import cascade_transport as transport
from compare import Comparison
from media_negative import VALID as MEDIA, ANSWER as RESPONSE, SEAM, VARIABLE, alter, TESTS
from variable_compare import check_section

# Muestra con UTF-8 multibyte, atributo, pseudo, contenido, saldo, versión inválida
# y lectura de datos conservados. Es la misma para los tres lectores.
VALID = """0 0 C small 14
0 1 D 0 3c626f64793e3c6469762069643d27706172656e74273e3c6469762069643d277461726765742720636c6173733d27612062273e3c7370616e2069643d276368696c64273e3c2f7370616e3e3c2f6469763e3c6469762069643d27736962273e3c2f6469763e3c2f6469763e3c2f626f64793e
0 2 B 0 0 746172676574
0 3 E 0 4089000000000000 4082c00000000000 3ff0000000000000 4030000000000000 0 0 0
0 4 A 0 0 7374796c65 2d2d696e6c696e653a3331
0 5 G 0 1 1 -1 6469762c6469763a3a6265666f7265 2d2dc3a13ac3a93b2d2d783ae4b8ade696873b636f6e74656e743a766172282d2d7829
0 6 V 0 0
0 7 Q 0 0 0 0 0 0
0 8 Q 1 0 0 0 1 0
0 9 K 0 1 -1 32 65536 1048576
0 10 T 0 2d2d78 766172282d2d782c37707829 32 65536 1048576
0 11 R 0
0 12 G 1 2 1 -1 2e61 2d2d7a3a31
0 13 V 1 0 1
0 14 L nul 1
"""
ANSWER = """0 0 C small 14
0 1 D
0 2 B -
0 3 E
0 4 A
0 5 G 2 3 3
0 6 V ok - -
0 7 Q ok 0 3 0
0 7 W 0 2d2dc3a1 0 0 1 0 1 0 0 4 7 c3a9 - 0 1 0 0 1 1
0 7 W 1 2d2d78 1 0 1 0 1 1 8 11 18 e4b8ade69687 - 0 1 0 0 1 1
0 7 W 2 2d2d696e6c696e65 0 0 1 0 1 0 0 8 11 3331 - 1 2 1 0 0 2147483647
0 8 Q ok 1 2 1
0 8 W 0 2d2dc3a1 0 0 1 0 1 0 0 4 7 c3a9 - 0 1 0 0 2 1
0 8 W 1 2d2d78 1 0 1 0 1 1 8 11 18 e4b8ade69687 - 0 1 0 0 2 1
0 8 W -1 636f6e74656e74 2 0 0 1 1 2 19 26 35 766172282d2d7829 - 0 1 0 0 2 1
0 9 K 2 V 0 e4b8ade69687 1048145
0 10 T 0 0 e4b8ade69687 1048451 0 e4b8ade69687 1048451 0 e4b8ade69687 1048121
0 10 T 1 0 e4b8ade69687 1048451 0 e4b8ade69687 1048451 0 e4b8ade69687 1048121
0 11 R ok 0 3 0
0 11 W 0 2d2dc3a1 0 0 1 0 1 0 0 4 7 c3a9 - 0 1 0 0 1 1
0 11 W 1 2d2d78 1 0 1 0 1 1 8 11 18 e4b8ade69687 - 0 1 0 0 1 1
0 11 W 2 2d2d696e6c696e65 0 0 1 0 1 0 0 8 11 3331 - 1 2 1 0 0 2147483647
0 12 G 1 1 1
0 13 V repeat 1 -
0 14 L nul 1 ok 1 0 0 3 5 1 -
"""
HEADER = "@cascade\n"
SAMPLE = HEADER + ANSWER


def malformed():
    # El número de operación permite distinguir el fallo previsto de uno anterior.
    trials = [(0, 0, ""), (1, 0, VALID+VALID), (1, 0, VALID+HEADER),
              (0, 14, VALID.rsplit("\n", 2)[0]+"\n"), (0, 7, VALID.replace("7 Q", "7  Q"))]

    def change(i, column, value):
        lines = VALID.splitlines(keepends=True)
        fields = lines[i].split()
        if fields[column] == value:
            raise SystemExit("Cambio de catálogo idéntico")
        fields[column] = value
        lines[i] = " ".join(fields)+"\n"
        trials.append((0, i, "".join(lines)))

    for args in [(0, 3, "Z"), (0, 3, "a"*65), (0, 4, "0"), (0, 4, "12001"), (0, 4, "014"),
                 (1, 0, "1"), (1, 1, "2"), (1, 3, "1"), (2, 4, "2"), (3, 3, "1"),
                 (4, 3, "1"), (4, 4, "-1"), (5, 3, "1"), (5, 4, "3"), (5, 6, "3"),
                 (6, 3, "2"), (6, 4, "1"), (7, 4, "1"), (7, 5, "1"), (7, 6, "1"),
                 (7, 7, "3"), (7, 8, "-1"), (8, 3, "0"), (9, 3, "1"), (9, 4, "2"),
                 (9, 5, "0"), (10, 3, "1"), (11, 3, "-1"), (12, 3, "0"), (13, 3, "0"),
                 (14, 2, "U"), (14, 3, "anything")]:
        change(*args)
    for bits in ("7ff8000000000001", "fff8000000000000", "7ff0000000000001", "3ff0000000000001",
                 "3ff000000000000A", "0000000000000001", "7fefffffffffffff", "0", "1"*17):
        change(3, 4, bits)
    for text in ("4A", "d", "c2", "80", "ff", "c080", "eda080", "f4908080", "61"*65538):
        change(10, 4, text)
    for n in ("+1", "01", "-0", "2147483648", "-2147483649", "1e2"):
        change(5, 5, n)
    for n in ("18446744073709551616", "-1", "1.1", "+1", "00", "0"*40):
        change(10, 8, n)
    for recipe in ("nul 2", "cross 33", "bytes 16777218", "segments 65538", "groups 20001",
                   "branches 10001", "true 9999", "first 5001", "chain 10001", "retained 16777217",
                   "expanded-box 32769", "expanded-bytes 16777217", "both 16777216"):
        trials.append((0, 14, VALID.replace("nul 1", recipe)))
    for op in ("P 0 0 0 3 0 0 0 0 0", "P 0 0 0 0 2147483648 0 0 0 0", "F 0", "M",
               "F"+" 0"*33, "Z 0 0", "Y 0 2", "J 0 0 1 1", "S 0 0 2", "Q 2 1 0 0 0 0"):
        trials.append((0, 14, VALID.replace("L nul 1", op)))
    if len({s for _, _, s in trials}) != len(trials):
        raise SystemExit("Catálogos de cascada duplicados")
    return trials


def readers(reference, binary):
    direct = ["nexo", "run", "--no-hot", "main.n", "--"]
    trials = malformed()
    for name, cmd in [("original", [reference]), ("run", direct+["--cascade"]), ("build", [binary, "--cascade"])]:
        for i, (sid, ordinal, source) in enumerate([(0, 0, VALID), *trials]):
            p = subprocess.run(cmd, cwd=TESTS, input=source.encode(), capture_output=True)
            if i == 0:
                ok = not p.returncode and p.stdout == ANSWER.encode() and not p.stderr
            elif name == "original":
                ok = p.returncode == 1 and p.stderr.startswith(f"Cascada {sid} {ordinal}: ".encode())
            else:
                ok = p.returncode == 1 and p.stderr == b"error: 12\n"
                if ordinal:
                    # Parsear mal una línea o agotar la entrada impide llegar a Step.
                    row = source.splitlines()[ordinal:ordinal+1]
                    if row and row[0].startswith(f"{sid} {ordinal} ") and "  " not in row[0]:
                        op = row[0].split()[2]
                        ok = ok and p.stdout.endswith(f"Cascada {sid} {ordinal} {op}\n".encode())
            if not ok:
                raise SystemExit(f"Lector {name} caso {i} en {sid} {ordinal}, estado {p.returncode}, "
                                 f"{p.stderr[:200]!r}, {p.stdout[-150:]!r}")
        print(f"Etapa 12, lector {name}, {len(trials)} catálogos inválidos rechazados")
    combined = MEDIA + HEADER + VALID
    errors = [(11, ""), (11, HEADER+VALID), (11, MEDIA), (11, MEDIA+VALID),
              (11, MEDIA+MEDIA+HEADER+VALID), (11, MEDIA.replace("L 1", "L 0")+HEADER+VALID),
              (11, combined.replace(HEADER, "@media\n")), (11, combined.replace(HEADER, "@cascade \n")),
              (12, MEDIA+HEADER), (12, MEDIA+HEADER+HEADER+VALID), (12, combined+HEADER),
              (12, combined+VALID), (12, combined.rsplit("\n", 2)[0]+"\n")]
    for name, cmd in [("run", direct), ("build", [binary])]:
        for code, source in [(0, combined), *errors]:
            p = subprocess.run(cmd+["--media-cascade"], cwd=TESTS, input=source.encode(), capture_output=True)
            if code:
                ok = p.returncode == 1 and p.stderr == f"error: {code}\n".encode()
            else:
                ok = not p.returncode and not p.stderr and p.stdout == (RESPONSE+ANSWER).encode()
            if not ok:
                raise SystemExit(f"Frontera {name}, estado {p.returncode}, {p.stderr!r}, {source[:110]!r}")
        print(f"Etapa 12, lector {name}, 1 empalme correcto y {len(errors)} inválidos rechazados")


def verify(root, catalog, *results):
    for name, text in zip(("cascade-input", "expected", "run", "build"), (catalog, *results), strict=True):
        (root/name).write_bytes(text.encode())
    with ExitStack() as files:
        c = Comparison(root, files)
        schema.compare(c, complete=False)
        c.finish()


def outputs(base, root):
    count = 0

    def reject(prefix, action, *args):
        nonlocal count
        try:
            action(*args)
        except SystemExit as e:
            if not str(e.code).startswith(prefix):
                raise
            count += 1
            return
        raise SystemExit(f"Control {count}, se esperaba {prefix}")

    # Comparar primero la muestra sin cambios y verificar el tramo real de la serie.
    check_section(base, combined=True, cascade=True)
    verify(root, VALID, SAMPLE, SAMPLE, SAMPLE)
    for _, _, bad in malformed():
        reject(("Esquema de cascada incorrecto,", "etapa 12, run,"), verify, root, bad, SAMPLE, SAMPLE, SAMPLE)

    # Daños independientes de los tres lectores. La validación sucede antes de ReadLine.
    for original, test in [(VALID, lambda p: list(transport.catalog(p))), (ANSWER, transport.output)]:
        path = root/"bytes"
        path.write_bytes(original.encode())
        test(path)
        for reason, bad in [("falta LF", original[:-1]), ("CR", original.replace("\n", "\r\n")),
                            ("BOM", "\ufeff"+original)]:
            path.write_bytes(bad.encode())
            reject("Transporte de cascada, "+reason, test, path)

    rows = SAMPLE.splitlines(keepends=True)
    structural = ["", HEADER, ANSWER, HEADER+SAMPLE, SAMPLE+rows[-1], SAMPLE[:-1], SAMPLE[:74],
                  SAMPLE.replace(HEADER, "@cascade\r\n"), "".join(rows[:7]+rows[8:]),
                  "".join(rows[:7]+rows[8:9]+rows[7:8]+rows[9:]),
                  SAMPLE.replace("V repeat 1 -\n", "V repeat 1 -\n"+rows[9])]
    changes = [
        ("0 5 G", 4, "4"), ("0 6 V", 4, "0"), ("0 7 Q", 3, "none"),
        ("0 7 Q", 5, "9999999999999999999"), ("0 7 Q", 6, "1"),
        ("0 7 W 0", 11, "3"), ("0 7 W 0", 12, "3"), ("0 7 W 0", 13, "6"),
        ("0 7 W 1", 4, "2d2dc3a1"), ("0 7 W 1", 5, "3"), ("0 7 W 1", 10, "3"),
        ("0 7 W 1", 21, "2"), ("0 7 W 1", 17, "2"), ("0 7 W 1", 19, "-1"),
        ("0 7 W 1", 14, "e4b8ade6968"), ("0 7 W 1", 14, "ff"), ("0 7 W 1", 4, "2d2d"),
        ("0 7 W 2", 21, "9"), ("0 7 W 2", 18, "0"), ("0 7 W 2", 17, "0"),
        ("0 8 W 0", 16, "1"), ("0 8 W -1", 7, "1"), ("0 8 W -1", 4, "2d2d78"),
        ("0 9 K", 3, "3"), ("0 9 K", 4, "L"), ("0 9 K", 5, "2"),
        ("0 10 T 0", 3, "1"), ("0 10 T 0", 4, "1"), ("0 10 T 0", 7, "-"),
        ("0 10 T 1", 9, "18446744073709551616"), ("0 10 T 1", 12, "1048577"),
        ("0 11 W 0", 14, "20"), ("0 13 V", 3, "ok"), ("0 13 V", 5, "1"),
        ("0 14 L", 4, "0")]
    for bad in structural + [alter(SAMPLE, *fault) for fault in changes]:
        for mode in ("run", "build"):
            reject(f"etapa 12, {mode},", verify, root, VALID, SAMPLE,
                   bad if mode == "run" else SAMPLE, bad if mode == "build" else SAMPLE)
        reject(("Esquema de cascada incorrecto,", "etapa 12, run,") if bad in structural
               else "Esquema de cascada incorrecto,", verify, root, VALID, bad, bad, bad)
    (root/"variables-input").write_text(VARIABLE)
    (root/"media-input").write_text(MEDIA)
    (root/"cascade-input").write_text(VALID)
    full = "@variables\n"+SEAM+HEADER+VALID
    (root/"input").write_text(full)
    check_section(root, True, True)
    for bad in [full.replace(HEADER, ""), full.replace(HEADER, HEADER*2), full+HEADER,
                full[:-len(VALID)], full[:-1], full.replace(HEADER, "@media\n"), HEADER+full]:
        (root/"input").write_text(bad)
        reject(("Falta @cascade", "La sección @cascade", "@cascade antes de"), check_section, root, True, True)
    print(f"Etapa 12, {count} copias inválidas rechazadas")


if __name__ == "__main__":
    if sys.argv[1] == "--readers":
        readers(*(str(Path(p).resolve()) for p in sys.argv[2:]))
    else:
        base = Path(sys.argv[1])
        with tempfile.TemporaryDirectory(dir=base) as temp:
            outputs(base, Path(temp))
