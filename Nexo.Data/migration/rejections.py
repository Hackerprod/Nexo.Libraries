"""Cada alteración se prueba aislada sobre una copia y con el resto de las huellas coherentes."""
import argparse
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path

from common import PHASES, RESULTS, WORK, files, read, require, save, setup
from verify import verify
from verify_probes import validate as validate_probes


def changes(phase):
    first = "matrix/640000-C1-1-data.1.json"
    m = "matrix/6400000-tty-1-integrated.1.json"
    pipe = "matrix/6400000-pipe-1-integrated.1.json"
    yield "A.json", ("compiler", "executable", "sha256"), "8"*64
    yield "B.json", ("compiler", "revision"), "b"*40
    yield "B.json", ("files", "engine/csv.n"), "remove"
    yield "A.json", ("generated", "adapter.diff", "bytes"), 1
    yield "A.json", ("executables", "consumer"), "remove"
    yield "A.json", ("api", "modules"), []
    yield "B.json", ("errors", "4", "data_race"), 99
    yield "B.json", ("dialect", "compiled", "sha256"), "0"*64
    yield "matrix/start.json", ("manifest", "environment", "versions", "pandas"), "2.2.4"
    yield "matrix/start.json", ("manifest", "sources", "matrix.py"), "remove"
    yield "matrix/start.json", ("manifest", "binaries"), "swap"
    yield "matrix/start.json", ("inputs",), "swap"
    yield "matrix/start.json", ("start", "at"), "2024-01-00"
    yield "matrix/start.json", (), "duplicate"
    yield first, ("workers",), True
    yield first, ("before", "rss_kib"), 24832
    yield first, ("after", "rss_kib"), 1
    yield first, ("workspace_bytes",), 8*2**30+1
    yield first, ("samples", 0, "rss_kib"), 256*1024
    yield first, ("samples", 1, "turn"), True
    yield first, ("samples", 2, "cmd", 10), "$INPUT/csv-6400/shards"
    yield first, ("samples", 2, "executable", "sha256"), "3"*64
    yield first, ("samples", 3, "output", "bytes"), 2
    yield first, ("samples", 3, "status"), False
    yield first, ("samples",), "repeat"
    yield first, ("samples",), "swap"
    yield first, ("samples", 3), "remove"
    yield first, ("samples", 3, "ns"), 0
    yield first, ("samples", 3, "cpu_s"), "nonfinite"
    yield first, ("samples", 2, "started"), "2026-12-30T00:00:00.000000+00:00"
    yield m, ("preflight", "A", "fifo", "bytes"), 75
    yield m, ("preflight", "A", "fifo", "ready_before_query"), False
    yield m, ("preflight", "B", "edges"), []
    yield m, ("samples", 2, "answers_ns"), -1
    yield m, ("samples", 2, "lines"), 1200
    yield m, ("samples", 2, "output", "sha256"), "5"*64
    yield pipe, ("samples", 2, "raw", "salida"), "5"*16
    yield pipe, ("before", "raw", "hilos"), True
    yield pipe, ("after", "raw", "GiB"), 1
    yield pipe, ("samples", 3, "raw", "filas"), 1199
    yield "matrix/extras.json", ("6400000", "plans", "C4"), ""
    yield "matrix/extras.json", ("6400000", "checks", 0, "samples", 1, "batch_rows"), 8192
    yield "matrix/6400-C2-1-data.1.json", ("samples",), "drop-external"
    yield "summary.json", ("cells", "640000-C1-1-data", "paired", "operation_s", "ratios", "median"), 57
    yield "summary.json", ("decisions", "goals"), {}
    yield "functional-A.json", ("vectors", "alphabet", "compiled", "count"), 55986
    yield "functional-A.json", ("vectors", "numbers", "interpreted", "input", "bytes"), 1
    yield "functional-B.json", ("client", "f64", "output", "sha256"), "f"*64
    yield "functional-B.json", ("client", "mixed", "modes"), ["compiled"]
    yield "functional-A.json", ("capacity", "methods", "exe-stdin", "reads", 0, 0), 65537
    yield "functional-B.json", ("errors", "races", "counts", "4-original-data"), 99
    yield "functional-B.json", ("errors", "close", "status"), 0
    yield "functional-B.json", ("errors", "late", "bytes"), 65535
    yield "functional-B.json", ("errors", "boundaries", "modes", "exe", "bytes", 2, 2, "status"), -13
    yield "functional-A.json", ("traces", "C3", "sizes", "65536"), 780
    yield "functional-A.json", ("traces", "M", "csv_bytes", "shard000.csv"), 0
    yield "resources-A.json", ("resources", "control_kib"), [9000, 24000]
    yield "resources-A.json", ("resources", "fields", 0, "validation"), 0
    yield "resources-B.json", ("reserve", "1", "median_ns", "with"), 0
    yield "resources-B.json", ("batches", 0, "samples", 3, "ns"), 99999999
    yield "resources-B.json", ("batches", 8, "samples"), "swap"
    yield "aggregates.json", ("A", "1", "iterations"), 0
    if phase == "implementation":
        yield "matrix/6400000-C3-1-data.1.json", ("samples",), "drop-external"
        yield m, ("samples",), "drop-original"


