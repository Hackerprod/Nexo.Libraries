"""Comprueba integridad, cobertura, memoria y composición de las series. No ejecuta motores."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

from fixtures import CONTROL, HERE, LARGE, REVISION, SEED, fingerprint, require, save

ALL = ["data", "polars", "duckdb", "arrow", "pandas"]


def read(path):
    return json.loads(path.read_text())


def stats(values):
    center = median(values)
    return dict(median=center, mad=median(abs(x-center) for x in values), maximum=max(values))


def digest(record, name, rows):
    require(record["bytes"] > 0 and len(bytes.fromhex(record["sha256"])) == 32, name)
    if rows == SEED and name in LARGE:
        require((record["bytes"], record["sha256"]) == LARGE[name], name)


def compare_control(entry):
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
    require(report["complete"] and "failure" not in report, path)
    require(env["revision"] == REVISION and env["compiler"] == "nexo 0.9.0", env["revision"])
    require(env["synthetic"] and env["rows"] == rows and env["profile"] == profile, path)
    require(env["python"] == manifest["python"] == "3.12.14" and manifest["seed"] == SEED, path)
    for relative, expected in env["code"].items():
        # El contrato público y los consumidores medidos forman parte de la evidencia.
        if relative.endswith(".n") or relative.endswith(".in") or relative == "bench/reference.py":
            actual = fingerprint([HERE.parent / relative])
            require(actual == expected, (relative, "Código de ejecución distinto del medido"))
    require(len(env["affinity"]["1"]) == 1 and len(env["affinity"]["4"]) == 4, "Afinidad")
    require(manifest["rows"] == rows and manifest["profile"] == profile, path)
    files = manifest["files"]
    require(len(files) == (64 if profile == "csv" else 128), "Fragmentos")
    require(sum(f["rows"] for f in files.values()) == rows, "Volumen")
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
        require(set(checks["plans"]) == {"C1", "C2", "C3", "C4"}, "Planes físicos")
        expected = {(c, 1): ALL for c in ("C1", "C2", "C3", "C4")}
        expected["C2", 4] = ALL[:3]
        if rows != 640000:
            expected["C2one", 1] = ["data"]
    else:
        require(oracle["counts"]["missing"] == 40, path)
        require(oracle["counts"]["channels"]["pos"] == rows//2, path)
        require(checks["provenance"]["control"] == CONTROL, "Control alterado")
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
        require(series["repeats"] == repeats and series["workspace_bytes"] <= 8*2**30, case)
        floor = compare_control(series)
        if case == "tty":
            for engine in engines:
                fifo = series["fifo"][engine]
                require(fifo["ready_before_query"] and fifo["bytes"] == 76 and fifo["status"] == 0
                        and fifo["lines"] == 2 and fifo["elapsed_ns"] < 10**10, fifo)
        samples = series["samples"]
        wanted = [(i, engine) for i in range(repeats+1)
                  for engine in engines[i % len(engines):] + engines[:i % len(engines)]]
        require([(s["turn"], s["engine"]) for s in samples] == wanted, (case, threads))
        size = checks["one"]["bytes"] if case == "C2one" else manifest["inputs"].get("csv", {}).get("bytes", 0)
        for s in samples:
            require(s["launch_dominated"] == (s["rss_kib"] <= floor+2048), s)
            require(s["rss_kib"] > 0, s)
            if case == "pipe":
                raw = s["raw"]
                require(raw["estado"] == 0 and raw["filas"] == 1200 and raw["hilos"] == threads, raw)
                require(raw["salida"] == oracle["outputs"]["answers"]["sha256"][:16], raw)
                require(round(raw["GiB"]*2**20) == s["rss_kib"], raw)
                continue
            require(s["status"] == 0 and s["elapsed_ns"] > 0, s)
            if case == "tty":
                require(s["output"] == oracle["outputs"]["M"] and s["lines"] == 1201, s)
                require(0 < s["ready_ns"] < s["ready_ns"]+s["answers_ns"] <= s["eof_ns"] <= s["elapsed_ns"], s)
                continue
            require(s["workers"] == threads and 0 < s["ns"] <= s["elapsed_ns"], s)
            require(s["output"] == oracle["outputs"]["C2" if case == "C2one" else case], s)
            if s["engine"] == "data":
                require(s["rss_kib"] < (1536 if case == "C3" else 256)*1024 and s["capacity"] >= 65536, s)
        summaries = {e: summarize([s for s in samples if s["turn"] and s["engine"] == e], case, rows, size)
                     for e in engines}
        product = "data" if profile == "csv" else "integrated"
        result[f"{case}-{threads}"] = dict(engines=summaries, ratios={
            e: ratios(summaries[product], summaries[e], case) for e in engines if e != product})
    require(not expected, expected)
    return result


def probes(root):
    resources = read(root / "resources.json")
    for mode in ("dense", "unit", "reader", "sparse"):
        row = resources[mode]
        require(row["rss_kib"] < 262144 and max(row["peak_add"], row["after"]) <= 545280, row)
    for point in ("before", "after"):
        require(resources["unit"][point] <= 2*resources["dense"][point]+4608, point)
    for name in ("heap", "reverse"):
        require(resources[name]["final_text"] <= 264, name)
    for run in resources["fields"]:
        require(sum(run["growth"]) <= 4+4*math.ceil(math.log2(run["bytes"]+1)), run)
        require(run["to_text"]+run["lists_including_copies"] <= 64, run)
        require(run["retained"] == (1 if run["discarded"] else run["bytes"]), run)
    dialect = read(root / "dialect.json")
    require(dialect["seed"] == SEED and dialect["generated"] >= 1000 and dialect["valid_mutations"] >= 500
            and dialect["invalid_mutations"] >= 500 and dialect["interpreted"]["count"] >= 2000, "Dialecto")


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
