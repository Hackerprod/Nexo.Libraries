"""Comprueba integridad, cobertura, memoria y composición de las series. No ejecuta motores."""
import argparse
import hashlib
import re
import sys
import json
import math
from pathlib import Path
from statistics import median

from adapt import METER
from fixtures import CONTROL, HERE, LARGE, REVISION, SEED, fingerprint, require, save

ALL = ["data", "polars", "duckdb", "arrow", "pandas"]
VERSIONS = {"polars": "2.2.0", "duckdb": "2.0.1", "arrow": "27.0.0", "pandas": "2.2.3"}
# Lista independiente de los nombres recibidos en el informe. Comprobar primero
# el conjunto exacto evita que un código omitido deje de estar sujeto a controles.
SOURCES = ({"data.n", "engine.n", "nexo.toml"} |
           {"engine/"+name+".n" for name in ("csv", "groups", "plan", "sort", "table", "writer")} |
           {"bench/"+name for name in ("nexo.toml", "nexo.lock", "baseline.json", "main.n", "adapter.n.in",
                                       "requirements.txt", "adapt.py", "baseline.py", "fixtures.py",
                                       "launch.py", "oracle.py", "reference.py", "run.py", "verify_results.py")})


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def valid_hash(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) and value != "0"*64


def unique(items):
    value = dict(items)
    require(len(value) == len(items), "Claves duplicadas en JSON")
    return value


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def stats(values):
    center = median(values)
    return dict(median=center, mad=median(abs(x-center) for x in values), maximum=max(values))


def digest(record, name, rows):
    require(integer(record["bytes"], 1) and valid_hash(record["sha256"]), name)
    if rows == SEED and name in LARGE:
        require((record["bytes"], record["sha256"]) == LARGE[name], name)


def launch_row(row, tty, lines, deadline=300):
    require(integer(row["status"]) and row["status"] == 0 and integer(row["rss_kib"], 1), "Estado o RSS")
    elapsed = row["elapsed_ns"]
    require(integer(elapsed, 1) and elapsed <= deadline*10**9 and number(row["cpu_s"]), "Tiempo de proceso")
    require(integer(row["lines"]) and row["lines"] == lines, "Número de líneas")
    if tty:
        require(integer(row["eof_ns"], 1) and row["eof_ns"] <= elapsed, "Tiempo de EOF")
    else:
        require(row["eof_ns"] is None, "EOF inesperado")
    if lines:
        require(tty and integer(row["ready_ns"], 1) and integer(row["answers_ns"], 1) and
                row["ready_ns"] + row["answers_ns"] <= row["eof_ns"], "Fases del PTY")
    else:
        require(row["ready_ns"] is None and row["answers_ns"] is None, "Fases inesperadas")


def meter_row(row, threads, exe, expected):
    raw = row["raw"]
    require(raw["kind"] == "batch" and raw["hilos"] == threads and raw["exe"] == exe, "Medidor y motor")
    require(raw["estado"] == 0 and raw["filas"] == (0 if exe == "true" else 1200)
            and raw["salida"] == expected, "Salida de medir.py")
    require(all(number(raw[k]) for k in ("cpu", "GiB", "total", "listo", "consultas")), "Medición negativa")
    require(integer(row["rss_kib"], 1) and row["rss_kib"] == round(raw["GiB"]*2**20), "RSS de medir.py")
    require(exe == "true" or raw["total"] > 0, "Sin tiempo total")


def compare_control(entry):
    for key in ("before", "after"):
        row = entry[key]
        if entry["case"] == "pipe":
            meter_row(row, entry["workers"], "true", "e3b0c44298fc1c14")
        else:
            launch_row(row, entry["case"] == "tty", 0)
    controls = [entry[k]["rss_kib"] for k in ("before", "after")]
    require(min(controls) > 0 and max(controls) <= 24576 and abs(controls[0]-controls[1]) <= 4096,
            ("Control RSS", controls))
    return max(controls)


def summarize(samples, case, rows, input_size):
    peak = stats([s["rss_kib"]/1024 for s in samples])
    result = dict(samples=len(samples), rss_mib=peak, launch_dominated=any(s["launch_dominated"] for s in samples))
    if case == "pipe":
        result["process_s"] = stats([s["raw"]["total"] for s in samples])
        result["cpu_s"] = stats([s["raw"]["cpu"] for s in samples])
        return result
    result["process_s"] = stats([s["elapsed_ns"]/1e9 for s in samples])
    result["cpu_s"] = stats([s["cpu_s"] for s in samples])
    if case == "tty":
        for key in ("ready", "answers", "eof"):
            result[key+"_s"] = stats([s[key+"_ns"]/1e9 for s in samples])
    else:
        seconds = [s["ns"]/1e9 for s in samples]
        result.update(operation_s=stats(seconds), rows_per_s=stats([rows/t for t in seconds]),
                      mib_per_s=stats([input_size/(2**20*t) for t in seconds]))
    return result


