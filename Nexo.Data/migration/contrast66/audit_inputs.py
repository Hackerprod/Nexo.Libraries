#!/usr/bin/env python3
"""Sella producto y entradas para el contraste 66; no ejecuta builds ni programas."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

PRODUCT_REVISION = "302f8f0bb8cb272dc9fbc3e8fd34c082334cec05"
PRODUCT_TREE = "ae5171ba652fef00430cc573dc1e80b67b2384a1"
DATASETS = ("csv-6400", "csv-640000", "csv-6400000", "mixed-6400", "mixed-6400000")
SCHEMA = "nexo-data-contrast66-inputs-v1"


def require(ok: bool, message: object) -> None:
    if not ok:
        raise SystemExit(f"error: {message}")


def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "--no-optional-locks", *args], cwd=repo, text=True, stderr=subprocess.PIPE
    ).strip()


def digest(path: Path) -> dict[str, object]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb", buffering=1024 * 1024) as stream:
        before = os.fstat(stream.fileno())
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            h.update(chunk)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and size == after.st_size,
            f"file changed during fingerprint: {path.name}")
    return {"bytes": size, "sha256": h.hexdigest()}


def source_inventory(repo: Path) -> tuple[str, dict[str, dict[str, object]]]:
    tree = git(repo, "rev-parse", f"{PRODUCT_REVISION}:Nexo.Data")
    require(tree == PRODUCT_TREE, f"árbol inesperado de Nexo.Data: {tree}")
    names = git(repo, "ls-tree", "-r", "--name-only", PRODUCT_REVISION, "--", "Nexo.Data").splitlines()
    inventory: dict[str, dict[str, object]] = {}
    for name in names:
        # La instrumentación se mantiene fuera del producto certificado.
        if name.startswith("Nexo.Data/migration/"):
            continue
        blob = subprocess.check_output(
            ["git", "--no-optional-locks", "show", f"{PRODUCT_REVISION}:{name}"],
            cwd=repo, stderr=subprocess.PIPE,
        )
        inventory[name.removeprefix("Nexo.Data/")] = {
            "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()
        }
    return tree, inventory


def input_inventory(root: Path) -> dict[str, dict[str, object]]:
    root = root.resolve(strict=True)
    datasets: dict[str, dict[str, object]] = {}
    for name in DATASETS:
        folder = root / name
        require(folder.is_dir() and not folder.is_symlink(), f"falta dataset regular {name}")
        files: dict[str, dict[str, object]] = {}
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(folder).as_posix()
            require(not path.is_symlink(), f"symlink no permitido en {name}/{rel}")
            if path.is_dir():
                continue
            require(path.is_file(), f"entrada no regular en {name}/{rel}")
            files[rel] = digest(path)
        require(files, f"dataset vacío {name}")
        datasets[name] = files
    return datasets


def write_capture(repo: Path, inputs: Path, output: Path) -> None:
    output = output.resolve()
    require(not output.exists(), f"no se sobrescribe evidencia existente: {output}")
    require(output != inputs.resolve() and inputs.resolve() not in output.parents,
            "la evidencia debe quedar fuera de las entradas")
    tree, sources = source_inventory(repo.resolve(strict=True))
    datasets = input_inventory(inputs)
    record = {
        "schema": SCHEMA,
        "product_revision": PRODUCT_REVISION,
        "product_tree": tree,
        "sources": sources,
        "datasets": datasets,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + ".new")
    require(not temp.exists(), f"temporal de salida ya existe: {temp}")
    try:
        temp.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                        encoding="utf-8")
        os.replace(temp, output)
    finally:
        if temp.exists():
            temp.unlink()
    print(f"captured {len(sources)} source files and {sum(map(len, datasets.values()))} data files")


def load(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"error: cannot read capture {path}: {exc}") from exc
    require(isinstance(value, dict) and value.get("schema") == SCHEMA, "unsupported capture schema")
    return value


def compare(left: Path, right: Path) -> None:
    a, b = load(left), load(right)
    require(a == b, "source tree, file paths, sizes, or SHA-256 differ")
    print("identical product tree and input fingerprints")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="fingerprint fixed source and existing datasets")
    capture.add_argument("--repo", type=Path, required=True)
    capture.add_argument("--inputs", type=Path, required=True)
    capture.add_argument("--output", type=Path, required=True)
    check = commands.add_parser("compare", help="compare two immutable capture records")
    check.add_argument("left", type=Path)
    check.add_argument("right", type=Path)
    args = parser.parse_args()
    if args.command == "capture":
        write_capture(args.repo, args.inputs, args.output)
    else:
        compare(args.left, args.right)


if __name__ == "__main__":
    main()
