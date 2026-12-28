"""Tiempos por llamada y memoria de proceso para versiones vivas y liberadas."""
from collections import defaultdict
import json
import os
from pathlib import Path
from statistics import quantiles
import subprocess
import sys

from media_measure import TESTS, limits
from text_memory import ROOT, check
from text_process import execute

OPS = ("prepare", "select320", "select900", "compute", "vivas", "liberadas")
ORDERS = ("AB", "AB", "BA", "AB", "BA", "AB", "BA", "AB", "BA")


def observe(pid):
    status = Path(f"/proc/{pid}/status").read_text()
    data = {x[0][:-1]: int(x[1]) for x in map(str.split, status.splitlines())
            if len(x) == 3 and x[0] in ("VmRSS:", "VmHWM:") and x[2] == "kB"}
    check(0 < data["VmRSS"] <= data["VmHWM"], "Lectura de memoria incoherente")
    return data


def report(lines, process):
    check(len(lines) == 19 and lines[-1] == "PASS 18 muestras verificadas", "Muestras incompletas")
    shots = process["snapshots"]
    check(len(shots) == 36, "Faltan muestras de memoria")
    data = defaultdict(list)
    for i, line in enumerate(lines[:-1]):
        pair = i//2
        order = ORDERS[pair]
        side = order[i % 2]
        n = 10000 if side == "A" else 20000
        row = line.split()
        check(len(row) == 8 and row[:4] == ["S", str(i), str(n), str(n//20)], f"Fila inválida {line}")
        values = [int(x)/1e6 for x in row[4:]] + [snap["VmRSS"] for snap in shots[2*i:2*i+2]]
        check(all(x > 0 for x in values), "Muestras no positivas")
        print("muestra", i, order if pair else "calentamiento", n, *values)
        if pair:
            for op, x in zip(OPS, values, strict=True):
                data[op, "todas", n].append(x)
                data[op, order, n].append(x)
    mixed = []
    for op in OPS:
        medians = {}
        for order in ("todas", "AB", "BA"):
            for n in (10000, 20000):
                values = data[op, order, n]
                check(len(values) == (8 if order == "todas" else 4), "Cantidad de muestras")
                q = quantiles(values, n=4, method="inclusive")
                medians[order, n] = q[1]
                print(op, order, n, *(f"{x:.6f}" for x in q))
        if op in OPS[:4]:
            ratios = [medians[o, 20000]/medians[o, 10000] for o in ("todas", "AB", "BA")]
            print("razón", op, *ratios)
            if min(ratios) < 1 or max(ratios) > 3.5:
                mixed.append(op)
    return mixed


def study(dest):
    check(dest != ROOT and ROOT not in dest.parents, "Usa un directorio externo nuevo")
    dest.mkdir(parents=True)
    binary = dest/"measure"
    subprocess.run(["nexo", "build", "--no-hot", "cascademeasure.n", "-o", binary], cwd=TESTS, check=True)
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", TESTS/"textmeasure.cpp",
                    "-o", dest/"launch"], check=True)
    print("CPU", sorted(os.sched_getaffinity(0)), "milisegundos por operación, KiB, Q1 mediana Q3 inclusivos")
    for mode, args in (("run", ["nexo", "run", "--no-hot", "cascademeasure.n"]),
                       ("build", [str(binary)])):
        accepted = 0
        for attempt in range(1, 5):
            base = dest/f"{mode}-{attempt}"
            before = limits()
            lines, process = execute(dest, TESTS, args, None, observe)
            after = limits()
            base.with_suffix(".out").write_text("\n".join(lines)+"\n")
            process.update(before=before, after=after, cmd=args)
            print(mode, attempt, process["wall"], "ns de pared con E/S", process["peak"], "KiB", before, after)
            mixed = report(lines, process)
            process["mixed"] = mixed
            base.with_suffix(".json").write_text(json.dumps(process, indent=1))
            if before != after:
                print("Repetir por limitación de CPU", flush=True)
                continue
            accepted += 1
            if mixed and accepted == 1:
                print("Repetir por discrepancia de orden o crecimiento en", mixed, flush=True)
                continue
            break
        else:
            raise ValueError(f"Repetir {mode} en aislamiento sin limitación de CPU")


if __name__ == "__main__":
    study(Path(sys.argv[1]).resolve())
