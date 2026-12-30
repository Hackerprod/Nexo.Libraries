"""Réplicas de duración. Se renuevan los trabajadores según el plan congelado."""
import argparse
import json
import math
import os
from pathlib import Path
import time

from inventory import read
import pairs
from journal import failure, failures
from pairs import FLOOR, TARGET, Worker, batch, count_after, order
from sources import sha, write


def independent(job, cwd, spec, index, launch, data=None):
    """Curva de intentos completa, también si el último proceso falla."""
    sides = spec["sides"]
    fresh = spec["fresh"]
    assert len(sides) == 2 and not spec["rss"]
    if data is None:
        data = {}
    data.update(calibration=[], attempts=[], worker_rss={}, memory=[])
    if fresh:
        data["pair_rss"] = []
    counts = dict.fromkeys(sides, 1)
    workers = {}

    def open_pair(keys):
        for side in keys:
            workers[side] = Worker(job, launch(side), cwd)

    def close_pair(peaks):
        for side, worker in workers.items():
            worker.close()
            peaks[side] = worker.rss
        errors = {side: w.error for side, w in workers.items() if w.error}
        workers.clear()
        assert not errors, errors

    try:
        open_pair(sides)
        pending = set(sides)
        while pending:
            row = {}
            keys = order(sides, index, len(data["calibration"]))
            data["calibration"].append(row)
            for side in keys:
                if side in pending:
                    row[side] = batch(workers[side], counts[side])
                    reps, ns = row[side][:2]
                    counts[side] = count_after(reps, ns)
                    if ns >= 10_000_000:
                        pending.remove(side)
        if fresh:
            close_pair(data["worker_rss"])
        for epoch in range(9):
            attempt = []
            data["attempts"].append(attempt)
            if fresh:
                peaks = []
                data["pair_rss"].append(peaks)
            for k in range(spec["n"] if fresh else spec["n"] + 2):
                short = []
                try:
                    if fresh:
                        rss = {}
                        peaks.append(rss)
                        open_pair(order(sides, index + epoch, k))
                    for j in range(3 if fresh else 1):
                        row = {}
                        attempt.append(row)
                        for s in order(sides, index + epoch + k, j):
                            row[s] = batch(workers[s], counts[s])
                        short = [s for s in sides if row[s][1] < FLOOR]
                        if short:
                            for s in short:
                                counts[s] = max(counts[s]+1, math.ceil(counts[s]*TARGET/row[s][1]))
                            break
                finally:
                    if fresh:
                        close_pair(rss)
                if short:
                    break
            else:
                return data
        raise RuntimeError("No se estabilizó la serie de confirmación")
    finally:
        if workers:
            close_pair(data["worker_rss"])


def complete_arena(row, data, cwd, dest, spec, index, launch):
    # Cada llamada conserva íntegra la preparación y las vueltas del programa original.
    row["arena"] = []
    for k in range(spec["n"]):
        trial = {}
        row["arena"].append(trial)
        for side in order(spec["sides"], index, k):
            single = dict(spec, n=1, sides=[side])
            result = pairs.arena(data, cwd, dest, single, index, launch)
            trial.update(result["arena"][0])
        print(f"  {spec['case']} {k+1}/{spec['n']}", flush=True)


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
    failures(dest, tasks)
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
                complete_arena(row, data, cwd, dest, spec, index, launch)
            else:
                independent(jobs[spec["case"]], cwd, spec, index, launch, row)
        except BaseException as exc:
            failure(dest, root, row, exc)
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
