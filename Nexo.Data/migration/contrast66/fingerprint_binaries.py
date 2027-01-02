#!/usr/bin/env python3
"""Registra identidades de compiladores y binarios de C sin ejecutar programas."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EXPECTED_COMPILERS = {
    "nexo_base": "42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0",
    "nexo_pin": "7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7",
}


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def fingerprint(path: Path) -> dict[str, object]:
    require(path.is_file() and not path.is_symlink(), f"not a regular binary: {path.name}")
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            h.update(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("nexo-base", "nexo-pin", "base-bench", "pin-bench", "base-consumer", "pin-consumer",
                  "base-m-original", "base-m-integrated", "pin-m-original", "pin-m-integrated"):
        parser.add_argument("--" + label, type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists(), "refusing to overwrite binary manifest")
    names = ("nexo-base", "nexo-pin", "base-bench", "pin-bench", "base-consumer", "pin-consumer",
             "base-m-original", "base-m-integrated", "pin-m-original", "pin-m-integrated")
    values = {name.replace("-", "_"): fingerprint(getattr(args, name.replace("-", "_"))) for name in names}
    require(values["nexo_base"]["sha256"] == EXPECTED_COMPILERS["nexo_base"], "base compiler SHA mismatch")
    require(values["nexo_pin"]["sha256"] == EXPECTED_COMPILERS["nexo_pin"], "pin compiler SHA mismatch")
    record = {"schema": "nexo-data-binary-identities-v1",
              "product_revision": "302f8f0bb8cb272dc9fbc3e8fd34c082334cec05",
              "base_revision": "4badaa41d921902731fe644de9a8f8d27aefe680",
              "pin_revision": "66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024",
              "binaries": values}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(f"recorded {len(values)} binary identities")


if __name__ == "__main__":
    main()
