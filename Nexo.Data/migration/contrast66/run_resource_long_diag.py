#!/usr/bin/env python3
"""Repite el caso long de resources con el pin propio y --cc gcc, fuera de series formales."""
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
TIMEOUT = 120


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def file_identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def capture(launcher: Path, output: Path, cwd: Path, command: list[str]) -> dict[str, object]:
    require(not output.exists(), f"capture already exists: {output.name}")
    stderr_path = output.with_name(output.name + ".driver.stderr")
    stdout_path = output.with_name(output.name + ".driver.stdout")
    argv = [sys.executable, "-I", "-S", str(launcher), str(output), "file", str(TIMEOUT), "", *command]
    env = os.environ.copy()
    env.update({"NEXO_CACHE": "no", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"})
    proc = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=TIMEOUT + 15, check=False)
    stdout_path.write_bytes(proc.stdout)
    stderr_path.write_bytes(proc.stderr)
    info = None
    if proc.returncode == 0:
        try:
            info = json.loads(proc.stdout)
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
    return {"command": command, "status": proc.returncode, "launcher": info,
            "driver_stdout": file_identity(stdout_path), "driver_stderr": file_identity(stderr_path),
            "application_stdout": file_identity(output) if output.is_file() else None,
            "application_stderr": file_identity(output.with_name(output.name + ".err"))
            if output.with_name(output.name + ".err").is_file() else None}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nexo", type=Path, required=True)
    parser.add_argument("--product-root", type=Path, required=True)
    parser.add_argument("--normal-project", type=Path, required=True)
    parser.add_argument("--default-binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    nexo = args.nexo.resolve(strict=True)
    root = args.product_root.resolve(strict=True)
    source_project = args.normal_project.resolve(strict=True)
    default_binary = args.default_binary.resolve(strict=True)
    output = args.output.resolve()
    require(file_identity(nexo)["sha256"] == PIN_SHA256, "wrong pin compiler identity")
    require(source_project.is_dir() and default_binary.is_file(), "missing original resources build")
    require(not output.exists(), "output directory already exists")
    output.mkdir(parents=True)
    launcher = root / "bench" / "launch.py"
    require(launcher.is_file(), "missing certified launcher")
    copied_project = output / "project-normal-gcc"
    shutil.copytree(source_project, copied_project)
    gcc_binary = output / "probe-normal-gcc"
    build_command = [str(nexo), "build", "--no-hot", "--cc", "gcc", str(copied_project), "-o", str(gcc_binary)]
    env = os.environ.copy()
    env.update({"NEXO_CACHE": "no", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"})
    build = subprocess.run(build_command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180,
                           check=False)
    (output / "build-gcc.stdout").write_bytes(build.stdout)
    (output / "build-gcc.stderr").write_bytes(build.stderr)
    require(build.returncode == 0 and gcc_binary.is_file(),
            ("--cc gcc build failed", build.returncode, build.stderr.decode("utf-8", "replace")))
    records = []
    for label, binary in (("pin-own", default_binary), ("pin-gcc", gcc_binary)):
        records.append({"kind": "control-before", "side": label,
                        "capture": capture(launcher, output / f"{label}-before", root, ["/bin/true"])})
        records.append({"kind": "long", "side": label, "binary": file_identity(binary),
                        "capture": capture(launcher, output / f"{label}-long", root, [str(binary), "long"])})
        records.append({"kind": "control-after", "side": label,
                        "capture": capture(launcher, output / f"{label}-after", root, ["/bin/true"])})
    manifest = {"schema": "nexo-data-resource-long-gcc-diagnostic-v1", "formal_series": False,
                "timeout_seconds": TIMEOUT, "compiler": file_identity(nexo),
                "launcher": file_identity(launcher), "resource_test": file_identity(root / "tests" / "resources.py"),
                "normal_project": {"path": "$RESOURCE_WORK/resources/normal", "identity": file_identity(source_project / "data.n")},
                "build_gcc": {"command": ["$PIN_NEXO", "build", "--no-hot", "--cc", "gcc",
                                           "$RESOURCE_WORK/resources/normal", "-o", "$DIAG/probe-normal-gcc"],
                              "status": build.returncode, "stdout": file_identity(output / "build-gcc.stdout"),
                              "stderr": file_identity(output / "build-gcc.stderr"),
                              "binary": file_identity(gcc_binary)},
                "default_binary": file_identity(default_binary), "records": records}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: repeated pin-own and pin --cc gcc long case with before/after controls in {len(records)} records")


if __name__ == "__main__":
    main()
