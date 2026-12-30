"""Reconstrucción fuera de la ventana. Los controles y la serie bruta se sellan antes de analizar."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
import json
from pathlib import Path
import shutil
from statistics import median
import tempfile

import block_log
import block_plan
import block_stats as stats
import blockctl
from contracts import load
import inventory
import power
import reports
from sources import sha, write
import tables
import verify_confirmation as v2
import verify_migration as migration


def signature(folder):
    return {k: v for k, v in migration.seal(folder).items()
            if k != "raw-seal.json" and not k.startswith("derived/")}


def intervals(state):
    for w in state["windows"]:
        item = dict(w)
        for k in ("start", "end"):
            item[k+"_utc"] = datetime.fromtimestamp(w[k+"_ns"]/1e9, tz=timezone.utc).isoformat()
        yield item


def process_rows(replay):
    """Calentamientos y útiles por bloque y lado, conservando el orden temporal."""
    data, warm, sizes = replay.times(), replay.warm, replay.item["sizes"]
    offset = 0
    for i, n in enumerate(sizes):
        side_a, side_b = replay.sides
        runs = data[offset:offset+n]
        for s in replay.sides:
            first, second = [Fraction(v[s][1], v[s][0]) for v in warm[2*i:2*i+2]]
            useful = [r[s] for r in runs]
            yield dict(index=replay.index, group=replay.spec["group"], case=replay.spec["case"],
                       block=i, offset=offset, length=n, side=s,
                       order="AB" if next(iter(runs[0])) == side_a else "BA",
                       warm1_ns=str(first), warm2_ns=str(second), first_ns=str(useful[0]),
                       last_ns=str(useful[-1]), median_ns=str(median(useful)),
                       last_first=float(useful[-1]/useful[0]), warm2_warm1=float(second/first),
                       first_warm2=float(useful[0]/second), peak_kib=replay.peaks[i][s],
                       ratio=str(median(r[side_b]/r[side_a] for r in runs)))
        offset += n


def audit_attempts(replay):
    row = replay.row
    for part in row["attempts"]:
        events = row["events"][part["start"]:part["stop"]]
        totals = Counter()
        for e in events:
            if e["op"] in ("open", "program"):
                totals["starts"] += 1
            if "fault" in e:
                totals["faults"] += 1
                continue
            kind = e["stage"]
            if e["op"] == "response":
                count, ns = e["value"][:2]
            elif e["op"] == "program" and kind == "arena":
                count, ns = e["value"]["runs"], e["value"]["ns"]
            else:
                continue
            totals[kind+"_lots"] += 1
            totals[kind+"_ns"] += ns
            totals[kind+"_runs"] += count
        entry = dict(index=row["index"], uid=row["uid"], kind=replay.item["kind"],
                     original=replay.index, series=row["status"], epoch=part["epoch"],
                     status=part["status"], starts=totals["starts"], faults=totals["faults"],
                     wall_ns=events[-1]["end_ns"]-events[0]["start_ns"] if events else 0)
        for name in ("calibration", "warmup", "sample", "arena", "memory"):
            for suffix in ("lots", "ns", "runs"):
                key = name+"_"+suffix
                entry[key] = totals[key]
        yield entry


def metrics(replay, output):
    spec, item = replay.spec, replay.item
    a, b = replay.sides
    if replay.samples:
        durations = replay.times()
        entry = dict(spec=spec, attempts=replay.row["attempts"])
        if replay.warm:
            job = replay.jobs[spec["case"]]
            size = len(job.pattern.encode()) if job.op == "compile" else (inventory.cases.DATA / job.source).stat().st_size
            entry.update(attempts=entry["attempts"][1:], pair_rss=[replay.peaks],
                         worker_rss={e["side"]: e["value"][0] for e in replay.row["events"]
                                     if e["op"] == "close" and e["stage"] == "calibration"})
            runs = None
            output["processes"].extend(process_rows(replay))
        else:
            first = replay.samples[0][a]
            size, runs = first["input_bytes"], first["runs"]
        for line in tables.summary(entry, size, runs, replay.samples, durations, replay.rss):
            side = line["side"]
            line.update(processes=len(item["sizes"]), warmup_pairs=len(replay.warm),
                        useful_pairs=len(replay.samples), useful_runs=line["n"]*line["reps"],
                        warmup_runs=sum(r[side][0] for r in replay.warm) if replay.warm
                        else sum(r[side]["warmup"] for r in replay.samples))
            output["summary"].append(line)
        result = tables.comparison(spec, "time", durations, a, b, False)
        output["ratios"].append(result)
        yield result, durations
    if replay.rss:
        storage = item["kind"] == "storage"
        if storage:
            spec = dict(group="storage", case=".".join(map(str, spec["case"])))
        result = tables.comparison(spec, "rss", replay.rss, a, b, False)
        for label, s in zip(("a", "b"), replay.sides, strict=True):
            rss = [r[s] for r in replay.rss]
            mid, mad = power.stats(rss)
            output["independent-rss"].append(dict(group=spec["group"], case=spec["case"],
                                                  side=s, rss_n=len(rss), rss_kib=mid,
                                                  rss_mad_kib=mad, rss_max_kib=max(rss)))
            if storage:
                result.update({label+"_kib": mid, label+"_mad_kib": mad, label+"_max_kib": max(rss)})
        tag = "storage" if storage else "ratios" if replay.samples else "memory-ratios"
        output[tag].append(result)
        yield result, replay.rss


def decision(item, pilot, current, post, extra, prior=None, prior_alerts=()):
    assert int(pilot["planned"]) == current["n"] == item["spec"]["n"]
    assert v2.key(pilot) == v2.key(current)
    flags = stats.signals(post, extra)
    repeat = item["capacity"] > 1 and bool(flags)
    doubts = []
    if pilot["unresolved"]:
        doubts.append("unresolved")
    if flags:
        doubts.append("diagnostics")
    changes = stats.disagree(pilot, current)
    if changes:
        doubts.append("review_pilot")
    a, b = stats.exact(pilot), stats.exact(current)
    if b["hi"] >= stats.LIMIT:
        doubts.append("threshold")
    slower = min(a["lo"], b["lo"]) > 1
    if slower:
        doubts.append("slower")
    gain = stats.strong_gain(pilot) and stats.strong_gain(current)
    extra_changes = []
    if prior:
        if any(stats.power_only([name]) for name in prior_alerts):
            doubts.append("primary_power")
        assert v2.key(prior) == v2.key(current) and int(prior["n"]) == current["n"]
        extra_changes = stats.disagree(prior, current)
        gain &= stats.strong_gain(prior)
        if extra_changes:
            doubts.append("review_primary")
        if stats.exact(prior)["hi"] >= stats.LIMIT:
            doubts.append("primary_threshold")
    return dict(index=item["index"], kind=item["kind"], metric=current["metric"],
                group=current["group"], case=current["case"], A=current["A"], B=current["B"],
                planned=current["n"], capacity=item["capacity"], blocks=len(item["sizes"]),
                post_doubt=post["post_doubt"], alerts=flags, power_only=stats.power_only(flags),
                repeat=repeat, pilot_unresolved=pilot["unresolved"], pilot_disagreement=changes,
                primary_alerts=list(prior_alerts), primary_disagreement=extra_changes, slower=slower,
                above_threshold=min(a["lo"], b["lo"]) > stats.LIMIT,
                opposite_direction=(a["median"]-1)*(b["median"]-1) < 0, pending=doubts,
                descriptive=bool(doubts), gain=bool(gain and not doubts),
                excludes_threshold=not doubts and b["hi"] < stats.LIMIT)


def derive(pilot, folder, jobs, dest, schedule, primary, diffs):
    output = defaultdict(list)
    observations, details, decisions = [], [], []
    totals = Counter()
    seen = set()
    reference = {v2.key(r): r for f in ("ratios", "storage")
                 for r in reports.rows(pilot / "derived" / (f+".csv")) if r["planned"]}
    prior, alerts = {}, {}
    if primary:
        alerts = {r["index"]: r["alerts"] for r in load(primary / "derived/decisions.json") if r["repeat"]}
        prior = {v2.key(r): r for r in reports.rows(primary / "derived/ratios.csv") if r["metric"] == "time"}
        earliest = load(primary / "derived/counts.json")["end_ns"]
    else:
        earliest = blockctl.elapsed_pilot(pilot)

    def consume(replay):
        output["attempts"].extend(audit_attempts(replay))
        if replay.row["status"] != "ok":
            return
        item = replay.item
        totals[item["kind"]+"_series"] += 1
        totals[item["kind"]+"_pairs"] += item["spec"]["n"]
        totals.update(replay.summary)
        for row, rounds in metrics(replay, output):
            key = v2.key(row)
            assert key not in seen
            seen.add(key)
            original = reference[key]
            observations.append(row)
            gain = "gain" in original["reasons"].split()
            post, scenarios = stats.v2_sensitivity(row, gain)
            extra = None
            if item["capacity"] > 1 or primary:
                assert row["metric"] == "time" and replay.warm
                extra = stats.diagnostics(rounds, item, row, gain)
            result = decision(item, original, row, post, extra, prior[key] if primary else None,
                              alerts[item["index"]] if primary else ())
            decisions.append(result)
            details.append(dict(index=item["index"], key=list(key), post=post, models=scenarios,
                                additional=extra, pilot=original["exact"], observed=row["exact"],
                                primary=prior[key]["exact"] if primary else None))

    state = block_log.read(folder, schedule, blockctl.CPU, jobs, consume, earliest=earliest)
    assert state["cursor"] == len(schedule["items"]) and state["windows"]
    output["windows"].extend(intervals(state))
    output["binaries-changed"].extend(diffs)
    if not primary:
        assert seen == reference.keys() and len(observations) == 348
        assert [totals[k+"_pairs"] for k in block_plan.PLANS] == [21032, 4298, 1034]
        output["both"] = v2.contrast(pilot, observations)
        indices = [r["index"] for r in decisions if r["repeat"]]
        assert len(indices) <= 77
        write(dest / "supplement.json", block_plan.supplement(pilot, schedule, indices))
    else:
        assert len(observations) == len(schedule["items"]) and not any(r["repeat"] for r in decisions)
        previous = load(primary / "derived/decisions.json")
        assert [r["index"] for r in previous if r["repeat"]] == [r["index"] for r in decisions]
        for r, row in zip(decisions, observations, strict=True):
            old = prior[v2.key(row)]
            output["both"].append(dict(group=r["group"], case=r["case"], A=r["A"], B=r["B"],
                                       primary=old["exact"], supplement=row["exact"],
                                       pilot=reference[v2.key(row)]["exact"],
                                       disagreement=" ".join(r["primary_disagreement"])))
    for name, rows in output.items():
        reports.save(dest / (name+".csv"), rows)
    write(dest / "decisions.json", decisions)
    write(dest / "diagnostics.json", dict(model=stats.MODEL, cases=details))
    write(dest / "counts.json", dict(totals=totals, failures=state["failures"], checks=len(observations),
                                     raw=sha(folder / "raw-seal.json"), end_ns=state["windows"][-1]["end_ns"],
                                     windows=len(state["windows"]), changed_binaries=len(diffs),
                                     starts=sum(r["starts"] for r in output["attempts"]),
                                     outcomes=Counter(k for r in decisions for k in
                                                      ("repeat", "power_only", "slower", "above_threshold",
                                                       "opposite_direction", "descriptive", "gain") if r[k])))


def review(pilot, plan, folder, primary, emit):
    block_plan.runtime()
    stats.runtime()
    assert not (folder / "differences").exists() and not (folder / "STOP").exists()
    if primary:
        review(pilot, plan, primary, None, False)
    else:
        migration.verify(pilot, False, False, None)
    schedule = blockctl.schedule_for(pilot, plan, primary, complete=True)
    info = load(folder / "identity.json")
    assert info["pilot"] == block_plan.PILOT and info["plan"] == sha(plan / "sha256.json")
    assert info["primary"] == (sha(primary / "sha256.json") if primary else None)
    if primary:
        expected = load(primary / "identity.json")
        assert dict(info, primary=None, schedule=expected["schedule"]) == expected
    assert info["schedule"] == sha(folder / "schedule.json") and schedule == load(folder / "schedule.json")
    if emit:
        assert not (folder / "sha256.json").exists() and not (folder / "derived").exists()
        cursor = block_log.read(folder, schedule, blockctl.CPU)["cursor"]
        assert cursor == len(schedule["items"])
        if not (folder / "raw-seal.json").exists():
            write(folder / "raw-seal.json", signature(folder))
    else:
        assert migration.seal(folder) == load(folder / "sha256.json")
    assert signature(folder) == load(folder / "raw-seal.json")
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        data, dest = temp / "inputs", temp / "derived"
        assert inventory.generate(data) == load(folder / "inputs.json") == load(pilot / "inputs.json")
        jobs = inventory.read(data)
        migration.check_controls(folder, temp, False, data, jobs)
        diffs = blockctl.provenance(pilot, folder, info, jobs)
        assert diffs == load(folder / "binaries-changed.json")
        dest.mkdir()
        derive(pilot, folder, jobs, dest, schedule, primary, diffs)
        assert signature(folder) == load(folder / "raw-seal.json")
        if emit:
            shutil.copytree(dest, folder / "derived")
            write(folder / "sha256.json", migration.seal(folder))
        assert migration.seal(dest) == migration.seal(folder / "derived")
        print(json.dumps(load(dest / "counts.json"), ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pilot", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--primary", type=Path)
    p.add_argument("--derive", action="store_true")
    args = p.parse_args()
    with blockctl.exclusive(args.folder):
        review(args.pilot, args.plan, args.folder, args.primary, args.derive)
