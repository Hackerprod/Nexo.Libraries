"""Manifiesto adicional de D. El piloto, sus tres planes y el verificador V2 son inmutables."""
import argparse
from collections import Counter, defaultdict
from functools import cache
import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile

from contracts import load
import pairs
import power
import reports
from sources import HERE, hashes, sha, write
import verify_migration

BASE = "7b45e655c8c08d5bc87573703f0b44e6fac97e21"
APPENDIX = "105fd0f575f09140924edf111d239a3f82b8a0ac"
PILOT = "c994fb5097ae3325a56a32879d06af1ed4b0caf070059e72cb5af52b82f930f3"
PLANS = {
    "time": "ca48eaacec1427b9ddc198ae90f6c16e0a5d8c633c6f5d73cadeed032c50ee2b",
    "memory": "7d81d7c1586b372c3b8657450f586ed23e2ce32587b77e7c0dbb5b3abc7718a4",
    "storage": "b4fcd989905e04848500aa9f54ba9e691d5335f109c59fb1c963ee295faa303b",
}
EXPECTED = "81a2983a28e287b1ebea4a3d2c70a183940c36eaf3deecc476dd90c6239313cd"
SPAN = 1200
FORMAT = 1


def runtime():
    if not __debug__ or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Se requiere Python 3.12 con aserciones activas")


def tooling():
    names = sorted(p.name for p in HERE.iterdir() if p.is_file() and p.suffix in (".py", ".c", ".in", ".cc", ".h"))
    historic = sorted(p.name for p in HERE.parent.glob("*.py"))
    return dict(version=FORMAT, controller=sha(HERE / "blockctl.py"),
                migration=hashes(HERE, names), bench=hashes(HERE.parent, historic))


def originals(pilot):
    runtime()
    assert sha(pilot / "sha256.json") == PILOT
    assert verify_migration.seal(pilot) == load(pilot / "sha256.json")
    plans = {}
    for kind, digest in PLANS.items():
        path = pilot / "derived" / (kind + "-plan.json")
        assert sha(path) == digest
        plans[kind] = load(path)
    return plans


