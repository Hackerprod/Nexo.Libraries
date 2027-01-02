#!/usr/bin/env python3
"""Extend one non-full stored DEFLATE block without changing the block count."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, required=True, help='the exact 67,108,864-byte raw fixture')
parser.add_argument('--output', type=Path, required=True, help='new path; existing files are refused')
a = parser.parse_args()
src, dst = a.source.resolve(), a.output.resolve()
meta = dst.with_name(dst.name + '.json')
if dst.exists() or meta.exists():
    raise SystemExit('refusing to overwrite result or metadata')
data = src.read_bytes()
if len(data) != 67108864 or hashlib.sha256(data).hexdigest() != '220b2b954766ab44b7e2dc80b676b80365128e3a1c21284c7b0c18b2068a596b':
    raise SystemExit('source length or SHA-256 does not match the frozen inclusive fixture')
blocks = []
pos = 0
while pos < len(data):
    header = data[pos]
    if (header >> 1) & 3:
        raise SystemExit(f'block {len(blocks)} is not stored DEFLATE')
    if header & 0xf8:
        raise SystemExit(f'nonzero stored-block padding at block {len(blocks)}')
    lenpos = pos + 1
    length = int.from_bytes(data[lenpos:lenpos + 2], 'little')
    nlen = int.from_bytes(data[lenpos + 2:lenpos + 4], 'little')
    if nlen != (length ^ 0xffff):
        raise SystemExit(f'LEN/NLEN mismatch at block {len(blocks)}')
    start, stop = lenpos + 4, lenpos + 4 + length
    if stop > len(data):
        raise SystemExit(f'truncated payload at block {len(blocks)}')
    blocks.append((header & 1, lenpos, start, stop, length))
    pos = stop
    if header & 1:
        if pos != len(data):
            raise SystemExit('bytes follow final stored block')
        break
if not blocks or blocks[-1][0] != 1 or any(block[0] for block in blocks[:-1]):
    raise SystemExit('invalid final-block layout')
choice = next((i for i, block in enumerate(blocks) if block[4] < 65535), None)
if choice is None:
    raise SystemExit('no non-full stored block can grow by one byte')
_, lenpos, _, stop, length = blocks[choice]
new_length = length + 1
fixed = new_length.to_bytes(2, 'little') + (new_length ^ 0xffff).to_bytes(2, 'little')
result = data[:lenpos] + fixed + data[lenpos + 4:stop] + b'\0' + data[stop:]
if len(result) != 67108865:
    raise SystemExit(f'generated length is {len(result)}, expected 67,108,865')
obj = zlib.decompressobj(wbits=-15)
decoded = obj.decompress(result) + obj.flush()
if len(decoded) != 67103745 or not obj.eof or obj.unused_data or obj.unconsumed_tail:
    raise SystemExit('independent zlib did not consume a valid raw stream to EOF')
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_bytes(result)
record = {'source_bytes': len(data), 'source_sha256': hashlib.sha256(data).hexdigest(),
          'block_count': len(blocks), 'grown_block': choice, 'old_len': length, 'new_len': new_length,
          'result_bytes': len(result), 'result_sha256': hashlib.sha256(result).hexdigest(),
          'valid_eof': True, 'decoded_bytes': len(decoded)}
meta.write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
print(json.dumps(record, sort_keys=True))
