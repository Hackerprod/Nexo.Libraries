"""Preparación sin medir, ejecución por tramos contiguos y consulta de estado de D."""
import argparse
from contextlib import contextmanager
import copy
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile
import time

import block_log
import block_plan
import block_run
from contracts import load
import inventory
import pairs
from sources import hashes, sha, write
import verify_migration as v2

CPU = 3
NAMES = v2.NAMES


def host():
    key = Path("/proc/sys/kernel/random/boot_id")
    return dict(boot=sha(key), cpu=CPU, cpu_mask=sorted(os.sched_getaffinity(0)),
                commands={name: sha(shutil.which(name)) for name in ("taskset", "gcc", "g++", "pkg-config")},
                python=sha(sys.executable), build=["nexo", "build", "--no-hot"],
                response_timeout=90, arena_timeout=300, target=pairs.TARGET, floor=pairs.FLOOR,
                native_flags=pairs.runner.NATIVE_FLAGS,
                clock="time.time_ns", elapsed_clock="time.monotonic_ns", measured_clock="time.Ticks()")


def evidence(folder, source=False):
    paths = {s: folder / s / "evidence" if source else folder / s for s in NAMES}
    return {s: v2.seal(path) for s, path in paths.items()}


def elapsed_pilot(pilot):
    return max(r["end_ns"] for part in ("paired", "storage") for r in pairs.records(pilot / part))


def provenance(pilot, folder, info, jobs):
    base = load(pilot / "paired/environment.json")
    env = copy.deepcopy(info["environment"])
    v2.provenance(folder, jobs, env)
    changes = []
    for side in NAMES:
        for label in ("binaries.json", "storage.json"):
            x, y = [load(p / side / label) for p in (pilot, folder)]
            assert x.keys() == y.keys()
            changes.extend(dict(side=side, file=label, key=k, pilot=x[k], confirmation=y[k])
                           for k in sorted(x) if x[k] != y[k])
        env["versions"][side]["binary"] = base["versions"][side]["binary"]
        assert sha(pilot / side / "requests.csv") == sha(folder / side / "requests.csv")
        assert info["storage"][side] == load(folder / side / "storage.json")
        assert info["compiler"][side] == env["versions"][side]["sha256"]
    assert env == base and env["cpu"] == info["machine"]["cpu"] == CPU
    assert env["available"] == info["machine"]["cpu_mask"]
    assert info["evidence"] == evidence(folder) and info["tools"] == block_plan.tooling()
    assert info["inputs"] == sha(folder / "inputs.json") == sha(pilot / "inputs.json")
    return changes


def schedule_for(pilot, plan, primary, complete=False):
    schedule = block_plan.check(pilot, plan, complete=complete)
    if not primary:
        return schedule
    assert v2.seal(primary) == load(primary / "sha256.json")
    previous = load(primary / "identity.json")
    assert previous["primary"] is None and previous["plan"] == sha(plan / "sha256.json")
    decisions = load(primary / "derived/decisions.json")
    indices = [r["index"] for r in decisions if r["repeat"]]
    extra = block_plan.supplement(pilot, schedule, indices)
    assert extra == load(primary / "derived/supplement.json") and extra["items"]
    return extra


def snapshot(pilot, plan, root, folder, primary):
    schedule = schedule_for(pilot, plan, primary)
    assert load(folder / "schedule.json") == schedule
    data = root / "data"
    jobs = inventory.read(data)
    env = pairs.metadata(root, NAMES, CPU, pairs.plan(jobs, NAMES), data)
    controls = evidence(root, source=True)
    assert controls == evidence(folder)
    compilers, storage = {}, {}
    for side in NAMES:
        base = root / side
        path = Path((base / "local.txt").read_text().splitlines()[0])
        compilers[side] = sha(path)
        bins = load(base / "evidence/storage.json")
        storage[side] = hashes(base / "storage", bins)
        assert storage[side] == bins
    info = dict(pilot=sha(pilot / "sha256.json"), plan=sha(plan / "sha256.json"),
                primary=sha(primary / "sha256.json") if primary else None,
                schedule=sha(folder / "schedule.json"), inputs=sha(data / "inputs.json"), environment=env,
                evidence=controls, tools=block_plan.tooling(), compiler=compilers, storage=storage, machine=host())
    assert sha(folder / "inputs.json") == info["inputs"]
    if primary:
        reference = load(primary / "identity.json")
        assert dict(info, primary=None, schedule=reference["schedule"]) == reference
    return info, jobs, schedule


