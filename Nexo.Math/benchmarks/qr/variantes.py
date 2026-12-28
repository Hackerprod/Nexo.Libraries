#!/usr/bin/env python3
"""Confirma por separado los costes de las tres rutas de QR ya validadas."""
import argparse
import csv
import os
from pathlib import Path
from statistics import median
import struct

from comparar import (AUX, CASES, HERE, check, check_inputs, digest, external, invoke, preflight,
                      read, save, serial_sum, sha, unchanged)
from medir import load

# Se repiten por igual los dos bancos. Se fijó la carga de cada variante
# antes de medir, a partir del coste por llamada del primer diagnóstico.
COUNTS = {16: (24000, 2400, 24000), 48: (2400, 100, 2400), 96: (512, 14, 512)}


def schedule(c):
    counts = dict(zip(AUX, COUNTS[c.m], strict=True))
    for i in range(-1, 16):
        for j in range(3):
            name = AUX[(i+j) % 3]
            yield i, name, counts[name]


def control(measured, expected):
    count, value = int(measured["repeticiones"]), int(measured["control"])
    total = serial_sum(expected["sumas"][i % 2] for i in range(count))
    check(value == struct.unpack("<Q", struct.pack("<d", total))[0], "suma de control")


def summary(folder, validation):
    with (folder/"muestras.csv").open() as f:
        rows = list(csv.DictReader(f))
    check(len(rows) == len(CASES)*51, "número de observaciones")
    report = {}
    for c in CASES:
        group = [row for row in rows if row["caso"] == c.name]
        series = {name: [] for name in AUX}
        for row, (i, name, reps) in zip(group, schedule(c), strict=True):
            check((int(row["ronda"]),row["programa"],int(row["repeticiones"])) == (i,name,reps),
                  "orden y repeticiones")
            control(row, validation[c.name][name])
            if i > 0:
                series[name].append(int(row["ns"]))
        data = {}
        for name, count in zip(AUX, COUNTS[c.m], strict=True):
            sample = series[name]
            center = median(sample)
            spread = median(abs(t-center) for t in sample)
            data[name] = dict(repeticiones=count, min_ns=min(sample), mediana_ns=center,
                              ns_op=center/count, MAD_rel=spread/center)
        valid = all(x["min_ns"] >= 100000000 and x["MAD_rel"] <= .05 for x in data.values())
        ratios = {key+"/Nexo": data[key]["ns_op"]/data["Nexo"]["ns_op"] for key in AUX[1:]}
        report[c.name] = dict(estado="verificado" if valid else "inconcluso", datos=data, cocientes=ratios)
    return report


def run(root, cpu):
    external(root)
    original = preflight()
    meta = read(root/"entorno.json")
    check_inputs(meta)
    manifest = read(root/"entradas.json")
    validation = read(root/"validación.json")
    for name in ("entradas.json","validación.json","regresiones.json"):
        check(sha(root/name) == sha(HERE/"resultados"/name), "otra validación de QR")
    expected = read(HERE/"resultados/entorno.json")["ejecutables"]
    check(expected == meta["ejecutables"], "otros ejecutables")
    for name in AUX:
        check(sha(root/name) == expected[name], "binario de "+name)
    for c in CASES:
        for name in AUX:
            raw, _ = invoke(root,cpu,c,name,0,manifest)
            check(digest(raw) == validation[c.name][name]["sha256"], "solución de "+name)
    out = root/"variantes"
    out.mkdir()
    env = dict(núcleo=cpu, script=sha(Path(__file__)), ejecutables=expected, rss=sha(root/"rss"),
               entradas=sha(root/"entradas.json"), validación=sha(root/"validación.json"), intervalos={})
    with (out/"muestras.csv").open("w",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["caso","ronda","programa","repeticiones","ns","control","RSS_KiB"])
        for c in CASES:
            start = load(cpu)
            for i, name, reps in schedule(c):
                raw,rss = invoke(root,cpu,c,name,reps,manifest)
                elapsed,value = map(int,raw.split())
                writer.writerow([c.name,i,name,reps,elapsed,value,rss])
                f.flush()
                control(dict(repeticiones=reps,control=value),validation[c.name][name])
            env["intervalos"][c.name] = dict(inicio=start, fin=load(cpu))
            print(c.name, "terminado", flush=True)
    save(out/"condiciones.json",env)
    save(out/"resumen.json",summary(out,validation))
    unchanged(original)


def audit(folder):
    env = read(folder/"condiciones.json")
    check(env["script"] == sha(Path(__file__)), "lanzador distinto")
    for key in ("entradas","validación"):
        check(env[key] == sha(HERE/"resultados"/(key+".json")), key)
    check(env["ejecutables"] == read(HERE/"resultados/entorno.json")["ejecutables"], "ejecutables")
    result = summary(folder,read(HERE/"resultados/validación.json"))
    check(result == read(folder/"resumen.json"), "estadísticos distintos")
    for case, data in result.items():
        print(case, data["estado"], data["cocientes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ejecución",type=Path,nargs="?",help="directorio externo de comparar.py")
    parser.add_argument("--auditar",action="store_true")
    parser.add_argument("--cpu",type=int,default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    if args.auditar:
        audit((args.ejecución or HERE)/"variantes")
    else:
        if args.ejecución is None:
            parser.error("indica una ejecución de comparar.py")
        check(args.cpu in os.sched_getaffinity(0), "CPU no disponible")
        run(args.ejecución.resolve(),args.cpu)
        audit(args.ejecución/"variantes")
