"""Reducción reproducible de las series crudas. No redondea antes de comparar."""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

from cases import ENGINES
from corpora import CONFIG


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
        if "nexo-primitives" in engines and "cpp-primitives" in engines:
            out.append(dict(case=case, nexo_over_cpp=engines["nexo-primitives"] / engines["cpp-primitives"]))
            continue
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
    if name.startswith(("ranges.", "captures.")) and ".log." in name:
        return "repeated-find"
    if name.endswith(".template"):
        return "template"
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
    manifest = rows(directory / "cases.csv")
    jobs = {r["case"]: r for r in manifest}
    if len(jobs) != len(manifest):
        raise ValueError("Casos duplicados en la matriz")
    states = rows(directory / "status.csv")
    last = {(r["case"], r["engine"]): int(r["epoch"]) for r in states}
    raw = defaultdict(list)
    rounds = defaultdict(list)
    numbers = {row["case"]: i for i, row in enumerate(manifest)}
    for record in rows(directory / "raw.csv"):
        case, engine, epoch = record["case"], record["engine"], record["epoch"]
        job = jobs[case]
        if not 0 <= int(epoch) <= last.get((case, engine), -1):
            raise ValueError(f"Intento desconocido {case}/{engine}/{epoch}")
        ranking = job["engines"].split().index(engine)
        # Tras un lote corto en la fase de muestras el trabajador
        # vuelve a calentarse, detrás de los que siguen midiendo.
        if record["phase"] == "warmup":
            ranking += len(job["engines"].split())
        n = int(record["reps"])
        if n <= 0 or int(record["ns"]) <= 0 or record["phase"] not in ("warmup", "calibrate", "sample"):
            raise ValueError(f"Registro inválido {case}/{engine}")
        for value in "abc":
            reps = 1 if job["op"] == "compile" and value != "a" else n
            if int(record[value]) != reps * int(job["expected_" + value]):
                raise ValueError(f"Control inválido {case}/{engine}/{value}")
        raw[(case, engine, epoch)].append(record)
        rounds[(case, int(record["round"]))].append((int(record["order"]), ranking))
    for (case, turn), order in rounds.items():
        ranks = [r for i, r in order]
        reverse = (numbers[case] + turn) % 2 == 1
        positions = [i for i, r in order]
        if ranks != sorted(set(ranks), reverse=reverse) or positions != sorted(set(positions)):
            raise ValueError(f"Orden de trabajadores inválido {case}/{turn}")
    summary = []
    for row in states:
        name, engine, epoch = row["case"], row["engine"], row["epoch"]
        job = jobs[name]
        nbytes = int(job["bytes"])
        result = dict(case=name, engine=engine, status=row["status"], bytes=nbytes, reps="",
                      ns_per_op="", mad_ns="", mib_s="", rss_kib=row["rss_kib"], error=row["error"])
        data = raw[name, engine, epoch]
        if row["status"] != "failed":
            warmups = [r for r in data if r["phase"] == "warmup"]
            samples = [r for r in data if r["phase"] == "sample"]
            calibration = [r for r in raw[name, engine, "0"] if r["phase"] == "calibrate"]
            if not calibration or int(calibration[-1]["ns"]) < 10_000_000:
                raise ValueError(f"Calibración incompleta {name}/{engine}")
            expected = "WorkLimit" if job["op"] == "limit" else "ok"
            if row["status"] != expected or int(row["rss_kib"]) <= 0:
                raise ValueError(f"Estado inválido {name}/{engine}")
            indices = [(r["phase"], int(r["index"])) for r in data if r["phase"] != "calibrate"]
            if indices != [("warmup", 0), ("warmup", 1)] + [("sample", i) for i in range(env["samples"])]:
                raise ValueError(f"Serie incompleta {name}/{engine}")
            for failed in range(int(epoch)):
                old = raw[name, engine, str(failed)]
                if not old or old[-1]["phase"] == "calibrate" or int(old[-1]["ns"]) >= env["minimum_ns"]:
                    raise ValueError(f"Intento invalidado sin justificación {name}/{engine}/{failed}")
            for r in warmups + samples:
                if int(r["ns"]) < env["minimum_ns"] or r["reps"] != samples[0]["reps"]:
                    raise ValueError(f"Lote inválido {name}/{engine}")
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
        # Incluir los objetivos de 1 MiB aunque se haya descartado
        # la fracción final de un bloque de 6 o 12 bytes.
        if "nexo_over_cpp" in row:
            ratio = row["nexo_over_cpp"]
            if ratio > 5 or ratio < 0.2:
                watches.append(dict(case=case, engine="cpp-primitives", nexo_over_ref=ratio,
                                    nexo_over_general="", family=case.split(".")[0]))
            continue
        if int(jobs[case]["bytes"]) < 2**20 and not case.endswith(".1048576"):
            continue
        for engine in ENGINES[1:]:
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
        if row["status"] != "ok":
            continue
        cfg, key = CONFIG[row["mode"]], row["case"]
        lines, warmup, runs, checksum = cfg[key]
        if (warmup, runs, checksum) != (row["warmup"], row["runs"], row["checksum"]):
            raise ValueError(f"Control de LangArena inválido {key}")
        if key == "log":
            values, files, selected = cfg["counts"], ("log",), sum(cfg["counts"])
        else:
            values, files, selected = [cfg["length"]], ("tpl", "out"), 3 * lines + 1
            if row["djb2"] != cfg["hash"]:
                raise ValueError("DJB2 inválido")
        if row["values"] != values * (warmup + runs) or row["selected"] != selected:
            raise ValueError(f"Componentes inválidos {key}")
        if row["sha256"] != {item: cfg["files"][item] for item in files}:
            raise ValueError(f"Huellas inválidas {key}")
        if min(row["rss_kib"], row["ns"], row["input_bytes"]) <= 0:
            raise ValueError(f"Medición inválida {key}")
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