def ratios(base, other, case):
    labels = ["process_s"] if case == "pipe" else (["ready_s", "answers_s"] if case == "tty" else ["operation_s"])
    if not base["launch_dominated"] and not other["launch_dominated"]:
        labels.append("rss_mib")
    return {k: base[k]["median"]/other[k]["median"] for k in labels if other[k]["median"] > 0}


def inspect(path, profile, rows):
    report = read(path)
    env, manifest, oracle = report["environment"], report["manifest"], report["oracle"]
    require(report["complete"] is True and "failure" not in report, path)
    require(env["revision"] == REVISION and env["compiler"] == "nexo 0.9.0", env["revision"])
    require(env["synthetic"] and env["rows"] == rows and env["profile"] == profile, path)
    require(env["python"] == manifest["python"] == "3.12.14" and manifest["seed"] == SEED, path)
    require(set(env["code"]) == SOURCES, "Inventario de fuentes incompleto o desconocido")
    for relative in sorted(SOURCES):
        require(fingerprint([HERE.parent / relative]) == env["code"][relative],
                (relative, "Código de ejecución distinto del medido"))
    require(manifest["generator"] == env["code"]["bench/fixtures.py"] and
            oracle["oracle"] == env["code"]["bench/oracle.py"], "Fuentes de oráculos")
    digest(env["compiler_hash"], "Compilador", rows)
    require(env["build"] == "nexo build --no-hot" and all(env[k] for k in
            ("platform", "date", "cpu", "cpu_max", "memory_max", "disk", "gcc")), "Entorno incompleto")
    require(len(env["allowed"]) >= 4 and len(set(env["allowed"])) == len(env["allowed"]), "CPU")
    require(env["affinity"] == {"1": env["allowed"][:1], "4": env["allowed"][:4]}, "Afinidad")
    inputs = {"csv"} if profile == "csv" else {"mixed.csv", "mixed.jsonl", "queries"}
    outputs = {"C1", "C2", "C2top", "C3", "C4"} if profile == "csv" else {"M", "answers"}
    require(set(manifest["inputs"]) == inputs and set(oracle["outputs"]) == outputs, "Entradas y salidas")
    require(manifest["synthetic"] is True and len(manifest["first"]) == 3, "Muestras del generador")
    require(manifest["rows"] == rows and manifest["profile"] == profile, path)
    files = manifest["files"]
    require(len(files) == (64 if profile == "csv" else 128), "Fragmentos")
    require(sum(f["rows"] for f in files.values()) == rows, "Volumen")
    for name, entry in files.items():
        digest(entry, name, rows)
    for name, record in {**manifest["inputs"], **oracle["outputs"]}.items():
        digest(record, name, rows)
    for suffix in (["csv"] if profile == "csv" else ["csv", "jsonl"]):
        expected_size = manifest["inputs"][suffix if profile == "csv" else "mixed."+suffix]["bytes"]
        group = [files[f"shard{i:03d}.{suffix}"] for i in range(64)]
        require(sum(s["bytes"] for s in group) == expected_size, suffix)
        require(all(s["rows"] == rows//len(files) and len(s["sha256"]) == 64 for s in group), suffix)
    if rows == 6400:
        baseline = read(HERE / "baseline.json")[profile]
        for key in ("first", "inputs", "counts", "outputs"):
            value = manifest[key] if key in manifest else oracle[key]
            require(value == baseline[key], (key, path))
    checks = report["checks"]
    if profile == "csv":
        require(oracle["counts"]["sum_id"] == rows*(rows+1)//2, "Suma de id")
        if rows == SEED:
            require(oracle["counts"]["groups"] == 20000 and oracle["counts"]["selected"] == 781511, path)
        require(oracle["outputs"]["C3"]["bytes"] == 8*rows and oracle["outputs"]["C4"]["bytes"] == 800, path)
        require(checks["prefix"] == oracle["outputs"]["C2top"] and checks["batch2048"] == oracle["outputs"]["C2"], path)
        require(set(checks["plans"]) == {"C1", "C2", "C3", "C4"} and
                all("multi-scan[csv]" in dot for dot in checks["plans"].values()), "Planes físicos")
        digest(checks["one"], "Archivo único", rows)
        require(checks["one"]["bytes"] == manifest["inputs"]["csv"]["bytes"] - 63*65, "Archivo único")
        expected = {(c, 1): ALL for c in ("C1", "C2", "C3", "C4")}
        expected["C2", 4] = ALL[:3]
        if rows != 640000:
            expected["C2one", 1] = ["data"]
    else:
        require(oracle["counts"]["missing"] == 40, path)
        require(oracle["counts"]["channels"]["pos"] == rows//2, path)
        provenance = checks["provenance"]
        require(provenance["control"] == CONTROL and provenance["meter"] == METER and
                provenance["reference"] == REVISION and provenance["license"] == "Apache-2.0", "Control alterado")
        for tag in ("adapter", "patch"):
            digest(provenance[tag], tag, rows)
        require(set(checks["edges"]) == {"missing", "empty", "boundaries", "extrema", "duplicate",
                                         "domain", "note"}, "Faltan controles de M")
        require(set(checks["full_pipe"]) == {"original-1", "original-4", "integrated-1", "integrated-4"},
                "Combinaciones por tubería")
        require(len(checks["full_pipe"]) == 4 and all(v == oracle["outputs"]["M"]
                for v in checks["full_pipe"].values()), "Tuberías")
        expected = {(mode, n): ["original", "integrated"] for mode in ("pipe", "tty") for n in (1, 4)}
    result = {}
    for series in report["series"]:
        if not series["valid"]:
            require(any(s["valid"] and s["case"] == series["case"] and s["workers"] == series["workers"]
                        and s["attempt"] > series["attempt"] for s in report["series"]), "Serie interrumpida")
            continue
        case, threads = series["case"], series["workers"]
        engines = expected.pop((case, threads))
        require(series["engines"] == engines, engines)
        repeats = 1 if rows == 6400 else 5 if profile == "csv" and rows == SEED and case != "C2one" else 3
        require(series["repeats"] == repeats and integer(series["workspace_bytes"], 1)
                and series["workspace_bytes"] <= 8*2**30, case)
        floor = compare_control(series)
        if case == "tty":
            for engine in engines:
                fifo = series["fifo"][engine]
                launch_row(fifo, True, 2, deadline=10)
                require(fifo["ready_before_query"] and fifo["bytes"] == 76 and fifo["status"] == 0
                        and fifo["lines"] == 2 and fifo["elapsed_ns"] < 10**10, fifo)
        samples = series["samples"]
        wanted = [(i, engine) for i in range(repeats+1)
                  for engine in engines[i % len(engines):] + engines[:i % len(engines)]]
        require([(s["turn"], s["engine"]) for s in samples] == wanted, (case, threads))
        size = checks["one"]["bytes"] if case == "C2one" else manifest["inputs"].get("csv", {}).get("bytes", 0)
        for s in samples:
            require(s["launch_dominated"] is (s["rss_kib"] <= floor+2048), s)
            require(s["rss_kib"] > 0, s)
            if case == "pipe":
                meter_row(s, threads, s["engine"], oracle["outputs"]["answers"]["sha256"][:16])
                continue
            launch_row(s, case == "tty", 1201 if case == "tty" else 0)
            if case == "tty":
                require(s["output"] == oracle["outputs"]["M"] and s["lines"] == 1201, s)
                require(0 < s["ready_ns"] < s["ready_ns"]+s["answers_ns"] <= s["eof_ns"] <= s["elapsed_ns"], s)
                continue
            require(s["workers"] == threads and 0 < s["ns"] <= s["elapsed_ns"], s)
            require(s["output"] == oracle["outputs"]["C2" if case == "C2one" else case], s)
            if s["engine"] == "data":
                require(s["rss_kib"] < (1536 if case == "C3" else 256)*1024 and
                        integer(s["capacity"], 65536) and s["batch_rows"] == 8192, s)
            else:
                require(s["version"] == VERSIONS[s["engine"]] and s["numpy"] == "2.3.5", s)
                if s["engine"] == "duckdb":
                    require(all(integer(s[k]) for k in ("temp_bytes", "spilled_bytes", "buffer_bytes")), s)
        summaries = {e: summarize([s for s in samples if s["turn"] and s["engine"] == e], case, rows, size)
                     for e in engines}
        product = "data" if profile == "csv" else "integrated"
        result[f"{case}-{threads}"] = dict(engines=summaries, ratios={
            e: ratios(summaries[product], summaries[e], case) for e in engines if e != product})
    require(not expected, expected)
    return result


def resources_probe(r):
    require(valid_hash(r["costs_sha256"]), "Huella de costes")
    controls = r["control_kib"]
    require(len(controls) == 2 and all(integer(x, 1) for x in controls) and max(controls) <= 24576
            and abs(controls[0]-controls[1]) <= 4096, "Control RSS de sondas")
    for value in (r["normal_rss_kib"], r["instrumented_rss_kib"],
                  *(r[k]["rss_kib"] for k in ("dense", "unit", "reader", "sparse", "heap", "reverse"))):
        require(integer(value, 1) and value < 262144, "RSS de sonda inválido")
    for mode in ("dense", "unit", "reader", "sparse"):
        row = r[mode]
        require(all(integer(row[k]) for k in ("before", "after", "peak_add")), mode)
        # Dos vectores I64, dos mapas de 4.096 bits y, al sellar, 4.096 ordinales.
        require(66560 <= row["before"] <= row["peak_add"] <= 545280 and
                row["before"]+32768 <= row["after"] <= 545280, mode)
    for point in ("before", "after"):
        require(r["unit"][point] <= 2*r["dense"][point]+4608, point)
    for name in ("heap", "reverse"):
        row = r[name]
        require(integer(row["final_text"], 4) and row["final_text"] <= 264, name)
        low, high = (1048576, 2097408) if name == "heap" else (4, 264)
        require(integer(row["peak_text"], low) and row["final_text"] <= row["peak_text"] <= high, name)
    sizes = [65536, 131072, 262144, 524288, 1048576]
    require([run["bytes"] for run in r["fields"]] == sizes, "Longitudes ausentes o repetidas")
    previous = None
    for run, n in zip(r["fields"], sizes, strict=True):
        discard = n == sizes[-1]
        require(run["discarded"] is discard and integer(run["ns"], 1), "Sonda de campo")
        counts = [run[k] for k in ("examined", "residue", "validation", "retained")]
        expected = [n+3, n+2, n+2, 1] if discard else [n+1, n, n, n]
        require(all(integer(x, 1) for x in counts) and counts == expected, "Contadores de bytes")
        if previous:
            require(all(x <= 2.1*y for x, y in zip(counts, previous)), "Crecimiento de contadores")
        previous = counts
        growth = run["growth"]
        require(len(growth) == 8 and all(integer(x) for x in growth) and growth[0] >= 1 and
                sum(growth) <= 4+4*math.ceil(math.log2(n+1)), "Ampliaciones")
        require(run["to_text"] == 1 and run["lists_including_copies"] == 8, "Temporales")


def dialect_probe(dialect):
    require(dialect["seed"] == SEED and dialect["generated"] == 1000 and
            dialect["valid_mutations"] == dialect["invalid_mutations"] == 500, "Cobertura del dialecto")
    sys.path.insert(0, str(HERE.parent / "tests"))
    try:
        from differential import suite
    finally:
        sys.path.pop(0)
    # Volver a calcular desde celdas tipadas, sin ejecutar ni consultar Data.
    cases = suite(SEED, 1000)
    require(dialect["directed"] == len(cases)-2000, "Casos dirigidos")
    for kind, inputs in (("compiled", cases), ("interpreted", [c for c in cases if len(c.body) <= 512])):
        entry = dialect[kind]
        require(entry["count"] == len(inputs) and number(entry["seconds"]) and entry["seconds"] > 0, kind)
        expected = hashlib.sha256()
        for case in inputs:
            expected.update((case.expected+"\n").encode())
        require(entry["sha256"] == expected.hexdigest(), kind)


def probes(root):
    resources_probe(read(root / "resources.json"))
    dialect_probe(read(root / "dialect.json"))
    errors = read(root / "parallel-errors.json")
    expected = dict(data_race=100, missing_race=20, stop_after_first_read=1,
                    io_after_prefix=1, late_data=2, late_eof=2, both_missing=2)
    require(errors == {"1": expected, "4": expected}, "Regresiones de errores entre archivos")
    reserve = read(root / "reserve.json")
    require(set(reserve) == {"1", "256", "8192"}, "Cardinalidades de reserva")
    for sample in reserve.values():
        for name in ("with", "without"):
            times = sample[name]
            require(len(times) == 10 and all(integer(x, 1) for x in times) and
                    sample["median_ns"][name] == median(times), "Sonda de reserva")


def verify(folder, pilot):
    probes(folder)
    plan = [("csv", 6400), ("mixed", 6400)] if pilot else [("csv", 640000), ("csv", SEED), ("mixed", SEED)]
    reports = {f"{p}-{r}": inspect(folder / f"{p}-{r}.json", p, r) for p, r in plan}
    if not pilot:
        for case in ("C1-1", "C2-1", "C4-1"):
            def rss(rows):
                return reports[f"csv-{rows}"][case]["engines"]["data"]["rss_mib"]["maximum"]
            require(rss(SEED)-rss(640000) < 64, ("Crecimiento de RSS", case))
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--folder", type=Path, default=HERE / "results")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    reports = verify(args.folder, args.pilot)
    if args.write:
        save(args.folder / ("pilot-summary.json" if args.pilot else "summary.json"), reports)
    print("Pilotos verificados." if args.pilot else "Perfiles grandes verificados.")
