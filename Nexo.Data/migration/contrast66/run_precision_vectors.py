#!/usr/bin/env python3
"""Ejecuta vectores diferenciales CSV con oráculos exactos y sin recopilar tiempos."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def load_vectors(path: Path):
    spec = importlib.util.spec_from_file_location("nexo_data_differential", path)
    require(spec is not None and spec.loader is not None, "cannot load differential vector source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    require(sys.flags.optimize == 0, "run without Python optimization so vector assertions remain enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vectors", type=Path, required=True, help="fixed tests/differential.py")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=6400000)
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--base-binary", type=Path, required=True)
    parser.add_argument("--pin-binary", type=Path, required=True)
    parser.add_argument("--base-nexo", type=Path)
    parser.add_argument("--pin-nexo", type=Path)
    args = parser.parse_args()
    require(args.count > 0 and args.count % 2 == 0, "count must be a positive even number")
    output = args.output.resolve()
    require(not output.exists(), "refusing to overwrite vector evidence")
    binaries = {"base-binary": args.base_binary.resolve(strict=True),
                "pin-binary": args.pin_binary.resolve(strict=True)}
    for name in ("base-nexo", "pin-nexo"):
        path = getattr(args, name.replace("-", "_").replace("base_", "base_").replace("pin_", "pin_"))
        if path is not None:
            binaries[name] = path.resolve(strict=True)
    require(all(path.is_file() and not path.is_symlink() for path in binaries.values()),
            "all executable paths must be regular files")
    vector_path = args.vectors.resolve(strict=True)
    require(vector_path.is_file() and not vector_path.is_symlink(), "vectors must be a regular source file")
    vector_sha256 = hashlib.sha256(vector_path.read_bytes()).hexdigest()
    cwd = vector_path.parents[1]
    dialect_source = cwd / "tests" / "dialect.n"
    require(dialect_source.is_file() and not dialect_source.is_symlink(), "dialect.n must be a regular source file")
    dialect_sha256 = hashlib.sha256(dialect_source.read_bytes()).hexdigest()
    vectors = load_vectors(vector_path)
    cases = vectors.suite(args.seed, args.count)
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for label, binary in binaries.items():
        compiled = label.endswith("binary")
        selected_cases = cases if compiled else [case for case in cases if len(case.body) <= 512]
        command = ([str(binary), "all"] if compiled else
                   [str(binary), "run", "--no-hot", "tests/dialect.n"])
        request = "".join(case.encode(args.seed + index) + "\n" for index, case in enumerate(selected_cases)).encode()
        binary_before = {"bytes": binary.stat().st_size,
                         "sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
        proc = subprocess.run(command, input=request, cwd=cwd,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300, check=False)
        binary_after = {"bytes": binary.stat().st_size,
                        "sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
        stdout_path, stderr_path = output / f"{label}.stdout", output / f"{label}.stderr"
        with stdout_path.open("xb") as stream:
            stream.write(proc.stdout)
        with stderr_path.open("xb") as stream:
            stream.write(proc.stderr)
        lines = proc.stdout.decode("utf-8", errors="backslashreplace").splitlines()
        failures = []
        for index, case in enumerate(selected_cases):
            observed = lines[index] if index < len(lines) else None
            if observed != case.expected:
                failures.append({"index": index, "expected": case.expected, "observed": observed})
        if len(lines) != len(selected_cases):
            failures.append({"line_count": len(lines), "expected_count": len(selected_cases)})
        rows.append({"label": label, "command": ["$" + label.upper().replace("-", "_"), *command[1:]],
                     "status": proc.returncode, "stdout": {"bytes": len(proc.stdout),
                     "sha256": hashlib.sha256(proc.stdout).hexdigest()},
                     "case_count": len(selected_cases), "case_bytes_at_most_512": sum(len(c.body) <= 512 for c in selected_cases),
                     "input_bytes": len(request), "input_sha256": hashlib.sha256(request).hexdigest(),
                     "stderr": {"bytes": len(proc.stderr), "sha256": hashlib.sha256(proc.stderr).hexdigest()},
                     "binary_before": binary_before, "binary_after": binary_after,
                     "cwd": "$DATA_WORKTREE/Nexo.Data", "failures": failures,
                     "stdout_file": stdout_path.name, "stderr_file": stderr_path.name})
    manifest = {"schema": "nexo-data-precision-vectors-v1", "seed": args.seed,
                "random_count": args.count, "total_vectors": len(cases),
                "interpreted_selection": "all vectors with body length <=512 bytes",
                "source_roles": {"oracle": "Nexo.Data/tests/differential.py suite(seed,count)",
                                 "dialect": "Nexo.Data/tests/dialect.n",
                                 "source_sha256": vector_sha256, "dialect_sha256": dialect_sha256},
                "oracle_source": "$DATA_WORKTREE/Nexo.Data/tests/differential.py",
                "oracle_source_sha256": vector_sha256,
                "dialect_source_sha256": dialect_sha256,
                "cwd": "$DATA_WORKTREE/Nexo.Data", "input_bytes": len(request),
                "input_sha256": hashlib.sha256(request).hexdigest(), "executions": rows}
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    require(all(row["status"] == 0 and row["stderr"]["bytes"] == 0 and
                row["binary_before"] == row["binary_after"] and not row["failures"] for row in rows),
            "differential failures were preserved in evidence")
    print(f"PASS: {len(cases)} exact vectors across {len(rows)} execution modes")


if __name__ == "__main__":
    main()
