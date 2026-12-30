"""Invariantes del candidato de Data que solo se pueden exigir tras decidir las sustituciones."""
import argparse
import ast
from copy import deepcopy
from pathlib import Path

from common import (BASE, DEST, HERE, digest, files, fingerprint, git, parse, read, require, same_record)
from verify import hash_record
from verify_results import resources_probe

CANDIDATE = "703e05f07d6b962d577e8cf5cb0ac57ea0eab628"
CHANGED = {"engine/plan.n", "engine/table.n", "engine/writer.n", "bench/main.n", "bench/nexo.lock",
           "examples/consumer/main.n", "examples/consumer/nexo.lock"}
TRUST = {
    "library": (set(), set()),
    "example": ({"std.console.RawWrite"}, {"std.console.RawWriteBytes", "std.console.RawFlush"}),
    "bench": (set(), {"std.prelude.ListTry"}),
    "adapter": (set(), set()),
}
RESERVE = b"edit self.integers.Reserve(if room < 256 then room else 256);"


def differences(a, b):
    return {k for k in set(a) | set(b) if k not in a or k not in b or a[k] != b[k]}


def compare(a, b):
    require(a["package"] == BASE and b["package"] == CANDIDATE, "Pares de Data")
    require(a["compiler"]["revision"] == DEST, "Revisión")
    same_record(a["compiler"], b["compiler"], "Compiladores distintos")
    changed = {k for k in differences(a["files"], b["files"]) if not k.startswith("docs/")}
    require(changed == CHANGED, "Cambios adicionales")
    same_record(a["api"], b["api"], "API pública")
    require(differences(a["generated"], b["generated"]) == {"adapter/nexo.lock"}, "Adaptador")
    # El SHA del segundo ejecutable cambia por la ruta. Solo se mide el control de A.
    for build in (a,b):
        hash_record(build["executables"]["mixed-build/original"])
    same_record(a["executables"]["mixed-build/original"]["bytes"],
                b["executables"]["mixed-build/original"]["bytes"], "Tamaño del control")
    for key, (removed, added) in TRUST.items():
        left, right = (record["projects"][key] for record in (a, b))
        same_record(left["doc"], right["doc"], "Documentación de " + key)
        same_record(left["modules"], right["modules"], "Módulos de " + key)
        old, new = left["symbols"], right["symbols"]
        require(set(old) - set(new) == removed and set(new) - set(old) == added, "Confianza en " + key)
        require(differences(old, new) == removed | added, "Firma modificada en " + key)
    for build in (a, b):
        functions = build["projects"]["library"]["functions"]
        for row in functions:
            if row[0] not in {"engine.plan.CompareText", "engine.plan.Accept", "engine.writer.Check",
                              "engine.plan.Distinct", "engine.table.Column.Matches"}:
                continue
            present = build["package"] == CANDIDATE
            if row[0] == "engine.plan.Distinct":
                alloc = present
            elif row[0] == "engine.table.Column.Matches":
                alloc = not present
            else:
                require(present, row[0])
                alloc = False
            require(row[1] == ("maybe" if alloc else "never") and
                    ("no_alloc" in row[3]) != alloc, row[0])


def resources(row, group, template, work):
    r = row["resources"]
    # Se conserva el lector completo. También se aplica al candidato la prueba literal de 0.1.0.
    resources_probe(r)
    for item in r["fields"]:
        require("direct" not in item and type(item["to_text"]) is int and
                type(item["lists_including_copies"]) is int, "Materialización de CSV")
    first, second, *compiled = row["commands"]
    same_record(first["cmd"], ["$PY", "-B", "tests/resources.py"], "Prueba de capacidad")
    same_record(second["cmd"], ["$PY", "-B", "tests/reserve.py"], "Prueba de reserva")
    same_record(parse(first["stdout"]), r, "Registro de capacidad distinto del impreso")
    same_record(ast.literal_eval(second["stdout"]), {k: v["median_ns"] for k, v in row["reserve"].items()},
                "Medianas de reserva")
    for cmd, flag in zip(compiled, ("with", "without"), strict=True):
        require(cmd["cwd"] == "out/reserve/" + flag, "Directorio de agregado")
        same_record(cmd["cmd"], ["nexo", "build", "--no-hot", "aggregate.n", "-o", "aggregate"],
                    "Compilación de agregado")
        target = row["binaries"][flag]
        hash_record(target["aggregate"])
        same_record(target["aggregate.n"], digest(template), "Fuente de agregado")
        expected = group if flag == "with" else group.replace(RESERVE, b"")
        same_record(target["engine/groups.n"], digest(expected), "Variante de reserva")
        if work:
            same_record(files(work / row["side"] / cmd["cwd"], target), target, "Agregado local")
    if work:
        costs = work / row["side"] / "out/resources/costs.txt"
        require(fingerprint([costs])["sha256"] == r["costs_sha256"], "Costes de la biblioteca")


def reject(check, name):
    try:
        check()
    except ValueError:
        return
    raise AssertionError("Alteración aceptada en " + name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=HERE / "evidence")
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    folder = args.folder / "implementation"
    a, b = [read(folder / (name + ".json")) for name in "AB"]
    compare(a, b)
    controls = 0
    for path in (folder / "matrix").glob("*-integrated.*.json"):
        case = read(path)
        if case["state"] == "valid":
            for sample in case["samples"]:
                if sample["side"] == "O":
                    same_record(sample["executable"], a["executables"]["mixed-build/original"], "Control O")
                    controls += 1
    require(controls == 36, "Se necesita un único control por vuelta en M")
    group = git("show", f"{BASE}:Nexo.Data/engine/groups.n")
    require(group.count(RESERVE) == 1, "Reserva entera")
    template = b"use data;\n" + (HERE / "aggregate.n.in").read_bytes()
    for side in "AB":
        record = read(folder / ("resources-" + side + ".json"))
        resources(record, group, template, args.work)
    for path, value in [
        (("files", "engine/csv.n"), a["files"]["engine/sort.n"]),
        (("projects", "library", "symbols", "std.fake"), []),
        (("executables", "mixed-build/original", "bytes"), 1),
        (("generated", "adapter/main.n", "sha256"), "0"*64),
    ]:
        bad = deepcopy(b)
        dest = bad
        for part in path[:-1]:
            dest = dest[part]
        dest[path[-1]] = value
        reject(lambda: compare(a, bad), str(path))
    for tag in ("direct", "capacity", "reserve", "program", "median"):
        bad = deepcopy(record)
        if tag == "direct":
            bad["resources"]["fields"][0].update(to_text=0, direct=1)
        elif tag == "capacity":
            bad["resources"]["fields"][0]["growth"][2] += 1
        elif tag == "reserve":
            bad["binaries"]["with"]["engine/groups.n"] = bad["binaries"]["without"]["engine/groups.n"]
        elif tag == "program":
            bad["binaries"]["without"]["aggregate.n"]["sha256"] = "a"*64
        else:
            bad["reserve"]["256"]["median_ns"]["without"] = -1
        reject(lambda: resources(bad, group, template, None), tag)
    print("Árboles, confianza, capacidad y fuentes de los agregados comprobados. Nueve alteraciones rechazadas.")


if __name__ == "__main__":
    main()
