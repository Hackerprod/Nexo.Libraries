"""Valida los oráculos extendidos, la E/S, las cuotas y los lotes adicionales."""
import argparse
from functools import cache
import math
from pathlib import Path
from statistics import median

import client
import vectors
from common import (BASE, DEST, HERE, HISTORY, PHASES, RESULTS, SEED, digest, git, read, require,
                    same_record, save)
from probes import MODES, inputs
from verify import hash_record, paired, stamp
from verify_results import compare_control, integer, launch_row, resources_probe, stats


@cache
def expected_vectors():
    result = {}
    for label, source, total in [("alphabet", vectors.exhaustive, 55987), ("lexical", vectors.lexical, 29952),
                                 ("numbers", vectors.numeric, 36350), ("integers", vectors.integer_runs, 5100)]:
        rows = list(source())
        require(len(rows) == total, label)
        result[label] = {}
        for mode, cases in (("compiled", rows), ("interpreted", [r for r in rows[::97] if len(r.body) <= 512])):
            request = "".join(c.encode(1568808+i)+"\n" for i,c in enumerate(cases)).encode()
            response = "".join(c.expected+"\n" for c in cases).encode()
            result[label][mode] = dict(count=len(cases), errors=sum(c.expected.startswith("Code.") for c in cases),
                                       unit=sum(len(c.body) <= 512 for c in cases) if mode=="compiled" else 0,
                                       input=digest(request), output=digest(response))
    require(result["integers"]["compiled"]["unit"] >= 5096, "Faltan entradas I64 cortas")
    return result


@cache
def expected_client():
    answer = {}
    for name, source in [("f64",client.precision),("mixed",client.mixed),("integers",client.integers),
                         ("bounds",lambda: (b"",b"OK\n"))]:
        body, result = source()
        answer[name] = dict(modes=["compiled"] if name=="integers" else ["compiled","interpreted"],
                            input=digest(body), output=digest(result))
    return answer


