#!/usr/bin/env python3
"""Seal four same-limit Reader/getter controls that deliberately skip Read."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def stop(message):
    raise SystemExit('seal-noop66: ' + message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        stop(f'{path}: {exc}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-root', type=Path, required=True,
                   help='66b077bf-own|66b077bf-cc-gcc/classic|checked.json')
    p.add_argument('--own-worker', type=Path, required=True)
    p.add_argument('--cc-worker', type=Path, required=True)
    p.add_argument('--probe', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    expected = {(compiler, family) for compiler in ('66b077bf-own', '66b077bf-cc-gcc')
                for family in ('classic', 'checked')}
    workers = {'66b077bf-own': (a.own_worker.resolve(), 'own-default'),
               '66b077bf-cc-gcc': (a.cc_worker.resolve(), 'c-gcc-override')}
    probe_hash = sha(a.probe)
    rows = []
    seen = set()
    for compiler, family in sorted(expected):
        path = a.raw_root / compiler / f'{family}.json'
        row = load(path)
        key = (row.get('compiler'), row.get('family'))
        worker, backend = workers[compiler]
        if (key != (compiler, family) or key in seen
                or row.get('schema') != 'compression-barrier-noop-c66-v1'
                or row.get('backend') != backend or row.get('worker_sha256') != sha(worker)
                or row.get('probe_sha256') != probe_hash or row.get('exit_code') != 0
                or not isinstance(row.get('readelf_sha256'), str)
                or re.fullmatch(r'[0-9a-f]{64}', row['readelf_sha256']) is None
                or row.get('limit_as_bytes') != 67108864
                or row.get('reserve_64gib_before_state') is not False
                or row.get('reserve_64gib_after_state') is not False
                or row.get('read_call_executed') is not False):
            stop(f'{path}: context/backend/worker/probe/RLIMIT/reserve/read identity mismatch')
        raw_paths = {suffix: path.with_suffix('.' + suffix) for suffix in ('stdout', 'stderr', 'alloc')}
        for suffix, raw_path in raw_paths.items():
            field = suffix + '_sha256'
            bytes_field = suffix + '_bytes'
            if (not raw_path.is_file() or row.get(field) != sha(raw_path)
                    or row.get(bytes_field) != raw_path.stat().st_size):
                stop(f'{path}: raw {suffix} length/hash mismatch')
        if raw_paths['stderr'].read_bytes():
            stop(f'{path}: successful no-op child wrote stderr')
        if raw_paths['stdout'].read_text().splitlines() != row.get('transcript'):
            stop(f'{path}: stdout does not match captured transcript')
        raw_artifacts = {}
        for suffix, raw_path in raw_paths.items():
            raw_artifacts[suffix] = {'member': f'raw/noop/{compiler}/{family}.{suffix}',
                                     'sha256': sha(raw_path),
                                     'bytes': raw_path.stat().st_size}
        for field in ('baseline_events', 'after_sites_events', 'before_read_events',
                      'after_read_events', 'after_noop_events', 'before_exit_events'):
            events = row.get(field)
            if not isinstance(events, list):
                stop(f'{path}: missing {field}')
            for event in events:
                if (not isinstance(event, dict) or event.get('kind') not in ('A', 'F', 'R', 'X')
                        or type(event.get('id')) is not int or type(event.get('bytes')) is not int
                        or not isinstance(event.get('address'), str)
                        or re.fullmatch(r'0x[0-9a-f]+', event['address']) is None):
                    stop(f'{path}: malformed allocator event in {field}')
        transcript = row.get('transcript')
        if (not isinstance(transcript, list)
                or sum(x.startswith('SITE ') for x in transcript) != 5
                or 'READ-PREPARED D' not in transcript
                or 'READ-NOT-CALLED D' not in transcript
                or not any(x.startswith('NOOP-ADVANCED D ') for x in transcript)):
            stop(f'{path}: no-op transcript does not cover the Reader/getter protocol')
        logical_lines = [x for x in transcript
                         if x.startswith('STATE SITE reader.logical ')
                         or x.startswith('STATE SNAP reader.logical ')]
        if len(logical_lines) != 2:
            stop(f'{path}: no-op omits logical Reader payload around the observation')
        logical = []
        for phase, line in zip(('SITE', 'SNAP'), logical_lines):
            parts = dict(piece.split('=', 1) for piece in line.split() if '=' in piece)
            if (not line.startswith(f'STATE {phase} reader.logical ')
                    or parts.get('logical_limit') != '65536'):
                stop(f'{path}: malformed logical Reader limit: {line}')
            logical.append(int(parts['logical_payload']))
        if logical[0] != logical[1] or not 0 <= logical[0] <= 65536:
            stop(f'{path}: no-op logical payload changed/exceeds limit: {logical}')
        seen.add(key)
        rows.append({**row, 'raw_artifacts': raw_artifacts,
                     'logical_limit': 65536,
                     'logical_payload_before': logical[0],
                     'logical_payload_after': logical[1]})
    if seen != expected:
        stop('matrix must contain exactly four no-Read contexts')
    result = {'schema': 'compression-memory-noop-c66-v1',
              'product': '21d076782fa7366942353c1609618c8b67202fbd',
              'source_tree': 'ccfea930d10c9d0f1ac21b13c909d3853d2548ec',
              'compiler_revision': '66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024',
              'limit_as_bytes': 67108864, 'read_call_executed': False,
              'contexts': rows}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(f'sealed {len(rows)} no-Read controls; sha256={sha(a.output)}')


if __name__ == '__main__':
    main()
