"""Réplicas de duración. Se renuevan los trabajadores según el plan congelado."""
import argparse
import json
import math
import os
from pathlib import Path
import time

from inventory import read
import pairs
from pairs import FLOOR, TARGET, Worker, batch, count_after, order
from sources import sha, write


def independent(job, cwd, spec, index, launch):
    """Parejas nuevas de procesos. Dos calentamientos y un lote útil por trabajador."""
    sides = spec["sides"]
    assert len(sides) == 2 and spec["fresh"] and not spec["rss"]
    data = dict(calibration=[], attempts=[], pair_rss=[], worker_rss={}, memory=[])
    counts = dict.fromkeys(sides, 1)
    workers = {}
    try:
        for side in sides:
            workers[side] = Worker(job, launch(side), cwd)
        pending = set(sides)
        while pending:
            row = {}
            for side in order(sides, index, len(data["calibration"])):
                if side in pending:
                    row[side] = batch(workers[side], counts[side])
                    reps, ns = row[side][:2]
                    counts[side] = count_after(reps, ns)
                    if ns >= 10_000_000:
                        pending.remove(side)
            data["calibration"].append(row)
    finally:
        for side, worker in workers.items():
            worker.close()
            data["worker_rss"][side] = worker.rss
        assert not any(w.error for w in workers.values())
    for epoch in range(9):
        attempt, peaks = [], []
        data["attempts"].append(attempt)
        data["pair_rss"].append(peaks)
        for k in range(spec["n"]):
            workers, rss = {}, {}
            short = []
            try:
                for side in order(sides, index + epoch, k):
                    workers[side] = Worker(job, launch(side), cwd)
                for j in range(3):
                    row = {s: batch(workers[s], counts[s]) for s in order(sides, index + epoch + k, j)}
                    attempt.append(row)
                    short = [s for s in sides if row[s][1] < FLOOR]
                    if short:
                        for side in short:
                            counts[side] = max(counts[side]+1, math.ceil(counts[side]*TARGET/row[side][1]))
                        break
            finally:
                for side, worker in workers.items():
                    worker.close()
                    rss[side] = worker.rss
                peaks.append(rss)
                assert not any(w.error for w in workers.values())
            if short:
                break
        else:
            return data
    raise RuntimeError("No se estabilizó la serie con procesos independientes")


def run(root, dest, names, cpu, jobs, tasks):
    data = root / "data"
    meta = pairs.metadata(root, names, cpu, tasks, data)
    meta["controller"] = sha(__file__)
    dest.mkdir(exist_ok=True, parents=True)
    config = dest / "environment.json"
    if config.exists():
        assert json.loads(config.read_text()) == meta
    else:
        write(config, meta)
    done = list(pairs.records(dest))
    for i, row in enumerate(done):
        assert row["spec"] == tasks[i] and row["status"] == "ok"
    assert cpu in os.sched_getaffinity(0)
    cwd = root / names[0] / "Nexo.Regex"
    start = time.monotonic()
    for index in range(len(done), len(tasks)):
        if (dest / "STOP").exists():
            break
        spec = tasks[index]
        assert len(spec["sides"]) == 2 and spec["n"] >= 10 and spec["n"] % 2 == 0
        print(f"{index+1}/{len(tasks)} {spec['group']} {spec['case']} {spec['n']} {time.monotonic()-start:.1f} s",
              flush=True)
        def launch(side):
            return pairs.command(root, names, cpu, spec, side)
        row = dict(index=index, spec=spec, status="ok", start_ns=time.time_ns())
        try:
            if spec["case"].startswith("arena."):
                row.update(pairs.arena(data, cwd, dest, spec, index, launch))
            else:
                execute = independent if spec["fresh"] else pairs.operations
                row.update(execute(jobs[spec["case"]], cwd, spec, index, launch))
        except BaseException as exc:
            row.update(status="failed", error=str(exc).replace(str(root), "$ROOT"))
            write(dest / ("error-" + str(row["start_ns"]) + ".json"), row)
            raise
        row["end_ns"] = time.time_ns()
        with (dest / "raw.jsonl").open("a") as f:
            print(json.dumps(dict(sha256=pairs.seal(row), series=row), separators=(",", ":")), file=f)
            f.flush()
            os.fsync(f.fileno())
    meta.pop("controller")
    assert pairs.metadata(root, names, cpu, tasks, data) == meta
    read(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--names", nargs=2, default=["old", "new"])
    args = parser.parse_args()
    root = args.root.resolve()
    run(root, args.dest.resolve(), args.names, args.cpu, read(root / "data"), json.loads(args.plan.read_text()))
