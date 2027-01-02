#!/usr/bin/env python3
"""Ejecutor C/D de series pareadas; exige una autorización explícita de reloj."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time
import statistics
from decimal import Decimal

SIZES = (6400, 640000, 6400000)
M_SIZES = (6400, 6400000)
C_CASES = (("C1", (6400, 640000, 6400000), (1,)),
           ("C2", (6400, 640000, 6400000), (1, 4)),
           ("C2one", (6400, 6400000), (1,)),
           ("C3", (6400, 640000, 6400000), (1,)),
           ("C4", (6400, 640000, 6400000), (1,)))
M_PROGRAMS = ("original", "integrated")
CHANNELS = ("file", "pipe", "pty")
MAX_TEMP_BYTES = 400 * 1024 * 1024
C01_BINARIES = {
    ("A", "C1"): "5930f15a712e4b10cd8152da906ed99fc6299e6cfdc50073cbe48d6602779b83",
    ("B", "C1"): "068c9306bc501c88782aa3ba94eb73d1b309f85ba7a40b90fcbf00e6c4371565",
    ("A", "original"): "9def01952cabda6596ca65f816e31ef33131f3ded326bf26366d132505ba49f9",
    ("A", "integrated"): "9c24c2285de10030790533ce8dead4ff105f279ed9db8c21e675dbddb49b6070",
    ("B", "original"): "728cea6c4905400658651beb71b98e9e57dc49f1e369d98ebf8447d911be5dba",
    ("B", "integrated"): "0d515803bb3d44ecca7938e3ff89e0fd784f9b22d289efcee684855516b3df24",
}


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def sha(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def output_bytes(root: Path) -> int:
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file())


def expected_ready(rows: int) -> bytes:
    require(rows % 2 == 0, ("M row count must be even", rows))
    return f'{{"ready":true,"records":{rows},"json":{rows//2},"csv":{rows//2}}}\n'.encode()


def meter_ns(value: object) -> int:
    number = Decimal(str(value))
    require(number >= 0 and number * 1000 == (number * 1000).to_integral_value(),
            ("meter seconds must retain its reported 3-decimal precision", value))
    return int(number * Decimal(1_000_000_000))


def meter_rss_kib(value: object) -> float:
    return float(Decimal(str(value)) * Decimal(2**20))


def check_m_inputs(inputs: Path) -> None:
    for rows in M_SIZES:
        data = inputs / f"mixed-{rows}"
        oracle, queries = data / "M", data / "queries.jsonl"
        require(oracle.is_file() and queries.is_file(), f"missing M files for {rows}")
        with oracle.open("rb") as stream:
            ready = stream.readline()
        require(ready == expected_ready(rows), ("M ready line mismatch", rows, ready))
        with queries.open("rb") as stream:
            count = sum(1 for _ in stream)
        require(count == 1200, ("M query count mismatch", rows, count))


def supervised(command: list[str], cwd: Path, env: dict[str, str], timeout: int) -> tuple[int | str, bytes, bytes]:
    proc = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            out, err = proc.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, err = proc.communicate()
        return "timeout", out, err


def same_bytes(left: Path, right: Path) -> bool:
    if left.stat().st_size != right.stat().st_size:
        return False
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            x, y = a.read(1024 * 1024), b.read(1024 * 1024)
            if x != y:
                return False
            if not x:
                return True


def gzip_identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with gzip.open(path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


@contextmanager
def pin(workers: int):
    original = os.sched_getaffinity(0)
    cpus = sorted(original)
    require(len(cpus) >= workers, ("insufficient authorized CPUs", cpus, workers))
    os.sched_setaffinity(0, set(cpus[:workers]))
    try:
        yield cpus[:workers]
    finally:
        os.sched_setaffinity(0, original)


def environment(workers: int) -> dict[str, str]:
    env = os.environ.copy()
    env.update({key: str(workers) for key in
                ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "NUMEXPR_MAX_THREADS", "VECLIB_MAXIMUM_THREADS", "POLARS_MAX_THREADS")})
    env["NEXO_CACHE"] = "no"
    env["LC_ALL"] = "C.UTF-8"
    env["LANG"] = "C.UTF-8"
    return env


def launch(launcher: Path, command: list[str], cwd: Path, folder: Path, workers: int,
           mode: str, timeout: int) -> dict[str, object]:
    capture = folder / "application.stdout"
    driver_out, driver_err = folder / "launcher.stdout", folder / "launcher.stderr"
    runner = [sys.executable, "-I", "-S", str(launcher), str(capture), mode,
              str(timeout), "", *command]
    started = time.monotonic_ns()
    with pin(workers):
        status, out, err = supervised(runner, cwd, environment(workers), timeout + 15)
    driver_out.write_bytes(out)
    driver_err.write_bytes(err)
    info = None
    if status == 0:
        try:
            info = json.loads(out)
        except (json.JSONDecodeError, UnicodeDecodeError):
            status = "invalid-launcher-json"
        else:
            if info.get("status") != 0:
                status = f"child-status-{info.get('status')}"
    app_err = capture.with_name(capture.name + ".err")
    return {"status": status, "launcher": info, "launcher_stdout": sha(driver_out),
            "launcher_stderr": sha(driver_err),
            "application_stdout": sha(capture) if capture.is_file() else None,
            "application_stderr": sha(app_err) if app_err.is_file() else None,
            "application_stdout_path": capture.name if capture.is_file() else None,
            "application_stderr_path": app_err.name if app_err.is_file() else None,
            "wall_wrapper_ns": time.monotonic_ns() - started}


def meter(meter_path: Path, command: list[str], root: Path, folder: Path,
          workers: int, timeout: int) -> dict[str, object]:
    driver_out, driver_err = folder / "meter.stdout", folder / "meter.stderr"
    runner = [sys.executable, "-I", "-S", str(meter_path), *command]
    started = time.monotonic_ns()
    with pin(workers):
        status, out, err = supervised(runner, root, environment(workers), timeout)
    driver_out.write_bytes(out)
    driver_err.write_bytes(err)
    info = None
    if status == 0:
        try:
            info = json.loads(out)
        except (json.JSONDecodeError, UnicodeDecodeError):
            status = "invalid-meter-json"
    return {"status": status, "meter": info, "stdout": sha(driver_out),
            "stderr": sha(driver_err), "wall_wrapper_ns": time.monotonic_ns() - started}


def display(argv: list[str], binary: Path, inputs: Path, folder: Path) -> list[str]:
    replacements = {str(binary): "$EXECUTABLE", str(inputs): "$DATA_INPUTS", str(folder): "$SAMPLE_DIR"}
    out = []
    for token in argv:
        value = str(token)
        for private, label in replacements.items():
            value = value.replace(private, label)
        out.append(value)
    return out


def pair_order(reverse: bool) -> list[tuple[str, str]]:
    first = ("B", "A") if reverse else ("A", "B")
    other = ("A", "B") if reverse else ("B", "A")
    return [first if i % 2 == 0 else other for i in range(6)]


def mad(values: list[float]) -> float:
    middle = statistics.median(values)
    return statistics.median(abs(value - middle) for value in values)


def summarize(samples: list[dict[str, object]], metric: str) -> dict[str, object]:
    ratios, differences, excluded, unresolved = [], [], [], []
    for pair in range(6):
        left_row, right_row = samples[pair * 2], samples[pair * 2 + 1]
        if metric == "rss_kib" and (left_row["launch_dominated"] or right_row["launch_dominated"]):
            excluded.append(pair + 1)
            continue
        left = left_row["metrics"][metric]
        right = right_row["metrics"][metric]
        base, pin_value = (left, right) if left_row["side"] == "A" else (right, left)
        if (isinstance(base, (int, float)) and isinstance(pin_value, (int, float)) and
                not isinstance(base, bool) and not isinstance(pin_value, bool) and base > 0 and pin_value > 0):
            ratios.append(pin_value / base)
            differences.append(pin_value - base)
        else:
            unresolved.append(pair + 1)
    if not ratios:
        return {"ratios_pin_over_base": [], "excluded_rss_pair_indices": excluded,
                "unresolved_pair_indices": unresolved,
                "ratio_median": None, "ratio_mad": None, "ratio_min": None, "ratio_max": None,
                "differences_pin_minus_base": [], "difference_median": None,
                "difference_mad": None, "difference_min": None, "difference_max": None}
    return {"ratios_pin_over_base": ratios, "excluded_rss_pair_indices": excluded,
            "unresolved_pair_indices": unresolved,
            "ratio_median": statistics.median(ratios), "ratio_mad": mad(ratios),
            "ratio_min": min(ratios), "ratio_max": max(ratios),
            "differences_pin_minus_base": differences, "difference_median": statistics.median(differences),
            "difference_mad": mad(differences), "difference_min": min(differences),
            "difference_max": max(differences)}


def sample_once(side: str, cell: dict[str, object], root: Path, inputs: Path, bins: dict,
                meter_path: Path, launcher: Path, folder: Path, timeout: int) -> dict[str, object]:
    folder.mkdir(mode=0o700, exist_ok=False)
    program, rows, workers, channel = (cell[k] for k in ("program", "rows", "workers", "channel"))
    binary_key = program[2:] if program.startswith("M-") else program
    binary = bins[(side, binary_key)]
    before = sha(binary)
    matched_summary = None
    match_basis = "byte-exact-output-against-oracle"
    witness = None
    witness_identity = None
    data = inputs / (("csv-" if program[0] == "C" else "mixed-") + str(rows))
    if program[0] == "C":
        single = program == "C2one"
        source = data / ("one.csv" if single else "shards")
        oracle = data / ("C2" if single else program)
        oracle_identity = sha(oracle)
        target = folder / "output"
        command = [str(binary), program, str(source), str(target), str(workers)]
        measured = launch(launcher, command, root, folder, workers, "file", timeout)
        output = sha(target) if target.is_file() else None
        matched = target.is_file() and same_bytes(target, oracle)
        witness = None
        witness_identity = None
        if target.is_file():
            target_identity = sha(target)
            witness_root = folder.parents[1] / "witnesses"
            witness_root.mkdir(mode=0o700, exist_ok=True)
            witness = witness_root / f"{program}-{rows}-{side}.output.gz"
            if witness.exists() and gzip_identity(witness) != target_identity:
                witness = witness_root / f"{program}-{rows}-{side}-{folder.name}.output.gz"
            if not witness.exists():
                with target.open("rb") as source_stream, witness.open("xb") as raw:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=6) as zipped:
                        shutil.copyfileobj(source_stream, zipped, length=1024 * 1024)
            witness_identity = sha(witness)
            require(gzip_identity(witness) == target_identity, "compressed witness failed round-trip")
            if matched:
                target.unlink()
        parsed = None
        app_path = folder / "application.stdout"
        if app_path.is_file():
            try:
                parsed = json.loads(app_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        metrics = {"operation_ns": parsed.get("ns") if isinstance(parsed, dict) else None,
                   "wall_ns": measured["launcher"].get("elapsed_ns") if measured["launcher"] else None,
                   "cpu_s": measured["launcher"].get("cpu_s") if measured["launcher"] else None,
                   "rss_kib": measured["launcher"].get("rss_kib") if measured["launcher"] else None}
        stdout_identity = measured["application_stdout"]
        stderr_identity = measured["application_stderr"]
        stdout_path, stderr_path = "application.stdout", "application.stdout.err"
        status = measured["status"]
    elif channel == "pipe":
        query = data / "queries.jsonl"
        command = [str(binary), str(data / "shards"), str(query), str(workers), "batch"]
        measured = meter(meter_path, command, root, folder, workers, timeout)
        info = measured["meter"] or {}
        answer_hash = hashlib.sha256()
        with (data / "M").open("rb") as stream:
            ready_line = stream.readline()
            require(ready_line == expected_ready(rows),
                    ("M oracle ready line differs from row-scale contract", rows, ready_line))
            answer_bytes = 0
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                answer_hash.update(chunk)
                answer_bytes += len(chunk)
        answer_digest = answer_hash.hexdigest()
        matched_summary = (info.get("estado") == 0 and info.get("salida") == answer_digest[:16]
                           and info.get("filas") == 1200)
        matched = matched_summary
        match_basis = "meter-16-hex-prefix-and-1200-row-count; C02 separately verifies complete bytes"
        oracle_identity = {"bytes": answer_bytes, "sha256": answer_digest}
        output = None
        witness, witness_identity = None, None
        metrics = {"operation_ns": None, "wall_ns": meter_ns(info.get("total", 0)),
                   "ready_ns": meter_ns(info.get("listo", 0)),
                   "answers_ns": meter_ns(info.get("consultas", 0)),
                   "cpu_s": info.get("cpu"), "rss_kib": meter_rss_kib(info.get("GiB", 0))}
        stdout_identity, stderr_identity, status = measured["stdout"], measured["stderr"], measured["status"]
        stdout_path, stderr_path = "meter.stdout", "meter.stderr"
    else:
        command = [str(binary), "batch", "--data", str(data / "shards"),
                   "--queries", str(data / "queries.jsonl"), "--threads", str(workers)]
        measured = launch(launcher, command, root, folder, workers, "tty", timeout)
        capture = folder / "application.stdout"
        oracle = data / "M"
        oracle_identity = sha(oracle)
        output = sha(capture) if capture.is_file() else None
        matched = capture.is_file() and same_bytes(capture, oracle)
        info = measured["launcher"] or {}
        metrics = {"operation_ns": None, "wall_ns": info.get("elapsed_ns"),
                   "ready_ns": info.get("ready_ns"), "answers_ns": info.get("answers_ns"),
                   "cpu_s": info.get("cpu_s"), "rss_kib": info.get("rss_kib")}
        stdout_identity, stderr_identity, status = measured["application_stdout"], measured["application_stderr"], measured["status"]
        stdout_path, stderr_path = "application.stdout", "application.stdout.err"
        witness = None
    after = sha(binary)
    exact = status == 0 and matched and before == after and stderr_identity is not None and stderr_identity["bytes"] == 0
    result = {"side": side, "cell": cell, "command": display(command, binary, inputs, folder), "binary_before": before,
              "binary_after": after, "status": status,
              "matched_oracle": matched if matched_summary is None else None,
              "matched_summary": matched_summary, "output_match_basis": match_basis,
              "stdout": stdout_identity, "stderr": stderr_identity, "output": output,
              "oracle": oracle_identity,
              "stdout_path": stdout_path, "stderr_path": stderr_path,
              "witness": str(witness.relative_to(folder.parents[1])) if witness else None,
        "witness_identity": witness_identity, "metrics": metrics,
              "launcher": measured, "exact": exact}
    (folder / "sample.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    require(exact, f"measurement sample failed; evidence retained in {folder.name}")
    return result


def cells() -> list[dict[str, object]]:
    result = []
    for program, scales, workers in C_CASES:
        for rows in scales:
            for count in workers:
                result.append({"program": program, "rows": rows, "workers": count, "channel": "file"})
    for program in M_PROGRAMS:
        for rows in M_SIZES:
            for workers in (1, 4):
                for channel in ("pipe", "pty"):
                    result.append({"program": program, "rows": rows, "workers": workers, "channel": channel})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", required=True, help="coordinator's explicit clock-window authorization")
    parser.add_argument("--role", choices=("C", "D"), required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--input-reference", type=Path, required=True,
                        help="C01 inputs-before.json immutable fingerprint")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--meter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-csv", type=Path, required=True)
    parser.add_argument("--pin-csv", type=Path, required=True)
    for name in ("base-original", "base-integrated", "pin-original", "pin-integrated"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    require(args.authorization.strip(), "explicit authorization is required")
    require(args.timeout == 300, "B-PASS full-cell timeout is fixed at 300 seconds")
    root, inputs = args.root.resolve(strict=True), args.inputs.resolve(strict=True)
    repo = args.repo.resolve(strict=True)
    reference = json.loads(args.input_reference.resolve(strict=True).read_text(encoding="utf-8"))
    audit_path = root / "migration" / "contrast66" / "audit_inputs.py"
    spec = importlib.util.spec_from_file_location("contrast66_audit_inputs", audit_path)
    require(spec is not None and spec.loader is not None, "cannot load fixed input auditor")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    tree, sources = audit.source_inventory(repo)
    datasets = audit.input_inventory(inputs)
    input_identity = {"product_tree": tree, "sources": sources, "datasets": datasets}
    require(reference.get("product_tree") == tree and reference.get("sources") == sources and
            reference.get("datasets") == datasets, "product/data fingerprints differ from C01")
    check_m_inputs(inputs)
    launcher = root / "bench" / "launch.py"
    meter_path = args.meter.resolve(strict=True)
    output = args.output.resolve()
    require(root.is_dir() and launcher.is_file() and inputs.is_dir(), "missing fixed product/inputs")
    require(not output.exists() and root not in output.parents and inputs not in output.parents,
            "output must be new and separate from product/input")
    bins = {("A", "C1"): args.base_csv.resolve(strict=True),
            ("A", "C2"): args.base_csv.resolve(strict=True),
            ("A", "C2one"): args.base_csv.resolve(strict=True),
            ("A", "C3"): args.base_csv.resolve(strict=True),
            ("A", "C4"): args.base_csv.resolve(strict=True),
            ("B", "C1"): args.pin_csv.resolve(strict=True),
            ("B", "C2"): args.pin_csv.resolve(strict=True),
            ("B", "C2one"): args.pin_csv.resolve(strict=True),
            ("B", "C3"): args.pin_csv.resolve(strict=True),
            ("B", "C4"): args.pin_csv.resolve(strict=True)}
    for side, program, path in (("A", "original", args.base_original), ("A", "integrated", args.base_integrated),
                                ("B", "original", args.pin_original), ("B", "integrated", args.pin_integrated)):
        bins[(side, program)] = path.resolve(strict=True)
    require(all(path.is_file() and not path.is_symlink() for path in [*bins.values(), meter_path, launcher]),
            "all executables and launchers must be regular files")
    available = shutil.disk_usage(output.parent).free
    require(available >= MAX_TEMP_BYTES, f"need at least 400 MiB free, have {available}")
    output.mkdir(parents=True, exist_ok=False)
    launcher_identity, meter_identity = sha(launcher), sha(meter_path)
    require(meter_identity["sha256"] == "354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407",
            "original M meter SHA differs from the B-PASS reference")
    initial_binaries = {}
    for key, expected_sha in C01_BINARIES.items():
        require(sha(bins[key])["sha256"] == expected_sha, f"C01 executable SHA mismatch: {key}")
    for side in ("A", "B"):
        for program in ("C1", "C2", "C2one", "C3", "C4", "original", "integrated"):
            initial_binaries[f"{side}-{program}"] = sha(bins[(side, program)])
            other = "B" if side == "A" else "A"
            require(initial_binaries[f"{side}-{program}"] != sha(bins[(other, program)]),
                    f"A/B executable identity unexpectedly equal for {program}")
    records = []
    reverse = args.role == "D"
    growth_peaks = {}
    for cell in cells():
        cell_key = "-".join(str(cell[k]) for k in ("program", "rows", "workers", "channel"))
        folder = output / cell_key
        folder.mkdir(mode=0o700)
        control = []
        for side in ("B", "A") if reverse else ("A", "B"):
            cdir = folder / ("control-before-" + side)
            cdir.mkdir(mode=0o700)
            if cell["program"].startswith("M-") and cell["channel"] == "pipe":
                data = inputs / f"mixed-{cell['rows']}"
                raw = meter(meter_path, ["/bin/true", str(data / "shards"),
                                         str(data / "queries.jsonl"), str(cell["workers"]), "batch"],
                            root, cdir, int(cell["workers"]), args.timeout)
                entry = {"side": side, "rss_kib": meter_rss_kib((raw["meter"] or {}).get("GiB", 0)),
                         "status": raw["status"], "raw": raw}
                (cdir / "control.json").write_text(json.dumps(entry, sort_keys=True, indent=2) + "\n")
                control.append(entry)
            else:
                raw = launch(launcher, ["/bin/true"], root, cdir, int(cell["workers"]),
                             "tty" if cell["channel"] == "pty" else "file", args.timeout)
                entry = {"side": side, "rss_kib": (raw["launcher"] or {}).get("rss_kib"),
                         "status": raw["status"], "raw": raw}
                (cdir / "control.json").write_text(json.dumps(entry, sort_keys=True, indent=2) + "\n")
                control.append(entry)
        warmups = []
        warmup_order = ("B", "A") if reverse else ("A", "B")
        for warmup_index, side in enumerate(warmup_order, 1):
            row = sample_once(side, cell, root, inputs, bins, meter_path, launcher,
                              folder / f"warmup-{side}", args.timeout)
            row["warmup_index"] = warmup_index
            (folder / f"warmup-{side}" / "sample.json").write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
            warmups.append(row)
        samples = []
        scheduled_pairs = pair_order(reverse)
        for pair_index, pair in enumerate(scheduled_pairs, 1):
            for side in pair:
                row = sample_once(side, cell, root, inputs, bins, meter_path, launcher,
                                  folder / f"pair-{pair_index}-{side}", args.timeout)
                row["pair_index"] = pair_index
                (folder / f"pair-{pair_index}-{side}" / "sample.json").write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
                samples.append(row)
        after = []
        for side in warmup_order:
            cdir = folder / ("control-after-" + side)
            cdir.mkdir(mode=0o700)
            if cell["program"].startswith("M-") and cell["channel"] == "pipe":
                data = inputs / f"mixed-{cell['rows']}"
                raw = meter(meter_path, ["/bin/true", str(data / "shards"),
                                         str(data / "queries.jsonl"), str(cell["workers"]), "batch"],
                            root, cdir, int(cell["workers"]), args.timeout)
                entry = {"side": side, "rss_kib": meter_rss_kib((raw["meter"] or {}).get("GiB", 0)),
                         "status": raw["status"], "raw": raw}
                (cdir / "control.json").write_text(json.dumps(entry, sort_keys=True, indent=2) + "\n")
                after.append(entry)
            else:
                raw = launch(launcher, ["/bin/true"], root, cdir, int(cell["workers"]),
                             "tty" if cell["channel"] == "pty" else "file", args.timeout)
                entry = {"side": side, "rss_kib": (raw["launcher"] or {}).get("rss_kib"),
                         "status": raw["status"], "raw": raw}
                (cdir / "control.json").write_text(json.dumps(entry, sort_keys=True, indent=2) + "\n")
                after.append(entry)
        controls_by_side = {
            side: [r["rss_kib"] for r in (*control, *after) if r["side"] == side and
                   isinstance(r["rss_kib"], (int, float)) and not isinstance(r["rss_kib"], bool) and
                   math.isfinite(r["rss_kib"])] for side in ("A", "B")}
        high_by_side = {side: max(values) for side, values in controls_by_side.items()}
        low_by_side = {side: min(values) for side, values in controls_by_side.items()}
        require(all(r["status"] == 0 for r in (*control, *after)), f"invalid control in {cell_key}")
        require(all(high_by_side[side] <= 24576 and high_by_side[side] - low_by_side[side] <= 4096
                    for side in ("A", "B")), f"unstable launch control in {cell_key}")
        for row in (*warmups, *samples):
            row["launch_dominated"] = row["metrics"]["rss_kib"] <= high_by_side[row["side"]] + 2048
            sample_dir = folder / (f"warmup-{row['side']}" if "warmup_index" in row else
                                   f"pair-{row['pair_index']}-{row['side']}")
            (sample_dir / "sample.json").write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
        metrics = sorted({k for row in samples for k, value in row["metrics"].items()
                          if isinstance(value, (int, float)) and not isinstance(value, bool)})
        summary = {}
        for key in metrics:
            summary[key] = summarize(samples, key)
        record = {"cell": cell, "key": cell_key, "role": args.role,
                  "warmup_order": list(warmup_order), "pair_order": [list(pair) for pair in scheduled_pairs],
                  "controls_before": control, "warmups": warmups, "samples": samples,
                  "controls_after": after, "control_high_kib": high_by_side,
                  "control_low_kib": low_by_side,
                  "summary": summary, "launcher_sha256": launcher_identity,
                  "meter_sha256": meter_identity}
        records.append(record)
        require(output_bytes(output) <= MAX_TEMP_BYTES, "measurement evidence exceeded 400 MiB; preserved as-is")
        if cell["program"].startswith("C"):
            ceiling_kib = (1536 if cell["program"] == "C3" else 256) * 1024
            rss_values = [row["metrics"]["rss_kib"] for row in (*warmups, *samples)]
            require(all(isinstance(value, (int, float)) and 0 < value < ceiling_kib for value in rss_values),
                    f"RSS ceiling exceeded for {cell_key}")
            if cell["program"] in ("C1", "C2", "C4") and cell["workers"] == 1:
                for side in ("A", "B"):
                    side_values = [row["metrics"]["rss_kib"] for row in (*warmups, *samples)
                                   if row["side"] == side]
                    growth_peaks[(side, cell["program"], cell["workers"], cell["rows"])] = max(side_values)
        (folder / "series.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    for program in ("C1", "C2", "C4"):
        for side in ("A", "B"):
            growth = growth_peaks[(side, program, 1, 6400000)] - growth_peaks[(side, program, 1, 640000)]
            require(growth < 64 * 1024, f"RSS growth threshold exceeded for {side}/{program}: {growth} KiB")
    require(sha(launcher) == launcher_identity and sha(meter_path) == meter_identity,
            "launcher or meter source changed during the run")
    for side in ("A", "B"):
        for program in ("C1", "C2", "C2one", "C3", "C4", "original", "integrated"):
            require(sha(bins[(side, program)]) == initial_binaries[f"{side}-{program}"],
                    f"binary changed during run: {side}-{program}")
    tree_after, sources_after = audit.source_inventory(repo)
    datasets_after = audit.input_inventory(inputs)
    require({"product_tree": tree_after, "sources": sources_after, "datasets": datasets_after} == input_identity,
            "product or corpus changed while measuring")
    manifest = {"schema": "nexo-data-timed-series-v1", "authorization": args.authorization,
                "role": args.role, "timeout_seconds": args.timeout,
                "meter_precision": {"seconds_fields_decimals": 3, "cpu_seconds_decimals": 2,
                                    "GiB_fields_decimals": 3,
                                    "time_quantum_ns": 1000000,
                                    "zero_policy": "preserve raw zero; exclude from ratios and record pair index"},
                "functional_references": {"M_pipe_complete_bytes": "../evidence-transport-c02/README.md"},
                "input_identity": input_identity, "initial_binaries": initial_binaries,
                "launcher": launcher_identity, "meter": meter_identity, "cells": records}
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(f"PASS: {len(records)} paired cells recorded")


if __name__ == "__main__":
    main()
