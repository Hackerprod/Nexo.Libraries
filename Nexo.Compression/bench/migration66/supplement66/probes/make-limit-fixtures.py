#!/usr/bin/env python3
"""Create reproducible whole-file input/output limit fixtures without overwriting."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

RAW_MAX = 67_108_864
OUT_MAX = 268_435_456
CHUNK = 1 << 20
EXPECTED_SHA256 = {
    'raw-exact.bin': '220b2b954766ab44b7e2dc80b676b80365128e3a1c21284c7b0c18b2068a596b',
    'raw-exact-plus1.bin': 'f0b3d9d027c0430fbaa55795a764489cf817f9d88dfed6e030f78bb5a26256b6',
    'zlib-exact.bin': 'b9b087b8acb50ee5b18b6fdd9e87d4f81de4cdc74820e85c7cf45f4b3e3c1c20',
    'zlib-plus1.bin': '52fa16ae60a9673e4165fb0c42d3394fab09d5d510dfd4be3fee5ef65d0f7457',
}


def write_new(path: Path, chunks):
    digest = hashlib.sha256()
    count = 0
    with path.open('xb') as out:
        for chunk in chunks:
            out.write(chunk)
            digest.update(chunk)
            count += len(chunk)
    return {'bytes': count, 'sha256': digest.hexdigest()}


def raw_stream(final_payload: int):
    # 1,024 stored blocks; the first 1,023 have LEN=65,535.
    for i in range(1024):
        size = 65535 if i < 1023 else final_payload
        yield bytes((1 if i == 1023 else 0,))
        yield size.to_bytes(2, 'little')
        yield (size ^ 0xffff).to_bytes(2, 'little')
        payload = b'A' * CHUNK
        if i == 1023 and final_payload == 61440:
            # The extra raw byte is the historical zero-valued final payload byte.
            size -= 1
        left = size
        while left:
            n = min(left, CHUNK)
            yield payload[:n]
            left -= n
        if i == 1023 and final_payload == 61440:
            yield b'\0'


def zlib_stream(output_size: int):
    compressor = zlib.compressobj(level=6, wbits=zlib.MAX_WBITS)
    left = output_size
    repeated = b'A' * CHUNK
    while left:
        n = min(left, CHUNK)
        encoded = compressor.compress(repeated[:n])
        if encoded:
            yield encoded
        left -= n
    tail = compressor.flush(zlib.Z_FINISH)
    if tail:
        yield tail


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output_dir', type=Path)
    args = p.parse_args()
    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if (root / 'fixtures.json').exists():
        raise SystemExit('refusing to overwrite fixtures.json')
    expected = {
        'raw-exact.bin': (raw_stream(61439), RAW_MAX),
        'raw-exact-plus1.bin': (raw_stream(61440), RAW_MAX + 1),
        'zlib-exact.bin': (zlib_stream(OUT_MAX), None),
        'zlib-plus1.bin': (zlib_stream(OUT_MAX + 1), None),
    }
    result = {}
    for name, (chunks, wanted) in expected.items():
        entry = write_new(root / name, chunks)
        if wanted is not None and entry['bytes'] != wanted:
            raise SystemExit(f'{name}: wrote {entry["bytes"]}, expected {wanted}')
        if entry['sha256'] != EXPECTED_SHA256[name]:
            raise SystemExit(f'{name}: SHA-256 {entry["sha256"]} does not match the frozen fixture')
        result[name] = entry
    (root / 'fixtures.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
