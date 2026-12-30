"""Verifica y reconstruye el corte inicial sin ejecutar el motor ni modificar los resultados."""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import contracts
from contracts import load
import design
import followups
import inventory
import journal
import memory_report
import pairs
import power
import reports
from sources import BASE, HERE, NEW, OLD, VARIANTS, extract, git, hashes, sha, write
import supplement
import tables

NAMES = ["old", "new"]
BANK = "06c6dc7114d382a926e768dbec7fd32418e59c0d"


def seal(folder):
    files = {str(p.relative_to(folder)): sha(p) for p in sorted(folder.rglob("*"))
             if p.is_file() and p != folder / "sha256.json"}
    assert files
    return files


def provenance(folder, jobs, env=None):
    if env is None:
        env = load(folder / "paired/environment.json")
    assert env["tasks"] == pairs.plan(jobs, NAMES)
    assert env["target"] == 140000000 and env["floor"] == 100000000
    assert env["cpu"] in env["available"] and env["inputs"] == sha(folder / "inputs.json")
    assert env["tools"] == hashes(HERE, ["pairs.py", "inventory.py", "sources.py"])
    assert list(env["versions"]) == NAMES
    for name, compiler in zip(NAMES, (OLD, NEW), strict=True):
        version = env["versions"][name]
        meta = load(folder / name / "sources.json")
        assert version == dict(binary=load(folder / name / "binaries.json"), compiler=compiler,
                               sha256=contracts.COMPILERS[compiler], revision=BASE,
                               nexo=meta["files"]["engine.n"], general=meta["general"]["engine.n"])
    left, right = (env["versions"][x] for x in NAMES)
    for key in ("general", "nexo"):
        assert left[key] == right[key]
    for key in ("measure", "native", "memchr"):
        assert left["binary"]["bin/" + key] == right["binary"]["bin/" + key]
    for key in ("sources.py", "pairs.py", "inventory.py", "diagnostic.py", "build.py"):
        blob = git(HERE, "rev-parse", BANK + ":Nexo.Regex/bench/migration/" + key)
        assert git(HERE, "hash-object", key) == blob
    return env


def reference(temp, history):
    extractions = {v: extract(temp / v, BASE, v) for v in VARIANTS}
    original = temp / "nexo/Nexo.Regex"
    if history:
        subprocess.run([sys.executable, "-B", "bench/verify_results.py"], check=True, cwd=original)
    return extractions, original


def supplemental_inputs(name):
    import hashlib
    status = hashlib.sha256()
    good = bad = count = 0
    for p, s, flag in supplement.family(name):
        status.update(f"{p.encode().hex()}\t{s.encode().hex()}\t{flag}\n".encode())
        count += 1
        if name not in ("mixed", "operators"):
            good += len(s) + 1
            bad += len(s.encode()) - len(s)
    return dict(inputs=status.hexdigest(), rows=count, boundaries=good, inner=bad)


def check_controls(folder, temp, history, data, jobs):
    extraction, historic = reference(temp, history)
    spans = {mode: supplement.lang_reference(inventory.arena_source(data, mode)) for mode in contracts.corpora_modes()}
    for name, compiler in zip(NAMES, (OLD, NEW), strict=True):
        key = folder / name
        contracts.sources(key, compiler, BASE, extraction, historic, folder / "old")
        contracts.controls(key, historic, jobs, True)
        contracts.supplement(key, folder / "old", compiler, spans)
        contracts.requests(key)
    for f in ("controls.csv", "visits.csv", "arena.json", "poison.json", "api.json", "costs.json"):
        assert sha(folder / "old" / f) == sha(folder / "new" / f)
    for family in contracts.SIZES:
        row = load(folder / "old" / ("extra-" + family + ".json"))
        assert all(row[k] == v for k, v in supplemental_inputs(family).items())


def derive(folder, jobs, dest):
    env = provenance(folder, jobs)
    counts, data = tables.reduce(folder / "paired", jobs, env["tasks"], NAMES)
    observed = memory_report.reduce(folder, folder / "storage", memory_report.tasks(), NAMES)
    sensitivity = design.allocate(data["ratios"] + observed)
    assert load(folder / "storage/environment.json")["cpu"] == env["cpu"]
    tables.save(dest, data)
    timed, memory, cost = followups.schedule(pairs.records(folder / "paired"), data["ratios"], NAMES)
    assert len(timed) == 140 and len(memory) == 136
    assert {(s["case"], s["group"]) for s in timed} == {
        (s["case"], s["group"]) for s in env["tasks"] if len(s["sides"]) >= 2}
    assert {(s["case"], s["group"]) for s in memory} == {
        (s["case"], s["group"]) for s in timed if not s["case"].startswith("arena.")}
    write(dest / "time-plan.json", timed)
    write(dest / "memory-plan.json", memory)
    reports.save(dest / "estimates.csv", cost)
    reports.save(dest / "storage.csv", observed)
    reports.save(dest / "sensitivity.csv", sensitivity)
    extra = memory_report.schedule(observed)
    assert [r["case"] for r in extra] == [r["case"] for r in memory_report.tasks()]
    failures = journal.failures(folder / "storage", memory_report.tasks())
    write(dest / "storage-plan.json", extra)
    write(dest / "counts.json", dict(series=counts, seed=power.SEED, simulations=power.SIMULATIONS,
                                    storage_failures=len(failures),
                                    grid=power.GRID, tools=BANK, old=OLD, new=NEW, revision=BASE,
                                    storage_processes=sum(2 * s["n"] for s in memory_report.tasks()),
                                    time_cases=len(timed), time_pairs=sum(s["n"] for s in timed),
                                    memory_cases=len(memory), memory_pairs=sum(s["n"] for s in memory),
                                    storage_cases=len(extra), storage_pairs=sum(s["n"] for s in extra),
                                    seconds=sum(row["seconds"] for row in cost)))


