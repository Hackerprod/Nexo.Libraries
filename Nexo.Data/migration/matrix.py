"""Comparación pareada, sin generar entradas ni compartir un proceso entre motores."""
import argparse
import importlib.metadata
import os
from pathlib import Path
import platform
import shutil
import subprocess

from common import (DEST, HERE, HISTORY, INPUT, METER, PHASES, PY, RESULTS, REVISION, ROOT, SEED, SETS,
                    WORK, compiler, digest, files, fingerprint, git, parse, read, require, same_record,
                    save, scrub, setup, utc)
from corpus import audit
from adapt import source_dir
import run
from verify_results import VERSIONS

CASES = [("C1", 1), ("C2", 1), ("C3", 1), ("C4", 1), ("C2", 4), ("C2one", 1)]
EXTERNAL = list(VERSIONS)
ROTATE = ["OAB", "BOA", "ABO", "OBA", "AOB", "BAO"]
EDGES = ["missing", "empty", "boundaries", "extrema", "duplicate", "domain", "note"]
THREADS = ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
           "NUMEXPR_MAX_THREADS", "VECLIB_MAXIMUM_THREADS", "POLARS_MAX_THREADS"]
EMPTY = "/bin/true"
NATIVE = ["duckdb", "numpy", "pandas", "polars-runtime-32", "pyarrow"]
FIFO = b'{"ready":true,"records":0,"json":0,"csv":0}\n{"qid":1,"op":"get","row":null}\n'


def inventory():
    return ["common.py", "history.py", "corpus.py", "build.py", "matrix.py", "probes.py",
            "faults.py", "vectors.py", "client.py", "client.n.in", "aggregate.n.in", "capacity.n.in", "pipe.n.in",
            "verify.py", "verify_probes.py", "rejections.py"]


def fixed_sources(revision):
    return {name: digest(git("show", f"{revision}:Nexo.Data/migration/{name}")) for name in inventory()}


def native_libraries():
    """Identifica las bibliotecas nativas instaladas, incluidas las de ejecución de Polars."""
    artifacts = {}
    for name in NATIVE:
        package = importlib.metadata.distribution(name)
        paths = sorted(p for p in package.files if ".so" in p.name and p.locate().is_file())
        require(paths, name)
        artifacts[name] = dict(version=package.version,
                               files={str(p): fingerprint([p.locate()]) for p in paths})
    return artifacts


def host():
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    versions = {lib: importlib.metadata.version(lib) for lib in
                ["polars", "duckdb", "pyarrow", "pandas", "numpy"]}
    return dict(platform=platform.platform(), python=platform.python_version(), cpu=cpu,
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
                cpu_max=Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
                memory_max=Path("/sys/fs/cgroup/memory.max").read_text().strip(),
                disk=subprocess.check_output(["stat", "-f", "-c", "%T block=%S", WORK], text=True).strip(),
                allowed=run.CPUS, versions=versions, python_bin=fingerprint([Path(PY)]),
                true_bin=fingerprint([Path(EMPTY)]), meter=METER, native=native_libraries())


def telemetry():
    return dict(at=utc(), available=shutil.disk_usage(WORK).free,
                load=list(os.getloadavg()), memory=int(Path("/sys/fs/cgroup/memory.current").read_text()),
                cpu_stat={line.split()[0]: int(line.split()[1])
                          for line in Path("/sys/fs/cgroup/cpu.stat").read_text().splitlines()})


def space():
    roots = [WORK, *(INPUT / n for n in SETS)]
    if not RESULTS.is_relative_to(WORK):
        roots.append(RESULTS)
    total = sum(p.stat().st_size for root in roots for p in root.rglob("*") if p.is_file())
    require(total <= run.LIMIT, ("Uso de disco", total))
    return total


def cells(phase, pilot):
    for n in [6400] if pilot else [640000, SEED]:
        for case, workers in CASES:
            if case == "C2one" and n == 640000:
                continue
            yield (n, case, workers, "data")
    for workers in (1, 4):
        for mode in ("pipe", "tty"):
            for engine in (["original", "integrated"] if phase == "compiler" else ["integrated"]):
                yield (6400 if pilot else SEED, mode, workers, engine)


