"""Escenarios de coste para organizar ventanas. No calcula cocientes de rendimiento."""
import argparse
from collections import Counter
import json
from pathlib import Path

from pairs import records


def query(entries, times, memory):
    for entry in entries:
        spec = entry["spec"]
        key = spec["group"], spec["case"]
        if key not in times:
            continue
        timed = times[key]
        count = timed["n"]
        seconds = (entry["end_ns"] - entry["start_ns"]) * 1e-9
        if "arena" in entry:
            elapsed = seconds * count / spec["n"]
            yield Counter(seconds=elapsed, with_discards=elapsed, arena=elapsed)
            continue
        sides = timed["sides"]
        attempts = entry["attempts"]
        fresh = timed["fresh"]
        loops = len(attempts[-1])
        # El tiempo de pared restante incluye lectura, validación fuera del reloj,
        # arranque, cierre, comunicación y pausas entre operaciones.
        all_rows = entry["calibration"] + [r for a in attempts for r in a] + entry["memory"]
        charged = sum(v[1] for row in all_rows for v in row.values()) * 1e-9
        starts = len(spec["sides"]) + sum(len(row) for row in entry["memory"])
        overhead = max(0., seconds - charged) / starts
        calibration = sum(v[1] for row in entry["calibration"] for s, v in row.items() if s in sides) * 1e-9
        pair = sum(row[s][1] for row in attempts[-1] for s in sides) / (loops * 1e9)
        visits = 3*count if fresh else count+2
        timed_work = pair*visits
        extra = 2*count*overhead if fresh else 0
        setup = extra + 2*overhead
        independent = memory[key]["n"]
        rss_work = independent * (sum(row[s][1] for row in entry["memory"] for s in sides)
                                  / (len(entry["memory"]) * 1e9) + 2*overhead)
        total = calibration + timed_work + setup + rss_work
        discarded = sum(len(r) for r in attempts[:-1]) / loops
        yield Counter(seconds=total, with_discards=total+discarded*(timed_work+extra),
                      calibration=calibration, setup=setup, batches=timed_work, rss=rss_work)


def estimate(folder):
    config = folder / "derived"
    def load(name):
        return json.loads((config / (name+"-plan.json")).read_text())
    times = {(s["group"], s["case"]): s for s in load("time")}
    memory = {(s["group"], s["case"]): s for s in load("memory")}
    forecasts = list(query(records(folder / "paired"), times, memory))
    assert len(forecasts) == len(times) == 140
    totals = sum(forecasts, Counter())
    for raw, target in zip(records(folder / "storage"), load("storage"), strict=True):
        assert raw["spec"]["case"] == target["case"]
        duration = (raw["end_ns"] - raw["start_ns"]) / 1e9 * target["n"]/raw["spec"]["n"]
        totals.update(seconds=duration, with_discards=duration, storage=duration)
    return {name: round(value, 3) for name, value in totals.items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    print(json.dumps(estimate(p.parse_args().folder), indent=2))
