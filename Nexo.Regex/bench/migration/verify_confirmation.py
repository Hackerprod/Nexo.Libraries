"""Reconstrucción de la campaña independiente a partir de su propio registro."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import shutil
import tempfile

import confirm
from contracts import load
import followups
import inventory
import journal
import memory_report
import pairs
import power
import reports
from sources import sha, write
import tables
from verify_migration import NAMES, check_controls, collect, provenance, seal, verify

PARTS = ("confirm-time", "confirm-memory", "confirm-storage")


def identity(pilot, folder, jobs, plans):
    base = load(pilot / "paired/environment.json")
    env = load(folder / PARTS[0] / "environment.json")
    assert env.pop("controller") == sha(confirm.__file__)
    assert env["tasks"] == plans[0]
    assert load(folder / PARTS[1] / "environment.json") == dict(env, tasks=plans[1])
    assert load(folder / PARTS[2] / "environment.json")["cpu"] == env["cpu"]
    env["tasks"] = base["tasks"]
    provenance(folder, jobs, env)
    # Las rutas de las extracciones y huellas de binarios reconstruidos pueden diferir.
    diffs = []
    for name in NAMES:
        for label in ("binaries.json", "storage.json"):
            a = load(pilot / name / label)
            b = load(folder / name / label)
            assert a.keys() == b.keys()
            diffs.extend(dict(side=name, file=label, key=k, pilot=a[k], confirmation=b[k])
                         for k in a if a[k] != b[k])
        env["versions"][name]["binary"] = base["versions"][name]["binary"]
        assert sha(pilot / name / "requests.csv") == sha(folder / name / "requests.csv")
    assert env == base
    earliest = max(r["end_ns"] for part in ("paired", "storage") for r in pairs.records(pilot / part))
    periods = sorted((r["start_ns"], r["end_ns"]) for part in PARTS for r in pairs.records(folder / part))
    for start, end in periods:
        assert earliest <= start < end
        earliest = end
    return diffs


def peaks(folder):
    for r in pairs.records(folder):
        spec = r["spec"]
        for side in spec["sides"]:
            rss = [sample[side][-1] for sample in r["memory"]]
            mid, mad = power.stats(rss)
            yield dict(group=spec["group"], case=spec["case"], side=side,
                       rss_n=len(rss), rss_kib=mid, rss_mad_kib=mad, rss_max_kib=max(rss))


def key(r):
    return tuple(r[k] for k in ("group", "case", "metric", "A", "B"))


def dependence(b, gain):
    # Diagnóstico de D sin cambiar tamaño ni escoger resultados tras observarlos.
    ratios = json.loads(b["ratios"])
    n = len(ratios)
    details = {}
    problems = []
    for label in ("null", "regression", "exclusion", "gain"):
        if label == "gain" and not gain:
            continue
        flags = power.shifts(ratios, label)
        for width in (2, 4):
            key = f"post_{label}_{width}"
            hits = power.monte_carlo(flags, n, width)[int(label == "null")]
            p, se, lo, hi = power.confidence(hits)
            details[key] = p
            if (label == "null" and lo > .05) or (label != "null" and hi < .80):
                problems.append(key)
    details.setdefault("post_gain_2", "")
    details.setdefault("post_gain_4", "")
    if "order" in b["reasons"].split():
        problems.append("order")
    details["post_doubt"] = " ".join(problems)
    return details


def contrast(pilot, observed):
    reference = reports.rows(pilot / "derived/ratios.csv") + reports.rows(pilot / "derived/storage.csv")
    expected = [r for r in reference if int(r["planned"] or 0)]
    actual = {key(r): r for r in observed}
    assert len(actual) == len(expected) == len(observed)
    comparisons = []
    columns = ["n", "n_sign", "median", "mad", "lo", "hi", "ab", "ba", "order_factor", "sign_p"]
    for a in expected:
        b = actual[key(a)]
        assert b["n"] == int(a["planned"])
        out = {k: a[k] for k in ("group", "case", "metric", "A", "B", "unresolved", "dependence")}
        for prefix, fields in (("pilot_", a), ("confirmation_", b)):
            out.update({prefix + field: fields[field] for field in columns})
        # Indicadores para investigación. La interpretación y la atribución requieren revisión.
        out.update(dependence(b, "gain" in a["reasons"].split()))
        x, y = [{k: Fraction(v) for k, v in json.loads(r["exact"]).items()} for r in (a, b)]
        out.update(slower=x["lo"] > 1 and y["lo"] > 1,
                   above_threshold=x["lo"] > Fraction(21, 20) and y["lo"] > Fraction(21, 20),
                   unresolved_threshold=y["hi"] >= Fraction(21, 20),
                   order=y["order_factor"] >= Fraction(21, 20),
                   opposite_direction=(x["median"] - 1) * (y["median"] - 1) < 0,
                   gain=(not a["unresolved"] and not out["post_doubt"] and
                         max(x["median"], y["median"]) <= Fraction(19, 20) and
                         max(x["hi"], y["hi"], x["ab"], x["ba"], y["ab"], y["ba"]) < 1))
        comparisons.append(out)
    return comparisons


def derive(pilot, folder, jobs, dest):
    plans = [load(pilot / "derived" / (cat + "-plan.json")) for cat in ("time", "memory", "storage")]
    failures = {part: len(journal.failures(folder / part, tasks)) for part, tasks in zip(PARTS, plans, strict=True)}
    diffs = identity(pilot, folder, jobs, plans)
    counts, data = tables.reduce(folder / PARTS[0], jobs, plans[0], NAMES, power=False)
    tables.save(dest, {k: data[k] for k in ("summary", "ratios")})
    rss = followups.check_memory(folder / PARTS[1], jobs, plans[1])
    storage = memory_report.reduce(folder, folder / PARTS[2], plans[2], NAMES, power=False)
    comparisons = contrast(pilot, data["ratios"] + rss + storage)
    reports.save(dest / "binaries-changed.csv", diffs)
    reports.save(dest / "independent-rss.csv", list(peaks(folder / PARTS[1])))
    reports.save(dest / "memory-ratios.csv", rss)
    reports.save(dest / "storage.csv", storage)
    reports.save(dest / "both.csv", comparisons)
    write(dest / "counts.json", dict(series=counts, pilot=sha(pilot / "sha256.json"),
                                    failed_series=failures,
                                    checks=len(comparisons), changed_binaries=len(diffs),
                                    outcomes=Counter(k for r in comparisons for k in
                                                     ("slower", "above_threshold", "unresolved_threshold",
                                                      "order", "opposite_direction", "gain") if r[k]),
                                    memory_processes=2*sum(t["n"] for t in plans[1]),
                                    storage_processes=2*sum(t["n"] for t in plans[2])))


def check(pilot, folder, root):
    verify(pilot, False, False, None)
    if root is not None:
        collect(root, folder, PARTS)
    else:
        assert seal(folder) == load(folder / "sha256.json")
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        data = temp / "inputs"
        assert inventory.generate(data) == load(folder / "inputs.json") == load(pilot / "inputs.json")
        jobs = inventory.read(data)
        check_controls(folder, temp, False, data, jobs)
        dest = temp / "derived"
        derive(pilot, folder, jobs, dest)
        if root is not None:
            shutil.copytree(dest, folder / "derived")
            write(folder / "sha256.json", seal(folder))
        assert seal(dest) == seal(folder / "derived")
        print(load(dest / "counts.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pilot", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--collect", type=Path)
    options = p.parse_args()
    check(options.pilot.resolve(), options.folder.resolve(), options.collect and options.collect.resolve())
