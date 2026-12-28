"""Controlador de validación, LangArena y operaciones de Nexo.Regex."""
import argparse
import json
import os
import re
import subprocess

import reports
import runner
from cases import ENGINES, matrix, manifest
from corpora import CONFIG, ROOT, WORK, digest, prepare


def check(raw, mode, case, base, directory):
    config = CONFIG[mode]
    lines, warm, runs, expected = config[case]
    head, sep, fields = raw.partition("[")
    values = json.loads(sep + fields)
    ns, checksum, size, *extra = map(int, head.split())
    assert checksum == expected and ns > 0
    if case == "log":
        parts = config["counts"]
        assert values == parts * (warm + runs)
        selected = sum(parts)
        files = ["log"]
    else:
        assert values == [config["length"]] * (warm + runs)
        selected = 1 + 3 * lines
        assert extra == [config["hash"], selected]
        files = ["tpl", "out"]
    hashes = {}
    for suffix in files:
        data = base.with_suffix("." + suffix).read_bytes()
        assert data == (directory / ("original." + suffix)).read_bytes()
        hashes[suffix] = digest(data)
        assert hashes[suffix] == config["files"][suffix]
        if suffix != "out":
            assert len(data) == size
    result = dict(mode=mode, case=case, input_bytes=size, warmup=warm, runs=runs,
                  checksum=checksum, selected=selected, sha256=hashes, ns=ns,
                  mib_s=size * runs / (ns * 1e-9 * 2**20), values=values)
    if case == "log":
        result["mib_s_13"] = result["mib_s"] * 13
    else:
        result["djb2"] = extra[0]
    return result


def langarena(opts):
    directory = WORK / opts.mode
    if opts.functional:
        subprocess.run(["gcc", "-O2", "bench/measure.c", "-o", WORK / "measure"],
                       cwd=ROOT, check=True)
        subprocess.run(["nexo", "build", "--no-hot", "bench/main.n", "-o", WORK / "nexo-regex"],
                       cwd=ROOT, check=True)
        env = dict(affinity=opts.cpu, nexo=runner.output("nexo", "--version"),
                   flags="nexo build --no-hot", compiler=runner.output("gcc", "--version").splitlines()[0])
        engines = ("nexo",)
        trials = 1
    else:
        runner.build(operations=False, arena=True)
        env = runner.metadata(opts.cpu)
        engines = ENGINES
        trials = 3 if opts.mode == "run" else 1
    prepare(opts.mode, directory)
    rows = []
    for trial in range(trials):
        for index, case in enumerate(["log", "template"]):
            order = engines if (trial + index) % 2 == 0 else reversed(engines)
            for name in order:
                base = directory / "observed"
                for ext in (".log", ".tpl", ".out"):
                    base.with_suffix(ext).unlink(missing_ok=True)
                try:
                    raw, rss = runner.run_complete(name, opts.mode, case, base, opts.cpu)
                    row = check(raw, opts.mode, case, base, directory)
                    row.update(engine=name, rss_kib=rss, status="ok", trial=trial + 1)
                    print(f"{trial+1}/{trials} {name} {case} {row['warmup']} + {row['runs']} "
                          f"control {row['checksum']} tiempo {row['ns']/1e9:.6f} s", flush=True)
                except Exception as error:
                    row = dict(engine=name, trial=trial + 1, case=case, status="failed",
                               error=runner.clean_error(error))
                    print(row, flush=True)
                rows.append(row)
                report = dict(environment=env, samples=rows)
                (directory / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    reports.langarena(directory)


def operations(opts):
    runner.build(operations=True, arena=False)
    jobs = matrix()
    if opts.case:
        jobs = [job for job in jobs if re.search(opts.case, job.label)]
        if not jobs:
            raise ValueError("No hay filas para --case")
    directory = WORK / ("pilot" if opts.pilot else "subset" if opts.case else "operations-run")
    directory.mkdir(exist_ok=True)
    path = directory / "cases.csv"
    temporary = path.with_suffix(".tmp")
    manifest(jobs, temporary)
    if opts.resume and path.exists() and path.read_bytes() != temporary.read_bytes():
        raise RuntimeError("La matriz ha cambiado desde la última serie")
    temporary.replace(path)
    runner.run_operations(jobs, directory, opts.cpu, 0 if opts.pilot else opts.samples, resume=opts.resume)
    if not opts.pilot:
        reports.operations(directory)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("No desactivar los controles mediante python -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["langarena", "operations"], default="langarena")
    parser.add_argument("--mode", choices=CONFIG, default="test")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--samples", type=int, default=9)
    parser.add_argument("--functional", action="store_true", help="una ronda de LangArena solo en Nexo")
    parser.add_argument("--pilot", action="store_true", help="comprobar cada operación una vez sin publicar medianas")
    parser.add_argument("--resume", action="store_true", help="continuar operaciones ya iniciadas")
    parser.add_argument("--case", help="filtrar las operaciones por expresión regular")
    opts = parser.parse_args()
    if opts.samples < 1 or opts.cpu not in os.sched_getaffinity(0):
        parser.error("número de muestras o procesador inválido")
    WORK.mkdir(exist_ok=True)
    if opts.suite == "langarena":
        langarena(opts)
    else:
        operations(opts)
