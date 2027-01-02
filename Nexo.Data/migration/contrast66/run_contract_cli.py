#!/usr/bin/env python3
"""Captura superficies JSON de API para los dos compiladores en el mismo cwd."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

COMMANDS = {
    "doc-json": ("doc", "--json"),
    "check-trust-json": ("check", "--trust", "--json"),
    "check-costs-json": ("check", "--costs", "--json"),
}


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def file_identity(path: Path) -> dict[str, object]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            h.update(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="same Nexo.Data tree for both sides")
    parser.add_argument("--base-nexo", type=Path, required=True)
    parser.add_argument("--pin-nexo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    require(args.timeout > 0, "timeout must be positive")
    root = args.root.resolve(strict=True)
    require(root.is_dir() and not root.is_symlink(), "root must be a regular directory")
    output = args.output.resolve()
    require(not output.exists() and root not in output.parents and output not in root.parents,
            "output must be new and outside the source tree")
    bins = {"base": args.base_nexo.resolve(strict=True), "pin": args.pin_nexo.resolve(strict=True)}
    require(all(p.is_file() and not p.is_symlink() for p in bins.values()),
            "compiler paths must be regular files")
    require(bins["base"] != bins["pin"], "base and pin must name distinct compiler paths")
    output.mkdir(parents=True, exist_ok=False)
    executions = []
    for command_name, argv in COMMANDS.items():
        sides = {}
        for side, binary in bins.items():
            before = file_identity(binary)
            command = [str(binary), *argv]
            try:
                proc = subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=args.timeout, check=False)
                status: int | str = proc.returncode
                stdout, stderr = proc.stdout, proc.stderr
            except subprocess.TimeoutExpired as exc:
                status = "timeout"
                stdout = exc.stdout or b""
                stderr = exc.stderr or b""
            after = file_identity(binary)
            stdout_path = output / f"{command_name}-{side}.stdout"
            stderr_path = output / f"{command_name}-{side}.stderr"
            stdout_path.write_bytes(stdout)
            stderr_path.write_bytes(stderr)
            sides[side] = {
                "command": [f"${side.upper()}_NEXO", *argv],
                "cwd": "$DATA_WORKTREE/Nexo.Data",
                "status": status,
                "stdout": {"bytes": len(stdout), "sha256": hashlib.sha256(stdout).hexdigest()},
                "stderr": {"bytes": len(stderr), "sha256": hashlib.sha256(stderr).hexdigest()},
                "compiler_before": before,
                "compiler_after": after,
                "stdout_file": stdout_path.name,
                "stderr_file": stderr_path.name,
            }
        equal = sides["base"]["stdout"] == sides["pin"]["stdout"]
        executions.append({"name": command_name, "argv": list(argv), "sides": sides,
                           "stdout_equal": equal})
    manifest = {"schema": "nexo-data-contract-cli-v1", "cwd": "$DATA_WORKTREE/Nexo.Data",
                "timeout_seconds": args.timeout,
                "commands": list(COMMANDS), "executions": executions}
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    failures = [f"{run['name']}:{side}" for run in executions for side, result in run["sides"].items()
                if result["status"] != 0 or result["compiler_before"] != result["compiler_after"]]
    require(not failures, f"contract CLI failures preserved in evidence: {failures}")
    print(f"PASS: {len(executions)} API CLI surfaces captured for base and pin")


if __name__ == "__main__":
    main()
