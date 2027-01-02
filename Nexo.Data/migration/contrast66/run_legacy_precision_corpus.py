#!/usr/bin/env python3
"""Contrasta corpus léxico histórico fb39b45 contra ambos intérpretes y binarios."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import types


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def identity(data: bytes) -> dict[str, object]:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main() -> None:
    require(sys.flags.optimize == 0, "run without Python optimization; reference vector generator uses assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vectors", type=Path, required=True, help="recovered fb39b45 migration/vectors.py")
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--client", type=Path, required=True, help="isolated adapted client with a fixed dependency manifest")
    parser.add_argument("--base-nexo", type=Path, required=True)
    parser.add_argument("--pin-nexo", type=Path, required=True)
    parser.add_argument("--base-dialect", type=Path, required=True)
    parser.add_argument("--pin-dialect", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    root, client, vector_source, evidence = (args.worktree.resolve(strict=True), args.client.resolve(strict=True),
                                              args.vectors.resolve(strict=True), args.evidence.resolve())
    require(root.is_dir() and not root.is_symlink(), "worktree must be a regular directory")
    require(client.is_dir() and not client.is_symlink() and client != root, "client must be separate from product")
    require(vector_source.is_file() and not vector_source.is_symlink(), "vector source must be a regular file")
    require(not evidence.exists() and root not in evidence.parents, "evidence must be new and outside product")
    bins = {"base-nexo": args.base_nexo.resolve(strict=True), "pin-nexo": args.pin_nexo.resolve(strict=True),
            "base-dialect": args.base_dialect.resolve(strict=True), "pin-dialect": args.pin_dialect.resolve(strict=True)}
    require(all(p.is_file() and not p.is_symlink() for p in bins.values()), "all binaries must be regular files")
    common = types.ModuleType("common")
    common.ROOT = root
    common.require = require
    common.digest = identity
    sys.modules["common"] = common
    sys.path.insert(0, str(root / "tests"))
    spec = importlib.util.spec_from_file_location("fb39_precision_vectors", vector_source)
    require(spec is not None and spec.loader is not None, "cannot load recovered vector source")
    vectors = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vectors)
    dialect = client / "main.n"
    require(dialect.is_file() and not dialect.is_symlink(), "missing isolated adapted dialect source")
    evidence.mkdir(parents=True, exist_ok=False)
    sections = (("alphabet", vectors.exhaustive, 55987), ("lexical", vectors.lexical, 29952),
                ("conversion", vectors.numeric, 36350), ("integer", vectors.integer_runs, 5100))
    records, failures = [], []
    for name, source, expected_count in sections:
        cases = list(source())
        require(len(cases) == expected_count, f"reference count differs for {name}")
        for side in ("base", "pin"):
            for mode in ("compiled", "interpreted"):
                selected = cases if mode == "compiled" else [case for case in cases[::97] if len(case.body) <= 512]
                request = "".join(case.encode(1568808 + i) + "\n" for i, case in enumerate(selected)).encode()
                oracle = "".join(case.expected + "\n" for case in selected).encode()
                binary = bins[f"{side}-dialect" if mode == "compiled" else f"{side}-nexo"]
                command = ([str(binary), "all"] if mode == "compiled" else
                           [str(binary), "run", "--no-hot"])
                before = identity(binary.read_bytes())
                try:
                    proc = subprocess.run(command, cwd=client, input=request, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE, timeout=300, check=False)
                    status, out, err = proc.returncode, proc.stdout, proc.stderr
                except subprocess.TimeoutExpired as exc:
                    status, out, err = "timeout", exc.stdout or b"", exc.stderr or b""
                after = identity(binary.read_bytes())
                key = f"{name}-{side}-{mode}"
                (evidence / f"{key}.input").write_bytes(request)
                (evidence / f"{key}.stdout").write_bytes(out)
                (evidence / f"{key}.stderr").write_bytes(err)
                record = {"key": key, "reference": "fb39b453feb8851b25e12489e96e5413fc1da5ba:Nexo.Data/migration/vectors.py",
                          "section": name, "source_count": len(cases), "mode": mode,
                          "selected_count": len(selected), "side": side,
                          "command": [f"${side.upper()}_{mode.upper()}", *command[1:]],
                          "cwd": "$PRECISION_CLIENT", "status": status,
                          "binary_before": before, "binary_after": after,
                          "input": identity(request), "oracle": identity(oracle),
                          "stdout": identity(out), "stderr": identity(err),
                          "matches_oracle": out == oracle, "files": {"input": f"{key}.input",
                          "stdout": f"{key}.stdout", "stderr": f"{key}.stderr"}}
                records.append(record)
                if status != 0 or err or before != after or out != oracle:
                    failures.append(key)
                    (evidence / f"{key}.oracle").write_bytes(oracle)
    manifest = {"schema": "nexo-data-legacy-precision-v1", "source_sha256": hashlib.sha256(vector_source.read_bytes()).hexdigest(),
                "dialect_sha256": hashlib.sha256(dialect.read_bytes()).hexdigest(),
                "client_manifest_sha256": hashlib.sha256((client / "nexo.toml").read_bytes()).hexdigest(),
                "sections": {name: count for name, _, count in sections}, "runs": records, "failures": failures}
    with (evidence / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, sort_keys=True, ensure_ascii=False, indent=2)
        stream.write("\n")
    require(not failures, f"legacy precision differences preserved: {failures}")
    print(f"PASS: {len(records)} runs; {sum(r['selected_count'] for r in records if r['mode']=='compiled')} compiled outputs and interpreted corpus subsets exact")


if __name__ == "__main__":
    main()
