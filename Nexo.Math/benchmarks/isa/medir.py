#!/usr/bin/env python3
"""Comprueba la CLI de ISA y compara únicamente dos compilaciones del mismo C emitido."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess

src = Path(__file__).resolve().parent / "base.n"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("destino", type=Path)
parser.add_argument("--cpu", type=int, default=max(os.sched_getaffinity(0)))
parser.add_argument("--pasos", type=int, default=1000000)
args = parser.parse_args()
out = args.destino.resolve()
if out.is_relative_to(src.parents[3]):
    raise SystemExit("El destino debe quedar fuera del repositorio")
out.mkdir(parents=True, exist_ok=True)
if any(out.iterdir()):
    raise SystemExit("Elige un directorio vacío")
if "avx2" not in Path("/proc/cpuinfo").read_text().split():
    raise SystemExit("Se necesita AVX2")
if args.pasos < 1:
    raise SystemExit("Número de pasos inválido")
(out / "base.n").write_text(src.read_text().replace("0..<1000000", "0..<"+str(args.pasos)))
commands = []


def run(*cmd):
    commands.append(" ".join(cmd))
    return subprocess.check_output(cmd, cwd=out, text=True)


options = []
for tail in (["--target-cpu", "x86-64-v3"], ["--", "-mavx2"]):
    invocation = ["nexo", "build", "--no-hot", "--cc", "gcc", "base.n", *tail]
    proc = subprocess.run(invocation, cwd=out, capture_output=True, text=True)
    if proc.returncode != 2 or "opción desconocida" not in proc.stderr:
        raise SystemExit("La CLI ha cambiado. Revisar el diagnóstico.")
    options.append(dict(orden=" ".join(invocation), salida=proc.stderr.strip(), código=proc.returncode))

version = run("nexo", "--version").strip()
compiler = run("gcc", "--version").splitlines()[0]
costs = run("nexo", "check", "base.n", "--costs")
if "`Axpy` no reserva memoria (comprobado)" not in costs:
    raise SystemExit("Cambió el contrato")
run("nexo", "build", "--no-hot", "--cc", "gcc", "base.n", "-o", "normal")
run("nexo", "build", "--no-hot", "--emit-c", "base.n", "-o", "base.c")
for name, flags in (("directo", []), ("avx2", ["-mavx2"])):
    run("gcc", "-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG",
        *flags, "-fopt-info-vec-optimized="+name+".txt", "base.c", "-pthread", "-lm", "-ldl", "-o", name)

programs = ["normal", "directo", "avx2"]
expected = float(sum(i % 7 for i in range(args.pasos)) * 1024)
samples = {name: [] for name in programs}
with (out / "muestras.csv").open("w") as dest:
    writer = csv.writer(dest, lineterminator="\n")
    writer.writerow(["ronda", "binario", "ns", "control"])
    for index in range(-2, 15):
        order = programs[index%3:] + programs[:index%3]
        for binary in order:
            response = subprocess.check_output(["taskset", "-c", str(args.cpu), "./"+binary], cwd=out, text=True)
            ns, value = response.split()
            if float(value) != expected:
                raise RuntimeError("control")
            writer.writerow([index+1, binary, ns, value])
            if index >= 0:
                samples[binary].append(int(ns))

summary = {}
for name, series in samples.items():
    median = statistics.median(series)
    mad = statistics.median(abs(t-median) for t in series)
    summary[name] = dict(mediana_ns=median, MAD_rel=mad/median, mínimo_ns=min(series))
report = dict(nexo=version, gcc=compiler, kernel=platform.release(), cpu=args.cpu,
              pasos=args.pasos, huella_fuente=hashlib.sha256((out/"base.n").read_bytes()).hexdigest(),
              huella_C=hashlib.sha256((out / "base.c").read_bytes()).hexdigest(),
              opciones=options, órdenes=commands, resumen=summary,
              directo_sobre_avx2=summary["directo"]["mediana_ns"]/summary["avx2"]["mediana_ns"])
(out/"resultado.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
print(summary, report["directo_sobre_avx2"])
