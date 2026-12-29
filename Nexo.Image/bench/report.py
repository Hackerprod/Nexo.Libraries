"""Reproduce estadísticas desde registros sin confiar en resúmenes ni cocientes previos."""

import argparse
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil

import apps
import build
import measure
import protocol
from measure import BUDGET
from protocol import grouped, manifest, noisy, repeat, stats, validate_all
from spec import NAMES, for_job, jobs

EMPTY = "-1,0,0,0,0"
LIMIT = {"cpu_ms": 2.0, "rss_KiB": 1.25}


def read_json(folder, name):
    return json.loads((folder / f"{name}.json").read_text())


def load(folder):
    path = folder / "records.jsonl"
    raw = path.read_bytes() if path.exists() else gzip.decompress((folder / "records.jsonl.gz").read_bytes())
    report = read_json(folder, "status")
    assert report["state"] == "completo" and report["sha256"] == sha256(raw).hexdigest()
    records = [json.loads(line) for line in raw.splitlines()]
    profile = records[0]["profile"]
    assert report["budget_s"] == BUDGET[profile]
    env = read_json(folder, "environment")
    assert env["cpu"] in env["available"] and env["env"]["GOMAXPROCS"] == "1"
    assert env["build"]["versions"]["python"] == env["python"] == "3.12.14"
    assert read_json(folder, "manifest") == manifest(profile)
    counts, series = validate_all(records, profile)
    expected = [{"job": j, "route": r, "phase": p, "cycles": n} for (j, r, p), n in counts.items()]
    assert read_json(folder, "lots") == expected
    assert report["completed"] == len(records) and report["series"] == len(series)
    for index, sample in enumerate(series):
        assert read_json(folder, f"noise{index}") == repeat(sample)
    history = [json.loads(line) for line in (folder / "history.jsonl").read_text().splitlines()]
    assert history[0]["event"] == "inicio" and history[-1]["event"] == "completo"
    assert history[-1]["records"] == len(records)
    return profile, records, series


def verify_sources(folder):
    """Comprobar los ficheros de la entrega sin exigir el mismo árbol absoluto de compilación."""
    env = read_json(folder, "environment")
    assert build.sources() == env["build"]["sources"]
    assert env["runner"] == {p.name: build.digest(p) for p in
                             (Path(measure.__file__), Path(protocol.__file__))}
    if (folder / "applications.json").exists():
        origin = read_json(folder, "applications")["origin"]
        assert origin["source"] == {p.name: build.digest(p) for p in sorted(apps.PKG.iterdir()) if p.is_file()}
        assert origin["script"] == build.digest(Path(apps.__file__))
        assert origin["launcher"] == env["build"]["executables"]["launch"]


def display(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return format(value, ".12g")
    return value


def table(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: display(v) for k, v in row.items()})
    return stream.getvalue().encode("utf8")


def values(rows):
    assert len(rows) == 11
    result = {"rss_KiB": stats([r["rss_KiB"] for r in rows])}
    for field in ("user", "system", "cpu"):
        # La decisión del 5 % se toma en microsegundos, antes de redondear.
        m, q1, q3, mad = stats([r[f"{field}_us"] for r in rows])
        result[f"{field}_ms"] = (m / 1000, q1 / 1000, q3 / 1000, mad)
    if rows[0]["operations"]:
        result["ns_op"] = stats([r["elapsed_ns"] / r["operations"] for r in rows])
    return result


