"""Compara los archivos completos de todas las rutas. Cada hijo ejecuta dos ciclos."""

import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import build
from spec import for_job, jobs, routes, tests
from reference import cycle, final_bytes

sys.path.insert(0, str(build.HERE.parent / "tests"))
import vectors

FIELDS = ("job", "route", "kind", "cycles", "expected", "observed",
          "src_size", "src_cap", "dst_size", "dst_cap", "src_sha256", "dst_sha256")


def compare(path, expected):
    data = path.read_bytes()
    if data != expected:
        if len(data) != len(expected):
            raise AssertionError(f"{path.name}: longitud {len(data)}, esperada {len(expected)}")
        pos = next(i for i, v in enumerate(data) if v != expected[i])
        raise AssertionError(f"{path.name}: byte {pos}, {data[pos]} frente a {expected[pos]}")
    path.unlink()


def check_crops(folder, work):
    expected, _, expected_go = vectors.crops()
    for exe, want in (("rust", expected), ("go", expected_go)):
        target = work / f"crops.{exe}.bin"
        target.unlink(missing_ok=True)
        subprocess.run([folder / exe, "recortes"], cwd=work, timeout=10, check=True)
        compare(target, want)


def verify_records(path, partial=False):
    ordered = routes("correccion")
    with path.open(newline="") as f:
        records = list(csv.DictReader(f))
    assert len(records) <= len(ordered) and (partial or len(records) == len(ordered))
    hashes = {}
    for row, route in zip(records, ordered):
        job = route.job
        assert (row["job"], row["route"], row["kind"]) == (*route.key, route.kind)
        assert int(row["cycles"]) == 2
        assert int(row["expected"]) == int(row["observed"]) == cycle(job) * 2
        for label in ("src", "dst"):
            n = job.shape(label == "dst")[-1]
            assert n == int(row[f"{label}_size"]) <= int(row[f"{label}_cap"])
            key = (job, label)
            digest = row[f"{label}_sha256"]
            assert digest == hashes.setdefault(key, digest)
    return len(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path, help="Directorio de build.py")
    parser.add_argument("out", type=Path, help="Directorio exclusivo de esta verificación")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    folder, work = args.bin.resolve(), args.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(VIPS_CONCURRENCY="1", OPENBLAS_NUM_THREADS="1", GOMAXPROCS="1")
    tests()
    key = {"build": build.check(folder),
           "oracles": {p.name: build.digest(p) for p in (Path(__file__), Path(vectors.__file__))}}
    manifest = work / "manifest.json"
    if manifest.exists():
        assert json.loads(manifest.read_text()) == key, "Nueva compilación. Usa otra carpeta."
    else:
        manifest.write_text(json.dumps(key, indent=2) + "\n")
    check_crops(folder, work)
    path = work / "correction.csv"
    completed = verify_records(path, True) if path.exists() else 0
    files = [work / "src.bin", work / "dst.bin"]
    done = 0
    with path.open("a", newline="", buffering=1) as stream:
        writer = csv.writer(stream, lineterminator="\n")
        if stream.tell() == 0:
            writer.writerow(FIELDS)
        for i, job in enumerate(jobs("correccion"), 1):
            group = for_job(job)
            if done + len(group) <= completed:
                done += len(group)
                continue
            inputs = final_bytes(job)
            hashes = [sha256(b).hexdigest() for b in inputs]
            for route in group:
                done += 1
                if done <= completed:
                    continue
                for p in files:
                    p.unlink(missing_ok=True)
                cmd = route.command(folder, "correccion", 2, cycle(job))
                try:
                    raw = subprocess.check_output(cmd, cwd=work, text=True, timeout=10,
                                                  stderr=subprocess.STDOUT)
                    count, _, total, *sizes = map(int, raw.split())
                    assert count == 2 and total == 2 * cycle(job), raw
                    assert len(sizes) == 4
                    for p, expected in zip(files, inputs, strict=True):
                        compare(p, expected)
                except Exception as exc:
                    (work / "failure.txt").write_text(
                        f"{route.key}\n{cmd}\n{exc!r}\n{getattr(exc, 'output', '')}\n")
                    raise
                writer.writerow([*route.key, route.kind, count, 2 * cycle(job), total, *sizes, *hashes])
            del inputs
            if i % 36 == 0:
                print(f"{i}/1296 trabajos, {done} rutas", flush=True)
    print("Rutas verificadas", verify_records(path), flush=True)
    print("SHA-256", build.digest(path), flush=True)


if __name__ == "__main__":
    main()
