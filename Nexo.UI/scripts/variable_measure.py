"""Medir dos subconjuntos exactos del catálogo ampliado ya comprobado."""
from pathlib import Path
import statistics
import subprocess
import sys

root, binary, launcher = map(Path, sys.argv[1:])
samples = {"scope-load": [], "repeat-8192": []}


def select(filename):
    values = {case: bytearray() for case in samples}
    with (root / filename).open("rb") as stream:
        for line in stream:
            for case, buf in values.items():
                if line.startswith(case.encode() + b" "):
                    buf.extend(line)
    if not all(values.values()):
        raise SystemExit(f"Carga ausente en {filename}")
    return values


inputs = select("variables-input")
expected = select("expected")
for iteration in range(-1, 10):
    for case in reversed(samples) if iteration % 2 else samples:
        run = subprocess.run([launcher, binary], input=inputs[case], capture_output=True, check=True)
        if run.stdout != expected[case]:
            raise SystemExit(f"Salida inesperada en la medición {case}")
        elapsed, peak = run.stderr.split()
        if iteration >= 0:
            samples[case].append((float(elapsed), int(peak)))


def summary(values):
    q1, median, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return f"mediana {median:.3f} [Q1 {q1:.3f}, Q3 {q3:.3f}]"


for case, values in samples.items():
    times, peaks = zip(*values)
    print(f"Carga {case} build, 1 calentamiento, {len(values)} muestras alternadas con arranque y E/S, "
          f"ms {summary(times)}, KiB {summary(peaks)}")
