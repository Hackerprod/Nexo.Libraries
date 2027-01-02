#!/usr/bin/env python3
"""Contrasta M por tubería, PTY crudo y FIFO, sin tomar tiempos."""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import time
import tty

SIZES = (6400, 6400000)
SIDES = ("base-original", "base-integrated", "pin-original", "pin-integrated")
WORKERS = (1, 4)
CHANNELS = ("pipe", "pty", "fifo")
READY_PREFIX = b'{"ready":true,"records":'
CHUNK = 65536


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def digest(raw: bytes) -> dict[str, object]:
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def fingerprint_file(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            h.update(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def same_bytes(actual: bytes, expected: Path) -> bool:
    if len(actual) != expected.stat().st_size:
        return False
    at = 0
    with expected.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            if actual[at:at + len(chunk)] != chunk:
                return False
            at += len(chunk)
    return at == len(actual)


def run_case(binary: Path, folder: Path, output: Path, side: str, size: int,
             workers: int, channel: str, timeout: int) -> dict[str, object]:
    expected = (folder / "M").read_bytes()
    requests = (folder / "queries.jsonl").read_bytes()
    key = f"{side}-{size}-{workers}-{channel}"
    case_dir = output / key
    case_dir.mkdir(mode=0o700, exist_ok=False)
    fifo = case_dir / "queries.fifo" if channel == "fifo" else None
    if fifo:
        os.mkfifo(fifo, 0o600)
    query_path = fifo if fifo else folder / "queries.jsonl"
    command = [str(binary), "batch", "--data", str(folder / "shards"),
               "--queries", str(query_path), "--threads", str(workers)]
    before = fingerprint_file(binary)
    master = slave = None
    child = None
    received = bytearray()
    sent = 0
    writer = None
    timed_out = False
    ready_end = None
    ready_at = None
    writer_opened_at = None
    first_write_at = None
    status: int | str = "launch-error"
    case_error = None
    with (case_dir / "stderr").open("xb") as errors:
        try:
            if channel in ("pty", "fifo"):
                master, slave = pty.openpty()
                tty.setraw(slave)
            child = subprocess.Popen(command, cwd=case_dir,
                                     stdout=slave if slave is not None else subprocess.PIPE,
                                     stderr=errors, bufsize=0)
            if slave is not None:
                os.close(slave)
                slave = None
            read_fd = master if master is not None else child.stdout.fileno()
            deadline = time.monotonic() + timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    if channel == "fifo" and ready_end is None:
                        case_error = "fifo-ready-timeout"
                    child.kill()
                    child.wait()
                    while select.select([read_fd], [], [], 0)[0]:
                        try:
                            tail = os.read(read_fd, CHUNK)
                        except OSError as exc:
                            if channel in ("pty", "fifo") and exc.errno == errno.EIO:
                                break
                            raise
                        if not tail:
                            break
                        received.extend(tail)
                    break
                if channel == "fifo" and ready_end is not None and writer is None and sent < len(requests):
                    try:
                        writer = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
                        writer_opened_at = time.monotonic()
                    except OSError as exc:
                        if exc.errno != errno.ENXIO:
                            raise
                readable, writable, _ = select.select([read_fd], [] if writer is None else [writer],
                                                       [], min(remaining, 1.0))
                if readable:
                    try:
                        data = os.read(read_fd, CHUNK)
                    except OSError as exc:
                        if channel in ("pty", "fifo") and exc.errno == errno.EIO:
                            data = b""
                        else:
                            raise
                    if not data:
                        break
                    received.extend(data)
                    if channel == "fifo" and ready_end is None and b"\n" in received:
                        ready_end = received.index(b"\n") + 1
                        ready = bytes(received[:ready_end])
                        require(ready.startswith(READY_PREFIX) and ready.endswith(b"\n"),
                                f"unexpected M ready line in {key}")
                        require(ready == expected[:ready_end], f"ready line differs from oracle in {key}")
                        ready_at = time.monotonic()
                    if channel == "fifo" and ready_end is not None and len(received) > ready_end:
                        require(received[:ready_end] == expected[:ready_end],
                                f"output preceded FIFO ready line in {key}")
                if writable and writer is not None:
                    count = os.write(writer, requests[sent:sent + 4096])
                    if first_write_at is None:
                        first_write_at = time.monotonic()
                    require(count > 0, f"FIFO write made no progress in {key}")
                    sent += count
                    if sent == len(requests):
                        os.close(writer)
                        writer = None
                if child.poll() is not None and not readable:
                    # Drain any bytes still buffered by the kernel before leaving.
                    continue
            status = "timeout" if timed_out else child.wait(
                timeout=max(0.1, deadline - time.monotonic()))
        except BaseException as exc:
            case_error = type(exc).__name__
            if status == "launch-error":
                status = "exception"
            if child is not None and child.poll() is None:
                child.kill()
                child.wait()
        finally:
            if child is not None and child.poll() is None:
                child.kill()
                child.wait()
            if writer is not None:
                os.close(writer)
            if child is not None and child.stdout is not None:
                child.stdout.close()
            for fd in (master, slave):
                if fd is not None:
                    os.close(fd)
    stdout_path = case_dir / "stdout"
    with stdout_path.open("xb") as stream:
        stream.write(received)
    after = fingerprint_file(binary)
    stderr_path = case_dir / "stderr"
    stderr = stderr_path.read_bytes()
    matched = status == 0 and not stderr and same_bytes(bytes(received), folder / "M")
    ready_before_fifo_write = (channel == "fifo" and ready_at is not None and
                               first_write_at is not None and ready_at <= first_write_at)
    writer_opened_after_ready = (channel == "fifo" and ready_at is not None and
                                 writer_opened_at is not None and ready_at <= writer_opened_at)
    if channel == "fifo":
        matched = (matched and sent == len(requests) and
                   ready_end == expected.index(b"\n") + 1 and ready_before_fifo_write and
                   writer_opened_after_ready)
    return {"case": key, "command": ["$" + side.upper().replace("-", "_"), "batch", "--data",
                                      "$DATA_INPUTS/mixed-<rows>/shards", "--queries",
                                      "$DATA_INPUTS/mixed-<rows>/queries.jsonl" if channel != "fifo" else "$CASE_DIR/queries.fifo",
                                      "--threads", str(workers)],
            "channel": channel, "status": status, "stdout": digest(bytes(received)),
            "stderr": fingerprint_file(stderr_path), "oracle": fingerprint_file(folder / "M"),
            "matches_oracle": matched, "requests": digest(requests), "sent": sent,
            "ready_before_fifo_write": ready_before_fifo_write,
            "writer_opened_after_ready": writer_opened_after_ready,
            "ready_line_bytes": ready_end, "binary_before": before,
            "binary_after": after, "error": case_error,
            "raw_stdout": f"{key}/stdout", "raw_stderr": f"{key}/stderr"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    for side in SIDES:
        parser.add_argument("--" + side, type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    require(args.timeout > 0, "timeout must be positive")
    inputs, evidence = args.inputs.resolve(strict=True), args.evidence.resolve()
    require(inputs.is_dir() and not inputs.is_symlink(), "inputs must be a regular directory")
    require(not evidence.exists() and inputs not in evidence.parents and evidence not in inputs.parents,
            "evidence must be new and outside inputs")
    bins = {side: getattr(args, side.replace("-", "_")).resolve(strict=True) for side in SIDES}
    require(all(path.is_file() and not path.is_symlink() for path in bins.values()),
            "all M programs must be regular files")
    folders = {}
    for size in SIZES:
        folder = inputs / f"mixed-{size}"
        require(folder.is_dir() and not folder.is_symlink(), f"missing mixed-{size}")
        require((folder / "M").is_file() and (folder / "queries.jsonl").is_file(),
                f"missing M oracle or queries for mixed-{size}")
        shards = folder / "shards"
        expected = {f"shard{i:03d}.{suffix}" for i in range(64) for suffix in ("csv", "jsonl")}
        actual = {p.name for p in shards.iterdir() if p.is_file() and not p.is_symlink()}
        require(actual == expected, f"unexpected shard inventory for mixed-{size}")
        folders[size] = folder
    evidence.mkdir(parents=True, exist_ok=False)
    rows = []
    for side in SIDES:
        for size in SIZES:
            for workers in WORKERS:
                for channel in CHANNELS:
                    rows.append(run_case(bins[side], folders[size], evidence, side, size,
                                         workers, channel, args.timeout))
    with (evidence / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump({"schema": "nexo-data-m-transport-v1", "cases": rows}, stream,
                  ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    failures = [row["case"] for row in rows if row["status"] != 0 or not row["matches_oracle"] or
                row["binary_before"] != row["binary_after"] or row["error"] is not None]
    require(not failures, f"transport failures preserved in evidence: {failures}")
    print(f"PASS: {len(rows)} M transport cases; pipe, PTY and FIFO captures preserved")


if __name__ == "__main__":
    main()
