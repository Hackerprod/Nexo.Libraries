#!/usr/bin/env python3
"""Copia logs de texto elegidos a una evidencia nueva y normaliza prefijos de rutas."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SUFFIXES = {".stdout", ".stderr", ".status", ".trace"}


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replace", action="append", default=[], metavar="PREFIX=TOKEN")
    args = parser.parse_args()
    source = args.source_root.resolve(strict=True)
    output = args.output.resolve()
    require(source.is_dir() and not source.is_symlink(), "source root must be a directory")
    require(not output.exists() and source not in output.parents, "output must be new and outside source")
    replacements = []
    for item in args.replace:
        require("=" in item, "replacement must use PREFIX=TOKEN")
        prefix, token = item.split("=", 1)
        require(prefix and token.startswith("$"), "replacement token must be a variable label")
        replacements.append((prefix.encode(), token.encode()))
    roots = ("base", "pin", "adapter-base", "adapter-pin", "build-recheck", "pin-original-diagnostic")
    selected = []
    for name in roots:
        folder = source / name
        if not folder.exists():
            continue
        require(folder.is_dir() and not folder.is_symlink(), f"expected directory {name}")
        selected.extend(path for path in folder.rglob("*") if path.is_file() and path.suffix in SUFFIXES)
    require(selected, "no selected text evidence found")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for original in sorted(selected):
        relative = original.relative_to(source)
        raw = original.read_bytes()
        sanitized = raw
        counts = {}
        for prefix, token in replacements:
            count = sanitized.count(prefix)
            if count:
                sanitized = sanitized.replace(prefix, token)
            counts[token.decode()] = counts.get(token.decode(), 0) + count
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(sanitized)
        records.append({"file": relative.as_posix(), "bytes": len(sanitized),
                        "redactions": {key: value for key, value in counts.items() if value}})
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump({"schema": "nexo-data-build-text-v1", "records": records}, stream,
                  ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(f"copied {len(records)} complete text logs with path prefixes parameterized")


if __name__ == "__main__":
    main()
