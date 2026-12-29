"""Series intercaladas, un proceso nuevo por muestra. Linux, CPython 3.12.14."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import select
import time
import subprocess
import sys
from tempfile import TemporaryDirectory

from adapt import source_dir
from fixtures import (COLUMNS, HERE, REVISION, SEED, SIZES, WORK, compact, fingerprint,
                      folder, require, save)

ROOT = HERE.parent
RESULTS = Path(os.environ.get("NEXO_DATA_RESULTS", HERE / "results")).resolve()
CPUS = sorted(os.sched_getaffinity(0))
ENGINES = ["data", "polars", "duckdb", "arrow", "pandas"]
BIN = WORK / "data-bench"
MIXED = WORK / "mixed-build"
EMPTY = "/bin/true"
LIMIT = 8 * 1024**3
PY = sys.executable


def space():
    total = sum(p.stat().st_size for p in WORK.rglob("*") if p.is_file())
    require(total <= LIMIT, f"Espacio de trabajo mayor de 8 GiB ({total})")
    return total


def checked_output(command):
    return subprocess.check_output(command, text=True, cwd=ROOT).strip()


def fetch(path):
    return json.loads(path.read_text())


def environment(profile, rows, ref):
    version = checked_output(["nexo", "--version"])
    require(version == "nexo 0.9.0", version)
    source_dir(ref)
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    sources = [ROOT / "data.n", ROOT / "engine.n", ROOT / "nexo.toml", *sorted((ROOT / "engine").glob("*.n")),
               HERE / "nexo.toml", HERE / "nexo.lock", HERE / "baseline.json",
               HERE / "main.n", HERE / "adapter.n.in", HERE / "requirements.txt", *sorted(HERE.glob("*.py"))]
    return dict(synthetic=True, profile=profile, rows=rows, date=datetime.now(timezone.utc).isoformat(),
                compiler=version, revision=REVISION, compiler_hash=fingerprint([Path(shutil.which("nexo"))]),
                build="nexo build --no-hot", gcc=checked_output(["gcc", "--version"]).splitlines()[0],
                python=platform.python_version(), platform=platform.platform(), cpu=cpu, allowed=CPUS,
                affinity={"1": CPUS[:1], "4": CPUS[:4]}, cpu_max=Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
                memory_max=Path("/sys/fs/cgroup/memory.max").read_text().strip(),
                disk=checked_output(["stat", "-f", "-c", "%T block=%S", WORK]),
                code={str(p.relative_to(ROOT)): fingerprint([p]) for p in sources})


def configured(threads):
    return dict(os.environ, **{key: str(threads) for key in
                ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "NUMEXPR_MAX_THREADS", "VECLIB_MAXIMUM_THREADS", "POLARS_MAX_THREADS")},
                TMPDIR=str(WORK), SQLITE_TMPDIR=str(WORK))


@contextmanager
def pinned(threads):
    require(len(CPUS) >= threads, CPUS)
    os.sched_setaffinity(0, CPUS[:threads])
    try:
        yield
    finally:
        os.sched_setaffinity(0, CPUS)


def launch(command, threads, terminal=False, fifo=None):
    capture = WORK / "stdout"
    cmd = [PY, "-I", "-S", HERE / "launch.py", capture, "tty" if terminal else "file",
           "10" if fifo else "300", fifo or "", *command]
    with pinned(threads):
        result = json.loads(subprocess.check_output(cmd, cwd=ROOT, env=configured(threads), timeout=315))
    if result["status"]:
        with (WORK / "stdout.err").open("rb") as log:
            raise RuntimeError((result, log.read(65536)))
    return result


def same(actual, expected):
    with actual.open("rb") as a, expected.open("rb") as b:
        at = 0
        while chunk := a.read(65536):
            require(chunk == b.read(65536), f"Discrepancia cerca del byte {at} de {expected.name}")
            at += len(chunk)
        require(not b.read(1), f"Salida truncada {at} de {expected.name}")
    return fingerprint([actual])


def reference(engine, case, path, target, threads, mode="run"):
    return [PY, HERE / "reference.py", engine, case, path, target, str(threads), mode]


def csv_sample(root, case, engine, threads):
    expected = case if case != "C2one" else "C2"
    source = root / ("one.csv" if case == "C2one" else "shards")
    target = WORK / "output"
    target.unlink(missing_ok=True)
    cmd = ([BIN, case, source, target, str(threads)] if engine == "data"
           else reference(engine, case, source, target, threads))
    info = launch(cmd, threads)
    extra = fetch(WORK / "stdout")
    require(extra["workers"] == threads and extra["ns"] > 0, extra)
    if engine == "data":
        require(extra["capacity"] >= 65536 and extra["batch_rows"] == 8192, extra)
    result = same(target, root / expected)
    target.unlink()
    return dict(engine=engine, output=result, **info, **extra)


def csv_setup(root):
    subprocess.run(["nexo", "build", "--no-hot", "bench", "-o", BIN], cwd=ROOT, check=True)
    with (root / "one.csv").open("wb") as out:
        for i, path in enumerate(sorted((root / "shards").glob("*.csv"))):
            with path.open("rb") as source:
                if i:
                    source.readline()
                shutil.copyfileobj(source, out, length=65536)
    for case in ("C1", "C2", "C3", "C4"):
        path = WORK / f"polars-{case}.dot"
        launch(reference("polars", case, root / "shards", path, 1, "plan"), 1)
        require("multi-scan[csv]" in path.read_text(), path)
    # Pruebas adicionales fuera de los cocientes y del calentamiento.
    top = csv_sample(root, "C2top", "data", 1)
    target = WORK / "result2048"
    launch([BIN, "C2", root / "shards", target, "1", "2048"], 1)
    other = same(target, root / "C2")
    return dict(one=fingerprint([root / "one.csv"]), prefix=top["output"], batch2048=other,
                plans={case: (WORK / f"polars-{case}.dot").read_text() for case in ("C1", "C2", "C3", "C4")})


def invocation(engine, data, queries, threads):
    return [MIXED / engine, "batch", "--data", data, "--queries", queries, "--threads", str(threads)]


def meter(source, root, engine, threads):
    exe = MIXED / engine if engine else EMPTY
    command = [PY, "-I", "-S", source / "medir.py", exe, root / "shards",
               root / "queries.jsonl", str(threads), "batch"]
    with pinned(threads):
        measure = json.loads(subprocess.check_output(command, cwd=ROOT, env=configured(threads), timeout=300))
    require(measure["estado"] == 0 and measure["hilos"] == threads, measure)
    return measure


def tiny(data):
    for i in range(64):
        (data / f"shard{i:03d}.jsonl").write_bytes(b"")
        (data / f"shard{i:03d}.csv").write_text(",".join(COLUMNS)+"\n")


def availability(engine, threads):
    with TemporaryDirectory(dir=WORK) as temp:
        data = Path(temp)
        tiny(data)
        fifo = data / "requests"
        os.mkfifo(fifo)
        command = invocation(engine, data, fifo, threads)
        info = launch(command, threads, True, fifo)
        expected = b'{"ready":true,"records":0,"json":0,"csv":0}\n{"qid":1,"op":"get","row":null}\n'
        require((WORK / "stdout").read_bytes() == expected and info["lines"] == 2, info)
        require(info["answers_ns"] > 0 and info["ready_ns"] > 0, info)
        return dict(bytes=len(expected), ready_before_query=True, **info)


def edge_cases(engine, threads):
    with TemporaryDirectory(dir=WORK) as temp:
        data = Path(temp)
        tiny(data)
        first = data / "shard000.csv"
        header = first.read_text()
        first.write_text(header + "1,1,0,0,1,-100000000,0,pos,x,y\n"
                         "9007199254740991,1000000,4102444799,31,20000,100000000,3,pos,x,y\n")
        requests = [dict(qid=0, op="get", id=2),
                    dict(qid=1, op="account", account=1, start=0, end=0, limit=1),
                    dict(qid=2, op="report", region=0, start=0, end=1, status=0, min_amount=-100000000, k=1),
                    dict(qid=3, op="report", region=31, start=4102444799, end=4102444800, status=3,
                         min_amount=100000000, k=1)]
        expected = [dict(ready=True, records=2, json=0, csv=2), dict(qid=0, op="get", row=None),
                    dict(qid=1, op="account", count=0, sum=0, rows=[])]
        for qid, product, amount in [(2, 1, -100000000), (3, 20000, 100000000)]:
            expected.append(dict(qid=qid, op="report", count=1, sum=amount, min=amount, max=amount,
                                 top=[dict(product=product, count=1, sum=amount)]))
        queries = data / "requests"
        queries.write_text("".join(map(compact, requests)))
        cmd = invocation(engine, data, queries, threads)
        launch(cmd, threads)
        require((WORK / "stdout").read_text() == "".join(map(compact, expected)), engine)
        for row, code in [("1,1,0,0,1,0,0,pos,x,y", b"DUPLICATE_ID"),
                          ("2,1,0,0,1,100000001,0,pos,x,y", b"BAD_VALUE"),
                          ("2,1,0,0,1,1,0,pos,x,"+"y"*1025, b"BAD_VALUE")]:
            (data / "shard001.csv").write_text(header + row + "\n")
            proc = subprocess.run(cmd, capture_output=True, timeout=10)
            require(proc.returncode == 2 and code in proc.stderr and not proc.stdout, (engine, proc))
        return True


def mixed_setup(root, ref):
    subprocess.run([PY, HERE / "adapt.py", "--nexo-ref", ref], check=True, cwd=ROOT)
    checks = {}
    for threads in (1, 4):
        for engine in ("original", "integrated"):
            key = f"{engine}-{threads}"
            edge_cases(engine, threads)
            # Una tubería real, drenada a un archivo sin guardar las respuestas en el padre.
            cmd = invocation(engine, root / "shards", root / "queries.jsonl", threads)
            with pinned(threads), (WORK / "pipe").open("wb") as sink:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, env=configured(threads))
                try:
                    deadline = time.monotonic() + 300
                    while True:
                        left = deadline - time.monotonic()
                        if left <= 0 or not select.select([proc.stdout], [], [], left)[0]:
                            raise TimeoutError(key)
                        chunk = os.read(proc.stdout.fileno(), 65536)
                        if not chunk:
                            break
                        sink.write(chunk)
                    require(proc.wait(timeout=max(0, deadline-time.monotonic())) == 0, key)
                finally:
                    proc.stdout.close()
                    if proc.returncode is None:
                        proc.kill()
                        proc.wait()
            checks[key] = same(WORK / "pipe", root / "M")
    return dict(provenance=fetch(MIXED / "manifest.json"), full_pipe=checks,
                edges=["missing", "empty", "boundaries", "extrema", "duplicate", "domain", "note"])


def mixed_sample(source, root, mode, engine, threads, oracle):
    if mode == "pipe":
        raw = meter(source, root, engine, threads)
        require(raw["filas"] == 1200 and raw["salida"] == oracle["outputs"]["answers"]["sha256"][:16], raw)
        return dict(engine=engine, rss_kib=round(raw["GiB"]*2**20), raw=raw)
    info = launch(invocation(engine, root / "shards", root / "queries.jsonl", threads), threads, True)
    output = same(WORK / "stdout", root / "M")
    require(info["lines"] == 1201 and info["ready_ns"] > 0 and info["answers_ns"] > 0, info)
    require(info["eof_ns"] >= info["ready_ns"]+info["answers_ns"], info)
    return dict(engine=engine, output=output, **info)


def series(source, root, key, engines, threads, repeats, report, path):
    def control():
        if key == "pipe":
            row = meter(source, root, None, threads)
            return dict(raw=row, rss_kib=round(row["GiB"] * 2**20))
        return launch([EMPTY], threads, key == "tty")

    for attempt in range(1, 4):
        record = dict(case=key, workers=threads, engines=engines, repeats=repeats, attempt=attempt,
                      valid=False, samples=[])
        report["series"].append(record)
        if key == "tty":
            record["fifo"] = {e: availability(e, threads) for e in engines}
        record["before"] = control()
        for turn in range(repeats+1):
            shift = turn % len(engines)
            for engine in engines[shift:] + engines[:shift]:
                result = (csv_sample(root, key, engine, threads) if key.startswith("C") else
                          mixed_sample(source, root, key, engine, threads, report["oracle"]))
                record["samples"].append(dict(turn=turn, **result))
                print(key, threads, turn, engine, flush=True)
        record["after"] = control()
        low, high = sorted(record[k]["rss_kib"] for k in ("before", "after"))
        record["valid"] = high <= 24*1024 and high-low <= 4*1024
        record["workspace_bytes"] = space()
        for sample in record["samples"]:
            sample["launch_dominated"] = sample["rss_kib"] <= high+2048
        save(path, report)
        if record["valid"]:
            for sample in record["samples"]:
                if sample["engine"] == "data":
                    ceiling = (1536 if key == "C3" else 256)*1024
                    require(sample["rss_kib"] < ceiling, (key, sample["rss_kib"]))
            return
    raise RuntimeError("RSS de control inestable. Se conservaron los intentos.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=("csv", "mixed"), required=True)
    parser.add_argument("--rows", type=int, choices=SIZES, default=SEED)
    parser.add_argument("--nexo-ref", type=Path, default=os.environ.get("NEXO_REF"))
    args = parser.parse_args()
    require(args.nexo_ref is not None, "Indica --nexo-ref o NEXO_REF.")
    ref = args.nexo_ref.resolve()
    source = source_dir(ref)
    profile, rows = args.profile, args.rows
    require(profile == "csv" or rows in (6400, SEED), "Escala no definida para M")
    root = folder(profile, rows)
    WORK.mkdir(parents=True, exist_ok=True)
    report = dict(environment=environment(profile, rows, ref), series=[], complete=False)
    path = RESULTS / f"{profile}-{rows}.json"
    # Nunca perder una ejecución anterior al repetir una serie.
    if path.exists():
        backup = WORK / "history" / f"{path.stem}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, backup)
    try:
        space()
        for script in ("fixtures.py", "oracle.py"):
            subprocess.run([PY, HERE / script, "--profile", profile, "--rows", str(rows)],
                           check=True, env=configured(1), cwd=ROOT)
            space()
        report.update(manifest=fetch(root / "manifest.json"), oracle=fetch(root / "oracle.json"))
        report["checks"] = csv_setup(root) if profile == "csv" else mixed_setup(root, ref)
        save(path, report)
        repeats = 1 if rows == 6400 else 3 if profile == "mixed" or rows == 640000 else 5
        if profile == "csv":
            for key in ("C1", "C2", "C3", "C4"):
                series(source, root, key, ENGINES, 1, repeats, report, path)
            series(source, root, "C2", ENGINES[:3], 4, repeats, report, path)
            if rows != 640000:
                series(source, root, "C2one", ["data"], 1, min(repeats, 3), report, path)
        else:
            for threads in (1, 4):
                for key in ("pipe", "tty"):
                    series(source, root, key, ["original", "integrated"], threads, repeats, report, path)
        report["complete"] = True
    except BaseException as exc:
        report["failure"] = str(exc)
        raise
    finally:
        save(path, report)


if __name__ == "__main__":
    main()
