"""Presupuesto por serie y réplicas solo de memoria, sin repetir las referencias externas."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import time

from inventory import read
from pairs import Worker, batch, command, metadata, order, records, seal
from sources import write
from tables import check_batch, comparison
from design import reasons


def schedule(entries, ratios, names):
    by_case = defaultdict(dict)
    fresh = set()
    for row in ratios:
        if row["A"] == "memchr":
            continue
        if row["planned"]:
            assert row["planned"] >= (20 if reasons(row) else 10)
            key = row["group"], row["case"]
            by_case[key][row["metric"]] = row["planned"]
            if row["fresh"]:
                fresh.add(key)
    timed, memory, projections = [], [], []
    for entry in entries:
        spec = entry["spec"]
        key = spec["group"], spec["case"]
        targets = by_case[key]
        if not targets:
            continue
        sides = spec["sides"][:2]
        assert sides == names or sides == ["loop", "index"]
        sec = 0
        if "arena" in entry:
            target = max(targets.values())
            timed.append(dict(spec, n=target, sides=sides))
            sec = target * (entry["end_ns"] - entry["start_ns"]) / (1e9 * spec["n"])
        else:
            if "time" in targets:
                timed.append(dict(spec, n=targets["time"], sides=sides, rss=False, fresh=key in fresh))
                samples = entry["attempts"][-1][2:]
                # Dos calentamientos y una aproximación de un lote para calibración.
                ns = sum(r[s][1] for r in samples for s in sides)
                total = 3 * targets["time"] + 1 if key in fresh else targets["time"] + 3
                sec += ns * total / (1e9 * len(samples))
                sec += .05 * (targets["time"] if key in fresh else 1)
            if "rss" in targets:
                memory.append(dict(spec, n=targets["rss"], sides=sides))
                rss = entry["memory"]
                ns = sum(r[s][1] for r in rss for s in sides)
                # 25 ms supuestos de preparación por proceso nuevo, aparte de la operación.
                sec += (ns / (1e9 * len(rss)) + .05) * targets["rss"]
        projections.append(dict(group=key[0], case=key[1], fresh=key in fresh, time_n=targets.get("time", 0),
                                rss_n=targets.get("rss", 0), seconds=round(sec, 3)))
    return timed, memory, projections


def memory_only(root, names, dest, cpu, jobs, tasks):
    info = metadata(root, names, cpu, tasks, root / "data")
    dest.mkdir(parents=True, exist_ok=True)
    config = dest / "environment.json"
    if config.exists():
        assert json.loads(config.read_text()) == info
    else:
        write(config, info)
    prior = list(records(dest))
    cwd = root / names[0] / "Nexo.Regex"
    for i, spec in enumerate(tasks):
        if i < len(prior):
            assert prior[i]["spec"] == spec and prior[i]["status"] == "ok"
            continue
        if (dest / "STOP").exists():
            break
        job = jobs[spec["case"]]
        entry = dict(index=i, spec=spec, status="ok", start_ns=time.time_ns(), memory=[])
        try:
            for k in range(spec["n"]):
                row = {}
                for side in order(spec["sides"], i, k):
                    worker = Worker(job, command(root, names, cpu, spec, side), cwd)
                    try:
                        value = batch(worker, 1)
                    finally:
                        worker.close()
                    assert not worker.error
                    row[side] = value + [worker.rss]
                entry["memory"].append(row)
        except BaseException as exc:
            entry.update(status="failed", error=str(exc).replace(str(root), "$ROOT"))
            write(dest / ("error-" + str(entry["start_ns"]) + ".json"), entry)
            raise
        entry["end_ns"] = time.time_ns()
        with (dest / "raw.jsonl").open("a") as f:
            print(json.dumps(dict(sha256=seal(entry), series=entry), separators=(",", ":")), file=f)
            f.flush()
            os.fsync(f.fileno())
        print(i + 1, len(tasks), spec["group"], spec["case"], flush=True)
    assert metadata(root, names, cpu, tasks, root / "data") == info
    read(root / "data")


def check_memory(folder, jobs, tasks):
    ratios = []
    for i, entry in enumerate(records(folder)):
        spec = tasks[i]
        assert entry["status"] == "ok" and entry["spec"] == spec
        assert len(entry["memory"]) == spec["n"] >= 10 and spec["n"] % 2 == 0
        rows = []
        for k, row in enumerate(entry["memory"]):
            assert list(row) == order(spec["sides"], i, k)
            for value in row.values():
                check_batch(jobs[spec["case"]], value, 1, memory=True)
            rows.append({s: d[-1] for s, d in row.items()})
        ratios.append(comparison(spec, "rss", rows, *spec["sides"], False))
    assert len(ratios) == len(tasks)
    return ratios


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("--cpu", type=int, required=True)
    p.add_argument("--names", nargs=2, default=["old", "new"])
    options = p.parse_args()
    root = options.root.resolve()
    memory_only(root, options.names, options.dest.resolve(), options.cpu,
                read(root / "data"), json.loads(options.plan.read_text()))
