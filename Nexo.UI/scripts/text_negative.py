"""Fallar ante una retención de cada familia y ante observaciones incompletas."""
from pathlib import Path
import json
import subprocess
import sys

from text_memory import ROOT, analyse, build_probe, check, read_output

# Cada copia recibe una sola alteración. Los defectos de retención mantienen
# intacta la salida, incluida la longitud visible de todos los campos.
CHANGES = {
    "html": ("dom/html/entities.n", 'return if normalized then s else "".Concat(s);',
             "return s;", "parse-plain", "vínculo"),
    "source": ("selector/parser.n", "let source = compact.Prefix(s, end);",
               'var source = "";\n        edit source.Append(s.SliceBytes(0, end).Or(""));',
               "source", "vínculo"),
    "prefix": ("dom/names.n", "return compact.Prefix(source, end);",
               'return source.SliceBytes(0, end).Or("");', "update", "vínculo"),
    "manual": ("dom/names.n", "return source;", 'return "".Concat(source);', "same", "copia manual"),
    "value": ("declaration/block.n", "Declaration(key, compact.Part(source),",
              "Declaration(key, source,", "inline-both", "vínculo"),
    "mask": ("declaration/block.n", "if detached then name else compact.Part(name)",
             "name", "block-huge-key", "capacidad"),
    "original": ("declaration/block.n", "alternative = Some(compact.Part(raw.Value));",
                 "alternative = None;", "block-clean", "AssertEq"),
    "piece": ("declaration/components.n", 'result[i] = "".Concat(result[i]);',
              "result[i] = result[i];", "comma-large", "vínculo"),
    "piece-only": ("declaration/components.n", 'return Some(["".Concat(s)]);',
                   "return Some([s]);", "comma", "vínculo"),
    "piece-last": ("declaration/components.n", 'compact.Part(s.SliceBytes(start, s.ByteLen()).Or(""))',
                   's.SliceBytes(start, s.ByteLen()).Or("")', "slash-large", "vínculo"),
    "strip": ("declaration.n", "compact.Portion(priority.Value, source)",
              "priority.Value", "strip-bad", "vínculo"),
    "single": ("declaration.n", "compact.Portion(name, source)", "name", "single", "vínculo"),
    "decode": ("declaration.n", 'if detached then name else "".Concat(name)', "name", "decode", "vínculo"),
}


def changed_copy(dest, name, output):
    file, old, new, route, reason = CHANGES[name]
    parent = dest / name
    root = parent / "ui"
    for file_in in [ROOT / "nexo.toml", *ROOT.rglob("*.n")]:
        path = file_in.relative_to(ROOT)
        if path.parts[0] == "tests":
            continue
        file_out = root / path
        file_out.parent.mkdir(parents=True, exist_ok=True)
        file_out.write_bytes(file_in.read_bytes())
    source = (root / file).read_text()
    check(source.count(old) == 1, f"Revisar el control {name}")
    (root / file).write_text(source.replace(old, new))
    program = parent / "program"
    build_probe(root, program)
    obs = subprocess.run(["./observed"], cwd=program, capture_output=True)
    (program / "observed.out").write_bytes(obs.stdout)
    (program / "observed.err").write_bytes(obs.stderr)
    if name == "original":
        check(obs.returncode and b"AssertEq" in obs.stderr and b"None" in obs.stderr
              and b"Some" in obs.stderr, f"Se esperaba la pérdida del original, recibido {obs.stderr[-500:]}")
    else:
        obs.check_returncode()
        check(obs.stdout == output, f"{name} cambió la salida")
        report = program / "report.jsonl"
        try:
            analyse(obs.stdout, obs.stderr, report)
        except ValueError:
            bad = [json.loads(line) for line in report.read_text().splitlines()]
            check(len(bad) == 1527 and any(row["case"][0] == route and reason in row["issues"] for row in bad),
                  f"Falló por otra razón {name}")
        else:
            raise ValueError(f"Se aceptó {name}")
    print(f"Rechazo correcto {name}, {reason}", flush=True)


def reject(call, expected):
    try:
        call()
    except ValueError as error:
        check(expected in str(error), f"Motivo distinto de {expected}, {error}")
        print(f"Rechazo correcto {expected}", flush=True)
        return
    raise ValueError(f"Se aceptó {expected}")


def check_records(output, trace, target):
    lines = output.splitlines(keepends=True)
    pos = lines.index(b"T strip 23 true 1\n")
    end = lines.index(b"P 4\n", pos) + 1
    reject(lambda: read_output(b"".join(lines[:pos] + lines[end:])), "Salida incompleta")
    reject(lambda: read_output(b"".join(lines[:end] + lines[pos:])), "duplicado")
    reject(lambda: read_output(output[:-4]), "Falta el final")
    reject(lambda: analyse(output, trace.replace(b"F 1\n", b"F 0\n", 1), target), "liberación desconocida")
    reject(lambda: analyse(output, trace.replace(b"S 1 0 2 0 1048576 0", b"S 1 0 2 0 1 0", 1), target),
           "falta la capacidad de Replace")
    reject(lambda: analyse(output, trace + b"error\n", target), "Registros sobrantes")
    reject(lambda: analyse(output, trace.replace(b"P 4\n", b"", 1), target), "fase P 4")


if __name__ == "__main__":
    good, dest = [Path(p).resolve() for p in sys.argv[1:3]]
    dest.mkdir(parents=True, exist_ok=True)
    output = (good / "observed.out").read_bytes()
    check_records(output, (good / "observed.err").read_bytes(), dest / "bad.jsonl")
    for case in sys.argv[3:] or CHANGES:
        changed_copy(dest, case, output)
