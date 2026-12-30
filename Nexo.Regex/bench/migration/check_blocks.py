"""Comprobaciones negativas y de repetibilidad. Nunca abre trabajadores ni ejecutables reales."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from itertools import count
import gzip
import io
import json
import math
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import block_log
import block_plan
import block_review
import block_run
import block_stats as stats
import block_trace
import blockctl
from contracts import load
import inventory
import journal
import pairs
import power
import reports
from sources import sha, write
import storage
import tables

COUNT = Counter()
SIDES = ["old", "new"]
CPU = 3


def reject(name, fn):
    try:
        fn()
    except (AssertionError, KeyError, ValueError, IndexError, FileNotFoundError, StopIteration):
        COUNT[name] += 1
        return
    raise AssertionError("No se rechazó " + name)


class Job:
    op, pattern = "compile", "x"

    def check(self, received, count):
        assert received == [count, 3, 5]


def arena():
    cfg = inventory.corpora.CONFIG["run"]
    rows, warm, runs, checksum = cfg["log"]
    size, ns = 7152839, 3_000_000_000
    speed = size*runs/(ns*1e-9*2**20)
    return dict(mode="run", case="log", warmup=warm, runs=runs, checksum=checksum,
                selected=sum(cfg["counts"]), input_bytes=size, values=cfg["counts"]*(warm+runs),
                sha256={"log": cfg["files"]["log"]}, ns=ns, rss_kib=7700, status=0, mib_s=speed,
                mib_s_13=speed*13)


class Fake:
    def __init__(self, path, short=None, fail=None):
        self.root = path
        self.short = short
        self.fail = fail
        self.cpu = CPU
        self.cancel = None
        self.jobs = {"known": Job()}
        self.live = {}
        self.pid = 4100

    def call(self, e, spec, count):
        side = e["side"]
        if e["op"] in ("open", "program"):
            assert side not in self.live
            self.pid += 1
            self.live[side] = self.pid
        e["pid"] = self.live[side]
        if e["op"] in ("close", "program"):
            del self.live[side]
            if e["op"] == "close":
                return [888 if e["stage"] == "memory" else 4411, 0]
            if e["stage"] == "arena":
                return arena()
            return [742, storage.expected(*spec["case"]), 0]
        if e["op"] == "open":
            return "READY"
        assert e["op"] == "response"
        if e["stage"] == "calibration":
            ns = 1_000_000 if count == 1 and side == "old" else 140_000_000
        elif e["stage"] == "memory":
            ns = 500
        else:
            if self.fail and e["stage"] == "sample" and e["block"] == 1 and side == "old":
                if self.fail == "control":
                    return [count, 100_000_000, count, 3, 6]
                raise self.fail("fallo simulado")
            short = side == "old" and (self.short == "nine" or self.short == (e["epoch"], e["block"], e["round"]))
            ns = 99_999_999 if short else 100_000_000
        return [count, ns, count, 3, 5]


def item(index=0, capacity=4, n=40, kind="time", primitive=False):
    if kind == "storage":
        spec = dict(case=list(next(storage.cases())), n=n)
    else:
        spec = dict(group="primitive" if primitive else "nexo", case="known", n=n,
                    sides=["loop", "index"] if primitive else SIDES, rss=kind == "memory")
        if kind == "arena":
            kind = "time"
            spec.update(case="arena.log", rss=True)
        elif kind != "memory":
            spec.update(fresh=True)
    return dict(index=index, kind=kind, capacity=capacity, sizes=block_plan.lengths(n, capacity), spec=spec,
                seconds=10., with_discards=20., reason="synthetic")


def setup(path, items):
    path.mkdir()
    schedule = dict(items=items, slots=block_plan.slots(items))
    write(path / "schedule.json", schedule)
    write(path / "identity.json", dict(cpu=CPU, schedule=sha(path / "schedule.json")))
    block_log.initialize(path)
    return schedule


def run(path, schedule, fake, stop=None):
    with redirect_stdout(io.StringIO()):
        block_run.segment(path, schedule, fake, stop)
    assert not fake.live


def read(path, schedule, fake):
    rows = []
    state = block_log.read(path, schedule, CPU, fake.jobs, rows.append)
    assert not fake.live
    return state, rows


def short_cases(base):
    for phase in (0, 1):
        for cap in (1, 2, 4):
            control = item(phase, cap)
            sizes = control["sizes"]
            for block, j in ((0, 0), (0, 1), (len(sizes)-1, sizes[-1]+1)):
                folder = base / f"short-{phase}-{cap}-{block}-{j}"
                fake = Fake(folder, short=(0, block, j))
                schedule = setup(folder, [control])
                run(folder, schedule, fake)
                state, (r,) = read(folder, schedule, fake)
                assert state["cursor"] == 1 and len(r.samples) == 40
                assert r.summary["discarded_pairs"] == (0 if j < 2 else 40)
                assert r.counts == {"old": 22, "new": 1}
                assert [e["status"] for e in r.row["attempts"]] == ["calibrated", "short", "ok"]
                bad = [e for e in r.row["events"] if e["epoch"] == 0 and e["op"] == "response"]
                assert [e["side"] for e in bad[-2:]] == pairs.order(SIDES, phase+sum(sizes[:block]), j)
                assert sorted(e["value"][1] for e in bad[-2:]) == [99_999_999, 100_000_000]
                assert list(r.samples[0]) == pairs.order(SIDES, phase+1, 0)
                assert all(v[1] == 100_000_000 for pair in r.samples for v in pair.values())
                COUNT["short-restarts"] += 1


def failures(base):
    for phase in (0, 1):
        for label, cause in (("timeout", TimeoutError), ("interrupt", KeyboardInterrupt),
                             ("control", "control"), ("nine", None)):
            path = base / f"failure-{phase}-{label}"
            fake = Fake(path, short="nine" if not cause else None, fail=cause)
            schedule = setup(path, [item(phase)])
            expected = RuntimeError if not cause else AssertionError if cause == "control" else cause
            try:
                run(path, schedule, fake)
            except expected:
                pass
            else:
                raise AssertionError("No llegó el fallo simulado")
            state, (r,) = read(path, schedule, fake)
            assert state["cursor"] == 0 and state["failures"] == 1 and state["windows"][0]["reason"] == "failed"
            assert r.row["exception"] == expected.__name__ and r.row["events"]
            if cause:
                assert any(e.get("fault") == expected.__name__ for e in r.row["events"])
            else:
                assert len(r.row["attempts"]) == 10 and r.summary["discarded_attempts"] == 9
            COUNT["failed-series"] += 1
            record = next(path.glob("error-*.json"))
            ledger = path / "failures.jsonl"
            stash = {f: f.read_bytes() for f in (record, ledger)}
            for missing in ([record], [ledger], [ledger, record]):
                for f in missing:
                    f.unlink()
                reject("missing-failure", lambda: read(path, schedule, fake))
                for f in missing:
                    f.write_bytes(stash[f])
            data = load(record)
            data["events"].pop()
            write(record, data)
            ledger.write_text(json.dumps(dict(file=record.name, sha256=sha(record)))+"\n")
            assert len(journal.failures(path, [item(phase)["spec"]])) == 1
            reject("rewritten-failure", lambda: read(path, schedule, fake))
            for f, content in stash.items():
                f.write_bytes(content)
            run(path, schedule, Fake(path))
            state, rows = read(path, schedule, fake)
            assert len(rows) == 2 and state["cursor"] == 1 and state["failures"] == 1


def normalize(replay):
    return [{k: v for k, v in e.items() if k not in ("id", "pid", "start_ns", "end_ns", "mono_start_ns", "mono_end_ns")}
            for e in replay.row["events"]]


def pauses(base):
    controls = [item(0, 4), item(1, 2), item(2, 1, primitive=True), item(3, 1, 10, "arena"),
                item(0, 1, 10, "memory"), item(0, 1, 10, "storage")]
    results = []
    for name in ("continuous", "pause"):
        path = base / name
        schedule = setup(path, controls)
        fake = Fake(path)
        if name == "pause":
            def stop(i):
                if i == 1:
                    (path / "STOP").touch()
                return (path / "STOP").exists()
            run(path, schedule, fake, stop)
            state, rows = read(path, schedule, fake)
            assert len(rows) == 1 and state["windows"][-1]["reason"] == "stop"
            (path / "STOP").unlink()
        for _ in schedule["slots"]:
            run(path, schedule, fake)
            read(path, schedule, fake)
        state, rows = read(path, schedule, fake)
        assert state["cursor"] == len(controls)
        assert len(state["windows"]) == len(schedule["slots"])+int(name == "pause")
        assert all(w["gap_ns"] >= 0 for w in state["windows"][1:])
        results.append(list(map(normalize, rows)))
        output = defaultdict(list)
        observed = [r for entry in rows for r, _ in block_review.metrics(entry, output)]
        assert len(observed) == 7 and len(output["summary"]) == 8
        assert rows[-2].rss[0]["old"] == 888 and rows[0].peaks[0]["old"] == 4411
        assert rows[-1].rss[0]["old"] == 742 and len(rows[3].rss) == 10
    assert results[0] == results[1]
    COUNT["continuous-equals-paused"] += 1
    return path, schedule, rows, fake


def corrupt(path, schedule, rows, fake):
    def trial(entry, name, edit):
        bad = deepcopy(entry.row)
        edit(bad)
        reject(name, lambda: block_trace.Replay(bad, fake.jobs).verify())

    r = rows[0]
    events = r.row["events"]
    useful = [i for i, e in enumerate(events) if e["stage"] == "sample"]
    warm = next(i for i, e in enumerate(events) if e["stage"] == "warmup")
    opens = [i for i, e in enumerate(events) if e["stage"] == "timing" and e["op"] == "open"]
    i = useful[-1]
    trial(r, "reuse-process", lambda b: b["events"][opens[2]].update(id=events[opens[0]]["id"]))
    trial(r, "lost-answer", lambda b: b["events"].pop(i))
    trial(r, "overlap", lambda b: b["events"][i].update(start_ns=events[i-1]["end_ns"]-1))
    trial(r, "lost-warmup", lambda b: b["events"].pop(warm))
    trial(r, "wrong-turn", lambda b: b["events"][i].update(side=events[i-1]["side"]))
    trial(r, "wrong-pid", lambda b: b["events"][i].update(pid=1))
    trial(r, "lost-control", lambda b: b["events"][i]["value"].pop())
    trial(r, "changed-reps", lambda b: b["events"][i]["value"].__setitem__(0, 23))
    trial(r, "changed-clock", lambda b: b["events"][i]["value"].__setitem__(1, 99_999_999))
    trial(r, "changed-cpu", lambda b: b["events"][i].update(cpu=4))
    trial(r, "short-series", lambda b: b["item"]["spec"].update(n=38))
    trial(rows[-2], "wrong-rss-origin", lambda b: b["events"][2].update(stage="timing", id=events[opens[0]]["id"]))
    trial(rows[-1], "storage-control", lambda b: b["events"][0]["value"].__setitem__(1, 12345))
    trial(rows[-3], "arena-control", lambda b: b["events"][0]["value"]["values"].pop())
    for field in ("index", "capacity", "sizes", "n", "sides", "case"):
        other = deepcopy(schedule)
        control = other["items"][0]
        if field in control:
            control[field] = [1]*40 if field == "sizes" else 2
        else:
            control["spec"][field] = {"n": 38, "case": "other", "sides": SIDES[::-1]}[field]
        reject("manifest-"+field, lambda: read(path, other, fake))
    for file in (path / "attempts.jsonl", path / "head.json", block_log.prefix(path, 1),
                 path / "identity.json", block_log.record(path, 0)):
        previous = file.read_bytes()
        file.unlink()
        reject("missing-file", lambda: read(path, schedule, fake))
        file.write_bytes(previous)
    ledger = path / "attempts.jsonl"
    original = ledger.read_text()
    lines = original.splitlines(keepends=True)
    for data in (lines[:-1], lines[1:], lines[:2]+lines[1:], lines[:4]+lines[5:]):
        ledger.write_text("".join(data))
        reject("changed-ledger", lambda: read(path, schedule, fake))
    ledger.write_text(original)
    wrong = block_log.record(path, 19)
    shutil.copyfile(block_log.record(path, 0), wrong)
    reject("duplicate", lambda: read(path, schedule, fake))
    wrong.unlink()
    before = block_log.record(path, 0)
    saved = before.read_bytes()
    raw = json.loads(gzip.decompress(saved))
    raw["events"].pop()
    before.write_bytes(gzip.compress(json.dumps(raw).encode()))
    reject("corrupt-raw", lambda: read(path, schedule, fake))
    before.write_bytes(saved)
    (path / "current.part").touch()
    reject("unsealed", lambda: read(path, schedule, fake))
    (path / "current.part").unlink()
    identity = load(path / "identity.json")
    write(path / "identity.json", dict(identity, cpu=4))
    reject("changed-fingerprint", lambda: read(path, schedule, fake))
    write(path / "identity.json", identity)
    read(path, schedule, fake)
    with patch.object(blockctl, "snapshot", return_value=(dict(identity, cpu=4), {}, schedule)):
        reject("changed-environment", lambda: blockctl.inspect(None, None, None, path, None))
    assert len(list((path / "differences").glob("*.json"))) == 1


def launcher(base):
    """Ejercitar el adaptador concreto con tubos y programas de prueba en memoria."""
    path = base / "launcher"
    items = [item(0, 4), item(1, 1, 10, "time", True), item(0, 1, 10, "arena"),
             item(0, 1, 10, "memory"), item(0, 1, 10, "storage")]
    schedule = setup(path, items)
    backend = block_run.Backend(path, {"known": Job()}, CPU)
    pids = count(9900)
    commands = []

    class Worker:
        def __init__(self, job, args, cwd):
            assert cwd == path / "old/Nexo.Regex" and args[:3] == ["taskset", "-c", "3"]
            commands.append(args[-1])
            self.proc = SimpleNamespace(pid=next(pids), stdin=io.StringIO(), returncode=None)

        def receive(self, event, count=None):
            return "READY" if count is None else f"140000000 {count} 3 5"

        def close(self, event):
            self.proc.returncode = 0
            self.rss = 6800

    class Program:
        def __init__(self, args, **kwargs):
            assert kwargs["start_new_session"] and args[:3] == ["taskset", "-c", "3"]
            self.pid = next(pids)
            self.args = args
            self.returncode = None

        def communicate(self, timeout):
            self.returncode = 0
            if self.args[4].name == "plain":
                assert timeout == 90
                kind, length, action = self.args[-3:]
                return f"valores {storage.expected(kind, int(length), action)}\n", "RSS_KiB 100"
            assert timeout == 300 and self.args[-3:-1] == ["run", "log"]
            return "sample", "RSS_KiB 7700"

    def checked(stdout, mode, case, out, data):
        assert (stdout, mode, case) == ("sample", "run", "log")
        assert out == path / "observed" and data == path / "data/data"
        return arena()

    with (patch.object(block_run, "Worker", Worker),
          patch.object(block_run.subprocess, "Popen", Program),
          patch.object(block_run.run, "check", checked),
          redirect_stdout(io.StringIO())):
        for _ in schedule["slots"]:
            block_run.segment(path, schedule, backend)
    assert not backend.workers
    assert {path / "new/bin/loop", path / "new/bin/index", path / "old/bin/nexo/operations",
            path / "new/bin/nexo/operations"} == set(commands)
    state = block_log.read(path, schedule, CPU, backend.jobs)
    assert state["cursor"] == len(items)
    COUNT["adapter-series"] += state["cursor"]


def controller(base):
    path = base / "controller"
    items = [item(0, 2), item(0, 1, 10, "memory"), item(0, 1, 10, "storage")]
    schedule = setup(path, items)
    observed = load(path / "identity.json")
    masks = [{0, 1, 2, 3, 4}]
    def set_cpu(pid, cpus):
        assert pid == 0
        masks.append(cpus)
    def fake_worker(root, jobs, cpu):
        return Fake(root)

    with (patch.object(blockctl, "snapshot", return_value=(observed, {"known": Job()}, schedule)),
          patch.object(block_run, "Backend", fake_worker),
          patch.object(blockctl.os, "sched_getaffinity", side_effect=lambda pid: masks[-1]),
          patch.object(blockctl.os, "sched_setaffinity", side_effect=set_cpu),
          redirect_stdout(io.StringIO())):
        with blockctl.exclusive(path):
            blockctl.run(None, None, path, path, None, 1)
            assert blockctl.status(path)["cursor"] == 1
            (path / "STOP").touch()
            blockctl.run(None, None, path, path, None, 2)
            assert blockctl.status(path)["cursor"] == 1
            (path / "STOP").unlink()
        with blockctl.exclusive(path):
            blockctl.run(None, None, path, path, None, 5)
            assert blockctl.status(path)["cursor"] == 3
    assert masks[1:] == [{CPU}, masks[0]]*3
    COUNT["controller-windows"] += 3


def supplementary_review(base):
    """Probar el circuito de salida de una repetición con datos enteramente sintéticos."""
    pilot = base / "reference"
    main = base / "primary"
    path = base / "fresh"
    control = item(1, 1, kind="supplement")
    schedule = setup(path, [control])
    fake = Fake(path)
    run(path, schedule, fake)
    write(path / "raw-seal.json", block_review.signature(path))
    _, (entry,) = read(path, schedule, fake)
    stat = ratio(entry.times())
    for folder in (pilot, main):
        (folder / "derived").mkdir(parents=True)
        reports.save(folder / "derived/ratios.csv", [dict(stat, planned=40, unresolved="")])
    reports.save(pilot / "derived/storage.csv", [])
    write(main / "derived/counts.json", dict(end_ns=0))
    write(main / "derived/decisions.json", [dict(index=1, repeat=True, alerts=["process_null"])])
    for name in ("first", "again"):
        dest = base / name
        dest.mkdir()
        block_review.derive(pilot, path, fake.jobs, dest, schedule, main, [])
        (result,) = load(dest / "decisions.json")
        assert result["descriptive"] and not result["repeat"] and result["primary_alerts"] == ["process_null"]
        assert load(dest / "counts.json")["starts"] == 82
    assert block_review.migration.seal(base / "first") == block_review.migration.seal(base / "again")
    COUNT["repeatable-derivations"] += 2


def synthetic_ratios(values, phase=0):
    result = []
    for k, value in enumerate(values):
        data = dict(old=Fraction(100), new=Fraction(100)*value)
        result.append({s: data[s] for s in pairs.order(SIDES, phase, k)})
    return result


def ratio(rows):
    return tables.comparison(dict(group="nexo", case="known"), "time", rows, "old", "new", False)


def planning():
    signs = (1, 0)*5
    for phase in (0, 1):
        key = block_plan.partition("+0"*5, [2]*10, phase)
        assert block_plan.exact(*key)[:2] == (0, 0)
        assert block_plan.simulation(*key) == (0, 0)
        assert power.curves(signs, 20)[1][20] == (0., 0., 1., 1.)
        for b in (1, 2, 4):
            sizes = block_plan.lengths(40, b)
            assert sum(sizes) == 40 and max(sizes) == b
            if b == 4:
                assert sizes[-2:] == [2, 1] and sizes.count(1) == 2
            turns = ["AB" if (phase+t)%2 == 0 else "BA" for t in range(40)]
            groups = stats.strata(sizes, turns)
            for replace in (True, False):
                rng = stats.np.random.Generator(stats.np.random.PCG64(stats.SEED))
                ix = stats.resample(rng, groups, 40, replace)
                for (width, first), starts in groups.items():
                    for j in range(width):
                        picks = ix[:, starts+j]
                        assert stats.np.isin(picks, starts+j).all()
                        if replace:
                            assert (picks == ix[:, starts]+j).all()
                        else:
                            assert (stats.np.sort(picks, axis=1) == starts+j).all()
            COUNT["phase-capacity"] += 1
    assert block_plan.lengths(218, 4) == [4]*27+[1]+[4]*27+[1]
    timed = [item(i, 1, 10) for i in range(3)]
    for row, seconds in zip(timed, (500, 700, 900), strict=True):
        row["with_discards"] = seconds
    assert [(s["start"], s["stop"]) for s in block_plan.slots(timed)] == [(0, 2), (2, 3)]


def statistics():
    stats.runtime()
    planning()
    lim = stats.LIMIT
    for edge in (1, lim):
        exact = (edge, edge)
        for alternate in ((edge-Fraction(1, 1000),)*2, (edge+Fraction(1, 1000),)*2):
            assert stats.interval_disagrees(exact, alternate) and stats.interval_disagrees(alternate, exact)
            COUNT["interval-changes"] += 2
    assert stats.alarm("null", False, .05000001, .08) and not stats.alarm("null", False, .05, .08)
    assert stats.alarm("regression", True, .78, .799999) and not stats.alarm("regression", True, .78, .80)
    assert not stats.alarm("gain", False, 0, .5)
    assert stats.permutation_alert(818) and not stats.permutation_alert(819)
    ranks = Counter({(0, 0): 409, (0, 1): 1, (1, 1): 15564, (1, 2): 1, (2, 2): 409})
    assert stats.empirical(ranks, [Fraction(i) for i in (1, 2, 3)]) == (Fraction(3, 2), Fraction(5, 2))

    grouped = item()
    sizes = grouped["sizes"]
    positions = [j for size in sizes for j in range(size)]
    r = synthetic_ratios([lim if j == 0 else 1 for j in positions])
    pos = stats.positions(r, sizes, 4, SIDES)
    assert pos["alert"] and pos["factors"] == {"AB": "21/20", "BA": "21/20"}
    assert len(pos["cells"]) == 8 and pos["cells"][0]["times"] == {"old": "100", "new": "105"}
    r = synthetic_ratios([lim-Fraction(1, 10**20) if j == 0 else 1 for j in positions])
    assert not stats.positions(r, sizes, 4, SIDES)["alert"]
    equal = synthetic_ratios([lim]*40)
    outcome = ratio(equal)
    flags = stats.diagnostics(equal, grouped, outcome, True)
    assert flags["bootstrap"]["lo"] == flags["bootstrap"]["hi"] == "21/20"
    assert not flags["bootstrap"]["disagree"] and flags["lags"]["insufficient"]
    assert flags["lags"]["terms"] == [None]*5 and flags["lags"]["p"] is None
    assert any(row["singleton"] for row in flags["strata"])
    assert flags["bootstrap"]["models"]["null"]["ties"] == 40
    alternate = ratio(synthetic_ratios([lim, 1]*20))
    assert "order" in alternate["reasons"].split()
    stable = ratio(synthetic_ratios([lim-Fraction(1, 10**20), 1]*20))
    assert "order" not in stable["reasons"].split()
    tied = ratio(synthetic_ratios([1]*40))
    assert tied["ties"] == 40 and tied["n_sign"] == 0 and tied["sign_p"] == 1

    lower, higher = Fraction(9, 10), Fraction(11, 10)
    clustered = synthetic_ratios([lower]*8+[higher]*8+[lower]*9+[higher]*12+[lower]*3, 1)
    obs = ratio(clustered)
    supplement = item(1, 1, kind="supplement")
    actual = stats.diagnostics(clustered, grouped, obs, False)
    assert actual["lags"]["alert"] and not actual["lags"]["insufficient"]
    assert actual["lags"]["hits"] <= 818
    assert actual["bootstrap"]["models"]["null"]["alert"]
    assert actual["bootstrap"]["models"]["regression"]["alert"]
    assert not actual["bootstrap"]["models"]["gain"]["alert"]
    fresh = stats.diagnostics(clustered, supplement, obs, False)
    assert not fresh["position"]["applicable"] and fresh["lags"]["alert"]
    assert actual == stats.diagnostics(clustered, grouped, obs, False)
    terms = actual["lags"]["terms"]
    logs = [math.log(float(r["new"]/r["old"])) for r in clustered]
    residuals = [v-(min(logs)+max(logs))/2 for v in logs]
    blocks = []
    for n in sizes:
        i = sum(sizes[:len(blocks)])
        blocks.append(power.stats(residuals[i:i+n])[0])
    def reference(sequence, delay):
        mean = sum(sequence)/len(sequence)
        offsets = [v-mean for v in sequence]
        return sum(a*b for a, b in zip(offsets[delay:], offsets))/sum(x*x for x in offsets)
    expected = [reference(residuals, d) for d in range(1, 5)]+[reference(blocks, 1)]
    assert all(abs(x-y) < 1e-12 for x, y in zip(terms, expected, strict=True))
    assert actual["lags"]["maximum"] == max(map(abs, terms))
    COUNT["permutations-per-model"] = stats.SIM

    post, modes = stats.v2_sensitivity(obs, False)
    assert set(modes) == set(power.DELTAS) and post["post_doubt"]
    ref = dict(obs, planned=40, unresolved="")
    decision = block_review.decision(grouped, ref, obs, post, actual)
    assert decision["repeat"] and decision["descriptive"] and not decision["power_only"]
    for reason in ("post_null_2", "post_gain_4", "order"):
        decision = block_review.decision(grouped, ref, obs, dict(post_doubt=reason), None)
        assert decision["repeat"] and decision["power_only"] == (reason == "post_gain_4")
    isolated = dict(post_doubt="")
    edge = dict(outcome, planned=40, unresolved="")
    d = block_review.decision(grouped, edge, outcome, isolated, None)
    assert d["descriptive"] and not d["excludes_threshold"] and not d["repeat"]
    extra = block_review.decision(supplement, ref, obs, post, fresh, outcome)
    assert extra["descriptive"] and extra["primary_disagreement"] and not extra["repeat"]
    win = ratio(synthetic_ratios([Fraction(19, 20)]*40))
    base = dict(win, planned=40, unresolved="")
    d = block_review.decision(supplement, base, win, isolated, None, win)
    assert d["gain"] and d["excludes_threshold"] and not d["descriptive"]
    power_doubt = block_review.decision(supplement, base, win, isolated, None, win, ["post_gain_4"])
    assert power_doubt["descriptive"] and "primary_power" in power_doubt["pending"]
    base["unresolved"] = "exclusion-unidentified"
    assert not block_review.decision(supplement, base, win, isolated, None, win)["gain"]
    assert not block_review.decision(grouped, ref, obs, isolated, flags)["power_only"]
    COUNT["statistical-boundaries"] += 1


def calendar(pilot, plan):
    manifest = block_plan.check(pilot, plan, complete=True)
    capacities = Counter()
    groups = []
    for c in manifest["items"]:
        if c["kind"] != "time" or c["reason"] == "arena":
            continue
        # Contraste deliberadamente extremo de la validación B.
        n, sizes = c["spec"]["n"], c["sizes"]
        limit = power.rank(n)[0]
        p = [1]
        for size in sizes:
            p = [x+y for x, y in zip(p+[0]*size, [0]*size+p, strict=True)]
        outside = 2*sum(p[:limit])/2**len(sizes)
        assert (outside > .05) == (c["capacity"] > 1)
        capacities[c["capacity"]] += 1
        if c["capacity"] > 1:
            groups.append(c["index"])
    assert capacities == {1: 59, 2: 9, 4: 68}
    extra = block_plan.supplement(pilot, manifest, groups)
    assert all(s["capacity"] == 1 and s["spec"] == manifest["items"][s["index"]]["spec"]
               for s in extra["items"])
    assert round(sum(c["seconds"] for c in extra["items"])+manifest["seconds"]) == 41730
    assert round(sum(c["with_discards"] for c in extra["items"])+manifest["with_discards"]) == 48355
    reject("duplicate-supplement", lambda: block_plan.supplement(pilot, manifest, groups[:1]*2))
    reject("out-of-order-supplement", lambda: block_plan.supplement(pilot, manifest, groups[::-1]))
    reject("invalid-supplement", lambda: block_plan.supplement(pilot, manifest, [0]))
    COUNT["extreme-dependence"] += len(groups)


def main():
    block_plan.runtime()
    args = argparse.ArgumentParser()
    args.add_argument("--calendar", nargs=2, type=Path, metavar=("PILOT", "PLAN"))
    options = args.parse_args()
    with tempfile.TemporaryDirectory() as tmp, patch("time.monotonic_ns", side_effect=count(1, 5_000_000_000)):
        root = Path(tmp)
        short_cases(root)
        failures(root)
        corrupt(*pauses(root))
        launcher(root)
        controller(root)
        supplementary_review(root)
    statistics()
    if options.calendar:
        calendar(*options.calendar)
    print(json.dumps(dict(tests=COUNT, model=stats.MODEL), sort_keys=True))


if __name__ == "__main__":
    main()
