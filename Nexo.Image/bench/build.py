"""Compilación portátil de los tres motores y el lanzador de Linux."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run(*args, cwd=HERE, env=None):
    return subprocess.run(args, cwd=cwd, env=env, check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def binaries(folder):
    return {name: digest(folder / name) for name in ("launch", "nexo", "rust", "go")}


def sources():
    files = [HERE / "launch.c", HERE / "spec.py", HERE / "reference.py",
             *HERE.parent.glob("*.n"), HERE.parent / "nexo.toml"]
    for name in ("nexo", "go", "rust"):
        files.extend(p for p in (HERE / name).rglob("*") if p.is_file() and "target" not in p.parts)
    return {str(p.relative_to(HERE.parent)): digest(p) for p in sorted(files)}


def check(folder):
    metadata = json.loads((folder / "build.json").read_text())
    if metadata["executables"] != binaries(folder) or metadata["sources"] != sources():
        raise RuntimeError("Fuentes o ejecutables distintos. Recompila y comienza otro registro.")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--offline", action="store_true", help="Usar únicamente la caché de Cargo")
    args = parser.parse_args()
    folder = args.out.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    versions = {
        "nexo": run("nexo", "--version"), "gcc": run("gcc", "-dumpfullversion"),
        "rust": run("rustc", "--version"), "cargo": run("cargo", "--version"),
        "go": run("go", "version"), "python": platform.python_version(),
    }
    print(versions, flush=True)
    assert sys.version_info[:3] == (3, 12, 14)
    assert versions["nexo"] == "nexo 0.9.0"
    assert versions["gcc"] == "14.2.0"
    assert versions["rust"].startswith("rustc 1.99.1 ")
    assert versions["go"].startswith("go version go1.27.5 ")
    env = os.environ.copy()
    for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "GOFLAGS", "GOAMD64", "GOEXPERIMENT"):
        env.pop(key, None)
    env["CGO_ENABLED"] = "0"
    target = Path(env.get("CARGO_TARGET_DIR", folder / "target")).resolve()
    env["CARGO_TARGET_DIR"] = str(target)
    run("gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "launch.c", "-o", folder / "launch")
    run("go", "build", "-o", folder / "go", ".", cwd=HERE / "go", env=env)
    run("cargo", "build", "--release", "--locked", *(["--offline"] if args.offline else []),
        cwd=HERE / "rust", env=env)
    shutil.copy2(target / "release" / "image-check", folder / "rust")
    pkg = HERE / "nexo"
    for action in (("lock", "--check"), ("fmt", ".", "--check"), ("check",), ("test",)):
        run("nexo", *action, cwd=pkg)
    for report in ["costs", "trust"]:
        data = run("nexo", "check", f"--{report}", "--json", cwd=pkg)
        (folder / f"{report}.json").write_text(data + "\n")
    (folder / "api.json").write_text(run("nexo", "doc", "--json", cwd=pkg) + "\n")
    run("nexo", "build", "--no-hot", "--emit-c", "-o", folder / "nexo.c", cwd=pkg)
    run("nexo", "build", "--no-hot", "-o", folder / "nexo", cwd=pkg)
    assert run("nexo", "run", "--no-hot", cwd=pkg).split()[2:] == run(folder / "nexo").split()[2:]
    meta = {"versions": versions, "sources": sources(), "executables": binaries(folder),
            "options": {"nexo": "build --no-hot", "rust": "build --release --locked",
                        "go": "build (CGO_ENABLED=0)", "gcc": "-std=c11 -O2"}}
    (folder / "build.json").write_text(json.dumps(meta, indent=2) + "\n")
    check(folder)
    print(folder / "build.json")


if __name__ == "__main__":
    main()
