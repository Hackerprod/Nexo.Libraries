"""Recalcula controles, órdenes, intentos, cocientes e intervalos a partir de las rondas."""
from collections import Counter
from fractions import Fraction
import json
import math

from inventory import cases, corpora
from pairs import FLOOR, TARGET, NATIVE, order, records
from power import diagnose, stats
from sources import VARIANTS
import reports


def check_arena(row, mode, case, measured):
    cfg = corpora.CONFIG[mode]
    rows, warm, runs, checksum = cfg[case]
    if case == "log":
        values = cfg["counts"] * (warm + runs)
        count = sum(cfg["counts"])
        files = ("log",)
        size = 1344 if mode == "test" else 7152839
    else:
        values = [cfg["length"]] * (warm + runs)
        count = 3 * rows + 1
        files = ("tpl", "out")
        size = 1500 if mode == "test" else 6011872
        assert row["djb2"] == cfg["hash"]
    assert row["mode"] == mode and row["case"] == case
    assert row["warmup"] == warm and row["runs"] == runs and row["checksum"] == checksum
    assert row["selected"] == count and row["input_bytes"] == size
    assert row["values"] == values and row["sha256"] == {key: cfg["files"][key] for key in files}
    if measured:
        assert row["ns"] > 0 and row["rss_kib"] > 0
        assert row["mib_s"] == size * runs / (row["ns"] * 1e-9 * 2**20)
        if case == "log":
            assert row["mib_s_13"] == row["mib_s"] * 13
    else:
        assert row["code"] == 0


def check_batch(job, value, reps, memory=False):
    assert len(value) == 5 + int(memory) and all(type(v) is int for v in value)
    assert value[0] == reps > 0 and value[1] > 0
    job.check(value[2:5], reps)
    if memory:
        assert value[-1] > 0


def check_operations(entry, job, total):
    spec = entry["spec"]
    sides, index = spec["sides"], entry["index"]
    counts = dict.fromkeys(sides, 1)
    pending = set(sides)
    for k, row in enumerate(entry["calibration"]):
        sequence = [key for key in order(sides, index, k) if key in pending]
        assert list(row) == sequence and sequence
        for side, value in row.items():
            check_batch(job, value, counts[side])
            count, ns = value[:2]
            if ns < 10_000_000:
                counts[side] = min(count * 100, max(count + 1, math.ceil(count * 15_000_000 / ns)))
            else:
                pending.remove(side)
                counts[side] = max(1, math.ceil(count * TARGET / ns))
            total["calibration"] += 1
    assert not pending
    attempts = entry["attempts"]
    n = spec["n"]
    fresh = spec.get("fresh", False)
    if fresh:
        assert not spec["rss"] and len(sides) == 2
        assert len(entry["pair_rss"]) == len(attempts)
    else:
        assert "pair_rss" not in entry
    length = 3*n if fresh else n+2
    assert 1 <= len(attempts) <= 9
    for epoch, attempt in enumerate(attempts):
        final = epoch == len(attempts) - 1
        assert 1 <= len(attempt) <= length
        if final:
            assert len(attempt) == length
        else:
            total["invalid_attempts"] += 1
        if fresh:
            peaks = entry["pair_rss"][epoch]
            assert len(peaks) == math.ceil(len(attempt) / 3)
            for k, row in enumerate(peaks):
                assert list(row) == order(sides, index + epoch, k)
                assert all(type(v) is int and v > 0 for v in row.values())
                total["new_workers"] += len(row)
        for k, row in enumerate(attempt):
            assert list(row) == order(sides, index + epoch, k)
            short = []
            for side, value in row.items():
                check_batch(job, value, counts[side])
                warm = k % 3 < 2 if fresh else k < 2
                total[("valid_" if final else "discarded_") + ("warmup" if warm else "samples")] += 1
                if value[1] < FLOOR:
                    short.append(side)
                    counts[side] = max(counts[side]+1, math.ceil(value[0] * TARGET / value[1]))
            assert bool(short) == (not final and k == len(attempt) - 1)
    assert set(entry["worker_rss"]) == set(sides)
    assert all(type(x) is int and x > 0 for x in entry["worker_rss"].values())
    assert len(entry["memory"]) == (n if spec["rss"] else 0)
    for k, row in enumerate(entry["memory"]):
        assert list(row) == order(sides[:2], index, k)
        for value in row.values():
            check_batch(job, value, 1, memory=True)
            total["rss_processes"] += 1


def check_series(entry, spec, jobs, total):
    assert entry["status"] == "ok" and entry["spec"] == spec
    assert entry["end_ns"] > entry["start_ns"] > 0
    assert spec["n"] >= 10 and spec["n"] % 2 == 0
    assert len(set(spec["sides"])) == len(spec["sides"])
    if spec["case"].startswith("arena."):
        assert len(entry["arena"]) == spec["n"]
        for k, row in enumerate(entry["arena"]):
            assert list(row) == order(spec["sides"], entry["index"], k)
            for value in row.values():
                check_arena(value, "run", spec["case"].split(".")[1], True)
                total["langarena_processes"] += 1
    else:
        check_operations(entry, jobs[spec["case"]], total)


