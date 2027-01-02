#!/usr/bin/env python3
"""Verifica un gzip completo contra el archivo oráculo sin materializar una copia."""
from __future__ import annotations

import argparse
import gzip
import hashlib
from pathlib import Path

CHUNK = 1024 * 1024


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def fingerprint(path: Path) -> tuple[int, str]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            size += len(chunk)
            h.update(chunk)
    return size, h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gzip", type=Path, required=True)
    parser.add_argument("--oracle", type=Path, required=True)
    parser.add_argument("--output-bytes", type=int, required=True)
    parser.add_argument("--output-sha256", required=True)
    parser.add_argument("--gzip-sha256", required=True)
    args = parser.parse_args()
    require(args.output_bytes > 0, "output size must be positive")
    require(len(args.output_sha256) == len(args.gzip_sha256) == 64, "SHA-256 must have 64 hex digits")
    gz_size, gz_hash = fingerprint(args.gzip)
    require(gz_size > 0 and gz_hash == args.gzip_sha256, "compressed file fingerprint mismatch")
    oracle_size, oracle_hash = fingerprint(args.oracle)
    require((oracle_size, oracle_hash) == (args.output_bytes, args.output_sha256),
            "oracle fingerprint mismatch")
    h, size = hashlib.sha256(), 0
    with gzip.open(args.gzip, "rb") as expanded, args.oracle.open("rb") as oracle:
        while True:
            actual, expected = expanded.read(CHUNK), oracle.read(CHUNK)
            require(actual == expected, f"decompressed output differs near byte {size}")
            if not actual:
                break
            size += len(actual)
            h.update(actual)
    require((size, h.hexdigest()) == (args.output_bytes, args.output_sha256),
            "decompressed fingerprint mismatch")
    print(f"PASS: {size} bytes match oracle; output sha256={h.hexdigest()}; gzip sha256={gz_hash}")


if __name__ == "__main__":
    main()