def reports(profile, series):
    groups = [grouped(rows) for rows in series]
    summaries = [{key: values(rows) for key, rows in group.items()} for group in groups]
    selected = {str(job): job for job in jobs(profile)}
    detail = []
    comparison = []

    def status(s, job, label, metric):
        key = (job, label, "comun")
        page = (job, label, "paginas")
        empty = (EMPTY, label.removesuffix("_bytes"), "vacio")
        row = summaries[s]
        m = row[key][metric][0]
        baseline = max(row[page][metric][0], row[empty][metric][0])
        reasons = []
        if baseline * 2 >= m:
            reasons.append("base")
        if not m or not row[page][metric][0] or not row[empty][metric][0]:
            reasons.append("cero")
        # Criterio conservador. La dispersión de cualquiera de los dos lotes o de
        # un control relevante basta para evitar una clasificación de esa métrica.
        if any(noisy(item[route][metric]) for item in summaries for route in (key, page, empty)):
            reasons.append("dispersion")
        return m, baseline, reasons

    for s, group in enumerate(groups):
        for key in sorted(group):
            job, label, phase = key
            spec = selected.get(job)
            rows = group[key]
            first = rows[0]
            fixed = ("cycles", "operations", "active_bytes", "src_bytes", "dst_bytes", "kind")
            assert all(all(row[k] == first[k] for k in fixed) for row in rows)
            data = summaries[s][key]
            result = {
                "profile": profile, "series": s, "job": job, "route": label, "phase": phase,
                "op": NAMES[spec.j] if spec else "empty", **{k: first[k] for k in fixed},
                "src_cap_min": min(r["src_cap"] for r in rows), "src_cap_max": max(r["src_cap"] for r in rows),
                "dst_cap_min": min(r["dst_cap"] for r in rows), "dst_cap_max": max(r["dst_cap"] for r in rows),
            }
            for metric in ("user_ms", "system_ms", "cpu_ms", "rss_KiB", "ns_op"):
                summary = data.get(metric, [None] * 4)
                for suffix, v in zip(("median", "q1", "q3", "mad_pct"), summary, strict=True):
                    result[f"{metric}_{suffix}"] = v
            ns = result["ns_op_median"] if phase == "tiempo" else None
            result.update({
                "MPix_s": spec.area * 1000 / ns if ns and spec.area else None,
                "GiB_s": spec.active * 1e9 / (ns * 2**30) if ns and spec.active else None,
                "creations_s": 1e9 / ns if ns and spec.j == 12 else None,
                "samples_capped_short": sum(r["cycles"] == 16384 and r["elapsed_ns"] < 20_000_000
                                            for r in rows) if phase == "tiempo" else None,
                "time_uncertain": int(any(noisy(ss[key]["ns_op"]) for ss in summaries))
                                  if phase == "tiempo" else None,
            })
            for metric in LIMIT:
                result[f"{metric}_notes"] = "+".join(status(s, job, label, metric)[2]) if phase == "comun" else None
            detail.append(result)

        for job in jobs(profile):
            key = str(job)
            library = [r.label for r in for_job(job) if r.kind == "L" and r.engine != "nexo"]
            for metric, cutoff in LIMIT.items():
                measured, base, reasons = status(s, key, "nexo", metric)
                ref = ""
                best = ref_base = ratio = exceeded = None
                notes = [f"nexo_{r}" for r in reasons]
                if library:
                    ref = min(library, key=lambda label: status(s, key, label, metric)[0])
                    best, ref_base, other = status(s, key, ref, metric)
                    notes.extend(f"{ref}_{r}" for r in other)
                    if best:
                        exceeded = int(measured > best * cutoff)
                        if not notes:
                            ratio = measured / best
                else:
                    notes.append("sin_L")
                comparison.append({
                    "profile": profile, "series": s, "job": key, "op": NAMES[job.j], "metric": metric,
                    "nexo_median": measured, "nexo_control": base, "best_L": ref, "reference_median": best,
                    "reference_control": ref_base, "threshold": cutoff, "over_threshold": exceeded,
                    "ratio": ratio, "notes": "+".join(notes),
                })
    return detail, comparison


def results(folder):
    profile, records, series = load(folder)
    detail, comparison = reports(profile, series)
    definitions = [r for r in detail if r["phase"] == "comun"]
    different = [r for r in definitions if r["src_bytes"] != r["src_cap_max"] or
                 r["dst_bytes"] != r["dst_cap_max"]]
    capacity = []
    for index, sample in enumerate(series):
        samples = grouped(sample)
        for (job, engine, phase), common in samples.items():
            if phase != "comun":
                continue
            caps = lambda rows: sorted(set((r["src_cap"], r["dst_cap"]) for r in rows))
            pages = samples[job, engine, "paginas"]
            short = samples[job, engine, "tiempo"]
            if caps(common) != caps(pages) or caps(common) != caps(short):
                capacity.append({"series": index, "job": job, "route": engine,
                                 "common": caps(common), "pages": caps(pages), "time": caps(short)})
    metrics = {"profile": profile, "processes": len(records), "series": len(series),
               "pilots": sum(r["phase"] == "piloto" for r in records),
               "discarded": sum(r["exclude"] == "descarte" for r in records),
               "included": sum(not r["exclude"] for r in records),
               "repetition_flags": [len(repeat(rows)) for rows in series],
               "overcapacity": len(different), "different_capacities": capacity,
               "capped_short": sum(r["samples_capped_short"] or 0 for r in detail),
               "child_wall_seconds": sum(r["wall_ns"] for r in records) / 1e9}
    for metric in LIMIT:
        cases = [r for r in comparison if r["metric"] == metric]
        metrics[metric] = {"total": len(cases), "without_L": sum(not r["best_L"] for r in cases),
                           "base": sum("base" in r["notes"] for r in cases),
                           "uncertain": sum("dispersion" in r["notes"] for r in cases),
                           "available_ratio": sum(r["ratio"] is not None for r in cases),
                           "excess": sum(r["over_threshold"] or 0 for r in cases)}
    outputs = {"summary.csv": table(detail), "comparisons.csv": table(comparison),
               "totals.json": (json.dumps(metrics, indent=2) + "\n").encode()}
    return outputs, metrics


def archive(folder, target, require_apps=True):
    outputs, metrics = results(folder)
    target.mkdir(parents=True, exist_ok=True)
    raw = folder / "records.jsonl"
    (target / "records.jsonl.gz").write_bytes(gzip.compress(raw.read_bytes(), compresslevel=9, mtime=0))
    for path in [*folder.glob("*.json"), folder / "history.jsonl"]:
        shutil.copyfile(path, target / path.name)
    for name, data in outputs.items():
        (target / name).write_bytes(data)
    verify(target, require_apps)
    return metrics


def verify(target, require_apps=True):
    outputs, metrics = results(target)
    for name, data in outputs.items():
        assert (target / name).read_bytes() == data, name
    if metrics["profile"] == "completo" and require_apps:
        apps.verify(read_json(target, "applications"))
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--fuentes", action="store_true", help="Verificar también las fuentes locales")
    parser.add_argument("--publicar-en", type=Path, help="Crear un directorio local de resultados verificables")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    if args.publicar_en:
        metrics = archive(args.input, args.publicar_en)
    else:
        metrics = verify(args.input)
    if args.fuentes:
        verify_sources(args.input)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
