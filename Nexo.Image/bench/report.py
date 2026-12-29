"""Reproduce estadísticas desde registros sin confiar en resúmenes ni cocientes previos."""

import argparse
import csv
from datetime import timedelta
import gzip
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import shutil

import apps
import build
import measure
import protocol
from measure import BUDGET
from protocol import descriptive, grouped, manifest, repeat, validate_all
from spec import NAMES, for_job, jobs

EMPTY = "-1,0,0,0,0"
LIMIT = {"cpu_ms": 2.0, "rss_KiB": 1.25}


def read_json(folder, name):
    return json.loads((folder / f"{name}.json").read_text())


def validate_history(history, plan, records, series):
    """Reproduce los hitos de cada intento, incluso si se interrumpió sin escribir el último."""
    total = len(records)
    assert history and history[0]["event"] == "inicio" and history[0]["existing"] == 0
    assert history[-1]["event"] == "completo"
    count = plan["pilot_processes"]
    milestones = [(count, "pilotos")]
    for entry in plan["rounds"]:
        if entry["series"] < series:
            milestones.append((count, f"serie {entry['series']} ronda {entry['round']}"))
            count += entry["processes"]
    assert count == total
    starts = []
    previous = None
    for index, event in enumerate(history):
        stamp = protocol.utc(event["utc"])
        assert previous is None or previous <= stamp
        previous = stamp
        assert type(event["records"]) is int and 0 <= event["records"] <= total
        load, elapsed = event["load"], event["elapsed_s"]
        assert type(load) is list and len(load) == 3
        assert all(type(n) in (int, float) and math.isfinite(n) and n >= 0 for n in [*load, elapsed])
        if event["event"] == "inicio":
            # El escritor vuelve a recorrer desde cero los registros ya persistidos.
            assert event["records"] == 0 and type(event["existing"]) is int
            starts.append(index)
        else:
            assert elapsed >= history[index - 1]["elapsed_s"]

    def check_span(first, last, begin, end):
        prior = protocol.utc(begin["utc"])
        wall = 0
        for i in range(first, last):
            stamp = protocol.utc(records[i]["utc"])
            assert stamp >= prior
            # Los instantes se truncan a milisegundos. El hijo anterior ya terminó.
            assert wall <= (stamp - prior) // timedelta(microseconds=1) * 1000 + 1_000_000
            prior, wall = stamp, records[i]["wall_ns"]
        finish = protocol.utc(end["utc"])
        assert finish >= prior
        assert wall <= (finish - prior) // timedelta(microseconds=1) * 1000 + 1_000_000

    for a, b in zip(starts, [*starts[1:], len(history)], strict=True):
        initial, last = history[a], history[b - 1]
        start = initial["existing"]
        stop = history[b]["existing"] if b < len(history) else total
        assert 0 <= start <= stop <= total
        closed = last["event"] in ("incompleto", "completo")
        if closed:
            assert last["records"] == stop
            if last["event"] == "completo":
                assert stop == total and type(last["series"]) is int and last["series"] == series
            else:
                assert stop < total and type(last["reason"]) is str and last["reason"]
                fields = protocol.pilot_steps(plan["profile"])[0].identity
                assert set(last["step"]) == set(fields)
                for k, v in last["step"].items():
                    assert type(v) is type(records[stop][k]) and v == records[stop][k]
        actual = history[a + 1:b - int(closed)]
        expected = [(n, label) for n, label in milestones if start <= n <= stop]
        # Si el proceso murió sin diagnóstico, pudo alcanzar la frontera exacta
        # entre dos rondas sin terminar de registrar los hitos de esa posición.
        if not closed:
            assert b < len(history) and len(actual) >= sum(n < stop for n, _ in expected)
            expected = expected[:len(actual)]
        assert [(e["records"], e["event"]) for e in actual] == expected
        prev, pos = initial, start
        for item in actual:
            check_span(pos, item["records"], prev, item)
            prev, pos = item, item["records"]
        check_span(pos, stop, prev, last if closed else history[b])
        if closed:
            # El cronómetro se reinicia al reanudar y no incluye a los hijos ya guardados.
            wall_ns = sum(records[i]["wall_ns"] for i in range(start, stop))
            assert wall_ns <= last["elapsed_s"] * 10**9 + 1_000_000


