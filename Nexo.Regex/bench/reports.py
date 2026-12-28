"""Reducción reproducible de las series crudas. No redondea antes de comparar."""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

from cases import ENGINES


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def save(path, table):
    with path.open("w", newline="") as f:
        if table:
            writer = csv.DictWriter(f, table[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)


def stats(ns):
    median = statistics.median(ns)
    mad = statistics.median(abs(v - median) for v in ns)
    return median, mad


def rate(nbytes, ns):
    return nbytes * 1e9 / (ns * 2**20)


def ratio_table(summary):
    times = defaultdict(dict)
    for row in summary:
        if row["status"] == "ok":
            times[row["case"]][row["engine"]] = row["ns_per_op"]
    out = []
    for case, engines in times.items():
        if "nexo" not in engines:
            continue
        result = {"case": case}
        for engine in ENGINES[1:]:
            result["nexo_over_" + engine] = engines["nexo"] / engines[engine] if engine in engines else ""
        out.append(result)
    return out


def reason(name):
    if name.startswith("adverse."):
        return "bounded-nfa"
    if name.endswith(".template"):
        return "capture-scan"
    if ".log." in name:
        label = name.split(".")[-1]
        if label in ("emails", "ips"):
            return "class-delimiter"
        if label in ("methods", "bots", "suspicious", "tokens"):
            return "alternatives"
        return "prefix-candidates"
    if ".begin." in name:
        return "first-hit"
    if ".end." in name or ".missing." in name:
        return "byte-search"
    if ".pairs." in name:
        return "capture-scan"
    return "single-atom"


def operations(directory):
    env = json.loads((directory / "environment.json").read_text())
    jobs = {r["case"]: r for r in rows(directory / "cases.csv")}
    raw = defaultdict(list)
    for record in rows(directory / "raw.csv"):
        raw[(record["case"], record["engine"], record["epoch"])].append(record)
    summary = []
    for row in rows(directory / "status.csv"):
        name, engine, epoch = row["case"], row["engine"], row["epoch"]
        job = jobs[name]
        nbytes = int(job["bytes"])
        result = dict(case=name, engine=engine, status=row["status"], bytes=nbytes, reps="",
                      ns_per_op="", mad_ns="", mib_s="", rss_kib=row["rss_kib"], error=row["error"])
        data = raw[name, engine, epoch]
        if row["status"] != "failed":
            warmups = [r for r in data if r["phase"] == "warmup"]
            samples = [r for r in data if r["phase"] == "sample"]
            if len(warmups) != 2 or len(samples) != env["samples"]:
                raise ValueError(f"Serie incompleta {name}/{engine}")
            for r in warmups + samples:
                if int(r["ns"]) < env["minimum_ns"] or r["reps"] != samples[0]["reps"]:
                    raise ValueError(f"Lote inválido {name}/{engine}")
                for value in "abc":
                    reps = 1 if job["op"] == "compile" and value != "a" else int(r["reps"])
                    if int(r[value]) != reps * int(job["expected_" + value]):
                        raise ValueError(f"Control inválido {name}/{engine}/{value}")
            median, mad = stats([int(s["ns"]) / int(s["reps"]) for s in samples])
            result.update(reps=int(samples[0]["reps"]), ns_per_op=median, mad_ns=mad,
                          mib_s=rate(nbytes, median) if row["status"] == "ok" else "")
        summary.append(result)
    targets = {(key, e) for key, job in jobs.items() for e in job["engines"].split()}
    measured = {(r["case"], r["engine"]) for r in summary}
    if targets != measured or len(summary) != len(measured):
        raise ValueError(f"Conjunto incompleto o duplicado. Faltan {sorted(targets - measured)[:5]}")
    ratios = ratio_table(summary)
    watches = []
    for row in ratios:
        case = row["case"]
        if int(jobs[case]["bytes"]) < 2**20:
            continue
        for engine in ("re2", "pcre2", "pcre2-jit"):
            ratio = row["nexo_over_" + engine]
            if ratio and (ratio > 5 or ratio < 0.2):
                watches.append(dict(case=case, engine=engine, nexo_over_ref=ratio,
                                    nexo_over_general=row["nexo_over_general"], family=reason(case)))
    save(directory / "summary.csv", summary)
    save(directory / "ratios.csv", ratios)
    save(directory / "investigate.csv", watches)
    print(len(summary), "series,", len(ratios), "filas de cocientes,", len(watches), "diferencias >5×")
    if any(r["status"] == "failed" for r in summary):
        raise RuntimeError("Hay fallos, consultar status.csv")


def langarena(directory):
    inputs = json.loads((directory / "results.json").read_text())
    grouped = defaultdict(list)
    for row in inputs["samples"]:
        grouped[(row["case"], row["engine"])].append(row)
    summary = []
    for (case, engine), records in grouped.items():
        ok = all(r["status"] == "ok" for r in records)
        item = dict(case=case, engine=engine, status="ok" if ok else "failed", samples=len(records),
                    bytes="", ns_per_op="", mad_ns="", mib_s="", mib_s_13="", rss_kib="")
        if ok:
            median, mad = stats([r["ns"] / r["runs"] for r in records])
            nbytes = records[0]["input_bytes"]
            mib_s = rate(nbytes, median)
            item.update(bytes=nbytes, ns_per_op=median, mad_ns=mad, mib_s=mib_s,
                        mib_s_13=13 * mib_s if case == "log" else "",
                        rss_kib=max(r["rss_kib"] for r in records))
        summary.append(item)
    save(directory / "summary.csv", summary)
    save(directory / "ratios.csv", ratio_table(summary))
    if any(r["status"] == "failed" for r in summary):
        raise RuntimeError("Hay fallos, consultar results.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    d = p.parse_args().directory
    if (d / "cases.csv").exists():
        operations(d)
    else:
        langarena(d)
