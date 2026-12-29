"""Perfiles de CPU del lote mixto, separados de las series de velocidad y memoria."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import profile_csv
from adapt import adapt
from fixtures import SEED, checked, fingerprint, folder, require, save
import run
from verify_results import inspect, read

M = folder("mixed", SEED)
MAIN = run.RESULTS / "mixed-6400000.json"
PATH = run.RESULTS / "profile-mixed.json"
CASES = [(e, t) for t in (1, 4) for e in ("original", "integrated")]


def sources():
    return {p.name: fingerprint([p]) for p in (Path(__file__), Path(profile_csv.__file__))}


def profile(temp, engine, threads):
    experiment = temp / f"{engine}-{threads}.er"
    command = ["gp-collect-app", "-p", "1", "-o", experiment,
               *run.invocation(engine, M / "shards", M / "queries.jsonl", threads)]
    environment = dict(run.configured(threads), LC_ALL="C")
    log, target = temp / "log", temp / "output"
    with run.pinned(threads), log.open("wb") as out:
        subprocess.run(command, cwd=temp, env=environment, stdout=out, check=True, timeout=300)
    # gprofng 2.44 escribe una línea propia antes de la salida del hijo.
    with log.open("rb") as raw, target.open("wb") as out:
        header = raw.readline(65536)
        if header.startswith(b'{"ready":'):
            out.write(header)
        else:
            require(re.fullmatch(rb"Creating experiment directory .+ \(Process ID: [0-9]+\) \.\.\.\n",
                                 header), header)
        shutil.copyfileobj(raw, out, length=65536)
    output = run.same(target, M / "M")
    top = profile_csv.sampled_functions(experiment, environment)
    run.space()
    return dict(engine=engine, workers=threads, output=output, top=top,
                binary=fingerprint([run.MIXED / engine]))


def verify(report, main):
    require(report["complete"] is True and "failure" not in report, "Informe incompleto")
    require(report["scripts"] == sources() and report["measurement"] == fingerprint([MAIN]), "Huellas")
    require(report["provenance"] == main["checks"]["provenance"], "Adaptador distinto")
    entries = report["profiles"]
    require([(row["engine"], row["workers"]) for row in entries] == CASES, "Perfiles incompletos")
    for row in entries:
        require(row["output"] == main["oracle"]["outputs"]["M"], row["engine"])
        require(len(row["top"]) > 6 and any(s.endswith("<Total>") for s in row["top"]), "Sin muestras")
    for engine in ("original", "integrated"):
        hashes = [row["binary"] for row in entries if row["engine"] == engine]
        require(hashes[0] == hashes[1], "Cambió el ejecutable")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    inspect(MAIN, "mixed", SEED)
    series = read(MAIN)
    if args.check:
        verify(read(PATH), series)
        print("Perfiles de CPU del lote mixto verificados.")
        return
    for extension in ("csv", "jsonl"):
        files = sorted((M / "shards").glob("*." + extension))
        require(len(files) == 64, extension)
        checked("mixed." + extension, files, SEED)
    checked("queries", [M / "queries.jsonl"], SEED)
    checked("M", [M / "M"], SEED)
    compiler = fingerprint([Path(shutil.which("nexo"))])
    require(compiler == series["environment"]["compiler_hash"], "Compilador distinto")
    provenance = adapt(Path(os.environ["NEXO_REF"]))
    require(provenance == series["checks"]["provenance"], "Fuente de integración distinta")
    version = run.checked_output(["gp-collect-app", "--version"]).splitlines()[0]
    report = dict(date=datetime.now(timezone.utc).isoformat(), scripts=sources(), measurement=fingerprint([MAIN]),
                  provenance=provenance, profiler=version, interval_ms=1, profiles=[], complete=False)
    if PATH.exists():
        backup = run.WORK / "history" / f"profile-mixed-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PATH, backup)
    try:
        with TemporaryDirectory(dir=run.WORK) as temp:
            for engine, threads in CASES:
                report["profiles"].append(profile(Path(temp), engine, threads))
                print(engine, threads, flush=True)
                save(PATH, report)
        report["complete"] = True
        verify(report, series)
    except BaseException as exc:
        report["failure"] = str(exc)
        raise
    finally:
        save(PATH, report)


if __name__ == "__main__":
    main()
