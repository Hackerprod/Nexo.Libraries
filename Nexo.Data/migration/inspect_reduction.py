"""Reconstrucción estática de las llamadas de C1. No cronometra el conjunto de variantes."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from common import (DEST, HERE, HISTORY, INPUT, RESULTS, WORK, compiler, files, fingerprint,
                    read, require, same_record, save, setup)
from verify import hash_record
import run

MIXES = {
    "without-cli": ("B", "A", ["merge", "reserve", "writer"]),
    "without-cli-writer": ("B", "A", ["merge", "reserve"]),
    "engine-only": ("B", "A", []),
    "bench-only": ("A", "B", []),
}
TOOLS = ["inspect_reduction.py", *("studies/" + p + ".diff" for p in MIXES["without-cli"][2])]
FLAGS = ["-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG", "-pthread", "-S"]
PROGRAMS = ["Reduce", "Worker_Add", "Integer"]


def inspect(path):
    raw = subprocess.check_output(["nm", "-S", path], text=True)
    names = {}
    for key in PROGRAMS:
        match = re.search(r"^\w+ (\w+) t (f\d+_" + key + r")$", raw, flags=re.M)
        if match:
            assembly = subprocess.check_output(["objdump", "-d", "--disassemble=" + match[2], path], text=True)
            hits = {k: len(re.findall(r"\bcallq?\s+[a-f0-9]+ <f\d+_" + k + r">", assembly))
                    for k in ("Column_View", "Integer", "Reduce", "Batch_TextBytes")}
            names[key] = dict(bytes=int(match[1], 16), calls=hits)
    return dict(symbols=names, binary=fingerprint([path]))


def project(side):
    return WORK / "implementation" / side / "Nexo.Data"


def mix(folder, label, env):
    engine, bench, changes = MIXES[label]
    app = folder / label / "Nexo.Data"
    app.mkdir(parents=True)
    for name in ("data.n", "engine.n", "nexo.toml"):
        shutil.copyfile(project(engine) / name, app / name)
    shutil.copytree(project(engine) / "engine", app / "engine")
    (app / "bench").mkdir()
    for f in ("nexo.lock", "nexo.toml"):
        shutil.copyfile(project(engine) / "bench" / f, app / "bench" / f)
    shutil.copyfile(project(bench) / "bench/main.n", app / "bench/main.n")
    for patch in changes:
        subprocess.run(["patch", "-p1", "--fuzz=0", "--batch"], cwd=app, check=True,
                       input=(HERE / f"studies/{patch}.diff").read_bytes())
    subprocess.run(["nexo", "fmt", "main.n"], cwd=app / "bench", env=env, check=True)
    subprocess.run(["nexo", "lock", "--check"], cwd=app / "bench", env=env, check=True)
    return app


def loaded(folder, side):
    return read(folder / f"implementation/{side}.json")


def diagnostics(folder, side, env, prepared):
    if not prepared:
        subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "bench", "-o", folder / (side + ".c")],
                       cwd=project(side), env=env, check=True)
        subprocess.run(["gcc", *FLAGS, f"-fopt-info-inline-all={side}.txt", side + ".c", "-o", side + ".s"],
                       cwd=folder, check=True, timeout=120)
    options = (folder / (side + ".txt")).read_text()
    rows = []
    for line in options.splitlines():
        if re.search(r"Inlined f\d+_(Batch_TextBytes|Column_View)/\d+ into f\d+_(Reduce|Batch_TextBytes)/", line):
            rows.append(line.split(" which now")[0])
        elif re.search(r"Batch_TextBytes/\d+ -> f\d+_Column_View/\d+, --param inline-unit-growth", line):
            rows.append(line)
    return rows


def observations(home, prepared):
    env, identity = compiler(DEST)
    data = dict(compiler=identity, tools=files(HERE, TOOLS), flags=FLAGS,
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0])
    for side in "AB":
        data[side] = inspect(project(side).parent / "out/data-bench")
        data[side]["gcc"] = diagnostics(prepared / "inline" if prepared else home, side, env, prepared)
    for label in ("cli", "writer"):
        data[label] = inspect(WORK / "studies" / label / "out/data-bench")
    for label in MIXES:
        app = mix(home, label, env)
        actual = prepared / "codepaths" / label / "Nexo.Data" if prepared else app
        target = actual.parent / "probe"
        paths = [p for p in loaded(RESULTS, "B")["files"] if p.startswith("engine/")]
        paths.extend(["data.n", "engine.n", "nexo.toml", "bench/main.n", "bench/nexo.toml", "bench/nexo.lock"])
        same_record(files(actual, paths), files(app, paths), "Fuentes del diagnóstico")
        if not prepared:
            subprocess.run(["nexo", "build", "--no-hot", "bench", "-o", target],
                           cwd=app, env=env, timeout=120, check=True)
        row = data[label] = dict(**inspect(target), source=files(actual, paths), outputs={})
        for case in ("C1", "C2", "C3"):
            src, dst = INPUT / "csv-6400", app.parent / "output"
            subprocess.run([target, case, src / "shards", dst, "1"], cwd=app, capture_output=True,
                           env=env, timeout=60, check=True)
            row["outputs"][case] = run.same(dst, src / case)
    return data


def verify(folder, data):
    same_record(data["tools"], files(HERE, TOOLS), "Procedencia")
    same_record(data["flags"], FLAGS, "Opciones de GCC")
    for side in "AB":
        record = loaded(folder, side)
        same_record(record["compiler"], data["compiler"], "Compilador de Nexo")
        same_record(record["executables"]["data-bench"], data[side]["binary"], "Programa medido")
        require(any("Batch_TextBytes" in r and "_Reduce/" in r for r in data[side]["gcc"]), side)
    for label in ("cli", "writer"):
        record = read(folder / f"studies/checks/{label}.json")
        same_record(data[label]["binary"], {k: record["executables"]["bench"][k] for k in ("bytes", "sha256")},
                    "Variante aislada")
    oracle = read(HISTORY / "csv-6400.json")["oracle"]["outputs"]
    for label, (engine, bench, patches) in MIXES.items():
        row = data[label]
        hash_record(row["binary"])
        for name, value in row["source"].items():
            if name != "bench/main.n" or not patches:
                ref = loaded(folder, bench if name == "bench/main.n" else engine)
                same_record(ref["files"][name], value, name)
        same_record(row["outputs"], {k: oracle[k] for k in ("C1", "C2", "C3")}, "Salida")
    for label in ["A", "B", "cli", "writer", *MIXES]:
        names = data[label]["symbols"]
        require(set(names) <= set(PROGRAMS) and {"Worker_Add", "Integer"} <= set(names), label)
        for item in names.values():
            require(item["bytes"] > 0 and all(type(n) is int and n >= 0 for n in item["calls"].values()), label)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", type=Path)
    p.add_argument("--prepared", type=Path, help="Construcciones de diagnóstico ya realizadas")
    opts = p.parse_args()
    if opts.check:
        verify(opts.check, read(opts.check / "reduction.json"))
    else:
        setup()
        dest = RESULTS / "reduction.json"
        require(not dest.exists(), "Este control ya está registrado")
        with TemporaryDirectory(dir=WORK) as folder:
            result = observations(Path(folder), opts.prepared)
        verify(RESULTS, result)
        save(dest, result)
