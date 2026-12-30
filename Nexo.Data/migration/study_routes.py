"""Valida la ruta sin materialización en una copia de la variante aislada direct."""
import argparse
import importlib.util
import math
import os
from pathlib import Path
import subprocess

from common import (BASE, DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, git, parse,
                    read, require, same_record, save, setup, utc)
from history import extract
from study_verify import patched
from verify import hash_record, stamp
from verify_results import integer

PATCHES = {
    "studies/direct.diff": ["engine/csv.n"],
    "study_routes.diff": ["tests/internal.n.in", "tests/resources.py"],
}


def sources():
    out = {}
    for patch, names in PATCHES.items():
        raw = {name: git("show", f"{BASE}:Nexo.Data/{name}") for name in names}
        out.update(patched(raw, (HERE / patch).read_bytes()))
    return out


def meanings(raw, traced):
    rows = raw.splitlines()
    if not traced:
        return [line.decode() for line in rows]
    pairs = zip(rows[::2], rows[1::2], strict=True)
    return {name.decode(): [parse(seq)[i] for i in (2, 9, 14, 15, 16)] for name, seq in pairs}


def verify(folder, report):
    trial = read(folder / "studies/checks/direct.json")
    same_record(report["compiler"], trial["compiler"], "Compilador")
    require(stamp(report["start"]) < stamp(report["end"]), "Cronología")
    same_record(report["source"], sources(), "Código de la sonda")
    same_record(report["source"]["engine/csv.n"], trial["after"]["engine/csv.n"], "Lector")
    same_record(report["tools"], files(HERE, ["study_routes.py", *PATCHES]), "Instrumentación")
    for name in ("probe-normal", "probe-traced"):
        hash_record(report["executables"][name])
    expected = {"plain": [3, 0, 1, 0, 0], "escaped": [6, 1, 0, 0, 1],
                "invalid": [1, 0, 1, 0, 0], "escaped-invalid": [6, 1, 0, 6, 0]}
    for mode in ("run", "exe"):
        same_record(report["samples"][mode], dict(normal=list(expected), traced=expected), mode)
    keys = ["validation", "to_text", "direct", "revalidation", "materialized"]
    same_record(report["routes"], {name: dict(zip(keys, values)) for name, values in expected.items()},
                "Rutas de control")
    last = None
    for entry, n in zip(report["fields"], (65536, 131072, 262144, 524288, 1048576), strict=True):
        c = entry["meter"]
        require(entry["size"] == n and len(c) == 17 and all(integer(i) for i in c), n)
        same_record(c[:4], ([n+3, n+2, n+2, 1] if n == 1048576 else [n+1, n, n, n]), n)
        require(c[9] == c[15] == c[16] == 0 and c[14] == 1 and c[13] == 8, "Conversiones o listas")
        require(sum(c[4:9]+c[10:13]) <= 4+4*math.ceil(math.log2(n+1)), "Ampliaciones")
        if last:
            require(all(a <= 2.1*b for a, b in zip(c[:4], last)), "Crecimiento")
        last = c[:4]


def collect():
    setup()
    require(not (RESULTS / "routes.json").exists(), "Ya hay resultados")
    env, identity = compiler(DEST)
    start = utc()
    root = WORK / "reading"
    project = extract(BASE, root)
    for patch in PATCHES:
        subprocess.run(["patch", "-p1", "--batch", "--forward", "--fuzz=0"], cwd=project, check=True,
                       input=(HERE / patch).read_bytes())
    report = dict(start=start, compiler=identity, source=files(project, sources()),
                  tools=files(HERE, ["study_routes.py", *PATCHES]), samples={"exe": {}, "run": {}})
    same_record(report["source"], sources(), "Aplicación de las diferencias")
    env.update(NEXO_DATA_WORK=str(root / "out"), NEXO_DATA_RESULTS=str(root / "results"))
    os.environ.update(env)
    spec = importlib.util.spec_from_file_location("routes", project / "tests/resources.py")
    tests = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tests)
    tests.WORK.mkdir(parents=True, exist_ok=False)
    normal, traced = tests.build(False), tests.build(True)
    report["executables"] = files(tests.WORK, [normal.name, traced.name])
    report["routes"] = tests.routes(normal, traced)
    for name, binary in (("normal", normal), ("traced", traced)):
        commands = {"exe": [binary], "run": ["nexo", "run", "--no-hot", tests.WORK / name]}
        for mode, args in commands.items():
            output = subprocess.check_output([*args, "routes"], env=env, timeout=60)
            report["samples"][mode][name] = meanings(output, name == "traced")
    rows = subprocess.check_output([normal, "long"], timeout=180, text=True).splitlines()
    data = subprocess.check_output([traced, "long"], timeout=180, text=True).splitlines()
    require(len(rows) == 5 and len(data) == 10, "Casos largos")
    report["fields"] = []
    for row, other, raw in zip(rows, data[::2], data[1::2], strict=True):
        require(row.split()[:-1] == other.split()[:-1], "Contenido de la versión instrumentada")
        report["fields"].append(dict(size=int(row.split()[1]), meter=parse(raw)))
    report["end"] = utc()
    verify(RESULTS, report)
    save(RESULTS / "routes.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        verify(args.check, read(args.check / "routes.json"))
    else:
        collect()
