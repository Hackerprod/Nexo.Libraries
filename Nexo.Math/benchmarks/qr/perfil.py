#!/usr/bin/env python3
"""Muestreo independiente de QR sobre el C emitido, fuera de la campaña de tiempos."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess

from comparar import (CASES, check, check_inputs, digest, external, preflight, read, save, serial_sum,
                      sha, unchanged, version)


def run(root, cpu):
    external(root)
    snapshot = preflight()
    meta = read(root/"entorno.json")
    check_inputs(meta)
    source = sha(root/"nexo.c")
    check(source == meta["C_sha256"]["nexo.c"], "otra emisión de C")
    check(sha(Path(shutil.which("gcc"))) == meta["compiladores_sha256"]["gcc"], "otra versión de GCC")
    manifest = read(root/"entradas.json")
    validation = read(root/"validación.json")
    target = root/"perfil"
    target.mkdir()
    details = target/"resultados"
    details.mkdir()
    env = {**os.environ, "LC_ALL":"C"}
    env.pop("GMON_OUT_PREFIX", None)

    def call(*args):
        return subprocess.check_output(args, cwd=target, env=env)

    cmd = ["gcc", "-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG",
           "-pg", "../nexo.c", "-pthread", "-lm", "-ldl", "-o", "instrumentado"]
    call(*cmd)
    # gprof puede omitir símbolos locales de clones como Apply.isra.0.
    # Se conservan las direcciones originales y se convierten los puntos de los nombres.
    symbols = call("nm", "-n", "--defined-only", "instrumentado")
    table = symbols.replace(b".", b"_")
    (target/"símbolos.txt").write_bytes(table)
    profile = ["gprof", "-b", "-p", "-S", "símbolos.txt", "instrumentado", "gmon.out"]
    result = dict(núcleo=cpu, C=source, compilación=cmd, perfil=profile, símbolos=digest(table),
                  ejecutable=sha(target/"instrumentado"), fuentes=sha(Path(__file__)),
                  nm=version("nm"), gprof=version("gprof"), casos={})
    for c, reps in zip(CASES, (50000, 5000, 1000), strict=True):
        expected = validation[c.name]["Nexo"]
        check(sha(root/c.filename) == manifest[c.name]["sha256"], "entrada distinta")
        invoke = ["taskset", "-c", str(cpu), "./instrumentado", "../"+c.filename, str(c.m)]
        check(digest(call(*invoke, "0")) == expected["sha256"], "solución de QR distinta")
        measured, checksum = map(int, call(*invoke, str(reps)).split())
        total = serial_sum(expected["sumas"][i%2] for i in range(reps))
        check(checksum == struct.unpack("<Q", struct.pack("<d", total))[0], "suma de control distinta")
        text = "\n".join(line.rstrip() for line in call(*profile).decode().splitlines()).strip()+"\n"
        (details/(c.name+".txt")).write_text(text)
        result["casos"][c.name] = dict(orden=invoke+[str(reps)], solución=expected["sha256"],
                                        repeticiones=reps, control=checksum, ns_instrumentado=measured,
                                        perfil=digest(text.encode()))
    unchanged(snapshot)
    save(details/"control.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ejecución", type=Path, help="directorio de comparar.py, también con --solo-validar")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    check(args.cpu in os.sched_getaffinity(0), "CPU no disponible")
    run(args.ejecución.resolve(), args.cpu)
