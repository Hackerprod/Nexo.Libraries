"""Reducción de los procesos independientes de almacenamiento."""

import contracts
from followups import reasons
from pairs import order, records
from power import stats
from sources import sha
import storage
from tables import comparison


def tasks():
    return [dict(case=list(c), n=10) for c in storage.cases()]


def reduce(source, folder, specs, names, *, power=True):
    env = contracts.load(folder / "environment.json")
    assert env["names"] == names and env["tasks"] == specs
    assert env["tool"] == sha(storage.__file__)
    for name in names:
        bins = contracts.load(source / name / "binaries.json")
        assert env["sources"][name]["binaries"] == contracts.load(source / name / "storage.json")
        assert env["sources"][name]["measure"] == bins["bin/measure"]
    rows = []
    for i, entry in enumerate(records(folder)):
        spec = specs[i]
        case = spec["case"]
        assert entry["status"] == "ok" and entry["spec"] == spec and entry["end_ns"] >= entry["start_ns"]
        assert len(entry["memory"]) == spec["n"] >= 10
        raw = []
        for k, trial in enumerate(entry["memory"]):
            assert list(trial) == order(names, i, k)
            for rss, observed, status in trial.values():
                assert rss > 0 and observed == storage.expected(*case) and status == 0
            raw.append({s: v[0] for s, v in trial.items()})
        for other in names[1:]:
            key = dict(group="storage", case=".".join(map(str, case)))
            stat = comparison(key, "rss", raw, names[0], other, power)
            for key, side in zip(("a", "b"), (names[0], other), strict=True):
                peaks = [r[side] for r in raw]
                stat[key + "_kib"], stat[key + "_mad_kib"] = stats(peaks)
                stat[key + "_max_kib"] = max(peaks)
            rows.append(stat)
    assert len(rows) == len(specs) * (len(names) - 1)
    return rows


def schedule(rows):
    plan = {}
    for r in rows:
        if r["planned"]:
            k = r["case"]
            mode, n, scenario = k.split(".")
            target = max(plan.get(k, {}).get("n", 0), r["planned"])
            assert target >= (20 if reasons(r) else 10)
            plan[k] = dict(case=[mode, int(n), scenario], n=target)
    return list(plan.values())
