"""Identidad de dos extremos Math y de sus dependencias bloqueadas."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

DOCS_APROBADOS = {
    "docs/propuesta-66b077bf.md",
    "docs/validacion-propuesta-66b077bf.md",
}


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventario(root: Path, excludes: set[str] = frozenset()) -> dict[str, str]:
    root = root.resolve()
    paths = sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix().encode())
    if any(p.is_symlink() for p in paths):
        raise ValueError("symbolic link in package tree")
    return {
        p.relative_to(root).as_posix(): sha(p)
        for p in paths
        if p.is_file() and "__pycache__" not in p.parts
        and p.relative_to(root).as_posix() not in excludes
        and not p.relative_to(root).as_posix().startswith("pruebas/migracion-66b077bf/")
    }


def comparar(base: Path, objetivo: Path) -> dict:
    a = inventario(base, DOCS_APROBADOS)
    b = inventario(objetivo, DOCS_APROBADOS)
    changed = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    if changed:
        raise ValueError(f"package source mismatch: {changed}")
    locks = {name: checksum for name, checksum in a.items()
             if name.endswith((".toml", ".lock"))}
    return {
        "archivos": len(a),
        "inventario_sha256": hashlib.sha256(
            "".join(f"{name}\0{checksum}\n" for name, checksum in sorted(a.items())).encode()
        ).hexdigest(),
        "bloqueos": locks,
        "fuentes_iguales": True,
        "documentos_excluidos": sorted(DOCS_APROBADOS),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("objetivo", type=Path)
    parser.add_argument("salida", type=Path)
    args = parser.parse_args()
    args.salida.write_text(json.dumps(comparar(args.base, args.objetivo), indent=2) + "\n")
