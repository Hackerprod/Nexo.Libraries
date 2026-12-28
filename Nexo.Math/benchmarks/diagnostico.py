"""Experimentos auxiliares en los mismos datos. Se mantienen aparte de las series principales."""
import csv
import os
from pathlib import Path
import re
import shutil
import statistics as stat
import subprocess

from medir import CPP, CPP_FLAGS, LIBS, NEXO, RUST, invoke
from datos import cases, check, digest, make, reference, save, serial_sum, verify
import numpy as np


def compile_variants(root):
    out = root / "diagnóstico"
    out.mkdir(exist_ok=False)
    env = os.environ.copy()
    commands = []

    def compile_here(cwd, args):
        commands.append(" ".join(map(str, args)).replace(str(root), "$OUT")
                        .replace(str(include), "$EIGEN_INCLUDE_DIR"))
        subprocess.run(args, cwd=cwd, check=True, env=env)

    include = Path(os.environ.get("EIGEN_INCLUDE_DIR", "/usr/include/eigen3"))
    # La primera directiva del C emitido reactiva la vectorización en GCC.
    # En la copia de diagnóstico se retira solo esta directiva para que surta efecto la opción.
    source = (root / "nexo.c").read_text()
    directive = '#pragma GCC optimize("tree-vectorize","vect-cost-model=dynamic")'
    check(source.count(directive) == 1, "cambió la directiva del C de referencia")
    (out / "sin-vectorizar.c").write_text(source.replace(directive, ""))
    flags = ["gcc", "-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG"]
    compile_here(out, [*flags, "-fopt-info-vec-optimized=bucles.txt", "../nexo.c", "-pthread", "-lm", "-ldl",
                       "-o", "recompilado"])
    compile_here(out, [*flags, "-fno-tree-vectorize", "sin-vectorizar.c", "-pthread", "-lm", "-ldl",
                       "-o", "Nexo"])
    compile_here(CPP, ["g++", *CPP_FLAGS, "-DEIGEN_DONT_VECTORIZE", "-fno-tree-vectorize",
                       "-I", include, "main.cpp", "-o", out / "Eigen"])
    env.update(CARGO_TARGET_DIR=str(out / "cargo"), MMTEST_FEATURE="sse2",
               RUSTFLAGS="-C no-vectorize-loops -C no-vectorize-slp")
    compile_here(RUST, ["cargo", "build", "--release", "--locked"])
    shutil.copy2(out / "cargo/release/comparador", out / "nalgebra")
    # Conservar huellas y líneas relevantes sin distribuir el runtime incrustado del compilador.
    relevant = ("RowsProduct", "GemvInto", "Gemm", "UpperSolve", "LuFactor_Substitute", "LuFactor_Solve",
                "Cholesky", "Lu", "CholeskyFactor_Solve", "Input", "SoftmaxInto", "Vec3_Cross")
    functions = {}
    for match in re.finditer(r"^static [^\n]+? f\d+_(\w+)\([^;\n]*\)\{\n(.*?)^\}", source, re.S | re.M):
        name, body = match.groups()
        if name in relevant:
            functions[name] = {"línea": source.count("\n", 0, match.start())+1,
                               "comprobaciones_índice_estáticas": body.count("nx_fail_index("),
                               "versiones_de_bucle_sin_prueba_interior": len(re.findall(r"^zF\d+:", body, re.M)),
                               "reservas_explícitas": len(re.findall(r"_Reserve\(", body))}
    save(out / "compilación.json", dict(órdenes=commands, MMTEST_FEATURE=env["MMTEST_FEATURE"],
         RUSTFLAGS=env["RUSTFLAGS"], C_sha256=digest(source.encode()), funciones=functions,
         variantes={lib:digest((out/lib).read_bytes()) for lib in LIBS}))
    for file in [*root.glob("entrada-*.bin"), root / "rss"]:
        os.link(file, out / file.name)
    return out


def diagnostics(root, cpu, result, manifest, valid):
    affected = [c for c in cases() if max(result[c.name]["datos"]["Nexo/"+lib] for lib in LIBS[1:]) > 2]
    if not affected:
        return {}
    out = compile_variants(root)
    report = {}
    with (out / "muestras.csv").open("w", newline="") as log:
        writer = csv.writer(log)
        writer.writerow(["caso","programa","variante","ronda","repeticiones","ns","control","RSS_KiB"])
        for c in affected:
            banks = list(make(c))
            expected = np.array([reference(c, bank) for bank in banks])
            report[c.name] = {}
            for lib in LIBS:
                raw, _ = invoke(out, cpu, c, lib, 0, manifest)
                variant = verify(c, banks, expected, raw)
                base = valid[c.name][lib]
                # Tiempo por lote estimado para unos 20 ms en la variante base.
                main = result[c.name]
                target = 2e7 / main["datos"][lib]["mediana_ns"] * main["repeticiones"]
                reps = 2 * max(1, round(target/2))
                times = {"normal":[], "control":[]}
                pairs = [("normal",root,base), ("control",out,variant)]
                for j in range(8):
                    for label,folder,info in pairs[::1 if j%2==0 else -1]:
                        response, rss = invoke(folder, cpu, c, lib, reps, manifest)
                        elapsed, checksum = map(int, response.split())
                        expected_sum = serial_sum(info["sumas"][i%2] for i in range(reps))
                        check(int(np.float64(expected_sum).view(np.uint64)) == checksum, "control de diagnóstico")
                        writer.writerow([c.name,lib,label,j,reps,elapsed,checksum,rss])
                        if j:
                            times[label].append(elapsed/reps)
                normal = stat.median(times["normal"])
                control = stat.median(times["control"])
                report[c.name][lib] = dict(normal_ns=normal, control_ns=control, control_sobre_normal=control/normal,
                         misma_salida=variant["sha256"] == base["sha256"], máximo_error_control=variant["error_máximo"])
            save(out / "resumen.json", report)
            print("diagnóstico", c.name, flush=True)
    return report
