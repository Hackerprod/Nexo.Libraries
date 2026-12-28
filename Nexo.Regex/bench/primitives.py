"""Medidas complementarias de lectura, búsqueda y acceso a listas."""
import argparse
import json
import os
import subprocess

import reports
import runner
from cases import Case, DATA, manifest, save
from corpora import ROOT, WORK, digest

ENGINES = ("nexo-primitives", "cpp-primitives")
DIRECTORY = WORK / "primitives"


def matrix():
    DATA.mkdir(exist_ok=True, parents=True)
    # 64 índices de 0 a 63 en una permutación y sin bytes de control.
    block = bytes(32 + (17 * k) % 64 for k in range(64))
    jobs = []
    for n in (2**20, 2**23):
        path = str(n)
        plain = save("plain.bytes." + path, "x" * n)
        resume = save("resume.bytes." + path, "a" + "x" * (n - 1))
        bounded = save("bounded.bytes." + path, "a" + "x" * (n - 3) + "ax")
        sparse = save("sparse.bytes." + path, ("a" + "x" * 1023) * (n // 1024))
        table = save("cells." + path, block * (n // 64))

        def emit(op, source, result):
            if result % 2:
                raise ValueError("La clave de la siguiente vuelta debe seguir siendo la primera")
            jobs.append(Case(op + "." + path, op, "a,A", source, (result, 0, 0), engines=ENGINES))

        for mode in ("bytes", "native"):
            emit("plain." + mode, plain, n)
            emit("resume." + mode, resume, n)
            emit("bounded." + mode, bounded, n)
            emit("sparse." + mode, sparse, sum(range(1024, n, 1024)))
        emit("resume.slice", resume, n)
        emit("list.read", table, sum(i * i + 7 for i in range(64)) * (n // 64))
        emit("list.write", table, n * (n // 64 + 1) // 2)
    for n in (8, 64, 16384):
        source = save("fill." + str(n), " " * n)
        for op in ("list.fill", "list.push"):
            jobs.append(Case(op + "." + str(n), op, "a,A", source, (8, 0, 0), engines=ENGINES))
    return jobs


def main(cpu, samples):
    # Las fuentes primitivas son autónomas. La herramienta de control
    # se construye aquí solo para registrar el entorno común.
    runner.build(operations=False, arena=False)
    subprocess.run(["nexo", *runner.NEXO_FLAGS, "bench/primitives.n", "-o", WORK / ENGINES[0]],
                   check=True, cwd=ROOT)
    subprocess.run(["g++", *runner.NATIVE_FLAGS, "bench/primitives.cc", "-o", WORK / ENGINES[1]],
                   check=True, cwd=ROOT)
    jobs = matrix()
    DIRECTORY.mkdir(exist_ok=True)
    manifest(jobs, DIRECTORY / "cases.csv")
    runner.run_operations(jobs, DIRECTORY, cpu, samples, engines=ENGINES)
    path = DIRECTORY / "environment.json"
    env = json.loads(path.read_text())
    env["primitive_sources"] = {name: digest((ROOT / "bench" / name).read_bytes())
                                for name in ("primitives.n", "primitives.cc", "primitives.py")}
    env["primitive_cpp_flags"] = " ".join(runner.NATIVE_FLAGS)
    path.write_text(json.dumps(env, indent=2) + "\n")
    reports.operations(DIRECTORY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--samples", type=int, default=9)
    opts = parser.parse_args()
    if opts.samples < 1 or opts.cpu not in os.sched_getaffinity(0):
        parser.error("número de muestras o procesador inválido")
    main(opts.cpu, opts.samples)