def validate_functional(report, new_writer, flush, phase):
    modern = report["compiler"] == DEST
    same_record(report["vectors"], expected_vectors(), "Oráculos léxico y tipado")
    same_record(report["client"], expected_client(), "Precisión y tablas externas")
    require(set(report["binaries"]) == {"contracts","capacity","extended"}, "Faltan consumidores")
    for item in report["binaries"].values():
        hash_record(item)
    methods = report["capacity"]["methods"]
    same_record(report["capacity"]["input"], digest(bytes(range(256))*512+b"abc"), "Entrada de capacidad")
    require(set(methods) == {"run-file","run-stdin","exe-file","exe-stdin"}, "Fuentes de E/S")
    for label, check in methods.items():
        require(integer(check["initial"], 131072) and sum(x[0] for x in check["reads"]) == 131075 and
                check["reads"][-1][0] == 0 and all(n > 0 for n, _ in check["reads"][:-1]), label)
        for n, capacity in check["reads"]:
            require(integer(n) and n <= 65536 and integer(capacity, n), label)
            if modern or label.startswith("exe"):
                require(capacity >= check["initial"], "Pérdida de reserva tras leer")
            else:
                require(capacity == n, "La reproducción de #82 ha cambiado")
    errors = report["errors"]
    counts = {}
    for workers, repetitions in [(1, 14),(4, 42)]:
        counts[f"{workers}-original-data"] = 100
        counts[f"{workers}-original-missing"] = 20
        counts[f"{workers}-open"] = 1
        counts.update({f"{workers}-{k}":repetitions for k in
                       ["InvalidValue","UnclosedQuote","BareCr","InvalidUtf8","missing"]})
    same_record(errors["races"]["counts"], counts, "Carreras insuficientes")
    require(errors["races"]["transcript"] == "c8fc970c87b12ac69df40b5196d498f7802549626c336a92e3813848eb30711c",
            "Diagnósticos de los 522 rechazos")
    messages = ["falta un argumento (-9301)", "el texto no es un número (-9101)",
                "Caso desconocido.", "Configuración no admitida."]
    same_record(errors["usage"], [dict(status=status, stderr="error: "+message+"\n")
                                  for status,message in zip([1,1,2,2], messages)], "Interfaz de línea de órdenes")
    same_record([(v["case"],v["workers"]) for v in errors["empty"]],
                [("C2",1),("C2",4),("C3",1),("C4",1)], "Casos sin resultados")
    for item in errors["empty"]:
        require(item["status"] == 0 and item["open"] == item["close"] == 1 and not item["stderr"],
                "No truncó una salida vacía")
    path = f"$WORK/{phase}/{report['side']}/entradas con tilde á"
    require(errors["prior_file"] == f"error: {path}/shard000.csv Error(Code: Code.InvalidUtf8, Detail: Registro "
            "CSV inválido., Offset: Some(115), Line: Some(4), Record: Some(3), Column: Some(10), "
            "Name: Some(note), Limit: None)\n", "Diagnóstico antes de abrir")
    for name, status, size in [("write",1,0), ("close",int(modern),24), ("tail",0,65560), ("late",1,65536)]:
        item = errors[name]
        require(item["status"] == status and item["bytes"] == size and item["injected"] == int(name != "tail"), name)
        require(item["open"] == item["close"] == (1 if size < 65536 or new_writer else 2), name)
        require(item["write"] == (1 if size < 65536 else 2), name)
        expected = f"error: falló la operación de archivo: {path}/out (-9299)\n" if status else ""
        require(item["stderr"] == expected, name)
    same_record(errors["full"], dict(status=1, stderr="error: no queda espacio en el disco: /dev/full (-9207)\n"),
                "Disco lleno")
    expected = dict(status=1, stderr="error: no se pudo escribir en la consola (-9002)\n") if flush else (
        dict(status=-13, stderr=""))
    same_record(errors["closed_pipe"], expected, "Tubería sin lector")
    if modern:
        pipe = errors["boundaries"]
        same_record(pipe["files"]["main.n"], digest((HERE / "pipe.n.in").read_bytes()), "Sonda de salida")
        hash_record(pipe["files"]["lengths"])
        caught = dict(status=1, stderr="error: no se pudo escribir en la consola (-9002)\n")
        signal = dict(status=-13, stderr="")
        for mode in ("run", "exe"):
            for kind in ("text", "bytes", "line", "print"):
                rows = []
                for n in (1, 65535, 65536, 65537, 131072, 1000000):
                    full = n > 65536 or n == 65536 and (mode == "run" or kind in ("line", "print"))
                    first = caught if full and kind != "print" else signal
                    last = signal if full and kind == "print" else caught
                    rows.append([n, first, last])
                same_record(pipe["modes"][mode][kind], rows, (mode, kind))
    c, m = (read(HISTORY / f"{name}-{SEED}.json") for name in ["csv","mixed"])
    traces = report["traces"]
    for key in ("C3","C2one","M"):
        row = traces[key]
        require(row["status"] == row["injected"] == 0 and not row["stderr"], key)
    c3 = traces["C3"]
    same_record(c3["sizes"], {"65536":781, "16384":1}, "Escrituras C3")
    same_record(c3["output"], c["oracle"]["outputs"]["C3"], "Permutación")
    require(c3["open"] == c3["close"] == (1 if new_writer else 782) and c3["write"] == 782, "Cierres C3")
    one = traces["C2one"]
    require(one["request"] == 65536 and one["bytes"] == 439016030 and integer(one["capacity"],65536)
            and one["open"] == one["close"] == 1, "Lectura de archivo único")
    same_record(one["output"], c["oracle"]["outputs"]["C2"], "Grupos")
    require(traces["heap"]["rows"] == SEED and traces["heap"]["k"] == 100, "Montículo")
    same_record(traces["heap"]["output"], c["oracle"]["outputs"]["C4"], "Primeras cien filas")
    mixed = traces["M"]
    same_record(mixed["output"], m["oracle"]["outputs"]["M"], "Salida de M")
    require(mixed["open"] == mixed["close"] == 64, "Aperturas de CSV")
    files = {k:v["bytes"] for k,v in m["manifest"]["files"].items() if k.endswith(".csv")}
    same_record(mixed["csv_bytes"], files, "CSV de M incompletos")
    for row, sizes in [(one, [one["bytes"]]), (mixed, files.values())]:
        require(row["read"] >= sum(math.ceil(n/65536)+1 for n in sizes), "Faltan lecturas")


@cache
def expected_batch(mode):
    body, result, count = inputs(mode)
    return digest(body), digest(result), count


def check_batches(row, mode):
    body, result, count = expected_batch(mode)
    require(row["case"] == mode and row["groups"] == count, mode)
    same_record(row["input"], body, mode)
    same_record(row["output"], result, mode)
    floor = compare_control(row)
    trials = row["calibration"]
    require(len(trials) >= 2 and len(trials)%2 == 0, mode)
    n = trials[-1]["n"]
    require(integer(n,1) and trials[-2]["n"] == n and min(t["ns"] for t in trials[-2:]) >= 170000000, mode)
    for item in trials + row["samples"]:
        require(integer(item["n"],1) and integer(item["ns"],1) and item["ns"] <= item["elapsed_ns"] and
                item["groups"] == count and item["rss_kib"] < 256*1024, mode)
        launch_row(item, False, 0)
    a, b = [], []
    for i in range(7):
        pair = row["samples"][2*i:2*i+2]
        order = ["with","without"] if i%2 else ["without","with"]
        same_record([s["variant"] for s in pair],order,"Alternancia de lotes")
        for sample in pair:
            require(integer(sample["turn"]) and sample["turn"] == i and sample["n"] == n and
                    sample["ns"] >= 100000000 and sample["launch_dominated"] is (sample["rss_kib"] <= floor+2048),
                    ("Lote corto o desigual", mode, i))
            if i:
                (a if sample["variant"] == "with" else b).append(sample["ns"])
    require(len(row["samples"]) == 14, mode)
    same_record(row["median_ns"], {"with":median(a), "without":median(b)}, mode)
    return dict(iterations=n, groups=count, with_ns=stats(a), without_ns=stats(b),
                without_over_with=paired(a,b,["AB","BA"]*3))


