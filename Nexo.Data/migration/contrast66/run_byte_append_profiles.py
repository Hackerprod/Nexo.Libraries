#!/usr/bin/env python3
"""Perfiles Callgrind n/2n del mínimo Bytes; no compila ni mide tiempos."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PIN_SHA256 = "7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7"
SIZES = (65536, 131072)
MODES = ("append", "control")
SIDES = ("pin-own", "pin-gcc")
MAX_BYTES = 400 * 1024 * 1024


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


def profile_summary(path: Path) -> tuple[int, int]:
    values = {}
    with path.open("r", encoding="utf-8", errors="strict") as stream:
        for line in stream:
            if line.startswith("summary:") or line.startswith("totals:"):
                key, value = line.rstrip("\n").split(":", 1)
                require(key not in values, f"duplicate Callgrind {key}")
                values[key] = int(value.strip())
    require(set(values) == {"summary", "totals"}, f"incomplete Callgrind totals in {path.name}")
    require(values["summary"] == values["totals"] and values["totals"] > 0,
            f"incoherent Callgrind Ir in {path.name}")
    return values["summary"], values["totals"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--pin-nexo", type=Path, required=True)
    parser.add_argument("--own-binary", type=Path, required=True)
    parser.add_argument("--gcc-binary", type=Path, required=True)
    parser.add_argument("--debug-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    nexo = args.pin_nexo.resolve(strict=True)
    own, gcc = args.own_binary.resolve(strict=True), args.gcc_binary.resolve(strict=True)
    debug = args.debug_path.resolve(strict=True)
    output = args.output.resolve()
    valgrind = shutil.which("valgrind")
    require(valgrind is not None, "Callgrind is unavailable")
    valgrind_path = Path(valgrind).resolve(strict=True)
    require(identity(nexo)["sha256"] == PIN_SHA256, "wrong 66 compiler")
    require(source.is_file() and debug.is_dir() and not output.exists(), "invalid source/debug/output path")
    require(own.is_file() and gcc.is_file() and own != gcc, "both distinct probe binaries are required")
    require(os.sched_getaffinity(0) == {2}, f"run must be pinned to CPU2: {sorted(os.sched_getaffinity(0))}")
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env["NEXO_CACHE"] = "no"
    binaries = {"pin-own": own, "pin-gcc": gcc}
    captures = []
    expected = {}
    for size in SIZES:
        for mode in MODES:
            expected[(size, mode)] = f"{mode} {size} {size} true\n".encode()
            paired_stdout = []
            for side in SIDES:
                stem = f"{side}-{size}-{mode}"
                profile = output / f"{stem}.callgrind"
                stdout_path, stderr_path = output / f"{stem}.stdout", output / f"{stem}.stderr"
                command = [valgrind_path, "--enable-debuginfod=no", f"--extra-debuginfo-path={debug}",
                           "--tool=callgrind", f"--callgrind-out-file={profile}", str(binaries[side]),
                           str(size), mode]
                proc = subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=300, check=False)
                stdout_path.write_bytes(proc.stdout)
                stderr_path.write_bytes(proc.stderr)
                profile_id = identity(profile) if profile.is_file() else None
                record = {"side": side, "size": size, "mode": mode,
                          "command": ["valgrind", "--enable-debuginfod=no", "--extra-debuginfo-path=$DEBUG",
                                      "--tool=callgrind", f"--callgrind-out-file=$OUT/{stem}.callgrind",
                                      f"${side.upper().replace('-', '_')}_BINARY", str(size), mode],
                          "status": proc.returncode, "binary": identity(binaries[side]),
                          "stdout": identity(stdout_path), "stderr": identity(stderr_path),
                          "profile": profile_id}
                if profile.is_file():
                    summary, totals = profile_summary(profile)
                    record["Ir_summary"] = summary
                    record["Ir_totals"] = totals
                else:
                    record["Ir_summary"] = None
                    record["Ir_totals"] = None
                captures.append(record)
                paired_stdout.append(proc.stdout)
                (output / "progress.json").write_text(json.dumps(captures, sort_keys=True, indent=2) + "\n",
                                                       encoding="utf-8")
                total_bytes = sum(p.stat().st_size for p in output.iterdir() if p.is_file())
                require(total_bytes <= MAX_BYTES, "Callgrind outputs exceed 400 MiB; captures preserved")
            require(all(chunk == expected[(size, mode)] for chunk in paired_stdout),
                    f"result mismatch for {size}/{mode}")
    manifest = {"schema": "nexo-data-byte-append-callgrind-v1", "formal_timing": False,
                "scope": "single-byte append to Bytes vs no-append control; no Data dependency",
                "events": ["Ir"], "sizes": list(SIZES), "modes": list(MODES), "side_order": list(SIDES),
                "compiler": identity(nexo), "valgrind": identity(valgrind_path), "source": identity(source),
                "binaries": {side: identity(path) for side, path in binaries.items()}, "captures": captures}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n",
                                           encoding="utf-8")
    print(f"PASS: {len(captures)} Callgrind profiles; n/2n, append/control, exact outputs and Ir totals checked")


if __name__ == "__main__":
    main()
