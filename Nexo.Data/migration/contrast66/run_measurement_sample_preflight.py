#!/usr/bin/env python3
"""Comprueba el encaje real de sample_once a 6.400 filas, sin series ni estadísticas."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

EXPECTED = {
    ("A", "C1"): "5930f15a712e4b10cd8152da906ed99fc6299e6cfdc50073cbe48d6602779b83",
    ("B", "C1"): "068c9306bc501c88782aa3ba94eb73d1b309f85ba7a40b90fcbf00e6c4371565",
    ("A", "C2one"): "5930f15a712e4b10cd8152da906ed99fc6299e6cfdc50073cbe48d6602779b83",
    ("B", "C2one"): "068c9306bc501c88782aa3ba94eb73d1b309f85ba7a40b90fcbf00e6c4371565",
    ("A", "original"): "9def01952cabda6596ca65f816e31ef33131f3ded326bf26366d132505ba49f9",
    ("A", "integrated"): "9c24c2285de10030790533ce8dead4ff105f279ed9db8c21e675dbddb49b6070",
    ("B", "original"): "728cea6c4905400658651beb71b98e9e57dc49f1e369d98ebf8447d911be5dba",
    ("B", "integrated"): "0d515803bb3d44ecca7938e3ff89e0fd784f9b22d289efcee684855516b3df24",
}
METER_SHA = "354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407"


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk); size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series-runner", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--product", type=Path, required=True)
    parser.add_argument("--meter", type=Path, required=True)
    parser.add_argument("--base-bench", type=Path, required=True)
    parser.add_argument("--pin-bench", type=Path, required=True)
    parser.add_argument("--base-original", type=Path, required=True)
    parser.add_argument("--base-integrated", type=Path, required=True)
    parser.add_argument("--pin-original", type=Path, required=True)
    parser.add_argument("--pin-integrated", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runner, inputs, root, meter = (p.resolve(strict=True) for p in
                                   (args.series_runner, args.inputs, args.product, args.meter))
    output = args.output.resolve()
    require(not output.exists() and root.is_dir() and inputs.is_dir(), "new output and product/input directories required")
    require(identity(meter)["sha256"] == METER_SHA, "wrong certified original meter")
    bins = {
        ("A", "C1"): args.base_bench.resolve(strict=True), ("A", "C2one"): args.base_bench.resolve(strict=True),
        ("B", "C1"): args.pin_bench.resolve(strict=True), ("B", "C2one"): args.pin_bench.resolve(strict=True),
        ("A", "original"): args.base_original.resolve(strict=True), ("A", "integrated"): args.base_integrated.resolve(strict=True),
        ("B", "original"): args.pin_original.resolve(strict=True), ("B", "integrated"): args.pin_integrated.resolve(strict=True),
    }
    for key, path in bins.items():
        require(path.is_file() and not path.is_symlink() and identity(path)["sha256"] == EXPECTED[key],
                f"binary differs from C01: {key}")
    spec = importlib.util.spec_from_file_location("measurement_series_preflight", runner)
    require(spec is not None and spec.loader is not None, "cannot load fixed sample_once code")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    module.check_m_inputs(inputs)
    launcher = root / "bench" / "launch.py"
    require(launcher.is_file(), "missing fixed launcher")
    output.mkdir(parents=True, exist_ok=False)
    cases = (
        {"program": "C1", "rows": 6400, "workers": 1, "channel": "file"},
        {"program": "C2one", "rows": 6400, "workers": 1, "channel": "file"},
        {"program": "M-original", "rows": 6400, "workers": 1, "channel": "pipe"},
        {"program": "M-integrated", "rows": 6400, "workers": 1, "channel": "pipe"},
        {"program": "M-original", "rows": 6400, "workers": 1, "channel": "pty"},
        {"program": "M-integrated", "rows": 6400, "workers": 1, "channel": "pty"},
    )
    records = []
    for cell in cases:
        key = "-".join(str(cell[k]) for k in ("program", "rows", "workers", "channel"))
        parent = output / key
        parent.mkdir()
        for side in ("A", "B"):
            sample = module.sample_once(side, cell, root, inputs, bins, meter, launcher,
                                        parent / side, 300)
            records.append({"case": key, "side": side, "sample": sample})
    manifest = {"schema": "nexo-data-sample-once-preflight-v1", "formal_timing": False,
                "statistics_computed": False, "timeout_seconds": 300,
                "purpose": "actual C/M output and sample_once schema validation at 6,400 rows",
                "launcher": identity(launcher), "meter": identity(meter),
                "binaries": {f"{side}-{program}": identity(path) for (side, program), path in bins.items()},
                "cases": list(cases), "records": records}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(f"PASS: {len(records)} actual sample_once runs; full outputs validated, no series statistics computed")


if __name__ == "__main__":
    main()
