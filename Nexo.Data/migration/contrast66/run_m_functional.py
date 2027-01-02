#!/usr/bin/env python3
"""Captura controles funcionales M de tubería sin modificar entradas ni pisar evidencia."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SIZES = (6400, 6400000)
PROGRAMS = ("original", "integrated")
WORKERS = (1, 4)


def require(condition: bool, detail: object) -> None:
    if not condition:
        raise SystemExit(f"error: {detail}")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def regular(path: Path, label: str) -> Path:
    require(path.is_file() and not path.is_symlink(), f"{label} is not a regular file: {path.name}")
    return path.resolve(strict=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-original", type=Path, required=True)
    parser.add_argument("--base-integrated", type=Path, required=True)
    parser.add_argument("--pin-original", type=Path, required=True)
    parser.add_argument("--pin-integrated", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()

    require(args.timeout > 0, "timeout must be positive")
    inputs = args.inputs.resolve(strict=True)
    output = args.output.resolve()
    require(inputs.is_dir(), "inputs must be a directory")
    require(output != inputs and inputs not in output.parents and output not in inputs.parents,
            "output and inputs must be disjoint")
    require(not output.exists(), "refusing to overwrite an existing output directory")
    bins = {
        ("base", "original"): regular(args.base_original, "base original"),
        ("base", "integrated"): regular(args.base_integrated, "base integrated"),
        ("pin", "original"): regular(args.pin_original, "pin original"),
        ("pin", "integrated"): regular(args.pin_integrated, "pin integrated"),
    }
    replacements = {str(inputs): "$DATA_INPUTS",
                    str(bins[("base", "original")]): "$BASE_M_ORIGINAL",
                    str(bins[("base", "integrated")]): "$BASE_M_INTEGRATED",
                    str(bins[("pin", "original")]): "$PIN_M_ORIGINAL",
                    str(bins[("pin", "integrated")]): "$PIN_M_INTEGRATED"}
    datasets = {}
    for size in SIZES:
        folder = inputs / f"mixed-{size}"
        require(folder.is_dir() and not folder.is_symlink(), f"missing regular dataset mixed-{size}")
        shards = folder / "shards"
        require(shards.is_dir() and not shards.is_symlink(), f"missing shard directory for mixed-{size}")
        expected = {f"shard{i:03d}.{suffix}" for i in range(64) for suffix in ("csv", "jsonl")}
        actual = {p.name for p in shards.iterdir() if p.is_file() and not p.is_symlink()}
        require(actual == expected, f"unexpected shard inventory for mixed-{size}")
        datasets[size] = (folder, regular(folder / "queries.jsonl", "queries"),
                          regular(folder / "M", "oracle output"))

    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for side in ("base", "pin"):
        for size in SIZES:
            folder, queries, oracle = datasets[size]
            for program in PROGRAMS:
                binary = bins[(side, program)]
                for workers in WORKERS:
                    key = f"{side}-{size}-{program}-{workers}"
                    command = [str(binary), "batch", "--data", str(folder / "shards"),
                               "--queries", str(queries), "--threads", str(workers)]
                    before = sha(binary)
                    try:
                        proc = subprocess.run(command, cwd=output, stdout=subprocess.PIPE,
                                              stderr=subprocess.PIPE, timeout=args.timeout, check=False)
                        status = proc.returncode
                        stdout, stderr = proc.stdout, proc.stderr
                    except subprocess.TimeoutExpired as exc:
                        status = "timeout"
                        stdout = exc.stdout or b""
                        stderr = exc.stderr or b""
                    after = sha(binary)
                    for suffix, raw in (("stdout", stdout), ("stderr", stderr)):
                        path = output / f"{key}.{suffix}"
                        with path.open("xb") as stream:
                            stream.write(raw)
                    same = status == 0 and not stderr and sha(oracle) == hashlib.sha256(stdout).hexdigest()
                    rows.append({"case": key, "command": display(command, replacements), "status": status,
                                 "stdout_bytes": len(stdout), "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
                                 "stderr_bytes": len(stderr), "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
                                 "oracle_sha256": sha(oracle), "matches_oracle": same,
                                 "binary_sha256_before": before, "binary_sha256_after": after})
    manifest = output / "manifest.json"
    with manifest.open("x", encoding="utf-8") as stream:
        json.dump({"schema": "nexo-data-m-functional-v1", "cases": rows}, stream,
                  ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    failures = [row["case"] for row in rows if row["status"] != 0 or not row["matches_oracle"] or
                row["binary_sha256_before"] != row["binary_sha256_after"]]
    require(not failures, f"functional M failures preserved in manifest: {failures}")
    print(f"PASS: {len(rows)} functional M cases; complete stdout and stderr preserved")


if __name__ == "__main__":
    main()
