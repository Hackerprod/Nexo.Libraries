"""Control diagnóstico, separado de las series. Conserva toda pareja al duplicar trabajo."""

import argparse
from dataclasses import replace
import gzip
from hashlib import sha256
import json
from pathlib import Path
import os
from statistics import median

import build
import measure
from protocol import pilot_steps
from spec import calibrate


def pair(folder, cpu, step, n, reverse):
    active = replace(step, phase="tiempo")

    def run(count):
        return measure.invoke(folder, cpu, active, {(*active.route.key, "tiempo"): count})

    if reverse:
        long, short = run(2 * n), run(n)
    else:
        short, long = run(n), run(2 * n)
    return {"single": short, "double": long, "ratio": long["elapsed_ns"] / short["elapsed_ns"]}


def check(row, step):
    from protocol import validate

    validate(step, {}, row["raw"])
    active = replace(step, phase="tiempo")
    for p in [row, *row.get("repetitions", [])]:
        n = p["single"]["cycles"]
        assert 1 <= n <= 8192
        for field, length in (("single", n), ("double", 2 * n)):
            validate(active, {(*step.route.key, "tiempo"): length}, p[field])
        assert p["ratio"] == p["double"]["elapsed_ns"] / p["single"]["elapsed_ns"]


def summarize(raw):
    steps = pilot_steps("completo")
    records = [json.loads(row) for row in raw.splitlines()]
    medians = []
    outside = []
    repeats = 0
    for row, step in zip(records, steps, strict=True):
        check(row, step)
        tau = calibrate([(b[0], b[1]) for b in row["raw"]["batches"]])
        assert row["single"]["cycles"] == min(8192, max(1, int(5_000_000 / tau)))
        if 1.25 <= row["ratio"] <= 3:
            assert "repetitions" not in row
        else:
            repeats += 1
            assert len(row["repetitions"]) == 5
            for pair in row["repetitions"]:
                assert pair["single"]["cycles"] == min(8192, max(1, int(15_000_000 / tau)))
        final = median(item["ratio"] for item in row.get("repetitions", [row]))
        medians.append(final)
        if not 1.25 <= final <= 3:
            outside.append([*step.route.key, final])
    return {"sha256": sha256(raw).hexdigest(), "routes": len(steps), "repeated": repeats,
            "processes": 3 * len(steps) + 10 * repeats,
            "initial_median": median(row["ratio"] for row in records),
            "checked_median": median(medians), "min": min(medians), "max": max(medians),
            "outside": outside}


def archive(target, data_path, identity, cpu):
    raw = data_path.read_bytes()
    summary = summarize(raw)
    target.mkdir(parents=True, exist_ok=True)
    measure.save(target / "scaling.json", {"build": identity, "cpu": cpu, "summary": summary})
    (target / "scaling.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    return summary


def verify(target):
    report = json.loads((target / "scaling.json").read_text())
    raw = gzip.decompress((target / "scaling.jsonl.gz").read_bytes())
    assert report["summary"] == summarize(raw)
    return report["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path, nargs="?")
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("--publicar-en", type=Path)
    parser.add_argument("--verificar", type=Path)
    parser.add_argument("--cpu", type=int, default=3)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    if args.verificar:
        print(verify(args.verificar))
        return
    if not args.bin or not args.out:
        parser.error("Indica el directorio de compilación y el archivo de registro.")
    folder, path = args.bin.resolve(), args.out.resolve()
    identity = build.check(folder)
    info = {"build": identity, "cpu": args.cpu}
    metadata = path.with_suffix(".json")
    if path.exists() or metadata.exists():
        assert json.loads(metadata.read_text()) == info
    else:
        measure.save(metadata, info)
    os.environ.update(GOMAXPROCS="1", OMP_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    steps = pilot_steps("completo")
    data = measure.read_data(path)
    if len(data) > len(steps):
        raise ValueError("Hay más registros que rutas")
    with path.open("a") as out:
        for step in steps[len(data):]:
            raw = measure.invoke(folder, args.cpu, step, {})
            tau = calibrate([(b[0], b[1]) for b in raw["batches"]])
            n = min(8192, max(1, int(5_000_000 / tau)))
            row = {"raw": raw, **pair(folder, args.cpu, step, n, False)}
            measure.line(out, row)
            data.append(row)
    result = path.with_suffix(".checked.jsonl")
    completed = measure.read_data(result)
    if len(completed) > len(steps):
        raise ValueError("Hay más comprobaciones que rutas")
    for row, base in zip(completed, data):
        assert {k: v for k, v in row.items() if k != "repetitions"} == base
    with result.open("a") as checks:
        for row, step in zip(data[len(completed):], steps[len(completed):], strict=True):
            check(row, step)
            # Una primera pareja ruidosa exige cinco pares alternando el sentido.
            if not 1.25 <= row["ratio"] <= 3:
                tau = calibrate([(b[0], b[1]) for b in row["raw"]["batches"]])
                n = min(8192, max(1, int(15_000_000 / tau)))
                row["repetitions"] = [pair(folder, args.cpu, step, n, k % 2 == 0) for k in range(5)]
                check(row, step)
            final = median(item["ratio"] for item in row.get("repetitions", [row]))
            measure.line(checks, row)
            if not 1.25 <= final <= 3:
                print("Inspeccionar", step.route.key, final, flush=True)
    print(summarize(result.read_bytes()))
    if args.publicar_en:
        archive(args.publicar_en, result, identity, args.cpu)
        verify(args.publicar_en)


if __name__ == "__main__":
    main()
