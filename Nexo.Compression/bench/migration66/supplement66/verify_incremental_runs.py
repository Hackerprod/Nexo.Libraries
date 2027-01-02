#!/usr/bin/env python3
"""Check reproduced boundary, progress and FNV runs against the sealed records."""
import argparse
import json
from pathlib import Path
import sys


def stop(message):
    raise SystemExit(message)


def load_runs(path):
    data = json.loads(path.read_text())
    runs = data.get('runs')
    if not isinstance(runs, list):
        stop(f'{path}: missing runs array')
    result = {}
    for row in runs:
        key = (row.get('compiler'), row.get('fixture'))
        if not all(isinstance(part, str) for part in key) or key in result:
            stop(f'{path}: invalid or repeated run key {key}')
        result[key] = row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_root', type=Path,
                        help='fresh captures: <probe>/<compiler>/<fixture>.{stdout,stderr,rc}')
    parser.add_argument('--fixtures', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    run_root = args.run_root.resolve()
    fixtures = args.fixtures.resolve()
    boundary = load_runs(root / 'limits/stream-boundaries.json')
    progress = load_runs(root / 'limits/stream-progress-raw.json')
    integrity = load_runs(root / 'limits/stream-integrity.json')
    expected_keys = {(compiler, fixture)
                     for compiler in ('bc58b9b', '66b077bf')
                     for fixture in ('raw-exact.bin', 'raw-exact-plus1.bin',
                                     'zlib-exact.bin', 'zlib-plus1.bin')}
    if set(boundary) != expected_keys or set(integrity) != expected_keys:
        stop('boundary or digest matrix is not the exact 2 × 4 cell set')
    progress_keys = {(compiler, fixture) for compiler in ('bc58b9b', '66b077bf')
                     for fixture in ('raw-exact.bin', 'raw-exact-plus1.bin',
                                     'zlib-exact.bin', 'zlib-plus1.bin')}
    if set(progress) != progress_keys:
        stop('progress matrix is not the exact 2 × 4 cell set')

    for fixture in expected_keys:
        filename = fixture[1]
        raw = (fixtures / filename).read_bytes()
        for record in (boundary[fixture], integrity[fixture], progress[fixture]):
            if len(raw) != record['fixture_bytes']:
                stop(f'{filename}: fixture length mismatch')
            import hashlib
            if hashlib.sha256(raw).hexdigest() != record['fixture_sha256']:
                stop(f'{filename}: fixture SHA-256 mismatch')

    checked = 0
    for probe, expected in (('limits', boundary), ('digest', integrity)):
        for key, record in expected.items():
            compiler, fixture = key
            folder = run_root / probe / compiler
            prefix = folder / fixture
            stdout = Path(str(prefix) + '.stdout')
            stderr = Path(str(prefix) + '.stderr')
            rc = Path(str(prefix) + '.rc')
            if not stdout.is_file() or not stderr.is_file() or not rc.is_file():
                stop(f'missing capture: {probe}/{compiler}/{fixture}')
            if rc.read_text().strip() != '0' or stderr.read_bytes():
                stop(f'failed child: {probe}/{compiler}/{fixture}')
            if stdout.read_text() != record['stdout']:
                stop(f'stdout mismatch: {probe}/{compiler}/{fixture}')
            checked += 1

    for key, record in progress.items():
        if boundary[key]['stdout'] != record['stdout']:
            stop(f'progress/boundary stdout mismatch: {key}')
    print(f'OK: {checked} native child captures (8 limits + 8 FNV), '
          f'8 progress controls, all fixtures length/SHA verified')


if __name__ == '__main__':
    main()
