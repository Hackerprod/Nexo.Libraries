"""Sondas adicionales separadas de la matriz y de las fuentes de producto."""
import argparse
import math
from statistics import median

from build import Check, EXES, MANIFEST
from common import (HERE, PHASES, RESULTS, WORK, compiler, digest,
                    files, parse, read, require, same_record, save, setup, utc)
import client
import faults
import run
import vectors
from verify_results import compare_control

MODES = ["1", "256", "8192", "null-first", "null-next", "skew", "mixed", "text", "unique"]


class Context(Check):
    def __init__(self, phase, side):
        self.dir = WORK / phase / side
        self.root = self.dir / "Nexo.Data"
        self.out = self.dir / "out"
        self.mixed = self.out / "mixed-build"
        self.records = read(RESULTS / phase / (side + ".json"))
        self.records["commands"] = []
        self.env, identity = compiler(self.records["compiler"]["revision"])
        self.env.update(NEXO_DATA_WORK=str(self.out), NEXO_DATA_RESULTS=str(self.dir / "results"))
        same_record(identity, self.records["compiler"], "Compilador cambiado")
        same_record(files(self.root, self.records["files"]), self.records["files"], "Fuentes cambiadas")
        same_record(files(self.out, EXES), self.records["executables"], "Binarios cambiados")


def capacity(ctx, path):
    (path / "main.n").write_bytes((HERE / "capacity.n.in").read_bytes())
    ctx.nexo("build", "--no-hot", "-o", "capacity", cwd=path)
    content = bytes(range(256)) * 512 + b"abc"
    (path / "capacity.bin").write_bytes(content)
    results = {}
    for kind, cmd in [("exe", ["./capacity"]), ("run", ["nexo", "run", "--no-hot", "."])]:
        for name in ["capacity.bin", "-"]:
            stdout = ctx.run([*cmd, name], cwd=path, data=content if name == "-" else None, keep=False)
            rows = stdout.decode().splitlines()
            initial = int(rows[0].split()[1])
            chunks = [list(map(int,line.split())) for line in rows[1:-1]]
            require(rows[-1] == f"total {len(content)} {sum(content)}", rows[-1])
            require(initial >= 131072 and chunks and chunks[-1][0] == 0 and
                    all(0 < n <= 65536 and size >= n for n,size in chunks[:-1]), chunks)
            results[kind + "-" + ("file" if name != "-" else "stdin")] = dict(initial=initial, reads=chunks)
    return dict(input=digest(content), methods=results)


def functional(ctx):
    destination = ctx.dir / "client"
    (destination / "nexo.toml").write_text(MANIFEST)
    sample = (ctx.root / "tests/dialect.n").read_text()
    (destination / "main.n").write_text(vectors.dialect_source(sample))
    ctx.nexo("lock", cwd=destination)
    ctx.nexo("build", "--no-hot", "-o", "extended", cwd=destination)
    report = {}
    for key, probe in [
            ("vectors", lambda: vectors.check_vectors(ctx.run, "./extended", destination)),
            ("client", lambda: client.exercise(ctx, destination)),
            ("capacity", lambda: capacity(ctx, destination)),
            ("errors", lambda: faults.exercise(ctx)),
            ("traces", lambda: faults.large(ctx))]:
        print(key, utc(), flush=True)
        report[key] = probe()
    report["binaries"] = files(destination, ["extended", "contracts", "capacity"])
    return report


def rows(mode):
    for j in range(8192):
        if mode in ("1","256","8192"):
            key = j % int(mode)
        elif mode in ("null-first", "null-next"):
            key = None if j%3 == int(mode == "null-next") else j%257
        elif mode == "skew":
            key = j if j%100 == 99 else 0
        elif mode == "mixed":
            key = None if j%17 == 1 else j%13
        else:
            key = "ñ"*120+str(j if mode == "unique" else j%31)
        secondary = (None if j%5 == 0 else "x"*35+str(j%7)) if mode == "mixed" else ""
        value = 1 if mode.isdigit() else None if j%41 == 0 else j%29-14
        yield [key, secondary, value]