def key(cell):
    return "-".join(map(str, cell))


def dataset(cell):
    rows, case = cell[:2]
    return ("csv-" if case.startswith("C") else "mixed-") + str(rows)


def sequence(phase, cell, turn, reverse=False):
    n, case, workers, kind = cell
    order = "AB" if (turn % 2 == 1) != reverse else "BA"
    if kind != "data" and phase == "implementation":
        pattern = ROTATE[(turn - 1) % len(ROTATE)]
        return list(pattern.replace("A", "_").replace("B", "A").replace("_", "B") if reverse else pattern)
    extra = []
    if n == 6400 and kind == "data" and case != "C2one":
        extra = EXTERNAL[:2] if workers == 4 else EXTERNAL
    elif n == SEED and phase == "implementation" and workers == 1 and case in ("C2", "C3"):
        extra = EXTERNAL[:3]
    entries = ["A", "B", *extra]
    shift = (turn-1) % len(entries)
    entries = entries[shift:] + entries[:shift]
    labels = iter(order)
    return [next(labels) if x in ("A", "B") else x for x in entries]


def schedule(phase, cell, reverse):
    return [(i, side) for i in range(2 if cell[0] == 6400 else 7)
            for side in sequence(phase, cell, i, reverse)]


def executable(cell, side):
    if side == "control":
        return EMPTY
    if side in EXTERNAL:
        return "$PY"
    return "$" + ("A" if side == "O" else side) + "/" + executable_name(cell, side)


def executable_name(cell, side):
    if cell[3] == "data":
        return "data-bench"
    return "mixed-build/" + ("original" if side == "O" else cell[3])


def command(cell, side, batch=8192):
    """Órdenes canónicas. Se expanden solo estos prefijos al ejecutar."""
    _, case, workers, _ = cell
    exe, folder = executable(cell, side), "$INPUT/" + dataset(cell)
    if case == "pipe":
        return ["$PY", "-I", "-S", "$METER", exe, folder+"/shards", folder+"/queries.jsonl",
                str(workers), "batch"]
    if side == "control":
        cmd = [EMPTY]
    elif case == "tty":
        cmd = [exe, "batch", "--data", folder+"/shards", "--queries", folder+"/queries.jsonl",
               "--threads", str(workers)]
    else:
        src = folder + ("/one.csv" if case == "C2one" else "/shards")
        cmd = [exe, case, src, "$WORK/output", str(workers)]
        if side in EXTERNAL:
            cmd = ["$PY", "$DATA/bench/reference.py", side, *cmd[1:], "run"]
        elif batch != 8192:
            cmd.append(str(batch))
    return ["$PY", "-I", "-S", "$DATA/bench/launch.py", "$WORK/stdout",
            "tty" if case == "tty" else "file", "300", "", *cmd]


def expand(phase, cmd):
    labels = dict(A=WORK / phase / "A/out", B=WORK / phase / "B/out", WORK=WORK, DATA=ROOT, INPUT=INPUT,
                  METER=Path(os.environ["NEXO_SRC_BASE"]) / "compilador/medidas/velocidad/transacciones/medir.py",
                  PY=PY)
    result = []
    for token in cmd:
        if token.startswith("$"):
            first, sep, last = token[1:].partition("/")
            token = str(labels[first]) + sep + last
        result.append(token)
    return result


