"""Contraste pareado de Data antes y después, con perfiles separados de gprofng."""
import argparse
import hashlib
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import run
from fixtures import LARGE, SEED, checked, fingerprint, folder, require, save
from verify_results import SOURCES, compare_control, launch_row, ratios, read, summarize

BEFORE = "8def01c754405102f02c3ac6359217620d585de6"
AFTER = "1dab8086ce00d654c615b5ceec8dfe2b30662bb9"
CASES = ("C1", "C2", "C3", "C4")
VARIANTS = ("before", "after")
CSV = folder("csv", SEED)
PATH = run.RESULTS / "profile-csv.json"
FILES = sorted(s for s in SOURCES if s.endswith((".n", ".toml", ".lock")))


def prepared():
    """Volver a leer las entradas y huellas fijadas, fuera del intervalo de tiempo."""
    shards = sorted((CSV / "shards").glob("*.csv"))
    require(len(shards) == 64, "Genera el perfil CSV de 6.400.000 filas")
    actual = checked("csv", shards, SEED)
    outputs = {case: checked(case, [CSV / case], SEED) for case in CASES}
    return actual, outputs


def snapshot(revision, relative):
    return subprocess.check_output(["git", "show", f"{revision}:Nexo.Data/{relative}"], cwd=ROOT)


def compile_pair(temp):
    # Dos compilaciones normales y aisladas. El árbol de trabajo queda intacto.
    result = {}
    for variant in VARIANTS:
        package = temp / variant
        hashes = {}
        for relative in FILES:
            path = package / relative
            path.parent.mkdir(exist_ok=True, parents=True)
            content = snapshot(BEFORE if variant == "before" else AFTER, relative)
            if variant == "after":
                require(content == (ROOT / relative).read_bytes(), f"Cambió {relative}")
            path.write_bytes(content)
            hashes[relative] = fingerprint([path])
        subprocess.run(["nexo", "lock", "--check"], cwd=package / "bench", check=True)
        binary = package / "data-bench"
        subprocess.run(["nexo", "build", "--no-hot", "bench", "-o", binary], cwd=package, check=True)
        result[variant] = dict(sources=hashes, executable=fingerprint([binary]))
    return result


def compare(temp, case, report):
    original = run.BIN
    record = dict(case=case, workers=1, before=run.launch([run.EMPTY], 1), samples=[])
    report["series"].append(record)
    try:
        for turn in range(6):
            for variant in (VARIANTS if turn % 2 == 0 else reversed(VARIANTS)):
                run.BIN = temp / variant / "data-bench"
                sample = run.csv_sample(CSV, case, "data", 1)
                require(sample["output"] == report["outputs"][case], case)
                record["samples"].append(dict(variant=variant, turn=turn, **sample))
                print(case, turn, variant, flush=True)
    finally:
        run.BIN = original
    record["after"] = run.launch([run.EMPTY], 1)
    high = compare_control(record)
    for s in record["samples"]:
        require(s["rss_kib"] < (1536 if case == "C3" else 256)*1024, (case, s))
        s["launch_dominated"] = s["rss_kib"] <= high + 2048
    for variant in VARIANTS:
        rows = [s for s in record["samples"] if s["variant"] == variant and s["turn"] > 0]
        record[variant + "_summary"] = summarize(rows, case, SEED, report["input"]["bytes"])
    record["after_over_before"] = ratios(record["after_summary"], record["before_summary"], case)
    record["workspace_bytes"] = run.space()


def profile(temp, case, variant):
    """Los porcentajes son muestras de PC. No mezclar sus tiempos con los normales."""
    binary = temp / variant / "data-bench"
    target = temp / "profile-output"
    target.unlink(missing_ok=True)
    experiment = temp / f"{case}-{variant}.er"
    environment = dict(run.configured(1), LC_ALL="C")
    command = ["gp-collect-app", "-p", "1", "-o", experiment, binary, case, CSV / "shards", target, "1"]
    with run.pinned(1):
        subprocess.run(command, cwd=temp, env=environment, check=True, timeout=300)
    result = run.same(target, CSV / case)
    top = sampled_functions(experiment, environment)
    run.space()
    return dict(case=case, variant=variant, output=result, top=top)


def sampled_functions(experiment, environment):
    table = subprocess.check_output(["gp-display-text", "-functions", experiment],
                                    cwd=experiment.parent, env=environment, text=True, timeout=60)
    lines = table.splitlines()
    start = next(i for i, line in enumerate(lines) if line.endswith("<Total>"))
    # Conservar el encabezado y cada fila con muestras exclusivas positivas.
    active = []
    for line in lines[start+1:]:
        cells = line.split(maxsplit=4)
        if len(cells) != 5 or float(cells[0]) == 0:
            break
        active.append(line.rstrip())
    require(active, "No hay muestras de reloj de gprofng")
    return [*lines[:start+1], *active]


def heap_source(code):
    """En C4, comprobar toda ampliación, cada fila y el pico al sellar."""
    for anchor, replacement in (
        ("edit self.heap.Push(move candidate);",
         'if self.heap.Len() >= k { Fail("Candidato en exceso."); } edit self.heap.Push(move candidate);'),
        ("edit self.Consider(batch, row, k)?;",
         'edit self.Consider(batch, row, k)?; if self.heap.Len() > k { Fail("Montículo en exceso."); }'),
        ("let count = if self.take.IsSome()",
         'if self.seen != 6400000 or self.heap.Len() != 100 { Fail("Pico de C4."); } let count = if self.take.IsSome()'),
    ):
        require(code.count(anchor) == 1, anchor)
        code = code.replace(anchor, replacement)
    return code


