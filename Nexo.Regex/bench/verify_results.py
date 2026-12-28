"""Recalcular la evidencia publicada sin cronometrar ni cambiar sus archivos."""
import argparse
import json
import shutil
from pathlib import Path

import cases
import primitives
import reports
from corpora import CONFIG, ROOT, WORK, digest, prepare

TMP = WORK / "recheck"


def require(condition, place):
    if not condition:
        raise ValueError("No coincide " + str(place))


def equal(a, b):
    require(a.read_bytes() == b.read_bytes(), a.name)


def sources(env):
    for key, base in [("package_sources", ROOT), ("benchmark_sources", ROOT / "bench"),
                      ("primitive_sources", ROOT / "bench")]:
        for file, sha in env.get(key, {}).items():
            require(digest((base / file).read_bytes()) == sha, file)


def arena(target, mode):
    src = target / ("langarena-" + mode)
    dst = TMP / mode
    prepare(mode, dst)
    shutil.copyfile(src / "results.json", dst / "results.json")
    report = json.loads((dst / "results.json").read_text())
    sources(report["environment"])
    sequence = []
    trials = 3 if mode == "run" else 1
    for trial in range(trials):
        for i, case in enumerate(("log", "template")):
            engines = cases.ENGINES if (trial + i) % 2 == 0 else reversed(cases.ENGINES)
            sequence.extend((trial + 1, case, name) for name in engines)
    rows = report["samples"]
    require([(r["trial"], r["case"], r["engine"]) for r in rows] == sequence, "orden de LangArena")
    for r in rows:
        case = r["case"]
        subject = "original.log" if case == "log" else "original.tpl"
        size = (dst / subject).stat().st_size
        require(r["input_bytes"] == size and r["mode"] == mode, "bytes de LangArena")
        speed = size * r["runs"] / (r["ns"] * 1e-9 * 2**20)
        require(speed == r["mib_s"], "tasa por documento")
        if case == "log":
            require(speed * 13 == r["mib_s_13"], "tasa por trece búsquedas")
    reports.langarena(dst)
    for item in ("ratios.csv", "summary.csv"):
        equal(src / item, dst / item)
    print("LangArena", mode, len(rows), "series completas")


def operations(target, name, jobs):
    src = target / name
    dst = TMP / name
    dst.mkdir(exist_ok=True)
    cases.manifest(jobs, dst / "cases.csv")
    equal(src / "cases.csv", dst / "cases.csv")
    for item in ("environment.json", "raw.csv", "status.csv"):
        shutil.copyfile(src / item, dst / item)
    env = json.loads((dst / "environment.json").read_text())
    require(env["samples"] == 9 and env["minimum_ns"] == 100_000_000, "protocolo de lotes")
    sources(env)
    reports.operations(dst)
    for file in ("ratios.csv", "summary.csv", "investigate.csv"):
        equal(src / file, dst / file)


def pilot(target, jobs):
    expected = {job.label: job for job in jobs if "nexo" in job.engines}
    directory = target / "pilot"
    sources(json.loads((directory / "after.json").read_text()))
    for state in ("before", "after"):
        items = reports.rows(directory / (state + ".csv"))
        require([row["case"] for row in items] == list(expected), "operaciones del piloto")
        for item in items:
            require(item["engine"] == "nexo" and item["reps"] == "1", "piloto individual")
            expected[item["case"]].check([int(item[k]) for k in "abc"], 1)
    print("Piloto", len(expected), "controles por revisión")


def audit(target, jobs):
    raw = reports.rows(target / "visits.csv")
    rows = {(r["case"], r["engine"]): r for r in raw}
    labels = [job.label for job in jobs if "nexo" in job.engines]
    require(len(rows) == len(raw) == 2 * len(labels), "cantidad de controles")
    for engine in ("nexo", "general"):
        previous = {}
        for job in jobs:
            if job.label not in labels:
                continue
            row = rows[(job.label, engine)]
            size = (cases.DATA / job.source).stat().st_size
            require(size == int(row["bytes"]), job.label)
            key = int(row["single"]) if int(row["single"]) >= 0 else int(row["stop"])
            if key >= 0 and job.op != "compile":
                count = (cases.DATA / job.source).read_bytes().count(bytes([key]))
                require(count == int(row["trigger_count"]), "frecuencia en " + job.label)
            if row["ascii_mask"]:
                mask = int(row["ascii_mask"], 16)
                doc = (cases.DATA / job.source).read_bytes()
                count = sum(doc.count(bytes([b])) for b in range(128) if mask & (1 << b))
                require(count == int(row["mask_count"]), "máscara en " + job.label)
            require(int(row["alloc_search"]) == 0, "reservas internas " + job.label)
            require(int(row["max_visits"]) <= int(row["instructions"]) * (size + 1), job.label)
            if job.op in ("count", "exists", "find"):
                require(row["alloc_total"] == row["alloc_prepare"], job.label)
            if job.op == "limit":
                require(row["status"] == "WorkLimit" and row["search_work"] == "100000", job.label)
            else:
                require(row["status"] == "ok", job.label)
            if job.label.startswith("adverse."):
                family, n = job.label.rsplit(".", 1)
                visits = int(row["visits"])
                if int(n) > 65536:
                    require(visits * 10 <= previous[family] * 21, job.label)
                previous[family] = visits
    print("Visitas y reservas", len(raw), "filas")


def verify(target):
    TMP.mkdir(exist_ok=True, parents=True)
    for mode in CONFIG:
        arena(target, mode)
    jobs = cases.matrix()
    pilot(target, jobs)
    operations(target, "operations", jobs)
    audit(target, jobs)
    operations(target, "primitives", primitives.matrix())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("La verificación requiere los controles de Python")
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path, nargs="?", default=ROOT / "bench/results")
    verify(p.parse_args().directory)