def inputs(mode):
    table = list(rows(mode))
    fields = {}
    for key, secondary, n in table:
        bucket = (key, secondary) if mode == "mixed" else (key,)
        fields.setdefault(bucket, []).append(n)
    totals = []
    for key, group in fields.items():
        known = [n for n in group if n is not None]
        totals.append([*key,len(group),len(known),sum(known) if known else None,
                       min(known, default=None),max(known, default=None)])
    return client.raw(table), client.raw(totals), len(fields)


def batched_exes(ctx):
    result = {}
    for label in ("with", "without"):
        folder = ctx.out / "reserve" / label
        src = folder / "aggregate.n"
        src.write_text("use data;\n" + (HERE / "aggregate.n.in").read_text())
        ctx.nexo("build", "--no-hot", "aggregate.n", "-o", "aggregate", cwd=folder)
        result[label] = files(folder, ["aggregate", "engine/groups.n", "aggregate.n"])
    return result


def batch(ctx, mode):
    body, expected, size = inputs(mode)
    source, target = ctx.dir / "groups.csv", ctx.dir / "expected.csv"
    source.write_bytes(body)
    target.write_bytes(expected)
    result = dict(case=mode, workers=1, input=digest(body), output=digest(expected), groups=size,
                  calibration=[], samples=[])
    variants = ("with", "without")

    def trial(label, count):
        exe = ctx.out / "reserve" / label / "aggregate"
        row = run.launch([exe, mode, source, target, str(count), str(size)], 1)
        require(not (WORK / "stdout.err").stat().st_size, mode)
        n, groups, elapsed = map(int, (WORK / "stdout").read_text().split())
        require(n == count and groups == size and 0 < elapsed <= row["elapsed_ns"], row)
        return dict(variant=label, n=n, groups=groups, ns=elapsed, **row)

    count = 4
    while True:
        trials = [trial(label, count) for label in variants]
        result["calibration"].extend(trials)
        fastest = min(v["ns"] for v in trials)
        if fastest >= 170_000_000:
            break
        count = max(count+1, math.ceil(count*240_000_000 / fastest))
        require(count <= 50000, "No se pudo calibrar")
    result["before"] = run.launch(["/bin/true"], 1)
    for turn in range(7):
        for label in variants if turn%2 else reversed(variants):
            result["samples"].append(dict(turn=turn, **trial(label, count)))
    result["after"] = run.launch(["/bin/true"], 1)
    floor = compare_control(result)
    for entry in result["samples"]:
        entry["launch_dominated"] = entry["rss_kib"] <= floor+2048
    result["median_ns"] = {v: median(s["ns"] for s in result["samples"] if s["turn"] and s["variant"] == v)
                           for v in variants}
    return result


def resources(ctx):
    result = {}
    with run.pinned(1):
        for label in ("resources", "reserve"):
            ctx.python("tests/" + label + ".py")
            result[label] = read(ctx.out / label / "summary.json")
    result["binaries"] = batched_exes(ctx)
    result["batches"] = []
    for mode in MODES:
        print("Lote", mode, utc(), flush=True)
        result["batches"].append(batch(ctx, mode))
    return result


def main():
    setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("kind", choices=["functional", "resources"])
    parser.add_argument("--side", choices=["A", "B"])
    args = parser.parse_args()
    for side in ([args.side] if args.side else ["A","B"]):
        ctx = Context(args.phase, side)
        path = RESULTS / args.phase / (args.kind + "-" + side + ".json")
        require(not path.exists(), "Ya se completó esta sonda")
        print(args.phase, args.kind, side, flush=True)
        start = utc()
        body = functional(ctx) if args.kind == "functional" else resources(ctx)
        same_record(files(ctx.root, ctx.records["files"]), ctx.records["files"], "Cambio en el producto")
        save(path, dict(start=start, end=utc(), side=side, compiler=ctx.records["compiler"]["revision"],
                        package=ctx.records["package"], commands=ctx.records["commands"], **body))


if __name__ == "__main__":
    main()