def heap_probe(temp):
    # Solo se instrumenta una copia, una vez terminados todos los perfiles.
    package = temp / "heap"
    shutil.copytree(temp / "after", package, ignore=shutil.ignore_patterns("data-bench"))
    sort = package / "engine" / "sort.n"
    sort.write_text(heap_source(sort.read_text()))
    source = fingerprint([sort])
    subprocess.run(["nexo", "lock"], cwd=package / "bench", check=True)
    binary = package / "data-bench"
    subprocess.run(["nexo", "build", "--no-hot", "bench", "-o", binary], cwd=package, check=True)
    target = temp / "heap-output"
    run.launch([binary, "C4", CSV / "shards", target, "1"], 1)
    return dict(rows=SEED, k=100, peak=100, output=run.same(target, CSV / "C4"), source=source)


def verify(report):
    require(report["complete"] is True and "failure" not in report, "Informe incompleto")
    require(report["script"] == fingerprint([Path(__file__)]), "Script")
    require(report["before_commit"] == BEFORE and report["after_commit"] == AFTER, "Revisiones")
    require(report["input"] == dict(zip(("bytes", "sha256"), LARGE["csv"])), "Datos")
    code = {s: fingerprint([ROOT / s]) for s in SOURCES}
    require(report["environment"]["code"] == code, "Código de medición")
    require(report["builds"]["after"]["sources"] == {s: code[s] for s in FILES}, "Fuentes compiladas")
    for variant, revision in zip(VARIANTS, (BEFORE, AFTER), strict=True):
        expected_sources = {}
        for relative in FILES:
            source = snapshot(revision, relative)
            expected_sources[relative] = dict(bytes=len(source), sha256=hashlib.sha256(source).hexdigest())
        require(report["builds"][variant]["sources"] == expected_sources, "Fuentes compiladas")
    require([r["case"] for r in report["series"]] == list(CASES), "Casos")
    for record in report["series"]:
        high = compare_control(record)
        case = record["case"]
        expected = dict(zip(("bytes", "sha256"), LARGE[case]))
        require(report["outputs"][case] == expected, case)
        require(len(record["samples"]) == 12 and record["workers"] == 1, "Muestras")
        for i, row in enumerate(record["samples"]):
            turn = i // 2
            launch_row(row, False, 0)
            require(row["turn"] == turn and row["variant"] == VARIANTS[(i+turn) % 2], "Orden")
            require(row["output"] == expected and 0 < row["ns"] <= row["elapsed_ns"] and row["workers"] == 1, case)
            require(row["engine"] == "data" and row["capacity"] >= 65536 and row["batch_rows"] == 8192, case)
            require(row["rss_kib"] < (1536 if case == "C3" else 256)*1024, "Cuota de RSS")
            require(row["launch_dominated"] == (row["rss_kib"] <= high+2048), "Control de RSS")
        for variant in VARIANTS:
            rows = [s for s in record["samples"] if s["variant"] == variant and s["turn"] > 0]
            require(record[variant+"_summary"] == summarize(rows, case, SEED, report["input"]["bytes"]), case)
        expected_ratio = ratios(record["after_summary"], record["before_summary"], case)
        require(record["after_over_before"] == expected_ratio, "Cocientes")
    probe = report["heap_probe"]
    instrumented = heap_source((ROOT / "engine" / "sort.n").read_text()).encode()
    require(probe["source"] == dict(bytes=len(instrumented), sha256=hashlib.sha256(instrumented).hexdigest()),
            "Instrumentación de C4")
    require(probe["rows"] == SEED and probe["k"] == probe["peak"] == 100
            and probe["output"] == report["outputs"]["C4"], "Capacidad de C4")
    order = [(x["case"], x["variant"]) for x in report["profiles"]]
    require(order == [(c, v) for c in CASES for v in VARIANTS], "Perfiles")
    for row in report["profiles"]:
        require(row["output"] == report["outputs"][row["case"]], row["case"])
        require(any(line.endswith("<Total>") for line in row["top"]) and len(row["top"]) > 6, "Perfil")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        verify(read(PATH))
        print("Contraste pareado y perfiles de Data verificados.")
        return
    run.WORK.mkdir(parents=True, exist_ok=True)
    environment = run.environment("csv", SEED, Path(os.environ["NEXO_REF"]).resolve())
    data, outputs = prepared()
    version = run.checked_output(["gp-collect-app", "--version"]).splitlines()[0]
    report = dict(environment=environment, before_commit=BEFORE, after_commit=AFTER,
                  script=fingerprint([Path(__file__)]),
                  input=data, outputs=outputs, profiler=version, interval_ms=1, series=[], profiles=[], complete=False)
    if PATH.exists():
        backup = run.WORK / "history" / f"profile-csv-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PATH, backup)
    try:
        with TemporaryDirectory(dir=run.WORK) as directory:
            temp = Path(directory)
            report["builds"] = compile_pair(temp)
            for case in CASES:
                compare(temp, case, report)
                save(PATH, report)
            for case in CASES:
                for variant in VARIANTS:
                    report["profiles"].append(profile(temp, case, variant))
                    save(PATH, report)
            report["heap_probe"] = heap_probe(temp)
        report["complete"] = True
        verify(report)
    except BaseException as exc:
        report["failure"] = str(exc)
        raise
    finally:
        save(PATH, report)


if __name__ == "__main__":
    main()
