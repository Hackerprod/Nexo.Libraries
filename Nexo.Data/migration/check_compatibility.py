"""Verifica la renovación de bloqueos y qué directorios admiten el compilador anterior."""
import argparse
from pathlib import Path
import subprocess

from common import (BASE, DEST, HERE, RESULTS, REVISION, WORK, compiler, digest, files, git,
                    inventory, parse, read, require, same_record, save, scrub, setup, tree, utc)
from history import extract
from verify import stamp

PREVIOUS = {"examples/consumer": [("std.console", "WriteBytes"), ("std.console", "Flush")],
            "bench": [("std.fs", "Writer")]}
COMMANDS = [["nexo", "lock", "--check"], ["nexo", "lock"], ["nexo", "lock", "--check"]]
CHECK = ["nexo", "check", "--json"]


def verify(record, candidate):
    require(record["candidate"] == candidate and record["tree"] == tree(candidate), "Árbol")
    same_record(record["source"], files(HERE, ["check_compatibility.py"]), "Prueba")
    require(stamp(record["start"]) < stamp(record["end"]), "Fechas")
    for side in "AB":
        reference = read(HERE / "evidence/compiler" / (side + ".json"))
        same_record(record[side]["compiler"], reference["compiler"], "Compilador")
        for project in [".", *PREVIOUS]:
            result = record[side]["projects"][project]
            expected = PREVIOUS.get(project, []) if side == "A" else []
            same_record(result["cmd"], CHECK, "Comprobación del proyecto")
            same_record(result["status"], int(bool(expected)), "Estado de compilación")
            same_record([(x["code"], x["message"]) for x in result["diagnostics"]],
                        [("NX-E0101", f"`{name}` no tiene `{member}`") for name, member in expected],
                        "Diagnóstico")
    for project in PREVIOUS:
        row = record["locks"][project]
        old, new = (digest(git("show", f"{rev}:Nexo.Data/{project}/nexo.lock"))
                    for rev in (BASE, candidate))
        require(old != new, "No se actualizó el bloqueo")
        same_record(row["previous"], old, "Bloqueo previo")
        same_record(row["current"], new, "Bloqueo renovado")
        same_record([r["cmd"] for r in row["orders"]], COMMANDS, "Secuencia de bloqueo")
        same_record([r["status"] for r in row["orders"]], [1, 0, 0], "Rechazo y renovación")
        require("su código ha cambiado" in row["orders"][0]["stdout"], "Causa del rechazo")


def collect(candidate):
    setup()
    root = extract(candidate, WORK / "compatibility")
    report = dict(candidate=candidate, tree=tree(candidate), start=utc(),
                  source=files(HERE, ["check_compatibility.py"]), locks={})
    for side, revision in (("A", REVISION), ("B", DEST)):
        env, identity = compiler(revision)
        entries = {}
        report[side] = dict(compiler=identity, projects=entries)
        for project in [".", *PREVIOUS]:
            proc = subprocess.run(CHECK, cwd=root / project, env=env, timeout=60, capture_output=True)
            require(not proc.stderr, proc.stderr)
            entries[project] = dict(cmd=CHECK, status=proc.returncode, diagnostics=parse(proc.stdout))
    # Sobre la extracción privada del candidato se sustituye únicamente el bloqueo de cada consumidor.
    for project in PREVIOUS:
        folder = root / project
        path = folder / "nexo.lock"
        path.write_bytes(git("show", f"{BASE}:Nexo.Data/{project}/nexo.lock"))
        orders = []
        row = report["locks"][project] = dict(previous=digest(path.read_bytes()), orders=orders)
        for cmd in COMMANDS:
            proc = subprocess.run(cmd, cwd=folder, env=env, timeout=30, capture_output=True)
            orders.append(dict(cmd=cmd, status=proc.returncode, stdout=scrub(proc.stdout.decode()),
                               stderr=scrub(proc.stderr.decode())))
        row["current"] = digest(path.read_bytes())
    hashes = inventory(candidate)
    same_record(files(root, hashes), hashes, "Los archivos regenerados difieren del candidato")
    report["end"] = utc()
    verify(report, candidate)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--product", required=True)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        verify(read(args.check / "compatibility.json"), args.product)
    else:
        path = RESULTS / "compatibility.json"
        require(not path.exists(), "El control ya tiene resultados")
        save(path, collect(args.product))