def agree(expected, observed):
    if expected != observed:
        raise ValueError("Diferencias de identidad en " +
                         ", ".join(k for k in sorted(expected.keys() | observed.keys())
                                   if expected.get(k) != observed.get(k)))


def inspect(pilot, plan, root, folder, primary):
    expected = load(folder / "identity.json")
    observed = None
    try:
        observed, jobs, schedule = snapshot(pilot, plan, root, folder, primary)
        agree(expected, observed)
    except BaseException as exc:
        write(folder / "differences" / f"{time.time_ns()}.json",
              dict(expected=sha(folder / "identity.json"), observed=observed, host=host(),
                   failure=type(exc).__name__))
        raise
    return jobs, schedule


def prepare(pilot, plan, root, folder, primary):
    assert not folder.exists()
    if primary:
        import block_review
        block_review.review(pilot, plan, primary, None, False)
    else:
        v2.verify(pilot, False, True, None)
    schedule = schedule_for(pilot, plan, primary, complete=True)
    v2.collect(root, folder, ())
    write(folder / "schedule.json", schedule)
    info, jobs, _ = snapshot(pilot, plan, root, folder, primary)
    with tempfile.TemporaryDirectory() as tmp:
        v2.check_controls(folder, Path(tmp), False, root / "data", jobs)
    changes = provenance(pilot, folder, info, jobs)
    write(folder / "binaries-changed.json", changes)
    write(folder / "identity.json", info)
    block_log.initialize(folder)
    print("Preparación cerrada", len(schedule["items"]), "series en", len(schedule["slots"]),
          "tramos. Diferencias de binarios", len(changes), flush=True)


@contextmanager
def exclusive(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


@contextmanager
def defer_signals(backend):
    def signal_received(number, _frame):
        backend.cancel = signal.Signals(number).name
    previous = {number: signal.signal(number, signal_received)
                for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def status(folder):
    schedule = load(folder / "schedule.json")
    assert sha(folder / "schedule.json") == load(folder / "identity.json")["schedule"]
    state = block_log.read(folder, schedule, CPU)
    i = state["cursor"]
    slot = next((s for s in schedule["slots"] if s["start"] <= i < s["stop"]), None)
    print(json.dumps(dict(done=i, total=len(schedule["items"]), ledger_entries=state["head"]["count"],
                          failures=state["failures"], windows=len(state["windows"]), next_slot=slot,
                          stopped=(folder / "STOP").exists(), changed=(folder / "differences").exists()),
                     ensure_ascii=False), flush=True)
    return state


def run(pilot, plan, root, folder, primary, segments):
    assert not (folder / "differences").exists() and not (folder / "sha256.json").exists()
    assert not (folder / "derived").exists() and not (folder / "raw-seal.json").exists() and segments >= 1
    for _ in range(segments):
        jobs, schedule = inspect(pilot, plan, root, folder, primary)
        state = status(folder)
        if state["cursor"] == len(schedule["items"]) or (folder / "STOP").exists():
            return
        backend = block_run.Backend(root, jobs, CPU)
        available = os.sched_getaffinity(0)
        assert CPU in available
        with defer_signals(backend):
            try:
                os.sched_setaffinity(0, {CPU})
                assert os.sched_getaffinity(0) == {CPU}
                result = block_run.segment(folder, schedule, backend)
            finally:
                os.sched_setaffinity(0, available)
                inspect(pilot, plan, root, folder, primary)
                status(folder)
        if result != "ok" or backend.cancel:
            return


def main():
    block_plan.runtime()
    p = argparse.ArgumentParser()
    commands = p.add_subparsers(dest="action", required=True)
    for command in ("prepare", "run", "status"):
        sub = commands.add_parser(command)
        if command != "status":
            for name in ("pilot", "plan", "root"):
                sub.add_argument(name, type=Path)
            sub.add_argument("--primary", type=Path)
        if command == "run":
            sub.add_argument("--segments", type=int, default=1)
        sub.add_argument("folder", type=Path)
    args = p.parse_args()
    folder = args.folder.resolve()
    if args.action == "status":
        with exclusive(folder):
            status(folder)
        return
    call = (args.pilot.resolve(), args.plan.resolve(), args.root.resolve(), folder,
            args.primary.resolve() if args.primary else None)
    if args.action == "prepare":
        prepare(*call)
    else:
        with exclusive(folder):
            run(*call, args.segments)


if __name__ == "__main__":
    main()
