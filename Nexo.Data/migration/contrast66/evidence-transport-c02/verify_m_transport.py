#!/usr/bin/env python3
"""Audita de forma independiente las 48 capturas C02 y su vínculo con oráculos/binarios."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

SIDES = ("base-original", "base-integrated", "pin-original", "pin-integrated")
SIZES = (6400, 6400000)
WORKERS = (1, 4)
CHANNELS = ("pipe", "pty", "fifo")


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def compare_file(actual: Path, expected: Path) -> None:
    require(actual.is_file() and not actual.is_symlink(), f"missing regular capture: {actual.name}")
    require(actual.stat().st_size == expected.stat().st_size, f"size mismatch: {actual.name}")
    with actual.open("rb") as left, expected.open("rb") as right:
        while True:
            a, b = left.read(1024 * 1024), right.read(1024 * 1024)
            require(a == b, f"oracle mismatch: {actual.name}")
            if not a:
                break


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    for side in SIDES:
        parser.add_argument("--" + side, type=Path, required=True)
    args = parser.parse_args()
    inputs = args.inputs.resolve(strict=True)
    evidence = args.evidence.resolve(strict=True)
    require(inputs.is_dir() and evidence.is_dir(), "inputs/evidence must be directories")
    manifest_path = evidence / "manifest.json"
    require(manifest_path.is_file() and not manifest_path.is_symlink(), "missing manifest")
    bins = {side: args.__getattribute__(side.replace("-", "_")).resolve(strict=True) for side in SIDES}
    expected_keys = {f"{side}-{size}-{workers}-{channel}" for side in SIDES
                     for size in SIZES for workers in WORKERS for channel in CHANNELS}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest.get("schema") == "nexo-data-m-transport-v1", "wrong manifest schema")
    rows = manifest.get("cases")
    require(isinstance(rows, list) and len(rows) == 48, "expected 48 case records")
    require({row.get("case") for row in rows} == expected_keys, "case set mismatch or duplicates")
    by_key = {row["case"]: row for row in rows}
    for side, binary in bins.items():
        require(binary.is_file() and not binary.is_symlink(), f"invalid binary for {side}")
        current = identity(binary)
        keys = [key for key in expected_keys if key.startswith(side + "-")]
        require(all(by_key[key]["binary_before"] == current and
                    by_key[key]["binary_after"] == current for key in keys),
                f"binary changed or identity mismatch for {side}")
    for side in SIDES:
        for size in SIZES:
            folder = inputs / f"mixed-{size}"
            oracle, requests = folder / "M", folder / "queries.jsonl"
            oracle_id, request_id = identity(oracle), identity(requests)
            ready_len = oracle.open("rb").readline().__len__()
            for workers in WORKERS:
                for channel in CHANNELS:
                    key = f"{side}-{size}-{workers}-{channel}"
                    row = by_key[key]
                    require(row["status"] == 0 and row["error"] is None, f"status/error: {key}")
                    require(row["oracle"] == oracle_id and row["requests"] == request_id, f"input identity: {key}")
                    require(row["binary_before"] == row["binary_after"], f"binary drift: {key}")
                    out = evidence / row["raw_stdout"]
                    err = evidence / row["raw_stderr"]
                    require(out.resolve().is_relative_to(evidence) and err.resolve().is_relative_to(evidence),
                            f"capture path escape: {key}")
                    require(out.is_file() and not out.is_symlink() and err.is_file() and not err.is_symlink(),
                            f"capture missing or not regular: {key}")
                    require(identity(out) == row["stdout"], f"stdout hash: {key}")
                    require(identity(err) == row["stderr"] and row["stderr"]["bytes"] == 0,
                            f"stderr hash/content: {key}")
                    compare_file(out, oracle)
                    fifo_ok = channel == "fifo"
                    require(row["ready_before_fifo_write"] == fifo_ok and
                            row["writer_opened_after_ready"] == fifo_ok,
                            f"ready ordering: {key}")
                    if fifo_ok:
                        require(row["ready_line_bytes"] == ready_len and row["sent"] == request_id["bytes"],
                                f"FIFO ready/send length: {key}")
                    else:
                        require(row["ready_line_bytes"] is None and row["sent"] == 0,
                                f"unexpected FIFO state: {key}")
    print("PASS: all 48 transport captures, binary identities, oracle bytes and FIFO order verified")


if __name__ == "__main__":
    main()