def rejected(test):
    try:
        test()
    except (AssertionError, ValueError, KeyError):
        return
    raise RuntimeError("El control aceptó una alteración deliberada")


def negatives(folder, temp, jobs):
    source = folder / "paired"
    bad = temp / "mutations"
    bad.mkdir()
    raw = (source / "raw.jsonl").read_text().splitlines()
    first = json.loads(raw[0])
    first["sha256"] = "0" * 64
    def read(lines):
        (bad / "raw.jsonl").write_text("\n".join(lines) + "\n")
        return list(pairs.records(bad))
    rejected(lambda: read([json.dumps(first)]))
    rejected(lambda: read(raw[1:]))
    rejected(lambda: read([raw[0], raw[0]]))
    any_job = next(row for row in pairs.records(source) if "attempts" in row and row["memory"])
    job = jobs[any_job["spec"]["case"]]
    for kind in ("control", "sample", "reps", "epoch", "rss", "order"):
        obj = copy.deepcopy(any_job)
        trial = obj["attempts"][-1]
        side = next(iter(trial[0]))
        if kind == "control":
            trial[-1][side][2] += 1
        elif kind == "sample":
            trial.pop()
        elif kind == "reps":
            trial[-1][side][0] += 1
        elif kind == "epoch":
            trial[0][side][1] = 99999999
        elif kind == "rss":
            next(iter(obj["memory"][0].values()))[-1] = 0
        else:
            trial[0] = dict(reversed(list(trial[0].items())))
        rejected(lambda: tables.check_operations(obj, job, Counter()))
    arena = next(pairs.records(source))
    spec = arena["spec"]
    next(iter(arena["arena"][1].values()))["values"][0] += 1
    rejected(lambda: tables.check_series(arena, spec, jobs, Counter()))
    shutil.copytree(folder / "old", bad / "old")
    changed = bad / "old/visits.csv"
    lines = reports.rows(changed)
    lines[0]["alloc_search"] = "1"
    reports.save(changed, lines)
    rejected(lambda: contracts.controls(bad / "old", temp / "nexo/Nexo.Regex", jobs, True))
    print("11 alteraciones rechazadas")


def collect(root, folder, parts=("paired", "storage")):
    folder.mkdir(parents=True)
    shutil.copyfile(root / "data/inputs.json", folder / "inputs.json")
    for name in NAMES:
        shutil.copytree(root / name / "evidence", folder / name)
    for part in parts:
        (folder / part).mkdir()
        for title in ("environment.json", "raw.jsonl"):
            if title == "raw.jsonl" and not (root / part / title).exists():
                assert not load(root / part / "environment.json")["tasks"]
                continue
            shutil.copyfile(root / part / title, folder / part / title)
        for failure in (root / part).glob("error-*.json"):
            shutil.copyfile(failure, folder / part / failure.name)
        ledger = root / part / "failures.jsonl"
        if ledger.exists():
            shutil.copyfile(ledger, folder / part / ledger.name)
    for f in folder.rglob("*"):
        if f.is_file():
            text = f.read_text()
            assert str(root) not in text and str(HERE) not in text, f


def verify(folder, history, mutations, work):
    if work is not None:
        collect(work, folder)
    else:
        assert seal(folder) == load(folder / "sha256.json")
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        data = temp / "inputs"
        assert inventory.generate(data) == load(folder / "inputs.json")
        jobs = inventory.read(data)
        check_controls(folder, temp, history, data, jobs)
        if mutations:
            negatives(folder, temp, jobs)
        dest = temp / "derived"
        derive(folder, jobs, dest)
        if work is not None:
            shutil.copytree(dest, folder / "derived")
            write(folder / "sha256.json", seal(folder))
        assert seal(dest) == seal(folder / "derived")
        print(json.dumps(load(dest / "counts.json"), ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--collect", type=Path, help="copiar las nuevas series a un destino inexistente")
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--mutations", action="store_true")
    opts = ap.parse_args()
    verify(opts.folder.resolve(), opts.history, opts.mutations, opts.collect and opts.collect.resolve())
