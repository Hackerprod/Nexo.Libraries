#!/usr/bin/env python3
"""Comprueba stdout y estado del mínimo sin Valgrind y sin recoger tiempos."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SIZES = (65536, 131072)
MODES = ("append", "control")
SIDES = ("pin-own", "pin-gcc")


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--own-binary", type=Path, required=True)
    parser.add_argument("--gcc-binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    own, gcc = args.own_binary.resolve(strict=True), args.gcc_binary.resolve(strict=True)
    output = args.output.resolve()
    require(own != gcc and not output.exists(), "distinct binaries and a new output directory are required")
    require(os.sched_getaffinity(0) == {2}, f"run must be pinned to CPU2: {sorted(os.sched_getaffinity(0))}")
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env["NEXO_CACHE"] = "no"
    binaries = {"pin-own": own, "pin-gcc": gcc}
    records = []
    for size in SIZES:
        for mode in MODES:
            expected = f"{mode} {size} {size} true\n".encode()
            side_outputs = []
            for side in SIDES:
                stem = f"{side}-{size}-{mode}"
                proc = subprocess.run([str(binaries[side]), str(size), mode], stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      env=env, timeout=120, check=False)
                stdout_path, stderr_path = output / f"{stem}.stdout", output / f"{stem}.stderr"
                stdout_path.write_bytes(proc.stdout)
                stderr_path.write_bytes(proc.stderr)
                records.append({"side": side, "size": size, "mode": mode,
                                "command": [f"${side.upper().replace('-', '_')}_BINARY", str(size), mode],
                                "status": proc.returncode, "binary": identity(binaries[side]),
                                "stdout": identity(stdout_path), "stderr": identity(stderr_path),
                                "stdout_matches_expected": proc.stdout == expected,
                                "stderr_empty": not proc.stderr})
                side_outputs.append(proc.stdout)
            require(all(x == expected for x in side_outputs), f"native output mismatch for {size}/{mode}")
    require(all(record["status"] == 0 and record["stderr_empty"] for record in records),
            "native command failed; raw stdout/stderr preserved")
    manifest = {"schema": "nexo-data-byte-append-native-v1", "timing_collected": False,
                "sizes": list(SIZES), "modes": list(MODES), "side_order": list(SIDES),
                "binaries": {side: identity(path) for side, path in binaries.items()}, "runs": records}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(records)} native commands; status/stdout checked, no time fields collected")


if __name__ == "__main__":
    main()