def lengths(n, capacity):
    assert capacity in (1, 2, 4) and n % 2 == 0 and n >= 10
    if capacity == 1:
        return [1] * n
    q, r = divmod(n-2, capacity)
    return [capacity] * (q//2) + [1] + [capacity] * (q-q//2) + ([r] if r else []) + [1]


def partition(signs, sizes, phase):
    """Cinco inicios circulares por bloque. En ausencia de empates basta contar positivos."""
    assert len(signs) == 10 and phase in (0, 1)
    assert set(signs) <= {"+", "-", "0"}
    short = "0" not in signs
    result = []
    for length in sizes:
        choices = []
        for start in range(phase, 10, 2):
            unit = (signs * 2)[start:start+length]
            choices.append((unit.count("+"), 0 if short else unit.count("-")))
        result.append(tuple(sorted(choices)))
        phase = (phase + length) % 2
    return sum(sizes), short, tuple(sorted(Counter(result).items()))


@cache
def exact(n, short, groups):
    mass = {(0, 0): 1}
    total = 1
    for quintet, mult in groups:
        weights = Counter(quintet)
        for _ in range(mult):
            nxt = defaultdict(int)
            for (a, b), w in weights.items():
                for (x, y), weight in mass.items():
                    nxt[x+a, y+b] += weight * w
            mass = nxt
            total *= 5
    assert sum(mass.values()) == total
    bound = n - power.rank(n)[0]
    favor = opposite = 0
    for (positive, negative), w in mass.items():
        if short:
            negative = n - positive
        if positive > bound:
            favor += w
        elif negative > bound:
            opposite += w
    return favor, favor + opposite, total


@cache
def simulation(n, short, groups):
    """Reiniciar la misma semilla por distribución y recorrer las quíntuplas lexicográficamente."""
    rng = random.Random(power.SEED)
    draws = [power.draw_function(rng, quintet, mult) for quintet, mult in groups]
    bound = n - power.rank(n)[0]
    favor = opposite = 0
    for _ in range(power.SIMULATIONS):
        positive = negative = 0
        for draw in draws:
            p, q = draw()
            positive += p
            negative += q
        if short:
            negative = n-positive
        if positive > bound:
            favor += 1
        elif negative > bound:
            opposite += 1
    return favor, favor + opposite


def scenarios(row, arms):
    assert set(arms) == set(power.DELTAS)
    result = {}
    valid = not row["unresolved"] and set(row["dependence"].split()) <= {"power4"}
    for name, arm in arms.items():
        assert arm["planned"] == row["planned"] and arm["first"] == row["first"]
        flags = power.shifts(json.loads(row["ratios"]), name)
        assert arm["signs"] == "".join({-1: "-", 0: "0", 1: "+"}[x] for x in flags)
        null = name == "null"
        if not null and arm["requested"] != "True":
            continue
        result[name] = arm["signs"]
        if not null:
            valid &= bool(arm["first82"])
            for w in (1, 2, 4):
                valid &= float(arm[f"b{w}_pchosen"]) >= .82 and float(arm[f"mc{w}_directed_lo"]) >= .80
        else:
            valid &= all(float(arm[f"b{w}_bothchosen"]) <= .05 for w in (1, 2, 4))
    assert {"regression", "exclusion", "null"} <= result.keys()
    return valid, result


def choose(index, row, arms, checks):
    eligible, targets = scenarios(row, arms)
    if not eligible:
        return 1, "v2"
    n = int(row["planned"])
    for b in (4, 2):
        sizes = lengths(n, b)
        if len(sizes) < 10:
            continue
        passed, rows = True, []
        for scenario, signs in targets.items():
            for phase in (0, 1):
                key = partition(signs, sizes, phase)
                positive, both, total = exact(*key)
                null = scenario == "null"
                ok = 20 * both <= total if null else 50 * positive >= 41 * total
                passed &= ok
                rows.append((key, dict(index=index, group=row["group"], case=row["case"], capacity=b,
                                       scenario=scenario, phase=phase, signs=signs, exact_ok=ok, tested=False,
                                       directed=positive/total, bilateral=both/total, hits="", simulated="",
                                       se="", lo="", hi="")))
        if not passed:
            checks.extend(r for _, r in rows)
            continue
        verified = True
        for key, r in rows:
            null = r["scenario"] == "null"
            hits = simulation(*key)[int(null)]
            estimate, se, lo, hi = power.confidence(hits)
            r.update(tested=True, hits=hits, simulated=estimate, se=se, lo=lo, hi=hi)
            verified &= null or lo >= .80
            checks.append(r)
        return (b, "grouped") if verified else (1, "simulation")
    return 1, "exact"


def costs(raw, n, g):
    """Duraciones en segundos. Dos calentamientos por bloque y dos procesos para calibrar."""
    wall = (raw["end_ns"] - raw["start_ns"]) * 1e-9
    if "arena" in raw:
        sec = wall*n/raw["spec"]["n"]
        return sec, sec, 0
    sides = raw["spec"]["sides"][:2]
    attempts = raw["attempts"]
    rows = raw["calibration"] + [r for a in attempts for r in a] + raw["memory"]
    charged = sum(v[1] for r in rows for v in r.values()) * 1e-9
    launches = len(raw["spec"]["sides"]) + sum(map(len, raw["memory"]))
    overhead = max(0., wall-charged)/launches
    calib = sum(v[1] for r in raw["calibration"] for s, v in r.items() if s in sides) * 1e-9
    batch = sum(r[s][1] for r in attempts[-1] for s in sides)/(len(attempts[-1])*1e9)
    measure = batch*(n+2*g) + 2*g*overhead
    total = calib + 2*overhead + measure
    discarded = sum(map(len, attempts[:-1]))/len(attempts[-1])
    rss = sum(r[s][1] for r in raw["memory"] for s in sides)/(len(raw["memory"])*1e9) + 2*overhead
    return total, total + measure*discarded, rss


def slots(items):
    """Fijar los cortes por el coste con descartes. Nunca dividir una serie."""
    result = []
    for i, item in enumerate(items):
        seconds = item["with_discards"]
        if not result or result[-1]["kind"] != item["kind"] or result[-1]["seconds"]+seconds > SPAN:
            result.append(dict(slot=len(result), kind=item["kind"], start=i, stop=i, seconds=0.))
        result[-1]["stop"] = i+1
        result[-1]["seconds"] += seconds
    return result


def make(pilot):
    plans = originals(pilot)
    ratios = {(r["group"], r["case"]): r for r in reports.rows(pilot / "derived/ratios.csv")
              if r["metric"] == "time" and r["plan"] == "True"}
    sensitivity = defaultdict(dict)
    for r in reports.rows(pilot / "derived/sensitivity.csv"):
        if r["metric"] == "time":
            sensitivity[r["group"], r["case"]][r["scenario"]] = r
    initial = {(r["spec"]["group"], r["spec"]["case"]): r for r in pairs.records(pilot / "paired")}
    memory_cost = {}
    items, checks, lines = [], [], []
    capacities = Counter()
    for i, spec in enumerate(plans["time"]):
        key = spec["group"], spec["case"]
        row, n = ratios[key], spec["n"]
        assert [row["A"], row["B"]] == spec["sides"] and n == int(row["planned"])
        assert all([r["A"], r["B"]] == spec["sides"] for r in sensitivity[key].values())
        if "arena" in initial[key]:
            b, reason = 1, "arena"
        else:
            assert spec["fresh"] and not spec["rss"]
            b, reason = choose(i, row, sensitivity[key], checks)
            lines.append("\t".join(map(str, (i, *key, n, b, ",".join(map(str, lengths(n, b)))))) + "\n")
            capacities[b] += 1
        sizes = lengths(n, b)
        normal, retry, rss = costs(initial[key], n, len(sizes))
        memory_cost[key] = rss
        items.append(dict(kind="time", index=i, spec=spec, capacity=b, sizes=sizes,
                          reason=reason, seconds=normal, with_discards=retry))
    assert len(ratios) == len(items) == 140 and capacities == {1: 59, 2: 9, 4: 68}
    text = "".join(lines)
    assert hashlib.sha256(text.encode()).hexdigest() == EXPECTED
    for i, spec in enumerate(plans["memory"]):
        sec = memory_cost[spec["group"], spec["case"]] * spec["n"]
        items.append(dict(kind="memory", index=i, spec=spec, capacity=1, sizes=[1]*spec["n"],
                          reason="rss", seconds=sec, with_discards=sec))
    for i, (raw, spec) in enumerate(zip(pairs.records(pilot / "storage"), plans["storage"], strict=True)):
        assert raw["spec"]["case"] == spec["case"]
        sec = (raw["end_ns"] - raw["start_ns"])/1e9 * spec["n"]/raw["spec"]["n"]
        items.append(dict(kind="storage", index=i, spec=spec, capacity=1, sizes=[1]*spec["n"],
                          reason="storage", seconds=sec, with_discards=sec))
    selected = [c for c in checks if c["tested"] and c["scenario"] != "null"]
    null = [c for c in checks if c["tested"] and c["scenario"] == "null"]
    assert len(selected) == 344 and len(null) == 154
    assert round(min(r["directed"] for r in selected), 6) == .822656
    assert round(min(r["lo"] for r in selected), 6) == .813494
    assert round(max(r["bilateral"] for r in null), 6) == .048978
    assert len(items) == 344
    sec, retry = [sum(r[k] for r in items) for k in ("seconds", "with_discards")]
    assert (round(sec), round(retry)) == (24404, 28330)
    meta = dict(format=FORMAT, reference=BASE, appendix=APPENDIX, pilot=PILOT, plans=PLANS, tools=tooling(),
                calendar=EXPECTED, seed=power.SEED, simulations=power.SIMULATIONS, window=SPAN,
                seconds=sec, with_discards=retry, slots=slots(items), items=items)
    return meta, text, checks


def supplement(pilot, manifest, indices):
    assert indices == sorted(set(indices))
    raw = {(r["spec"]["group"], r["spec"]["case"]): r for r in pairs.records(pilot / "paired")}
    items = []
    for i in indices:
        original = manifest["items"][i]
        assert original["kind"] == "time" and original["index"] == i and original["capacity"] > 1
        spec = original["spec"]
        n = spec["n"]
        normal, retry, _ = costs(raw[spec["group"], spec["case"]], n, n)
        items.append(dict(original, kind="supplement", capacity=1, sizes=[1]*n, reason="supplement",
                          seconds=normal, with_discards=retry))
    return dict(items=items, slots=slots(items), window=SPAN)


def emit(pilot, out):
    manifest, lines, checks = make(pilot)
    out.mkdir(parents=True)
    write(out / "manifest.json", manifest)
    (out / "calendar.tsv").write_text(lines)
    reports.save(out / "phases.csv", checks)
    write(out / "sha256.json", verify_migration.seal(out))


def check(pilot, folder, *, complete):
    originals(pilot)
    assert verify_migration.seal(folder) == load(folder / "sha256.json")
    assert sha(folder / "calendar.tsv") == EXPECTED
    if complete:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan"
            emit(pilot, path)
            assert verify_migration.seal(path) == verify_migration.seal(folder)
    data = load(folder / "manifest.json")
    assert data["pilot"] == PILOT and data["plans"] == PLANS and data["tools"] == tooling()
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pilot", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--emit", action="store_true")
    args = p.parse_args()
    runtime()
    verify_migration.verify(args.pilot, False, True, None)
    if args.emit:
        emit(args.pilot, args.folder)
    result = check(args.pilot, args.folder, complete=not args.emit)
    print(EXPECTED, len(result["items"]), len(result["slots"]), result["seconds"], result["with_discards"])
