"""Verifica en local las evidencias de la entrega, sin ejecutar los motores ni importar oráculos externos."""

from collections import defaultdict
import csv
from datetime import datetime
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from statistics import median
import sys

import build
import contrast
import correct
import report
import scaling
import variants

ROOT = build.HERE / "results"
CORRECTION = "3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2"


def functional():
    folder = ROOT / "correction"
    manifest = report.read_json(folder, "manifest")
    assert build.sources() == manifest["build"]["sources"]
    for source in (build.HERE / "correct.py", build.HERE.parent / "tests" / "vectors.py"):
        assert build.digest(source) == manifest["oracles"][source.name]
    path = folder / "correction.csv"
    assert build.digest(path) == CORRECTION
    assert correct.verify_records(path) == 3960
    return manifest["build"]


def diagnostics(identity):
    folder = ROOT / "diagnostics"
    data = report.read_json(folder, "variants")
    raw = gzip.decompress((folder / "variants.jsonl.gz").read_bytes())
    assert sha256(raw).hexdigest() == data["raw_sha256"]
    assert (folder / "variants.csv").read_bytes() == variants.summarize(raw)
    prior = report.read_json(folder / "before", "scaling")["build"]
    assert prior["executables"]["nexo"] == data["variants"]["binaries"]["binary"]
    assert prior["executables"]["launch"] == data["launcher"]
    for name, value in data["variants"]["binaries"]["sources"].items():
        assert prior["sources"][name] == value
    post = folder / "after"
    assert report.read_json(post, "scaling")["build"] == identity
    for entry in (folder / "before", post):
        assert scaling.verify(entry)["routes"] == 258
    extra = gzip.decompress((post / "contrast.jsonl.gz").read_bytes())
    assert contrast.analyze(post, extra) == report.read_json(post, "contrast")


def controls(folder):
    """Contrastar umbrales en las unidades enteras originales, sin los resúmenes de report.py."""
    with (folder / "comparisons.csv").open(newline="") as stream:
        table = list(csv.DictReader(stream))
    jobs = set(r["job"] for r in table)
    samples = defaultdict(list)
    times = defaultdict(list)
    with gzip.open(folder / "records.jsonl.gz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            if row["exclude"]:
                continue
            key = row["series"], row["phase"], row["job"], row["route"]
            if row["phase"] == "tiempo":
                times[key].append(Fraction(row["elapsed_ns"], row["operations"]))
            else:
                samples[key, "cpu_ms"].append(row["cpu_us"])
                samples[key, "rss_KiB"].append(row["rss_KiB"])

    def uncertain(data):
        center = median(data)
        return center == 0 or 20 * median(abs(x - center) for x in data) > center

    series = sorted(set(int(r["series"]) for r in table))
    assert len(table) == 2 * len(jobs) * len(series)
    for s in series:
        print(f"Serie {s}. Rutas de tiempo con mediana cero o MAD relativa superior al 5 % "
              f"en {sum(uncertain(v) for k, v in times.items() if k[0] == s)} casos.")
        for field, cutoff, unit in (("cpu_ms", 2, 1000), ("rss_KiB", Fraction(5, 4), 1)):
            selected = [r for r in table if int(r["series"]) == s and r["metric"] == field and r["best_L"]]
            base = noise = excess = 0
            for row in selected:
                job = row["job"]
                medians = []
                dominated = False
                variable = False
                for label in ("nexo", row["best_L"]):
                    batch = samples[(s, "comun", job, label), field]
                    pages = samples[(s, "paginas", job, label), field]
                    empty = samples[(s, "vacio", "-1,0,0,0,0", label), field]
                    assert len(batch) == len(pages) == len(empty) == 11
                    center = median(batch)
                    control = max(median(pages), median(empty))
                    prefix = "nexo" if label == "nexo" else "reference"
                    assert Fraction(row[f"{prefix}_median"]) * unit == center
                    assert Fraction(row[f"{prefix}_control"]) * unit == control
                    medians.append(center)
                    dominated |= 2 * control >= center
                    variable |= uncertain(batch)
                assert dominated == ("base" in row["notes"])
                if dominated or variable:
                    assert row["ratio"] == ""
                if medians[1]:
                    assert (medians[0] > cutoff * medians[1]) == (row["over_threshold"] == "1")
                base += dominated
                noise += variable
                excess += row["over_threshold"] == "1"
            print(f"  {field} en {len(selected)} trabajos con otra L. Base dominante en {base}, "
                  f"trabajo común incierto en {noise}, excedencias en {excess}.")


def measurements(profile, identity):
    folder = ROOT / profile
    totals = report.verify(folder)
    report.verify_sources(folder)
    assert totals["profile"] == profile
    env = report.read_json(folder, "environment")
    assert env["build"] == identity
    history = [json.loads(line) for line in (folder / "history.jsonl").read_text().splitlines()]
    if profile == "completo":
        cases = report.read_json(folder, "applications")["cases"]
        latest = datetime.fromisoformat(history[-1]["utc"])
        for name, case in cases.items():
            start = datetime.fromisoformat(case["start_utc"])
            end = datetime.fromisoformat(case["end_utc"])
            assert latest <= start <= end and (end - start).total_seconds() <= case["deadline_s"]
            latest = end
            cpus = {p["cpu"] for p in case["processes"]}
            assert cpus <= set(env["available"])
            if name != "servidor":
                assert cpus == {env["cpu"]}
    controls(folder)
    return totals["processes"]


def checksums():
    lines = []
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            lines.append(f"{build.digest(path)}  {path.relative_to(ROOT)}\n")
    return "".join(lines)


def main():
    if not __debug__ or sys.version_info[:3] != (3, 12, 14):
        raise SystemExit("Usa Python 3.12.14 con aserciones activadas.")
    assert (ROOT / "SHA256SUMS").read_text() == checksums()
    identity = functional()
    diagnostics(identity)
    print("Coinciden las fuentes, las 3.960 rutas de corrección y los diagnósticos.")
    for profile in ("breve", "completo"):
        count = measurements(profile, identity)
        print(f"Perfil {profile} verificado con {count} procesos.")
    print("Aplicaciones verificadas en 6 procesos adicionales.")


if __name__ == "__main__":
    main()
