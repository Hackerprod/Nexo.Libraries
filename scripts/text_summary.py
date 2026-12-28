"""Tablas derivadas de los registros de text_measure.py. Mantener las muestras crudas."""
from collections import defaultdict
import csv
import json
from statistics import median, quantiles


def save(root, label, rows):
    if not rows:
        raise ValueError(f"Faltan datos de {label}")
    with (root / (label + ".csv")).open("w", newline="") as file:
        out = csv.DictWriter(file, list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def read(path):
    with path.open() as data:
        for line in data:
            yield json.loads(line)


def reservations(root, jobs):
    rows = []
    for sample in read(root / "counts.jsonl"):
        for job, data in zip(jobs, sample["rows"], strict=True):
            if data["name"] != job.name:
                raise ValueError(f"Carga fuera de orden {job.name}")
            prep, work, kept, end = data["phases"]
            n = job.size
            k = data["fields"]
            rows.append(dict(name=job.name, version=sample["version"], input_file=n, effective=job.effective,
                             fields=k, output=data["size"],
                             input_live=prep["live"], prep_peak=prep["peak"], alloc=work["born"],
                             requested=work["requested"], written=work["written"], inline=work["short"],
                             peak=work["peak"], held=kept["live"], buffers=kept["count"], end=end["live"],
                             written_per_byte=work["written"]/job.effective if job.effective else "",
                             held_per_byte=kept["live"]/job.effective if job.effective else "",
                             written_per_field=work["written"]/k if k else "", held_per_field=kept["live"]/k if k else ""))
    save(root, "reservations", rows)


def processes(root, mode, phase):
    grouped = defaultdict(list)
    path = root / f"{phase}-{mode}.jsonl"
    for sample in read(path):
        if sample["mode"] != mode or sample["status"] or sample["pid"] <= 0 or len(sample["affinity"]) != 1:
            raise ValueError(f"Falta el proceso o la afinidad en {path}")
        if sample.get("pair", 0) < 0:
            continue
        grouped[sample["version"]].append(sample)
    result = []
    for version, samples in grouped.items():
        row = dict(version=version, mode=mode, phase=phase, processes=len(samples),
                   limited_periods=sum(s["throttled"] for s in samples))
        for stat in ("wall", "cpu", "peak"):
            values = [s[stat] for s in samples]
            row[stat+"_q1"], row[stat+"_median"], row[stat+"_q3"] = quantiles(values, method="inclusive")
        result.append(row)
    return result


def memory(root, mode, expected):
    groups = defaultdict(list)
    rows = []
    cpu = {}
    for sample in read(root / f"memory-{mode}.jsonl"):
        [data] = sample["rows"]
        if len(sample["snapshots"]) != 5 or cpu.setdefault(sample["pair"], sample["affinity"]) != sample["affinity"]:
            raise ValueError(f"Pausas o CPU inconsistentes en {data['name']}")
        groups[data["name"], sample["version"]].append(sample)
    if set(groups) != {(name, version) for name in expected for version in ("base", "candidate")}:
        raise ValueError(f"Selección incompleta de memoria en {mode}")
    for (name, version), samples in groups.items():
        if sorted(s["pair"] for s in samples) != [0, 1, 2]:
            raise ValueError(f"Parejas ausentes en memoria de {name} {version}")
        stats = [s["snapshots"] for s in samples]
        row = dict(name=name, version=version, mode=mode, peak=median(s["peak"] for s in samples),
                   spans_before=sum(bool(points[0]["spans"]) for points in stats),
                   spans_new=sum(not p[0]["spans"] and any(q["spans"] for q in p) for p in stats))
        for key in ("VmData", "VmSize", "VmRSS"):
            row[key + "_baseline"] = median(p[0][key] for p in stats)
            for i, label in enumerate(("input", "both", "held", "released"), 1):
                row[key + "_" + label] = median(p[i][key] - p[0][key] for p in stats)
        rows.append(row)
    save(root, f"memory-{mode}", rows)


def by_size(root, mode, jobs):
    rows = []
    for sample in read(root / f"matrix-{mode}.jsonl"):
        for entry in sample["rows"]:
            j = jobs[len(rows) % len(jobs)]
            k = entry["fields"]
            if entry["name"] != j.name or sample["version"] != ("base" if len(rows) < len(jobs) else "candidate"):
                raise ValueError(f"Falta la medida {j.name}")
            rows.append(dict(version=sample["version"], name=j.name, input_file=j.size, effective=j.effective,
                             fields=k, size=entry["size"],
                             prep=entry["prep"], read=entry["read"], release=entry["release"],
                             ns_per_input_byte=entry["read"]/j.size,
                             ns_per_read_byte=entry["read"]/j.effective if j.effective else "",
                             ns_per_field=entry["read"]/k if k else ""))
    if len(rows) != 2 * len(jobs):
        raise ValueError(f"Matriz incompleta {mode}")
    save(root, f"matrix-{mode}", rows)


def report(root, jobs, selected):
    reservations(root, jobs)
    overview = []
    for mode in ("build", "run"):
        for phase in ("memory", "matrix", "timing", "repeat", "tiebreak"):
            if not (root / f"{phase}-{mode}.jsonl").exists():
                continue
            if phase == "memory":
                memory(root, mode, selected)
            elif phase == "matrix":
                by_size(root, mode, jobs)
            overview.extend(processes(root, mode, phase))
    if overview:
        save(root, "processes", overview)