def load(folder):
    path = folder / "records.jsonl"
    raw = path.read_bytes() if path.exists() else gzip.decompress((folder / "records.jsonl.gz").read_bytes())
    report = read_json(folder, "status")
    assert report["state"] == "completo" and report["sha256"] == sha256(raw).hexdigest()
    records = [json.loads(line) for line in raw.splitlines()]
    profile = records[0]["profile"]
    assert report["budget_s"] == BUDGET[profile]
    env = read_json(folder, "environment")
    assert all(type(cpu) is int and 0 <= cpu < 1024 for cpu in [env["cpu"], *env["available"]])
    assert env["cpu"] in env["available"] and env["env"]["GOMAXPROCS"] == "1"
    assert env["build"]["versions"]["python"] == env["python"] == "3.12.14"
    plan = manifest(profile)
    assert read_json(folder, "manifest") == plan
    counts, series = validate_all(records, profile)
    expected = [{"job": j, "route": r, "phase": p, "cycles": n} for (j, r, p), n in counts.items()]
    assert read_json(folder, "lots") == expected
    assert report["completed"] == len(records) and report["series"] == len(series)
    for index, sample in enumerate(series):
        assert read_json(folder, f"noise{index}") == repeat(sample)
    history = [json.loads(line) for line in (folder / "history.jsonl").read_text().splitlines()]
    validate_history(history, plan, records, len(series))
    return profile, records, series


# 1464a40 produjo los registros publicados y las réplicas anteriores a la revisión D.
# No se cambian sus manifiestos. También se exige el par local revisado para que una
# edición posterior sin revisar no pase por la revisión auxiliar de estos archivos.
ORIGINAL_RUNNER = {
    "measure.py": "9aa636e089433ed9a1228682f0310f2d13e8908bdb53d4fac174306b556f9318",
    "protocol.py": "46326e678e2214a2ec2f328c07785e160b06447e6f0c18ea9a5b28c1ea1a228d",
}
ORIGINAL_APPS = "6423682ddb591073e223e3909d75e490ffef33f6072e7b473bfcfac3b3233ff4"
REVIEWED_PROTOCOL = "1125e2e47daefabe1c9f3488b8919559043cc3ebbbc3e1ab0af1be1f8a66b143"
REVIEWED_APPS = "f810168a87735fddb2d8b1f20bd7e9a933545170542928db97eea482124523ae"


def verify_sources(folder):
    """Comprobar los ficheros de la entrega sin exigir el mismo árbol absoluto de compilación."""
    env = read_json(folder, "environment")
    assert build.sources() == env["build"]["sources"]
    local = {p.name: build.digest(p) for p in (Path(measure.__file__), Path(protocol.__file__))}
    original = env["runner"] == ORIGINAL_RUNNER
    if original:
        assert local == {**ORIGINAL_RUNNER, "protocol.py": REVIEWED_PROTOCOL}
    else:
        assert env["runner"] == local
    if (folder / "applications.json").exists():
        origin = read_json(folder, "applications")["origin"]
        assert origin["source"] == {p.name: build.digest(p) for p in sorted(apps.PKG.iterdir()) if p.is_file()}
        script = build.digest(Path(apps.__file__))
        if original:
            assert origin["script"] == ORIGINAL_APPS and script == REVIEWED_APPS
        else:
            assert origin["script"] == script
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
    result = {"rss_KiB": descriptive([r["rss_KiB"] for r in rows])}
    for field in ("user", "system", "cpu"):
        # La decisión del 5 % se toma en microsegundos, antes de redondear.
        m, q1, q3, mad = descriptive([r[f"{field}_us"] for r in rows])
        result[f"{field}_ms"] = (m / 1000, q1 / 1000, q3 / 1000, mad)
    if rows[0]["operations"]:
        result["ns_op"] = descriptive([r["elapsed_ns"] / r["operations"] for r in rows])
    return result


def reports(profile, series):
    groups = [grouped(rows) for rows in series]
    # La clasificación se basa en las muestras enteras, incluso en el límite del 5 %.
    flags = {tuple(flag) for sample in series for flag in repeat(sample)}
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
        raw_metric = "cpu_us" if metric == "cpu_ms" else metric
        if any((*route, raw_metric) in flags for route in (key, page, empty)):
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
                "time_uncertain": int((*key, "ns_op") in flags)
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
        last = json.loads((target / "history.jsonl").read_text().splitlines()[-1])
        apps.verify(read_json(target, "applications"), read_json(target, "environment"),
                    protocol.utc(last["utc"]))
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
