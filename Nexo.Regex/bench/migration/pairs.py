"""Series pareadas. Un único proceso activo. Los lotes cortos invalidan la pareja entera."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import time

from inventory import arena_source, cases, chosen, read
from sources import HERE, VARIANTS, hashes, sha, write
import run
import runner

FLOOR, TARGET = runner.FLOOR, runner.TARGET
NATIVE = ("re2", "pcre2", "pcre2-jit")


def plan(jobs, names, include_native=True):
    tasks = []
    for variant in VARIANTS:
        for case in ("log", "template"):
            tasks.append(dict(group=variant, case="arena." + case, sides=names, rss=True, n=10))
        for j in jobs.values():
            if chosen(j):
                refs = [k for k in NATIVE if k in j.engines] if include_native and variant == "nexo" else []
                tasks.append(dict(group=variant, case=j.label, sides=names + refs, rss=True, n=10))
    if include_native:
        for j in jobs.values():
            if j.op == "validate" and not j.label.endswith((".65536", ".1048576")):
                tasks.append(dict(group="subject", case=j.label, sides=["pcre2"], rss=False, n=10))
            if j.label.startswith(("resume.native.", "bounded.native.", "sparse.native.")):
                tasks.append(dict(group="primitive", case=j.label, sides=["loop", "index", "memchr"], rss=True, n=10))
    return tasks


def metadata(root, names, cpu, tasks, inputs):
    versions = {}
    for side in names:
        out = root / side
        meta = json.loads((out / "evidence/sources.json").read_text())
        for f, key in ((out / "Nexo.Regex", "files"), (out / "general/Nexo.Regex", "general")):
            assert hashes(f, meta[key]) == meta[key]
        bins = json.loads((out / "evidence/binaries.json").read_text())
        assert bins == hashes(out, bins)
        versions[side] = dict(binary=bins, compiler=meta["compiler"], sha256=meta["sha256"],
                              revision=meta["revision"], nexo=meta["files"]["engine.n"],
                              general=meta["general"]["engine.n"])
    return dict(cpu=cpu, available=sorted(os.sched_getaffinity(0)),
                model=next(l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                           if l.startswith("model name")),
                quota=Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
                memory=Path("/sys/fs/cgroup/memory.max").read_text().strip(),
                platform=platform.platform(), python=platform.python_version(),
                gcc=runner.output("gcc", "--version").splitlines()[0],
                cpp=runner.output("g++", "--version").splitlines()[0],
                re2=runner.output("pkg-config", "--modversion", "re2"),
                pcre2=runner.output("pkg-config", "--modversion", "libpcre2-8"),
                inputs=sha(inputs / "inputs.json"), tools=hashes(HERE, ["pairs.py", "inventory.py", "sources.py"]),
                target=TARGET, floor=FLOOR, versions=versions, tasks=tasks)


def order(sides, index, iteration):
    return sides[::-1] if (index + iteration) % 2 else sides


def command(root, names, cpu, spec, side):
    variant = spec["group"]
    path = root / (side if side in names else names[1])
    binary = path / "bin"
    cmd = ["taskset", "-c", str(cpu), binary / "measure"]
    if side in NATIVE:
        return cmd + [binary / "native", side]
    if variant == "primitive":
        return cmd + [binary / side]
    assert side in names
    return cmd + [binary / variant / ("main" if spec["case"].startswith("arena.") else "operations")]


class Worker(runner.Worker):
    def __init__(self, job, args, cwd):
        self.case = job
        self.error = ""
        self.rss = 0
        self.proc = subprocess.Popen([*args, *job.args()], cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            assert self.receive() == "READY"
        except BaseException:
            self.close()
            raise


def batch(worker, count):
    worker.count = count
    ns, a, b, c = worker.batch()
    return [count, ns, a, b, c]


def count_after(count, ns):
    if ns < 10_000_000:
        return min(count * 100, max(count + 1, math.ceil(count * 15_000_000 / ns)))
    return max(1, math.ceil(count * TARGET / ns))


def operations(job, cwd, spec, index, launch):
    sides = spec["sides"]
    workers, data = {}, dict(calibration=[], attempts=[], worker_rss={}, memory=[])
    counts = dict.fromkeys(sides, 1)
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
        for epoch in range(9):
            attempt = []
            data["attempts"].append(attempt)
            for k in range(spec["n"] + 2):
                row = {s: batch(workers[s], counts[s]) for s in order(sides, index + epoch, k)}
                attempt.append(row)
                short = [s for s in sides if row[s][1] < FLOOR]
                if short:
                    for s in short:
                        counts[s] = max(counts[s] + 1, math.ceil(counts[s] * TARGET / row[s][1]))
                    break
            else:
                break
        else:
            raise RuntimeError("No se estabilizó el lote")
    finally:
        for side, worker in workers.items():
            worker.close()
            data["worker_rss"][side] = worker.rss
        assert not any(w.error for w in workers.values())
    if spec["rss"]:
        for k in range(spec["n"]):
            row = {}
            for side in order(sides[:2], index, k):
                worker = Worker(job, launch(side), cwd)
                try:
                    value = batch(worker, 1)
                finally:
                    worker.close()
                assert not worker.error
                row[side] = value + [worker.rss]
            data["memory"].append(row)
    return data


def arena(data, cwd, destination, spec, index, launch):
    case = spec["case"].split(".")[1]
    rows = []
    for k in range(spec["n"]):
        row = {}
        for side in order(spec["sides"], index, k):
            base = destination / "observed"
            for ext in (".log", ".tpl", ".out"):
                base.with_suffix(ext).unlink(missing_ok=True)
            proc = subprocess.Popen(launch(side) + ["run", case, base], cwd=cwd, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            try:
                out, err = proc.communicate(timeout=300)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
                raise
            assert proc.returncode == 0 and err.startswith("RSS_KiB "), (proc.returncode, err)
            r = run.check(out, "run", case, base, arena_source(data, "run"))
            r.update(rss_kib=int(err.split()[1]))
            row[side] = r
        rows.append(row)
        print("  LangArena", spec["group"], case, k+1, flush=True)
    return dict(arena=rows)


def seal(record):
    return hashlib.sha256(json.dumps(record, separators=(",", ":")).encode()).hexdigest()


def records(folder):
    file = folder / "raw.jsonl"
    if file.exists():
        with file.open() as f:
            for index, line in enumerate(f):
                entry = json.loads(line)
                assert entry["sha256"] == seal(entry["series"]) and entry["series"]["index"] == index
                yield entry["series"]


def execute(root, data, dest, names, jobs, tasks, cpu, stop=None):
    meta = metadata(root, names, cpu, tasks, data)
    dest.mkdir(exist_ok=True, parents=True)
    config = dest / "environment.json"
    if config.exists():
        assert json.loads(config.read_text()) == meta
    else:
        write(config, meta)
    done = list(records(dest))
    for i, row in enumerate(done):
        assert row["spec"] == tasks[i] and row["status"] == "ok"
    assert cpu in os.sched_getaffinity(0)
    cwd = root / names[0] / "Nexo.Regex"
    start = time.monotonic()
    for index in range(len(done), len(tasks)):
        if (dest / "STOP").exists() or index == stop:
            break
        spec = tasks[index]
        print(f"{index+1}/{len(tasks)} {spec['group']} {spec['case']} {time.monotonic()-start:.1f} s", flush=True)
        def launch(side):
            return command(root, names, cpu, spec, side)
        row = dict(index=index, spec=spec, status="ok", start_ns=time.time_ns())
        try:
            if spec["case"].startswith("arena."):
                row.update(arena(data, cwd, dest, spec, index, launch))
            else:
                row.update(operations(jobs[spec["case"]], cwd, spec, index, launch))
        except BaseException as exc:
            row.update(status="failed", error=str(exc).replace(str(root), "$ROOT"))
            write(dest / ("error-" + str(row["start_ns"]) + ".json"), row)
            raise
        row.update(end_ns=time.time_ns())
        with (dest / "raw.jsonl").open("a") as f:
            print(json.dumps(dict(sha256=seal(row), series=row), separators=(",", ":")), file=f)
            f.flush()
            os.fsync(f.fileno())
    assert metadata(root, names, cpu, tasks, data) == meta
    read(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--names", nargs=2, default=["old", "new"])
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--stop", type=int)
    args = parser.parse_args()
    root = args.root.resolve()
    jobs = read(root / "data")
    tasks = json.loads(args.plan.read_text()) if args.plan else plan(jobs, args.names)
    execute(root, root / "data", args.dest.resolve(), args.names, jobs, tasks, args.cpu, args.stop)
