#!/usr/bin/env python3
"""Resolve the zlib+1 output-limit cursor bit with an independent DEFLATE walk."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zlib

if not __debug__:
    raise SystemExit('Python -O/-OO is unsupported because blockscan uses assert.')

PACKAGE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PACKAGE / 'tests'))
from blockscan import DISTS, LIT, Reader
from streams import DBITS, DIST, LBITS, LENGTH


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def zlib_eof(data):
    decoder = zlib.decompressobj(wbits=15)
    pending = data
    total = 0
    while True:
        out = decoder.decompress(pending, 1 << 20)
        total += len(out)
        pending = decoder.unconsumed_tail
        if pending:
            continue
        if len(out) == 1 << 20:
            pending = b''
            continue
        break
    total += len(decoder.flush())
    require(decoder.eof, 'zlib oracle did not reach EOF')
    require(decoder.unused_data == b'' and decoder.unconsumed_tail == b'',
            'zlib oracle found trailing or unconsumed bytes')
    return total


def crossing(raw, limit):
    require(len(raw) >= 6, 'zlib stream is too short')
    cmf, flg = raw[:2]
    require((cmf & 15) == 8 and (cmf >> 4) <= 7 and not (flg & 32)
            and ((cmf << 8) | flg) % 31 == 0,
            'invalid zlib header or unsupported preset dictionary')
    reader = Reader(raw[2:-4])
    output = 0
    block_number = 0
    while True:
        final = reader.read(1)
        kind = reader.read(2)
        require(kind in (0, 1, 2), f'reserved DEFLATE block type {kind}')
        made = 0
        if kind == 0:
            reader.read(-reader.pos % 8)
            size = reader.read(16)
            complement = reader.read(16)
            require(size + complement == 65535, 'stored block LEN/NLEN mismatch')
            reader.pos += 8 * size
            made = size
            output += made
        else:
            lit, dist = (LIT, DISTS) if kind == 1 else reader.trees()
            while True:
                symbol = reader.sym(lit)
                if symbol < 256:
                    output += 1
                    continue
                if symbol == 256:
                    break
                require(257 <= symbol <= 285, f'invalid length symbol {symbol}')
                index = symbol - 257
                length = LENGTH[index] + reader.read(LBITS[index])
                distance_code = reader.sym(dist)
                require(0 <= distance_code < 30, f'invalid distance code {distance_code}')
                distance = DIST[distance_code] + reader.read(DBITS[distance_code])
                before = output
                after = before + length
                if after > limit:
                    total_bits = 16 + reader.pos
                    byte, bit = divmod(total_bits, 8)
                    return {
                        'block': block_number,
                        'block_type': kind,
                        'final_block': bool(final),
                        'field': 'length-and-distance-decoded-before-output-limit-check',
                        'output_before_match': before,
                        'match_length': length,
                        'match_distance': distance,
                        'output_if_match_completed': after,
                        'raw_deflate_bits_consumed': reader.pos,
                        'zlib_bits_consumed_including_header': total_bits,
                        'cursor_byte': byte,
                        'cursor_bit': bit,
                    }
                output = after
        block_number += 1
        if final:
            break
    raise SystemExit(f'no match crosses output limit {limit}; parser counted {output} bytes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--max-output', type=int, default=268435456)
    parser.add_argument('--expected-byte', type=int, default=260918)
    parser.add_argument('--expected-bit', type=int, default=5)
    args = parser.parse_args()
    data = args.fixture.read_bytes()
    fixture_sha = hashlib.sha256(data).hexdigest()
    require(len(data) == 260923, f'fixture size mismatch: {len(data)}')
    require(fixture_sha == '52fa16ae60a9673e4165fb0c42d3394fab09d5d510dfd4be3fee5ef65d0f7457',
            'fixture SHA-256 mismatch')
    output_bytes = zlib_eof(data)
    require(output_bytes == args.max_output + 1,
            f'independent zlib output is {output_bytes}, expected {args.max_output + 1}')
    cursor = crossing(data, args.max_output)
    require((cursor['cursor_byte'], cursor['cursor_bit']) ==
            (args.expected_byte, args.expected_bit),
            f'independent cursor is {cursor["cursor_byte"]}:{cursor["cursor_bit"]}, '
            f'expected {args.expected_byte}:{args.expected_bit}')
    result = {
        'schema': 'nexo-compression-error-bit-oracle-c66-v1',
        'fixture_bytes': len(data),
        'fixture_sha256': fixture_sha,
        'independent_zlib_output_bytes': output_bytes,
        'max_output': args.max_output,
        'cursor': cursor,
        'method': 'existing tests/blockscan.py Reader and inspect-field tables; zlib.decompressobj EOF check',
        'status': 'resolved',
    }
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
