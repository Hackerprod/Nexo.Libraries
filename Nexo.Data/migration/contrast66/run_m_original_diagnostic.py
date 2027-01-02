#!/usr/bin/env python3
"""Repite M original en pin propio y --cc gcc, preservando los mismos casos funcionales."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SIZES = (6400, 6400000)
WORKERS = (1, 4)
CHUNK = 1024 * 1024


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def sha_file(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            size += len(chunk)
            h.update(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def same(raw: bytes, oracle: Path) -> bool:
    if len(raw) != oracle.stat().st_size:
        return False
    at = 0
    with oracle.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            if raw[at:at + len(chunk)] != chunk:
                return False
            at += len(chunk)
    return at == len(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--default", type=Path, required=True)
    parser.add_argument("--cc", type=Path, required=True)
    args = parser.parse_args()
    inputs, evidence = args.inputs.resolve(strict=True), args.evidence.resolve()
    binaries = {"pin-default": args.default.resolve(strict=True), "pin-cc-gcc": args.cc.resolve(strict=True)}
    require(not evidence.exists() and inputs not in evidence.parents and evidence not in inputs.parents,
            "evidence must be new and separate from read-only inputs")
    require(all(path.is_file() and not path.is_symlink() for path in binaries.values()),
            "both diagnostic binaries must be regular files")
    folders = {}
    for size in SIZES:
        folder = inputs / f"mixed-{size}"
        require(folder.is_dir() and not folder.is_symlink() and (folder / "M").is_file() and
                (folder / "queries.jsonl").is_file(), f"missing fixed mixed-{size} inputs")
        folders[size] = folder
    evidence.mkdir(parents=True, exist_ok=False)
    rows = []
    for side, binary in binaries.items():
        for size in SIZES:
            folder = folders[size]
            for workers in WORKERS:
                key = f"{side}-{size}-{workers}"
                command = [str(binary), "batch", "--data", str(folder / "shards"),
                           "--queries", str(folder / "queries.jsonl"), "--threads", str(workers)]
                before = sha_file(binary)
                proc = subprocess.run(command, cwd=evidence, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, timeout=300, check=False)
                with (evidence / f"{key}.stdout").open("xb") as stream:
                    stream.write(proc.stdout)
                with (evidence / f"{key}.stderr").open("xb") as stream:
                    stream.write(proc.stderr)
                after = sha_file(binary)
                rows.append({"case": key, "command": ["$" + side.upper(), "batch", "--data",
                             "$DATA_INPUTS/mixed-<rows>/shards", "--queries",
                             "$DATA_INPUTS/mixed-<rows>/queries.jsonl", "--threads", str(workers)],
                             "status": proc.returncode, "matches_oracle": same(proc.stdout, folder / "M"),
                             "stdout": {"bytes": len(proc.stdout),
                                        "sha256": hashlib.sha256(proc.stdout).hexdigest()},
                             "stderr": {"bytes": len(proc.stderr),
                                        "sha256": hashlib.sha256(proc.stderr).hexdigest()},
                             "binary_before": before, "binary_after": after,
                             "files": {"stdout": f"{key}.stdout", "stderr": f"{key}.stderr"}})
    with (evidence / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump({"schema": "nexo-data-m-original-diagnostic-v1", "cases": rows}, stream,
                  ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    failures = [row["case"] for row in rows if row["status"] != 0 or not row["matches_oracle"] or
                row["stderr"]["bytes"] != 0 or row["binary_before"] != row["binary_after"]]
    require(not failures, f"diagnostic failures preserved in manifest: {failures}")
    print(f"PASS: {len(rows)} original M diagnostic cases")


if __name__ == "__main__":
    main()
