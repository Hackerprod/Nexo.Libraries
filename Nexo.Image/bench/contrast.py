"""Contrastar tres tamaños cuando duplicar los lotes da un resultado dudoso."""

import argparse
from dataclasses import replace
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
from statistics import median

import build
import measure
import protocol
import scaling


def plan(folder):
    watch = {(key, route) for key, route, _ in scaling.verify(folder)["outside"]}
    data = gzip.decompress((folder / "scaling.jsonl.gz").read_bytes())
    for step, line in zip(protocol.pilot_steps("completo"), data.splitlines(), strict=True):
        if step.route.key not in watch:
            continue
        row = json.loads(line)
        # Objetivo mínimo aproximado de 60 ms, con hasta cuatro veces el lote dentro del tope.
        per_cycle = median(p["single"]["elapsed_ns"] / p["single"]["cycles"] for p in row["repetitions"])
        n = min(4096, max(1, round(60_000_000 / per_cycle)))
        timed = replace(step, phase="tiempo")
        for i in range(9):
            factors = [1, 2, 4]
            Random(1111 + i).shuffle(factors)
            for factor in factors:
                yield timed, {(*step.route.key, "tiempo"): n * factor}, i, factor


def analyze(folder, raw):
    jobs = {}
    for (step, counts, i, factor), line in zip(plan(folder), raw.splitlines(), strict=True):
        row = json.loads(line)
        protocol.validate(step, counts, row)
        by_scale = jobs.setdefault(step.route.key, {})
        samples = by_scale.setdefault(factor, [])
        assert len(samples) == i
        samples.append(row)
    report = []
    for (job, route), grouped in jobs.items():
        medians = [median(r["elapsed_ns"] for r in grouped[f]) for f in (1, 2, 4)]
        assert min(medians) > 0
        report.append({"job": job, "route": route, "n": grouped[1][0]["cycles"],
                       "medians_ns": medians, "double": medians[1] / medians[0],
                       "quadruple": medians[2] / medians[0]})
    return {"summary": report, "sha256": sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--bin", type=Path, help="Ejecutar controles nuevos sobre el diagnóstico previo")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    folder = args.results
    path = folder / "contrast.jsonl.gz"
    info = folder / "contrast.json"
    if args.bin:
        env = json.loads((folder / "scaling.json").read_text())
        assert build.check(args.bin) == env["build"]
        os.environ.update(GOMAXPROCS="1", OMP_NUM_THREADS="1", RAYON_NUM_THREADS="1")
        data = bytearray()
        for step, counts, _, _ in plan(folder):
            row = measure.invoke(args.bin.resolve(), env["cpu"], step, counts)
            data.extend((json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n").encode())
        report = analyze(folder, data)
        measure.save(info, report)
        path.write_bytes(gzip.compress(data, mtime=0))
    report = analyze(folder, gzip.decompress(path.read_bytes()))
    assert report == json.loads(info.read_text())
    print(report)


if __name__ == "__main__":
    main()
