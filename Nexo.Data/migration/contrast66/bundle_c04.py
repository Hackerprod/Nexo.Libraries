#!/usr/bin/env python3
"""Empaqueta evidencia C04 explícita y sanea prefijos de rutas locales."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil

MAX_BYTES = 400 * 1024 * 1024
SOURCES = (
    ("resources-base", "resources-run-base/work/resources", "control-ventana-resources-base"),
    ("resources-pin", "resources-run-pin/work/resources", "control-ventana-resources-pin"),
    ("resource-long-gcc", "resource-long-gcc-diag", "control-ventana-resource-gcc-diagnostic"),
    ("callgrind-resource-long", "callgrind-resource-long", None),
    ("parallel-base", "parallel-run-base/work/errors", "control-ventana-parallel-base"),
    ("parallel-pin", "parallel-run-pin/work/errors", "control-ventana-parallel-pin"),
    ("verification-base", "verification-replay-base", None),
    ("verification-pin", "verification-replay-pin", None),
    ("io-base-c04", "io-base-c04", "wrapper-io-base-c04"),
    ("io-pin-c04", "io-pin-c04", "wrapper-io-pin-c04"),
    ("io-pin-gcc-c04", "io-pin-cc-gcc-c04", "wrapper-io-pin-gcc-c04"),
    ("byte-append-native", "minimal-byte-append/native-v1", "control-window-minimal-native"),
    ("byte-append-callgrind", "minimal-byte-append/profiles-v1", "control-window-minimal-profile-v1"),
    ("runtime-preflight", "measurement-runtime-preflight-c04-v1", None),
    ("sample-once-preflight", "measurement-sample-preflight-c04-v2", None),
)
EXTRA_FILES = (("evidence-functional-c04-v4/measurement-preflight/cd-results.json",
                "measurement-preflight/cd-results.json"),)


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def ident(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
            size += len(block)
    return {"bytes": size, "sha256": h.hexdigest()}


def sanitize(data: bytes, replacements: list[tuple[bytes, bytes]]) -> bytes:
    for old, new in replacements:
        if old:
            data = data.replace(old, new)
    return data


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agent-tmp", type=Path, required=True)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    tmp, repo, output = args.agent_tmp.resolve(strict=True), args.repo.resolve(strict=True), args.output.resolve()
    require(tmp.is_dir() and repo.is_dir() and not output.exists(), "inputs must exist; output must be new")
    require(output != tmp and tmp not in output.parents and output != repo,
            "output must be separate from temporary evidence and cannot replace the worktree")
    replacements = [(str((tmp / ".." / ".." / "m_compression_c").resolve()).encode(), b"$CALLGRIND_TOOLS"),
                    (str(tmp).encode(), b"$AGENT_TMP"), (str(repo).encode(), b"$LIBS_REPO")]
    output.mkdir(parents=True, exist_ok=False)
    files = []
    excluded = []
    for label, relative, wrapper in SOURCES:
        source = tmp / relative
        require(source.is_dir() and not source.is_symlink(), f"missing evidence source {label}")
        for path in sorted(source.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(source)
            with path.open("rb") as stream:
                signature = stream.read(4)
            if signature == b"\x7fELF":
                excluded.append({"source": f"$AGENT_TMP/{relative}/{rel.as_posix()}",
                                 "identity": ident(path), "reason": "compiled ELF excluded; SHA retained"})
                continue
            dest_rel = Path(label) / rel
            target = output / dest_rel
            target.parent.mkdir(parents=True, exist_ok=True)
            original = ident(path)
            data = path.read_bytes()
            # Keep binary outputs exact. Sanitize textual metadata/captures only.
            if b"\0" not in data and (path.suffix in {".json", ".log", ".txt", ".strace", ".stdout", ".stderr", ".status", ".callgrind"}
                                      or path.name in {"stdout", "stderr", "orden-privada", "estado", "inicio-utc", "fin-utc"}):
                data = sanitize(data, replacements)
            target.write_bytes(data)
            files.append({"source": f"$AGENT_TMP/{relative}/{rel.as_posix()}",
                          "path": dest_rel.as_posix(), "original": original,
                          "portable": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                          "sanitized": data != path.read_bytes()})
            require(sum(item["portable"]["bytes"] for item in files) <= MAX_BYTES,
                    "portable C04 evidence exceeds 400 MiB; package left in place")
        if wrapper:
            control = tmp / wrapper
            require(control.is_dir(), f"missing wrapper record {label}")
            for name in ("stdout", "stderr", "estado", "inicio-utc", "fin-utc", "orden-privada"):
                path = control / name
                if not path.is_file():
                    continue
                dest_rel = Path(label) / "wrapper" / name
                target = output / dest_rel
                target.parent.mkdir(parents=True, exist_ok=True)
                data = sanitize(path.read_bytes(), replacements)
                target.write_bytes(data)
                files.append({"source": f"$AGENT_TMP/{wrapper}/{name}", "path": dest_rel.as_posix(),
                              "original": ident(path),
                              "portable": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                              "sanitized": data != path.read_bytes()})
    for relative, dest_name in EXTRA_FILES:
        source = tmp / relative
        require(source.is_file() and not source.is_symlink(), f"missing required preflight result {relative}")
        data = sanitize(source.read_bytes(), replacements)
        target = output / dest_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        files.append({"source": f"$AGENT_TMP/{relative}", "path": dest_name,
                      "original": ident(source),
                      "portable": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                      "sanitized": data != source.read_bytes()})
    manifest = {"schema": "nexo-data-evidence-c04-v1", "private_roots_removed": True,
                "sources": [label for label, _, _ in SOURCES], "files": files,
                "excluded_compiled_elf": excluded}
    with (output / "integrity.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(f"PASS: packaged {len(files)} files; portable bytes recorded in integrity.json")


if __name__ == "__main__":
    main()
