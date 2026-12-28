#!/usr/bin/env python3
"""Genera, compila y valida. Con la opción predeterminada también cronometra todas las series."""
from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import platform
import shutil
import statistics as stat
import subprocess
import sys
import time

THREADS = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1",
               RAYON_NUM_THREADS="1", BLIS_NUM_THREADS="1")
os.environ.update(THREADS)
for key in ["RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "MMTEST_FEATURE", "CXXFLAGS", "CFLAGS"]:
    os.environ.pop(key, None)

import numpy as np
import scipy
from datos import LIBS, build_inputs, cases, check, digest, make, reference, save, serial_sum, verify

HERE = Path(__file__).resolve().parent
NEXO = HERE / "nexo"
CPP = HERE / "cpp"
RUST = HERE / "rust"
LIBRARY = HERE.parent
sys.path.insert(0, str(LIBRARY / "pruebas"))
from distribucion import external, preflight, unchanged
MINIMUM_MS = 190
RETRY_MS = 320
NEXO_REV = "b87b8031c08f1e1afec119aa438cf64d5ae7d989"
CPP_FLAGS = ["-std=c++20", "-O3", "-DNDEBUG", "-ffp-contract=off", "-DEIGEN_DONT_PARALLELIZE"]


def get(*args, cwd=HERE):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def version(*args):
    return get(*args, "--version").splitlines()[0]


def hash_tree(path):
    return digest(b"".join(f.relative_to(path).as_posix().encode() + b"\0" + f.read_bytes()
                           for f in sorted(path.rglob("*")) if f.is_file()))


def build(root, cpu):
    check((np.__version__, scipy.__version__) == ("2.3.5", "1.17.0"), "versiones de Python")
    check(version("nexo") == "nexo 0.9.0", "se requiere Nexo 0.9.0")
    include = Path(os.environ.get("EIGEN_INCLUDE_DIR", "/usr/include/eigen3"))
    check((include / "Eigen/Core").is_file(), "indica EIGEN_INCLUDE_DIR")
    os.environ["CARGO_TARGET_DIR"] = str(root / "cargo")
    cmds = []

    def call(cwd, *cmd, output=None):
        args = list(map(str, cmd))
        printed = " ".join(args).replace(str(root), "$OUT").replace(str(include), "$EIGEN_INCLUDE_DIR")
        cmds.append([os.path.relpath(cwd, HERE), printed])
        if output:
            (root / output).write_text(get(*args, cwd=cwd) + "\n")
        else:
            subprocess.run(args, cwd=cwd, check=True)

    call(NEXO, "nexo", "lock", "--check")
    call(NEXO, "nexo", "fmt", ".", "--check")
    call(LIBRARY, "nexo", "test", "--filter", "RangoYPivotes", output="controles.txt")
    call(NEXO, "nexo", "check", "--costs", output="costes.txt")
    call(NEXO, "nexo", "build", "--no-hot", "--emit-c", "-o", root / "nexo.c")
    call(NEXO, "nexo", "build", "--no-hot", "--cc", "gcc", "-o", root / "Nexo")
    call(CPP, "g++", *CPP_FLAGS, "-I", include, "main.cpp", "-o", root / "Eigen")
    call(RUST, "cargo", "build", "--release", "--locked")
    shutil.copy2(root / "cargo/release/comparador", root / "nalgebra")
    call(HERE, "gcc", "-O2", "rss.c", "-o", root / "rss")
    simd = get(root / "nalgebra", "--simd")
    dispatch = any("cargo:rustc-cfg=has_avx512" in file.read_text()
                   for file in (root / "cargo/release/build").glob("matrixmultiply-*/output"))
    kernel = ("AVX-512" if dispatch and "avx512f=true" in simd else
              "FMA/AVX2" if "fma=true" in simd and "avx2=true" in simd else
              "AVX" if "avx=true" in simd else "base")
    cpuinfo = Path("/proc/cpuinfo").read_text()
    metadata = dict(cpu=next(x.split(":", 1)[1].strip() for x in cpuinfo.splitlines()
                             if x.startswith("model name")), núcleo=cpu, afinidad=sorted(os.sched_getaffinity(0)),
                    sistema=platform.freedesktop_os_release()["PRETTY_NAME"], kernel=platform.release(),
                    arquitectura=platform.machine(), hilos=THREADS, compilación=cmds,
                    gcc=version("gcc"), gxx=version("g++"), rust=version("rustc"), cargo=version("cargo"),
                    python=platform.python_version(), scipy=scipy.__version__, numpy=np.__version__,
                    nexo=version("nexo"), revisión_Nexo_requerida=NEXO_REV,
                    nexo_sha256=digest(Path(shutil.which("nexo")).read_bytes()),
                    compiladores_sha256={p:digest(Path(shutil.which(p)).read_bytes())
                                             for p in ("gcc", "g++", "rustc", "cargo")},
                    C_sha256=digest((root/"nexo.c").read_bytes()),
                    objetivo_inicial_ms=MINIMUM_MS, objetivo_tras_ruido_ms=RETRY_MS,
                    nexomath_lock=(NEXO/"nexo.lock").read_text().split('checksum = ')[-1].strip().strip('"'),
                    eigen="3.4.0", eigen_headers=hash_tree(include / "Eigen"),
                    eigen_simd=get(root/"Eigen", "--simd"), nalgebra="0.34.1",
                    rust_cpu=simd, matrixmultiply="0.3.11", dgemm_dinámica=kernel,
                    cargo_lock=digest((RUST / "Cargo.lock").read_bytes()),
                    ejecutables={lib: digest((root / lib).read_bytes()) for lib in LIBS},
                    fuentes={name: digest((HERE / name).read_bytes()) for name in
                             ("cpp/main.cpp", "rust/src/main.rs", "nexo/main.n", "rss.c", "medir.py", "datos.py",
                              "informe.py", "diagnostico.py", "ejecutar.py", "../pruebas/distribucion.py")})
    save(root / "entorno.json", metadata)
    return metadata


def invoke(root, cpu, c, lib, reps, manifest):
    path = root / c.filename
    check(digest(path.read_bytes()) == manifest[c.name]["sha256"], f"entrada modificada {c.name}")
    args = ["taskset", "-c", str(cpu), root / "rss", root / lib, *c.args(path, reps)]
    p = subprocess.run(args, capture_output=True)
    check(p.returncode == 0, f"{lib} {c.name}: {p.stderr.decode()}")
    return p.stdout, int(p.stderr.decode().split("rss=")[-1])


def validate(root, cpu, manifest):
    results = {}
    for c in cases():
        banks = list(make(c))
        expected = np.array([reference(c, bank) for bank in banks])
        results[c.name] = {}
        for lib in LIBS:
            output, _ = invoke(root, cpu, c, lib, 0, manifest)
            results[c.name][lib] = verify(c, banks, expected, output)
        print("verificado", c.name, flush=True)
    save(root / "validación.json", results)
    return results


def stats(raw, c, reps):
    out = {}
    for lib in LIBS:
        series = [entry["ns"] for entry in raw if entry["programa"] == lib]
        median = stat.median(series)
        mad = stat.median(abs(v-median) for v in series)
        unit = median / (reps*c.batch)
        values = dict(mediana_ns=median, MAD_ns=mad, p90_ns=float(np.percentile(series, 90)),
                      MAD_rel=mad/median, ns_op=unit, min_ns=min(series),
                      RSS_KiB=max(entry["RSS_KiB"] for entry in raw if entry["programa"] == lib))
        if c.op in (6, 7):
            values["GFLOP_s"] = 2*c.m*c.k*c.n/unit
        if c.op == 9:
            values["ns_resolución"] = unit / 16
        out[lib] = values
    for lib in LIBS[1:]:
        out[f"Nexo/{lib}"] = out["Nexo"]["mediana_ns"] / out[lib]["mediana_ns"]
    return out


def load(cpu):
    values = dict(carga=os.getloadavg(), hora_UTC=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    for key in ("cpu.stat", "cpu.max", "cpu.pressure"):
        path = Path("/sys/fs/cgroup") / key
        if path.exists():
            values[key] = path.read_text().strip()
    fields = ("user","nice","system","idle","iowait","irq","softirq","steal","guest","guest_nice")
    line = next(s for s in Path("/proc/stat").read_text().splitlines() if s.startswith(f"cpu{cpu} "))
    values["ticks_CPU"] = dict(zip(fields, map(int,line.split()[1:])))
    return values


class Campaign:
    def __init__(self, root, cpu, manifest, validation):
        self.root, self.cpu = root, cpu
        self.manifest, self.validation = manifest, validation
        self.result = {}
        self.log = (root / "muestras.csv").open("w", newline="")
        self.writer = None
        self.attempt = 0

    def record(self, c, lib, reps, stage, round_no):
        output, rss = invoke(self.root, self.cpu, c, lib, reps, self.manifest)
        elapsed, checksum = map(int, output.split())
        sums = self.validation[c.name][lib]["sumas"]
        expected = serial_sum(sums[j%2] for j in range(reps))
        bits = int(np.float64(expected).view(np.uint64))
        check(bits == checksum, f"control {lib} {c.name}, {bits} != {checksum}")
        entry = dict(caso=c.name, intento=self.attempt, fase=stage, ronda=round_no,
                     programa=lib, repeticiones=reps, operaciones=reps*c.batch, ns=elapsed,
                     ns_op=elapsed/(reps*c.batch), control=checksum, RSS_KiB=rss)
        if self.writer is None:
            self.writer = csv.DictWriter(self.log, fieldnames=entry)
            self.writer.writeheader()
        self.writer.writerow(entry)
        self.log.flush()
        return entry

    def calibrate(self, c, minimum):
        preliminary = {}
        for lib in LIBS:
            for j in range(2):
                preliminary[lib] = self.record(c, lib, 2, "calentamiento", j+1)["ns"] / 2
        # Dos órdenes de magnitud separan las operaciones fijas de las matrices mayores.
        reps = max(2, int(20e6 / min(preliminary.values())))
        pilot = [self.record(c, lib, reps, "calibración", 1)["ns"] / reps for lib in LIBS]
        reps = max(2, int(minimum / min(pilot)) + 1)
        return reps + reps % 2

    def growth(self, c, reps):
        result = {}
        for lib in LIBS:
            ratios = []
            for r in range(3):
                a = self.record(c, lib, reps, "crecimiento-1", r+1)["ns"]
                b = self.record(c, lib, 2*reps, "crecimiento-2", r+1)["ns"]
                ratios.append(b/a)
                if r == 0 and 1.5 <= ratios[0] <= 2.7:
                    break
            check(1.35 <= stat.median(ratios) <= 2.8, f"crecimiento dudoso {c.name} {lib}: {ratios}")
            result[lib] = ratios
        return result

    def case(self, c):
        attempts = []
        noisy = 0
        minimum = MINIMUM_MS * 1e6
        for index in range(1, 6):
            self.attempt = index
            before = load(self.cpu)
            reps = self.calibrate(c, minimum)
            growth = self.growth(c, reps)
            rows = []
            for round_no in range(15):
                start = round_no % 3
                for lib in LIBS[start:] + LIBS[:start]:
                    rows.append(self.record(c, lib, reps, "serie", round_no+1))
            summary = stats(rows, c, reps)
            smallest = min(summary[lib]["min_ns"] for lib in LIBS)
            mad = max(summary[lib]["MAD_rel"] for lib in LIBS)
            if smallest < 100e6:
                status = "recalibrar"
                minimum = max(minimum*1.25, 135e6*minimum/smallest)
            elif mad > .05:
                noisy += 1
                status = "repetir por dispersión" if noisy == 1 else "inconcluso"
                minimum = max(RETRY_MS * 1e6, minimum*1.25)
            else:
                status = "verificado"
            attempts.append(dict(estado=status, repeticiones=reps, operaciones=reps*c.batch,
                                 crecimiento=growth, inicio=before, fin=load(self.cpu), datos=summary))
            self.result[c.name] = attempts
            save(self.root / "resumen.json", self.result)
            print(c.name, status, f"n={reps} MAD={mad:.1%}",
                  *(f"{summary['Nexo/'+lib]:.2f}x" for lib in LIBS[1:]), flush=True)
            if status in ("verificado", "inconcluso"):
                return
        raise RuntimeError(f"sin calibrar: {c.name}")

    def run(self):
        try:
            for c in cases():
                self.case(c)
        finally:
            self.log.close()
        check(all(attempts[-1]["estado"] == "verificado" for attempts in self.result.values()),
              "quedan series inconclusas")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--cpu", type=int, default=max(os.sched_getaffinity(0)))
    parser.add_argument("--solo-validar", action="store_true")
    options = parser.parse_args()
    check(options.cpu in os.sched_getaffinity(0), "núcleo fuera de la afinidad disponible")
    root = options.destino.resolve()
    external(root)
    snapshot = preflight()
    root.mkdir(parents=True, exist_ok=True)
    check(not any(root.iterdir()), "elige un directorio vacío para conservar las series anteriores")
    manifest = build_inputs(root)
    build(root, options.cpu)
    results = validate(root, options.cpu, manifest)
    if not options.solo_validar:
        Campaign(root, options.cpu, manifest, results).run()
    unchanged(snapshot)


if __name__ == "__main__":
    main()