def check_resources(item):
    measurements = item["resources"]
    if item["package"] == BASE:
        resources_probe(measurements)
    else:
        # El candidato puede omitir la materialización, pero las otras puertas son idénticas.
        for field in measurements["fields"]:
            require(integer(field["to_text"]) and integer(field["lists_including_copies"]) and
                    field["to_text"] + field["lists_including_copies"] <= 64, "Temporales")
        candidate_resources(measurements)
    require(set(item["reserve"]) == {"1","256","8192"}, "Cardinalidad de las reservas")
    for row in item["reserve"].values():
        for name in ("with","without"):
            samples = row[name]
            require(len(samples) == 10 and all(integer(s,1) for s in samples) and
                    row["median_ns"][name] == median(samples), "Reserva inicial")
    return {mode:check_batches(entry,mode) for mode,entry in zip(MODES,item["batches"],strict=True)}


def candidate_resources(r):
    """Comprueba independientemente los mismos límites, incluidas las rutas directas."""
    controls = r["control_kib"]
    require(len(controls) == 2 and all(integer(c,1) for c in controls) and max(controls) <= 24576
            and abs(controls[0]-controls[1]) <= 4096, "Arranque de la sonda")
    for peak in [r["normal_rss_kib"], r["instrumented_rss_kib"],
                 *(r[k]["rss_kib"] for k in ["dense","unit","reader","sparse","heap","reverse"])]:
        require(integer(peak,1) and peak < 262144, "RSS de sonda")
    for mode in ["dense","unit","reader","sparse"]:
        row = r[mode]
        require(all(integer(row[k],1) for k in ["before","after","peak_add"]) and
                66560 <= row["before"] <= row["peak_add"] <= 545280 and
                row["before"]+32768 <= row["after"] <= 545280, mode)
    for moment in ("before","after"):
        require(r["unit"][moment] <= 2*r["dense"][moment]+4608, moment)
    for mode, low, high in [("heap",1048576,2097408),("reverse",4,264)]:
        row = r[mode]
        require(integer(row["final_text"],4) and integer(row["peak_text"],low) and row["final_text"] <= 264 and
                row["final_text"] <= row["peak_text"] <= high, mode)
    previous = None
    for entry, n in zip(r["fields"],[65536,131072,262144,524288,1048576],strict=True):
        discarded = n == 1048576
        require(entry["bytes"] == n and entry["discarded"] is discarded and integer(entry["ns"],1), n)
        counts = [entry[k] for k in ["examined","residue","validation","retained"]]
        same_record(counts, [n+3,n+2,n+2,1] if discarded else [n+1,n,n,n], n)
        if previous:
            require(all(c <= 2.1*p for c,p in zip(counts,previous)), n)
        previous = counts
        growth = entry["growth"]
        require(len(growth) == 8 and all(integer(v) for v in growth) and growth[0] >= 1
                and sum(growth) <= 4+4*math.ceil(math.log2(n+1)), "Ampliaciones")
        require(entry["lists_including_copies"] == 8 and entry["to_text"] + entry.get("direct",0) == 1, n)


def validate(folder, phase, write=False):
    results = {}
    for side in "AB":
        build = read(folder / phase / (side + ".json"))
        candidate = build["package"] != BASE
        ref = build["package"] + ":Nexo.Data/"
        writer = candidate and b"fs.OpenWrite(" in git("show", ref + "bench/main.n")
        flush = candidate and b"console.Flush()" in git("show", ref + "examples/consumer/main.n")
        for kind in ["functional","resources"]:
            item = read(folder / phase / (kind+"-"+side+".json"))
            require(item["side"] == side and item["package"] == build["package"]
                    and item["compiler"] == build["compiler"]["revision"]
                    and stamp(build["end"]) <= stamp(item["start"]) < stamp(item["end"]), kind)
            require(item["commands"] and all(c["status"] == 0 and integer(c["status"]) for c in item["commands"]), kind)
            if kind == "functional":
                validate_functional(item,writer,flush,phase)
            else:
                results[side] = check_resources(item)
    name = folder / phase / "aggregates.json"
    if write:
        require(not name.exists(), name)
        save(name,results)
    same_record(read(name),results,"Resumen de agregación")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("phase", choices=PHASES)
    args.add_argument("--folder", type=Path, default=RESULTS)
    args.add_argument("--write", action="store_true")
    opts = args.parse_args()
    validate(opts.folder,opts.phase,opts.write)
    print("Sondas, errores, cuotas y reservas verificados.")
