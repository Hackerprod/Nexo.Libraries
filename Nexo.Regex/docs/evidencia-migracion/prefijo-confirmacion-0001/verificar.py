"""Recomponer el primer tramo de D y contrastarlo con la campaña si está disponible."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path("docs/evidencia-migracion")
ARCHIVE = Path(__file__).resolve().parent
sys.path.insert(0, str((ROOT / "validacion-controlador/f44f98e").resolve()))
from piloto import check_arena, digest, load


def seal(obj):
    return sha256(json.dumps(obj, separators=(",", ":")).encode()).hexdigest()


def iso(ns):
    seconds, fraction = divmod(ns, 10**9)
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + f".{fraction:09d}Z"


def stats(samples):
    center = median(samples)
    return dict(median=str(center), mad=str(median(abs(x-center) for x in samples)))


def metrics(data):
    output = {}
    for label, subset in [("total", data), ("AB", data[::2]), ("BA", data[1::2])]:
        result = dict(pairs=len(subset))
        for field in ("ns_per_run", "rss_kib"):
            a, b = ([pair[s][field] for pair in subset] for s in ("old", "new"))
            result[field] = dict(old=stats(a), new=stats(b),
                                 new_over_old=stats([y/x for x, y in zip(a, b, strict=True)]))
            for side, values in (("old", a), ("new", b)):
                if field == "rss_kib":
                    result[field][side]["max"] = int(max(values))
                else:
                    rate = F(7152839 * 10**9, 2**20) / median(values)
                    result[field][side].update(mib_s=str(rate), mib_s_13=str(rate*13))
        output[label] = result
    return output


def campaign(path, start, head):
    assert digest(path / "identity.json") == start["identity"]
    assert digest(path / "schedule.json") == start["schedule"]
    for filename in ("records/0000.json.gz", "prefixes/0001.json"):
        assert (path / filename).read_bytes() == (ARCHIVE / filename).read_bytes()
    continuation(path, start, head)


def continuation(path, start, head):
    data = (ARCHIVE / "attempts.jsonl").read_bytes()
    with (path / "attempts.jsonl").open("rb") as stream:
        assert stream.read(len(data)) == data
        seventh = stream.readline()
    if seventh:
        link = json.loads(seventh)
        assert link["seq"] == head["count"] and link["cursor"] == head["cursor"]
        assert link["action"] == "window-open" and link["previous"] == head["previous"]
        assert link["identity"] == start["identity"]
    else:
        assert load(path / "head.json") == head and not (path / "current.part").exists()


def arena(folder, live):
    start = load(ROOT / "validacion-controlador/f467172/preparacion.json")
    plan = ROOT / "controlador-confirmacion-plazos"
    assert digest(plan / "sha256.json") == start["plan"]
    assert digest(plan / "manifest.json") == start["schedule"]
    assert digest(ROOT / "compiladores/sha256.json") == start["pilot"]
    assert digest(ROOT / "compiladores/inputs.json") == start["inputs"]
    schedule = load(plan / "manifest.json")
    slot, item = schedule["slots"][0], schedule["items"][0]
    assert slot == start["first_slot"] and item["spec"] == start["first_job"]
    assert item["index"] == 0 and item["kind"] == "time" and item["spec"]["n"] == 210
    assert item["spec"]["group"] == "nexo" and item["spec"]["case"] == "arena.log" and item["spec"]["rss"]
    trace = folder / "attempts.jsonl"
    prefix_chain = [json.loads(b) for b in trace.read_bytes().splitlines()]
    window, opened, phase, result, closed, end = prefix_chain
    assert [e["action"] for e in prefix_chain] == [
        "window-open", "series-open", "attempt-open", "attempt-close", "series-close", "window-close"]
    assert window["slot"] == slot and window["cursor"] == 0 and end["cursor"] == 1
    assert window["identity"] == end["identity"] == start["identity"] and end["reason"] == "ok"
    assert opened["index"] == 0 and opened["item"] == seal(item) and opened["cpu"] == 3
    assert phase["epoch"] == result["epoch"] == phase["start"] == result["start"] == 0 and result["stop"] == 420
    assert result["status"] == closed["status"] == "ok"
    previous, tick = start["identity"], 0
    for i, event in enumerate(prefix_chain):
        assert event["seq"] == i and event["previous"] == previous and event["time_ns"] >= tick
        previous, tick = seal(event), event["time_ns"]
    data = folder / "records/0000.json.gz"
    assert digest(data) == closed["sha256"]
    row = json.loads(gzip.decompress(data.read_bytes()))
    assert row["index"] == 0 and row["item"] == item and row["spec"] == item["spec"] and row["cpu"] == 3
    assert row["attempts"] == [dict(epoch=0, start=0, stop=420, status="ok")] and row["status"] == "ok"
    assert all(event["uid"] == row["uid"] for event in prefix_chain[1:-1])
    assert opened["time_ns"] <= row["start_ns"] <= phase["time_ns"] < result["time_ns"]
    assert result["time_ns"] <= row["end_ns"] <= closed["time_ns"]
    assert len(row["events"]) == 420 and seal(row["events"]) == result["events"]
    clock, monotonic = phase["time_ns"], 0
    sides, orders, pids, pairs = Counter(), Counter(), set(), []
    for i, event in enumerate(row["events"]):
        k, pos = divmod(i, 2)
        side = ("old", "new")[(k+pos) % 2]
        assert event["id"] == row["uid"] + "/" + str(i) and event["pid"] > 0 and event["cpu"] == 3
        assert event["side"] == side and event["stage"] == "arena" and event["op"] == "program"
        assert event["epoch"] == event["round"] == 0 and event["block"] == k and "fault" not in event
        assert clock <= event["start_ns"] < event["end_ns"] <= result["time_ns"]
        assert monotonic <= event["mono_start_ns"] < event["mono_end_ns"]
        clock, monotonic = event["end_ns"], event["mono_end_ns"]
        v = event["value"]
        assert v["status"] == 0 and type(v["rss_kib"]) is int and v["rss_kib"] > 0
        assert type(v["ns"]) is int and 0 < v["ns"] <= min(300_000_000_000, monotonic-event["mono_start_ns"])
        assert set(v["sha256"]) == {"log"}
        check_arena("arena.log", v)
        assert v["mib_s"] == 7152839 * 10 / (v["ns"] * 1e-9 * 2**20) and v["mib_s_13"] == 13*v["mib_s"]
        sides[side] += 1
        pids.add(event["pid"])
        if not pos:
            orders[side] += 1
            pairs.append({})
        pairs[-1][side] = dict(ns_per_run=F(v["ns"], v["runs"]), rss_kib=F(v["rss_kib"]))
    assert sides == {"old": 210, "new": 210} and orders == {"old": 105, "new": 105}
    expected = dict(count=6, previous=previous, cursor=1, windows=1)
    assert load(folder / "prefixes/0001.json") == expected
    if live is not None:
        campaign(live, start, expected)
    execution = folder / "ejecucion"
    shell = load(folder / "diagnostico-bash.json")
    for key in ("run_exit", "run_output"):
        assert digest(folder / shell[key+"_file"]) == shell[key+"_sha256"]
    assert int((execution / "salida.txt").read_text()) == shell["run_exit"] == 0
    before, description, after = (execution / "run.txt").read_text().splitlines()
    assert description == "1/344 time 0 arena.log"
    assert json.loads(before) == dict(done=0, total=344, ledger_entries=0, failures=0, windows=0,
                                      next_slot=slot, stopped=False, changed=False)
    assert json.loads(after) == load(execution / "estado.json") == dict(
        done=1, total=344, ledger_entries=6, failures=0, windows=1,
        next_slot=schedule["slots"][1], stopped=False, changed=False)
    assert (execution / "inicio.txt").read_text().strip() <= iso(window["time_ns"])
    assert iso(end["time_ns"]) <= (execution / "fin.txt").read_text().strip()
    return dict(controller="f467172dcfa817e6ab6cdc25b5288e360a6b8333",
                validation="562cd17d8c89f60e07d396c53eb574c71a04b4bc",
                pilot=start["pilot"], plan=start["plan"], identity=start["identity"],
                prefix=expected, attempts_sha256=digest(trace), series_sha256=closed["sha256"],
                processes=sides, distinct_pids=len(pids), first_side=orders,
                started_utc=iso(window["time_ns"]), ended_utc=iso(end["time_ns"]),
                wall_ns=end["time_ns"]-window["time_ns"], rss=420, warmup=840, measured=4200,
                descriptive=metrics(pairs))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    parser = argparse.ArgumentParser()
    parser.add_argument("--campana", type=Path, help="copia del directorio privado o de la campaña publicada")
    report = arena(ARCHIVE, parser.parse_args().campana)
    print(json.dumps(report, indent=2))