def base_values(entry, jobs):
    spec = entry["spec"]
    if "arena" in entry:
        first = next(iter(entry["arena"][0].values()))
        return (first["input_bytes"], first["runs"], entry["arena"],
                [{s: Fraction(d["ns"], d["runs"]) for s, d in r.items()} for r in entry["arena"]],
                [{s: d["rss_kib"] for s, d in r.items()} for r in entry["arena"]])
    job = jobs[spec["case"]]
    size = len(job.pattern.encode()) if job.op == "compile" else (cases.DATA / job.source).stat().st_size
    rows = entry["attempts"][-1][2::3] if spec.get("fresh") else entry["attempts"][-1][2:]
    times = [{s: Fraction(d[1], d[0]) for s, d in r.items()} for r in rows]
    memory = [{s: d[-1] for s, d in r.items()} for r in entry["memory"]]
    return size, None, rows, times, memory


def comparison(spec, metric, rounds, side_a, side_b, power):
    ratios = [Fraction(r[side_b], r[side_a]) for r in rounds]
    turns = [list(r).index(side_a) < list(r).index(side_b) for r in rounds]
    row = dict(group=spec["group"], case=spec["case"], metric=metric, A=side_a, B=side_b,
               first="AB" if turns[0] else "BA",
               ratios=json.dumps(list(map(float, ratios)), separators=(",", ":")))
    result = diagnose(ratios, turns, power=power)
    fractions = {k: str(v) for k, v in result.items() if isinstance(v, Fraction)}
    row["exact"] = json.dumps(fractions, separators=(",", ":"))
    return dict(**row, **{k: float(v) if isinstance(v, Fraction) else v for k, v in result.items()})


def summary(entry, size, runs, rows, times, memory):
    spec = entry["spec"]
    for side in spec["sides"]:
        elapsed, spread = stats([r[side] for r in times])
        throughput = size * 1e9 / (2**20 * elapsed)
        rss = [r[side] for r in memory if side in r]
        peaks = [p[side] for p in entry["pair_rss"][-1]] if spec.get("fresh") else []
        center, mad = stats(rss) if rss else ("", "")
        yield dict(group=spec["group"], case=spec["case"], side=side,
                   attempts=len(entry.get("attempts", [None])), bytes=size,
                   n=len(rows), reps=runs or rows[0][side][0], ns_per_op=float(elapsed), mad_ns=float(spread),
                   exact_ns=str(elapsed),
                   mib_s=throughput, mib_s_13=throughput * 13 if spec["case"] == "arena.log" else "",
                   worker_peak_kib=entry.get("worker_rss", {}).get(side, ""), rss_n=len(rss),
                   fresh_workers=len(peaks), fresh_worker_max_kib=max(peaks) if peaks else "",
                   rss_kib=center, rss_mad_kib=mad, rss_max_kib=max(rss) if rss else "")


def relative(rows, names):
    # Las variantes se intercalan por separado. Esta tabla solo divide las medianas.
    lookup = {(r["group"], r["case"], r["side"]): Fraction(r["exact_ns"]) for r in rows}
    for r in rows:
        group, label, side = r["group"], r["case"], r["side"]
        if group != "nexo" or side not in names:
            continue
        general = lookup.get(("general", label, side))
        if not general:
            continue
        elapsed = lookup[group, label, side]
        result = dict(case=label, side=side, bytes=r["bytes"], nexo_over_general=float(elapsed / general))
        for ref in NATIVE:
            value = lookup.get((group, label, ref))
            result["nexo_over_" + ref] = float(elapsed / value) if value else ""
            result["exact_over_" + ref] = str(elapsed / value) if value else ""
        yield result


def investigations(rows):
    for row in rows:
        label = row["case"]
        if row["bytes"] < 1048576 and not label.endswith(".1048576"):
            continue
        for engine in NATIVE:
            factor = row["nexo_over_" + engine]
            value = Fraction(row["exact_over_" + engine]) if factor else None
            if value and (value > 5 or value < Fraction(1, 5)):
                yield dict(case=label, side=row["side"], engine=engine, ratio=factor,
                           family=reports.reason(label), bytes=row["bytes"])


def reduce(folder, jobs, tasks, names, *, power=True, partial=False):
    counts, summaries, pairs = Counter(), [], []
    processed = 0
    last = 0
    for i, entry in enumerate(records(folder)):
        spec = tasks[i]
        assert entry["start_ns"] >= last
        check_series(entry, spec, jobs, counts)
        last = entry["end_ns"]
        processed += 1
        size, runs, rows, times, memory = base_values(entry, jobs)
        summaries.extend(summary(entry, size, runs, rows, times, memory))
        if len(spec["sides"]) < 2:
            continue
        a, b = spec["sides"][:2]
        pairs.append(comparison(spec, "time", times, a, b, power))
        if memory:
            pairs.append(comparison(spec, "rss", memory, a, b, power))
        if spec["group"] == "primitive" and "memchr" in spec["sides"]:
            for side in [a, b]:
                pairs.append(comparison(spec, "time", times, "memchr", side, False))
    if not partial:
        assert processed == len(tasks)
    counts["series"] = processed
    relative_time = list(relative(summaries, names))
    return counts, dict(summary=summaries, ratios=pairs, native=relative_time,
                        investigate=list(investigations(relative_time)))


def save(target, table):
    target.mkdir(parents=True, exist_ok=True)
    for key, rows in table.items():
        reports.save(target / (key + ".csv"), rows)
