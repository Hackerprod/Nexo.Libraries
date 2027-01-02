#!/usr/bin/env python3
"""Valida el índice portable C04 y, opcionalmente, los ELF excluidos en el temporal."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
            size += len(block)
    return {"bytes": size, "sha256": h.hexdigest()}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--agent-tmp", type=Path, help="optional source root for verifying excluded ELF hashes")
    args = p.parse_args()
    root = args.evidence.resolve(strict=True)
    index_path = root / "integrity.json"
    require(index_path.is_file() and not index_path.is_symlink(), "missing portable integrity index")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    require(index.get("schema") == "nexo-data-evidence-c04-v1" and
            index.get("private_roots_removed") is True, "wrong C04 evidence schema")
    seen = set()
    for item in index.get("files", []):
        rel = Path(item["path"])
        require(not rel.is_absolute() and ".." not in rel.parts and rel.as_posix() not in seen,
                f"unsafe/duplicate evidence path {rel}")
        seen.add(rel.as_posix())
        path = root / rel
        require(path.is_file() and not path.is_symlink(), f"missing C04 file {rel}")
        require(identity(path) == item["portable"], f"C04 portable hash mismatch {rel}")
        data = path.read_bytes()
        require(b"/workspace/" not in data and b"/home/" not in data,
                f"private absolute path remains in {rel}")
    if args.agent_tmp:
        tmp = args.agent_tmp.resolve(strict=True)
        for item in index.get("excluded_compiled_elf", []):
            marker = "$AGENT_TMP/"
            source = item["source"]
            require(source.startswith(marker), "bad excluded ELF source label")
            path = tmp / source[len(marker):]
            require(path.is_file() and not path.is_symlink() and identity(path) == item["identity"],
                    f"excluded ELF identity mismatch {source}")
    print(f"PASS: {len(seen)} portable files verified; {len(index.get('excluded_compiled_elf', []))} ELF identities recorded")


if __name__ == "__main__":
    main()
