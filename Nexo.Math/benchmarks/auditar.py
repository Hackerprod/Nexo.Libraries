#!/usr/bin/env python3
"""Contrasta las medidas de una campaña o revisa el registro ya distribuido."""
from __future__ import annotations

import argparse
import csv
import json
import math
from fractions import Fraction
from pathlib import Path
import shutil
import statistics as stat
import struct
import subprocess
import tomllib

from medir import HERE, LIBS, NEXO, check, digest, external, invoke, preflight, unchanged
from datos import cases, make, reference, save, serial_sum, verify
import numpy as np


def read(path):
    return json.loads(path.read_text())


def sha(file):
    return digest(file.read_bytes())


def rows(folder):
    with (folder/"muestras.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def tools(meta):
    for command, expected in meta["compiladores_sha256"].items():
        check(sha(Path(shutil.which(command))) == expected, command)
    check(sha(Path(shutil.which("nexo"))) == meta["nexo_sha256"], "nexo")
    # Los comandos rustc y cargo pueden apuntar al mismo selector de rustup.
    root = Path(subprocess.check_output(["rustc","--print","sysroot"], text=True).strip())
    return {name:sha(root/"bin"/name) for name in ("rustc","cargo") if (root/"bin"/name).exists()}


def check_inputs(meta):
    lock = tomllib.loads((NEXO/"nexo.lock").read_text())["package"][0]
    check(lock["checksum"] == meta["nexomath_lock"], "paquete distinto del medido")
    for path, expected in meta["fuentes"].items():
        check(sha(HERE/path) == expected, path)
    check(sha(HERE/"rust/Cargo.lock") == meta["cargo_lock"], "Cargo.lock")


def control(row, validation, sums):
    name, lib, reps = row["caso"], row["programa"], int(row["repeticiones"])
    key = (name, lib, reps)
    if key not in sums:
        pair = validation[name][lib]["sumas"]
        total = serial_sum(pair[i % 2] for i in range(reps))
        sums[key] = struct.unpack("<Q",struct.pack("<d",total))[0]
    check(sums[key] == int(row["control"]), f"control de {name}, {lib}")


def series(folder, catalog, validation, selected, label, cpu, accepted):
    summaries = read(folder/"resumen.json")
    data = rows(folder)
    checksums = {}
    check(set(summaries) == {r["caso"] for r in data}, "serie ausente")
    for row in data:
        control(row, validation, checksums)
        count = int(row["repeticiones"])*catalog[row["caso"]].batch
        check(int(row["operaciones"]) == count and float(row["ns_op"]) == int(row["ns"])/count, "unidad")
    for name, attempts in summaries.items():
        check(name not in accepted, "se volvió a medir una serie aceptada")
        noisy = 0
        for index, entry in enumerate(attempts, 1):
            trial = [r for r in data if r["caso"] == name and int(r["intento"]) == index]
            records = [r for r in trial if r["fase"] == "serie"]
            check(len(records) == 45, f"rondas de {name}")
            for i, record in enumerate(records):
                check(record["programa"] == LIBS[(i//3 + i%3) % 3]
                      and int(record["ronda"]) == 1+i//3
                      and int(record["repeticiones"]) == entry["repeticiones"], "orden rotativo")
            for lib in LIBS:
                group = [r for r in trial if r["programa"] == lib]
                check(sum(r["fase"] == "calentamiento" for r in group) == 2, "calentamientos")
                check(sum(r["fase"] == "calibración" for r in group) == 1, "calibraciones")
                low, high = ([r for r in group if r["fase"] == f"crecimiento-{j}"] for j in (1, 2))
                check(len(low) == len(high) and len(low) in (1, 3), "pares de crecimiento")
                check(all(int(b["repeticiones"]) == 2*int(a["repeticiones"]) == 2*entry["repeticiones"]
                          for a, b in zip(low, high)), "factor de crecimiento")
                ratios = [int(b["ns"])/int(a["ns"]) for a, b in zip(low, high)]
                check(ratios == entry["crecimiento"][lib] and 1.35 <= stat.median(ratios) <= 2.8,
                      f"crecimiento de {name}, {lib}")
                times = [int(r["ns"]) for r in group if r["fase"] == "serie"]
                median = stat.median(times)
                mad = stat.median(abs(t-median) for t in times)
                actual = entry["datos"][lib]
                check((median, mad, mad/median, min(times)) == (actual["mediana_ns"], actual["MAD_ns"],
                      actual["MAD_rel"], actual["min_ns"]), "dispersión")
            if min(entry["datos"][lib]["min_ns"] for lib in LIBS) < 100_000_000:
                status = "recalibrar"
            elif max(entry["datos"][lib]["MAD_rel"] for lib in LIBS) > .05:
                noisy += 1
                status = "repetir por dispersión" if noisy == 1 else "inconcluso"
            else:
                status = "verificado"
            check(entry["estado"] == status, f"estado de {name}")
            if status in ("verificado", "inconcluso"):
                check(index == len(attempts), "repetición fuera de protocolo")
            if status == "verificado":
                check(selected[name] == dict(campaña=label, núcleo=cpu, **entry), "selección")
                accepted.add(name)
    return len(data)


def lu_pivots(directory, report, catalog):
    """Verificar qué ruta del producto diagonal corresponde a los bancos medidos."""
    from verificar import Case, Reader
    program = directory/"consulta-lu"
    subprocess.run(["nexo","build","--no-hot","-o",program],
                   cwd=HERE.parent/"pruebas/corpus", check=True)
    manifest = read(report/"entradas.json")
    result = {}
    for c in catalog.values():
        if c.op != 8:
            continue
        name = c.name
        data = list(make(c))
        original = b"".join(v.astype("<f8").tobytes() for bank in data for v in bank.values())
        check(digest(original) == manifest[name]["sha256"], "banco LU distinto")
        exponents = []
        for bank in data:
            n = c.m
            case = Case(1, n, n, 0, (bank["A"], bank["b"][0]))
            path = directory/"consulta-lu.bin"
            path.write_bytes(case.pack())
            output = directory/"consulta-lu.txt"
            output.write_bytes(subprocess.check_output([program, path]))
            reader = Reader(output)
            reader.permutation(n)
            reader.array(n, n)
            upper = reader.array(n, n)
            reader.array(n)
            reader.array(n, n)
            det = float(reader.scalar())
            exact = math.prod(Fraction(float(x)) for x in np.diag(upper))
            exponent = math.frexp(abs(det))[1]-1
            check(exponent == math.frexp(abs(float(exact)))[1]-1, "exponente de LU")
            check(-1022 < exponent < 1023, "se activó la ruta de límites de LU")
            exponents.append(exponent)
        result[name] = exponents
    return result


def variants(directory, report, enabled, catalog):
    setup = read(report/"diagnóstico/compilación.json")
    meta = read(report/"entorno.json")
    check(setup["C_sha256"] == meta["C_sha256"], "C emitido distinto")
    check(sha(directory/"nexo.c") == meta["C_sha256"], "C modificado")
    for lib in LIBS:
        check(sha(directory/lib) == meta["ejecutables"][lib], lib)
        check(sha(directory/"diagnóstico"/lib) == setup["variantes"][lib], lib)
    manifest = read(report/"entradas.json")
    validated = {}
    for name in enabled:
        c = catalog[name]
        banks = list(make(c))
        expected = np.array([reference(c, bank) for bank in banks])
        validated[name] = {}
        for lib in LIBS:
            raw, _ = invoke(directory/"diagnóstico", meta["núcleo"], c, lib, 0, manifest)
            validated[name][lib] = verify(c, banks, expected, raw)
    return validated


def diagnostic(report, normal, validation, expected):
    data = rows(report/"diagnóstico")
    check(len(data) == 48*len(expected), "tamaño de diagnóstico")
    checksums = {"normal": {}, "control": {}}
    for row in data:
        label = row["variante"]
        control(row, normal if label == "normal" else validation, checksums[label])
    for name in expected:
        for lib in LIBS:
            group = [r for r in data if r["caso"] == name and r["programa"] == lib]
            check(len(group) == 16, "pares de diagnóstico")
            for i, row in enumerate(group):
                label = ("normal", "control")[(i%2 + i//2)%2]
                check(int(row["ronda"]) == i//2 and row["variante"] == label, "orden de pares")
            times = [stat.median(int(r["ns"])/int(r["repeticiones"]) for r in group
                                 if r["variante"] == label and int(r["ronda"]) > 0)
                     for label in ("normal", "control")]
            stats = expected[name][lib]
            check(times == [stats["normal_ns"], stats["control_ns"]]
                  and times[1]/times[0] == stats["control_sobre_normal"], "medianas")
            match = normal[name][lib]["sha256"] == validation[name][lib]["sha256"]
            check(match == stats["misma_salida"], "huella de variante")
    return len(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaña", nargs="?", type=Path, help="directorio generado por ejecutar.py")
    args = parser.parse_args()
    before = preflight()
    raw = args.campaña.resolve() if args.campaña else None
    if raw:
        external(raw)
    report = (raw or HERE)/"resultados"
    meta = read(report/"entorno.json")
    check_inputs(meta)
    selected = read(report/"selección.json")
    valid = read(report/"validación.json")
    catalog = {c.name:c for c in cases()}
    check(set(selected) == set(valid) == set(catalog), "selección incompleta")
    expected = read(report/"diagnóstico/resumen.json")
    needed = {n for n, x in selected.items() if any(x["datos"]["Nexo/"+lib] > 2 for lib in LIBS[1:])}
    check(set(expected) == needed, "diagnósticos omitidos")
    destination = report/"contraste.json"
    if raw:
        validation = variants(raw, report, expected, catalog)
        rust = tools(meta)
        pivots = lu_pivots(raw, report, catalog)
    else:
        prior = read(destination)
        validation, rust = prior["variantes"], prior["herramientas_Rust"]
        pivots = prior["exponentes_LU"]
    counts = {}
    accepted = set()
    processors = set()
    for label in ("inicial", "confirmación", "ampliación"):
        path = report if label == "inicial" else report/label
        if path.is_dir():
            cpu = meta["núcleo"] if label == "inicial" else read(path/"condiciones.json")["núcleo"]
            check(cpu not in processors, "afinidad repetida entre campañas")
            processors.add(cpu)
            check(set(read(path/"resumen.json")) == set(catalog) - accepted, "casos omitidos")
            counts[label] = series(path, catalog, valid, selected, label, cpu, accepted)
    check(accepted == set(catalog), "quedaron casos inconclusos")
    pairs = diagnostic(report, valid, validation, expected)
    check(sum(counts.values()) == read(report/"auditoría.json")["registros"], "total de filas")
    result = dict(estado="verificado", registros=counts, registros_diagnóstico=pairs,
                  auditor_sha256=sha(Path(__file__)), herramientas_Rust=rust,
                  exponentes_LU=pivots, variantes=validation)
    unchanged(before)
    if raw:
        save(destination, result)
    else:
        check(prior == result, "registro no reproducible")
    print(f"{sum(counts.values())} registros y {pairs} controles de diagnóstico verificados")


if __name__ == "__main__":
    main()
