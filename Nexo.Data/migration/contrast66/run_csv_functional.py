#!/usr/bin/env python3
"""Ejecuta y sella la matriz funcional CSV, sin tiempos ni copias del corpus."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

SIZES = (6400, 640000, 6400000)
CASES = (("C1", 1, "C1", False), ("C2", 1, "C2", False),
         ("C2top", 1, "C2top", False), ("C3", 1, "C3", False),
         ("C4", 1, "C4", False), ("C2one", 1, "C2", True), ("C2", 4, "C2", False))
CHUNK = 1024 * 1024


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def sha(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            size += len(chunk)
            h.update(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def equal(left: Path, right: Path) -> bool:
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            x, y = a.read(CHUNK), b.read(CHUNK)
            if x != y:
                return False
            if not x:
                return True


def safe_file(path: Path, label: str) -> Path:
    require(path.is_file() and not path.is_symlink(), f"{label} must be a regular file")
    return path.resolve(strict=True)


def compressed_copy(source: Path, destination: Path) -> None:
    require(not destination.exists(), f"refusing to overwrite {destination.name}")
    with source.open("rb") as inp, destination.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=6) as out:
            while chunk := inp.read(CHUNK):
                out.write(chunk)


def display(argv: list[str], replacements: dict[str, str]) -> list[str]:
    result = []
    for item in argv:
        for private, label in replacements.items():
            item = item.replace(private, label)
        result.append(item)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--large-output-dir", type=Path, required=True,
                        help="temporary location for complete C3 gzip files at 640k and 6.4M")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--pin", type=Path, required=True)
    args = parser.parse_args()
    inputs = args.inputs.resolve(strict=True)
    evidence = args.evidence.resolve()
    large_outputs = args.large_output_dir.resolve()
    require(inputs.is_dir() and not inputs.is_symlink(), "inputs must be a regular directory")
    require(not evidence.exists() and evidence != inputs and inputs not in evidence.parents,
            "evidence must be new and outside inputs")
    require(not large_outputs.exists() and large_outputs != inputs and inputs not in large_outputs.parents,
            "large output directory must be new and outside inputs")
    require(evidence != large_outputs and evidence not in large_outputs.parents and
            large_outputs not in evidence.parents, "evidence and temporary large outputs must be disjoint")
    bins = {"base": safe_file(args.base, "base binary"), "pin": safe_file(args.pin, "pin binary")}
    folders = {}
    for size in SIZES:
        folder = inputs / f"csv-{size}"
        shards = folder / "shards"
        require(folder.is_dir() and shards.is_dir() and not shards.is_symlink(), f"missing csv-{size}")
        expected_names = {f"shard{i:03d}.csv" for i in range(64)}
        actual_names = {p.name for p in shards.iterdir() if p.is_file() and not p.is_symlink()}
        require(actual_names == expected_names, f"unexpected shard inventory for csv-{size}")
        folders[size] = (folder, shards, safe_file(folder / "one.csv", "single CSV"))
        for _, _, expected, _ in CASES:
            safe_file(folder / expected, f"oracle {expected}")
    evidence.mkdir(parents=True, exist_ok=False)
    large_outputs.mkdir(parents=True, exist_ok=False)
    tmp = evidence / "active-output"
    rows = []
    replacements = {str(inputs): "$DATA_INPUTS", str(evidence): "$EVIDENCE",
                    str(bins["base"]): "$BASE_DATA_BENCH", str(bins["pin"]): "$PIN_DATA_BENCH"}
    for side in ("base", "pin"):
        for size in SIZES:
            folder, shards, one = folders[size]
            for case, workers, oracle_name, single in CASES:
                key = f"{side}-{size}-{case}-{workers}"
                require(not tmp.exists(), "active output unexpectedly exists")
                source = one if single else shards
                command = [str(bins[side]), case, str(source), str(tmp), str(workers)]
                before = sha(bins[side])
                try:
                    proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                          timeout=300, check=False)
                    status, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
                except subprocess.TimeoutExpired as exc:
                    status, stdout, stderr = "timeout", exc.stdout or b"", exc.stderr or b""
                out_path = (large_outputs if case == "C3" and size >= 640000 else evidence) / f"{key}.output.gz"
                output = sha(tmp) if tmp.exists() else {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
                oracle = safe_file(folder / oracle_name, "oracle")
                matches = status == 0 and tmp.is_file() and equal(tmp, oracle)
                if tmp.exists():
                    compressed_copy(tmp, out_path)
                    tmp.unlink()
                for suffix, raw in (("stdout", stdout), ("stderr", stderr)):
                    with (evidence / f"{key}.{suffix}").open("xb") as stream:
                        stream.write(raw)
                after = sha(bins[side])
                compressed = sha(out_path) if out_path.exists() else None
                archive_path = ("$AGENT_TMP/" + out_path.name
                                if out_path.parent == large_outputs else out_path.name)
                rows.append({"case": key, "command": display(command, replacements), "status": status,
                             "output": output, "oracle": sha(oracle), "matches_oracle": matches,
                             "stdout": {"bytes": len(stdout), "sha256": hashlib.sha256(stdout).hexdigest()},
                             "stderr": {"bytes": len(stderr), "sha256": hashlib.sha256(stderr).hexdigest()},
                             "binary_before": before, "binary_after": after,
                             "compressed_output": archive_path if out_path.exists() else None,
                             "compressed_fingerprint": compressed})
    manifest = evidence / "manifest.json"
    with manifest.open("x", encoding="utf-8") as stream:
        json.dump({"schema": "nexo-data-csv-functional-v1", "cases": rows}, stream,
                  ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    failures = [r["case"] for r in rows if r["status"] != 0 or not r["matches_oracle"] or
                r["binary_before"] != r["binary_after"]]
    require(not failures, f"CSV functional failures preserved in manifest: {failures}")
    print(f"PASS: {len(rows)} CSV cases; compressed complete outputs and per-case hashes preserved")


if __name__ == "__main__":
    main()