def sample(phase, cell, side, batch=8192):
    _, case, workers, kind = cell
    cmd = command(cell, side, batch)
    image = expand(phase, [executable(cell, side)])[0]
    binary = fingerprint([Path(image)])
    target = WORK / "output"
    capture = WORK / "stdout"
    target.unlink(missing_ok=True)
    folder = INPUT / dataset(cell)
    start = utc()
    with run.pinned(workers):
        proc = subprocess.run(expand(phase, cmd), cwd=ROOT, env=run.configured(workers), capture_output=True,
                              timeout=300 if case == "pipe" else 315)
    require(not proc.returncode and not proc.stderr, (cmd, proc.returncode, proc.stderr))
    info = parse(proc.stdout)
    if case == "pipe":
        require(info["estado"] == 0, info)
        row = dict(rss_kib=round(info["GiB"]*2**20), raw=info)
    else:
        require(info["status"] == 0 and not (WORK / "stdout.err").stat().st_size, info)
        row = info
        if side == "control":
            require(capture.stat().st_size == 0, "Salida en el control")
        elif case == "tty":
            row["output"] = run.same(capture, folder / "M")
        else:
            result = parse(capture.read_bytes())
            require(not set(row).intersection(result), result)
            row.update(result, output=run.same(target, folder / ("C2" if case == "C2one" else case)))
            target.unlink()
    return dict(side=side, started=start, cmd=cmd, executable=binary, end=utc(), **row)


def preliminary(phase, cell):
    _, case, workers, kind = cell
    if kind == "data" or case != "tty":
        return {}
    reports = {}
    for side in sequence(phase, cell, 1):
        engine = "original" if side == "O" else kind
        run.MIXED = WORK / phase / ("A" if side == "O" else side) / "out/mixed-build"
        run.edge_cases(engine, workers)
        fifo = run.availability(engine, workers)
        require((WORK / "stdout").read_bytes() == FIFO, fifo)
        require(not (WORK / "stdout.err").stat().st_size, "stderr de FIFO")
        mapped = command(cell, side)[8:]
        with run.pinned(workers):
            proc = subprocess.run(expand(phase, mapped), capture_output=True, env=run.configured(workers),
                                  cwd=ROOT, timeout=300)
        require(not proc.returncode and not proc.stderr, (side, proc.stderr))
        require(proc.stdout == (INPUT / dataset(cell) / "M").read_bytes(), "Tubería incompleta")
        reports[side] = dict(edges=EDGES, fifo=dict(output=digest(FIFO), **fifo), cmd=mapped,
                             status=proc.returncode, output=digest(proc.stdout))
    return reports


def csv_extras(phase):
    reports = {}
    for rows in (6400, 640000, SEED):
        folder = INPUT / f"csv-{rows}"
        plans = {}
        for case in ("C1", "C2", "C3", "C4"):
            target = WORK / "plan.dot"
            target.unlink(missing_ok=True)
            cmd = run.reference("polars", case, folder / "shards", target, 1, "plan")
            run.launch(cmd, 1)
            plan = target.read_text()
            require("multi-scan[csv]" in plan, plan)
            plans[case] = plan
        checks = []
        for case, batch in [("C2", 2048), ("C2top", 8192)]:
            cell = rows, case, 1, "data"
            before = sample(phase, cell, "control")
            records = [sample(phase, cell, side, batch) for side in ("A", "B")]
            after = sample(phase, cell, "control")
            checks.append(dict(case=case, workers=1, before=before, samples=records, after=after))
        reports[str(rows)] = dict(plans=plans, checks=checks)
    return reports


def identity(phase):
    revision = os.environ["NEXO_DATA_PROTOCOL"]
    scripts = files(HERE, inventory())
    same_record(scripts, fixed_sources(revision), "El banco debe coincidir con el commit de referencia")
    for side in ("A", "B"):
        record = read(RESULTS / phase / (side+".json"))
        _, info = compiler(REVISION if phase == "compiler" and side == "A" else DEST)
        same_record(record["compiler"], info, "Compilador cambiado")
        work = WORK / phase / side
        for folder, label in [("Nexo.Data", "files"), ("out", "executables"), ("out/mixed-build", "generated")]:
            same_record(files(work / folder, record[label]), record[label], (side, label))
    source_dir(Path(os.environ["NEXO_SRC_BASE"]))
    historical = read(HISTORY / "csv-6400000.json")["environment"]
    current = host()
    for name in ("platform", "cpu", "python", "gcc", "cpu_max", "memory_max", "disk", "allowed"):
        same_record(historical[name], current[name], name)
    return dict(environment=current, protocol=revision, sources=scripts, binaries=files(RESULTS / phase, ["A.json", "B.json"]),
                declarations=files(ROOT / "bench", ["reference.py", "run.py", "launch.py", "requirements.txt"]))


