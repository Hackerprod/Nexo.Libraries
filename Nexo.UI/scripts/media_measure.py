"""Coste de compilar y consultar medios, sin contar la creación de las entradas ni la salida."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import statistics
import subprocess
import time

from text_memory import ROOT, check

TESTS = ROOT / "tests"
# Encabeza cada grupo la pareja de calentamiento. Se comparan las otras
# cuatro, en orden AB, BA, AB, BA. Las unidades de salida son ns por llamada.
ORDERS = ((0, 1), (0, 1), (1, 0), (0, 1), (1, 0))


def parse(out, mode):
    rows = iter(out.splitlines())
    samples = defaultdict(list)
    direct = mode == "run"

    def add(key, pair, elapsed, count=1):
        check(elapsed > 0 and len(samples[key]) == pair, f"Muestra incorrecta {key} {pair}")
        samples[key].append(elapsed / count)

    for kind in ("and", "or"):
        for pair, order in enumerate(ORDERS):
            for side in order:
                n = (10000, 20000)[side]
                size = n * (22 if kind == "and" else 18) - 5
                loops = 4 if direct else 128
                wanted = loops * (loops + 1) // 2 if kind == "and" else loops * loops // 4
                row = next(rows, "").split()
                check(len(row) == 9 and row[:2] == ["terms", kind] and
                      list(map(int, row[2:6])) == [pair, n, size, loops] and int(row[-1]) == wanted,
                      f"Serie de términos incorrecta {row}")
                add((f"compile-{kind}", n), pair, int(row[6]))
                add((f"evaluate-{kind}", n), pair, int(row[7]), loops)
    for pair, order in enumerate(ORDERS):
        for side in order:
            for op, n in (("limit", (0, 65536)[side]), ("outside", (65537, 16777217)[side]),
                          ("prefix", (0, 4194304)[side])):
                label = "prefix" if op == "prefix" else "profile"
                loops = 50000 if direct else 4000000
                wanted = 0
                if op == "prefix":
                    loops = 500 if direct else 8192
                    wanted = loops * 61
                elif n == 65536:
                    loops = 2 if direct else 256
                    wanted = loops * 65537
                row = next(rows, "").split()
                check(len(row) == 6 and row[0] == label and list(map(int, row[1:4])) == [pair, n, loops]
                      and int(row[-1]) == wanted, f"Serie de perfil o prefijo incorrecta {row}")
                add((op, n), pair, int(row[4]), loops)
    check(next(rows, None) is None, "Filas sobrantes")
    return samples


def summary(samples):
    mixed = []
    for (op, n), (warm, *data) in samples.items():
        quartiles = statistics.quantiles(data, n=4, method="inclusive")
        print(op, n, "calentamiento", f"{warm:.3f}", "muestras", *(f"{v:.3f}" for v in data),
              "cuartiles", *(f"{v:.3f}" for v in quartiles))
        other = next(values for (name, size), values in samples.items() if name == op and size != n)
        if n in (0, 65537, 10000):
            changes = [b - a for a, b in zip(data, other[1:])]
            ab = statistics.median(changes[::2])
            ba = statistics.median(changes[1::2])
            if ab * ba < 0:
                mixed.append(op)
    return mixed


def limits():
    path = Path("/sys/fs/cgroup/cpu.stat")
    if not path.is_file():
        return None
    values = dict(row.split() for row in path.read_text().splitlines())
    return {key: int(values[key]) for key in ("nr_throttled", "throttled_usec") if key in values}


def study(dest):
    check(dest != ROOT and ROOT not in dest.parents, "Usa un directorio temporal externo")
    dest.mkdir(parents=True, exist_ok=False)
    cpus = sorted(os.sched_getaffinity(0))
    print("CPU", cpus, "reloj de Nexo en ns, cuartiles inclusivos por llamada")
    binary = dest / "measure"
    subprocess.run(["nexo", "build", "--no-hot", "mediameasure.n", "-o", binary], cwd=TESTS, check=True)
    for mode, cmd in (("run", ["nexo", "run", "--no-hot", "mediameasure.n", "--", "run"]),
                      ("build", [str(binary), "build"])):
        accepted = 0
        for attempt in range(1, 5):
            base = dest / f"{mode}-{attempt}"
            before = limits()
            begin = time.monotonic_ns()
            out = subprocess.check_output(cmd, cwd=TESTS, text=True)
            elapsed = time.monotonic_ns() - begin
            after = limits()
            base.with_suffix(".out").write_text(out)
            print(mode, attempt, elapsed, "ns de pared con arranque", before, after)
            mixed = summary(parse(out, mode))
            record = dict(cpu=cpus, cmd=cmd, elapsed=elapsed, before=before, after=after, mixed=mixed)
            base.with_suffix(".json").write_text(json.dumps(record, indent=1))
            if before != after:
                print("Repetir por limitación de CPU", flush=True)
                continue
            accepted += 1
            if mixed:
                print("El signo de la diferencia depende del orden en", mixed, flush=True)
                if accepted == 1:
                    continue
            break
        else:
            raise ValueError(f"Repetir {mode} en aislamiento sin limitación de CPU")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    study(parser.parse_args().dest.resolve())