def mutate(path, keys, value):
    if value == "duplicate":
        path.write_bytes(b'{"workspace":0,' + path.read_bytes().lstrip()[1:])
        return
    node = obj = read(path)
    for k in keys[:-1]:
        node = node[k]
    key = keys[-1]
    if value == "remove":
        del node[key]
    elif value == "swap":
        target = node[key]
        x, y = (2, 3) if isinstance(target, list) else list(target)[:2]
        target[x], target[y] = target[y], target[x]
    elif value == "repeat":
        node[key][4] = node[key][3]
    elif value in ("drop-external", "drop-original"):
        old = node[key]
        wanted = {"O"} if value == "drop-original" else {"arrow"}
        node[key] = [s for s in old if s["side"] not in wanted]
        require(len(old) != len(node[key]), value)
    elif value == "nonfinite":
        node[key] = "nonfinite"
    else:
        node[key] = value
    save(path, obj)
    if value == "nonfinite":
        path.write_bytes(path.read_bytes().replace(b'"nonfinite"', b'1e999'))


def main():
    setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--product")
    args = parser.parse_args()
    phase = args.phase
    verify(RESULTS, phase, args.product)
    validate_probes(RESULTS, phase)
    rejected = []
    with TemporaryDirectory(dir=WORK) as temp:
        folder = Path(temp)
        for name in ("history.json", "corpus", phase):
            src = RESULTS / name
            if src.is_dir():
                shutil.copytree(src, folder / name)
            else:
                shutil.copy(src, folder / name)
        local = folder / phase
        matrix = local / "matrix"
        verify(folder, phase, args.product)
        validate_probes(folder, phase)
        for filename, keys, value in changes(phase):
            path = local / filename
            if filename.endswith(".1.json") and read(path)["state"] != "valid":
                path = next(p for p in matrix.glob(path.name.removesuffix(".1.json")+".*.json") if read(p)["state"] == "valid")
            restore = {p:p.read_bytes() for p in (path, matrix / "start.json", matrix / "end.json")}
            mutate(path, keys, value)
            # Una huella del archivo alterado no debe ser el único motivo del rechazo.
            if filename in {"A.json", "B.json"}:
                starter = read(matrix / "start.json")
                starter["manifest"]["binaries"] = files(local, ["A.json", "B.json"])
                save(matrix / "start.json", starter)
            end = read(matrix / "end.json")
            end["records"] = files(matrix, end["records"])
            save(matrix / "end.json", end)
            try:
                if filename.startswith(("functional-", "resources-", "aggregates.")):
                    validate_probes(folder, phase)
                else:
                    verify(folder, phase, args.product)
            except ValueError as e:
                rejected.append(dict(file=path.name, keys=keys, change=value, reason=str(e)[:120]))
            else:
                raise AssertionError((filename, keys, value))
            for p, data in restore.items():
                p.write_bytes(data)
        verify(folder, phase, args.product)
        validate_probes(folder, phase)
    report = dict(before=True, after=True, rejected=rejected)
    save(RESULTS / phase / "rejections.json", report)
    print("Alteraciones rechazadas", len(rejected))


if __name__ == "__main__":
    main()