def conduct(phase, cell, reverse, folder):
    attempts = sorted(folder.glob(key(cell) + ".*.json"))
    for path in attempts:
        old = read(path)
        if old["state"] == "valid":
            print("Ya medida", key(cell), flush=True)
            return
        if old["state"] == "running":
            old.update(state="interrupted", error="Interrupción del lanzador")
            save(path, old)
    for attempt in range(len(attempts) + 1, 4):
        path = folder / f"{key(cell)}.{attempt}.json"
        rows, case, workers, engine = cell
        info = dict(state="running", rows=rows, case=case, workers=workers, engine=engine, attempt=attempt,
                    affinity=run.CPUS[:workers], threads={k: run.configured(workers)[k] for k in THREADS},
                    start=telemetry(), samples=[])
        save(path, info)
        try:
            info["preflight"] = preliminary(phase, cell)
            info["before"] = sample(phase, cell, "control")
            for turn, side in schedule(phase, cell, reverse):
                observed = sample(phase, cell, side)
                info["samples"].append(dict(turn=turn, **observed))
                save(path, info)
                print(key(cell), attempt, turn, side, observed["end"], flush=True)
            info["after"] = sample(phase, cell, "control")
            low, high = sorted(info[k]["rss_kib"] for k in ("before", "after"))
            for item in info["samples"]:
                item["launch_dominated"] = item["rss_kib"] <= high+2048
            info["workspace_bytes"] = space()
            info["end"] = telemetry()
            info["state"] = "valid" if low > 0 and high <= 24576 and high-low <= 4096 else "unstable"
            save(path, info)
        except BaseException as e:
            info.update(state="interrupted", error=scrub(f"{type(e).__name__} {e}"[:1024]), end=telemetry())
            save(path, info)
            raise
        if info["state"] == "valid":
            return
    raise RuntimeError(("Controles inestables", cell))


def main():
    setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--only", choices=["pilot", "csv", "mixed"])
    args = parser.parse_args()
    phase = args.phase
    folder = RESULTS / phase / "matrix"
    folder.mkdir(exist_ok=True, parents=True)
    require(not (folder / "end.json").exists(), "Campaña ya cerrada")
    manifest = dict(phase=phase, reverse=args.reverse, **identity(phase))
    start = folder / "start.json"
    if not start.exists():
        save(start, dict(start=telemetry(), manifest=manifest, workspace=space(),
                         inputs={n: digest_record(audit(n)) for n in SETS}))
    else:
        same_record(manifest, read(start)["manifest"], "Cambió el banco durante la pausa")
    if not (folder / "extras.json").exists():
        save(folder / "extras.json", csv_extras(phase))
    pending = []
    for pilot in (True, False):
        for cell in cells(phase, pilot):
            group = "pilot" if pilot else ("csv" if cell[3] == "data" else "mixed")
            if args.only and args.only != group:
                if not any(read(p)["state"] == "valid" for p in folder.glob(f"{key(cell)}.*.json")):
                    pending.append(key(cell))
                continue
            conduct(phase, cell, args.reverse, folder)
    if pending:
        print("Quedan", pending)
        return
    same_record(manifest, dict(phase=phase, reverse=args.reverse, **identity(phase)), "Cambio de identidad")
    inputs = {n: digest_record(audit(n)) for n in SETS}
    same_record(inputs, read(start)["inputs"], "Cambio de datos")
    save(folder / "end.json", dict(end=telemetry(), inputs=inputs, workspace=space(),
                                  records=files(folder, [p.name for p in folder.glob("*.json")])))


def digest_record(record):
    from common import canon
    return digest(canon(record).encode())


if __name__ == "__main__":
    main()
