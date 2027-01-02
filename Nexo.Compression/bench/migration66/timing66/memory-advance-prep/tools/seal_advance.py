#!/usr/bin/env python3
"""Aggregate 24 post-advance captures into the strict 66 memory evidence schema."""
import argparse
import hashlib
import json
from pathlib import Path
import re

COMPILERS = ('bc58b9b', '66b077bf')
BACKENDS = {'bc58b9b': 'c-gcc-default', '66b077bf': 'own-default'}
ROUTES = {
    'D': {'reader.ring': (32768, 1), 'reader.literal_tree': (8672, 8),
          'reader.distance_tree': (1024, 8), 'reader.aux_tree': (1328, 8),
          'reader.lengths': (318, 1)},
    'S': {'store.data': (32768, 1), 'store.queue': (32774, 1)},
    'F': {'fast.data': (65536, 1), 'fast.tokens': (131072, 4),
          'fast.index': (524288, 8), 'fast.queue': (32774, 1)},
}


def stop(message):
    raise SystemExit(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        stop(f'{path}: cannot read capture: {exc}')


def logical_metrics(row, route):
    label = {'D': 'reader', 'S': 'S', 'F': 'F'}[route]
    lines = [line for line in row.get('transcript', [])
             if line.startswith('STATE SITE ') or line.startswith('STATE SNAP ')]
    if len(lines) != 2:
        stop(f'{route}: expected logical payload before and after advance')
    result = {}
    for phase, line in zip(('SITE', 'SNAP'), lines):
        parts = dict(piece.split('=', 1) for piece in line.split() if '=' in piece)
        if (not line.startswith(f'STATE {phase} {label}.logical ')
                or parts.get('logical_limit') != ('65536' if route == 'D' else '1048576')):
            stop(f'{route}: malformed logical payload/limit record: {line}')
        result[phase.lower()] = int(parts['logical_payload'])
    limit = 65536 if route == 'D' else 1048576
    if any(value < 0 or value > limit for value in result.values()):
        stop(f'{route}: logical payload exceeds B limit: {result}')
    return {'logical_limit': limit, 'logical_payload_before': result['site'],
            'logical_payload_after': result['snap']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-root', type=Path, required=True,
                   help='A|B/classic|checked/unlimited|rlimit/D|S|F.json')
    p.add_argument('--base-worker', type=Path, required=True)
    p.add_argument('--pin-worker', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--backend-evidence', type=Path, required=True,
                   help='sanitized per-worker readelf/backend facts for these exact worker hashes')
    a = p.parse_args()
    worker_paths = {'bc58b9b': a.base_worker.resolve(), '66b077bf': a.pin_worker.resolve()}
    worker_sha = {key: sha(path) for key, path in worker_paths.items()}
    if any(re.fullmatch(r'[0-9a-f]{64}', value) is None for value in worker_sha.values()):
        stop('worker identity hash is malformed')
    backend_evidence = load(a.backend_evidence)
    if set(backend_evidence) != set(COMPILERS):
        stop('backend evidence must identify exactly both compiler workers')
    for compiler in COMPILERS:
        evidence = backend_evidence[compiler]
        if (evidence.get('worker_sha256') != worker_sha[compiler]
                or evidence.get('backend') != BACKENDS[compiler]
                or not isinstance(evidence.get('readelf_sha256'), str)
                or len(evidence['readelf_sha256']) != 64):
            stop(f'backend evidence mismatch for {compiler}')
    contexts = []
    for compiler in COMPILERS:
        side = 'A' if compiler == 'bc58b9b' else 'B'
        for family in ('classic', 'checked'):
            for limit in ('unlimited', 'rlimit'):
                for route in ('D', 'S', 'F'):
                    path = a.raw_root / side / family / limit / f'{route}.json'
                    row = load(path)
                    if (row.get('route') != route or row.get('family') != family
                            or row.get('exit_code') != 0 or row.get('site_backing_stable_across_advance') is not True
                            or any(not isinstance(row.get(field), list) for field in
                                   ('allocator_activity_prepare', 'allocator_activity_during_advance',
                                    'allocator_activity_after_advance'))
                            or row.get('work_prepared_marker') !=
                               (('READ-PREPARED D') if route == 'D' else f'WORK-PREPARED {route}')
                            or row.get('work_done_marker') !=
                               (('READ-DONE D') if route == 'D' else f'WORK-DONE {route}')
                            or row.get('advance', {}).get('verified') is not True):
                        stop(f'{path}: failed route/family/advance/allocator verification')
                    logical = logical_metrics(row, route)
                    sites = row.get('sites')
                    expected = ROUTES[route]
                    if not isinstance(sites, list) or len(sites) != len(expected):
                        stop(f'{path}: wrong site count')
                    seen = set()
                    for site in sites:
                        name = site.get('site')
                        if name not in expected or name in seen:
                            stop(f'{path}: unknown or duplicate site {name}')
                        seen.add(name)
                        requested, width = expected[name]
                        if (site.get('requested_bytes') != requested
                                or site.get('element_width') != width
                                or site.get('same_address_live_before_and_after_advance') is not True
                                or site.get('address_before') != site.get('address_after')
                                or site.get('released') is not True
                                or site.get('acquired') is not True):
                            stop(f'{path}: site lifecycle/dimensions/address mismatch: {name}')
                    if seen != set(expected):
                        stop(f'{path}: required site set incomplete')
                    normalized_sites = []
                    for site in sites:
                        normalized_sites.append({**site, 'name': site['site'],
                                                 'element_width_source': 'mem.SizeOf'})
                    raw_artifacts = {}
                    for suffix in ('json', 'stdout', 'stderr', 'alloc'):
                        raw_path = path.with_suffix('.' + suffix)
                        if not raw_path.is_file():
                            stop(f'{path}: missing raw {suffix} capture')
                        raw_artifacts[suffix] = {
                            'member': f'raw/advance/{side}/{family}/{limit}/{route}.{suffix}',
                            'sha256': sha(raw_path), 'bytes': raw_path.stat().st_size}
                    contexts.append({'compiler': compiler, 'family': family, 'limit': limit,
                                     'route': route, 'backend': BACKENDS[compiler],
                                     'worker_sha256': worker_sha[compiler], 'exit_code': 0,
                                     'site_backing_stable_across_advance': True,
                                     'allocator_activity_prepare': row['allocator_activity_prepare'],
                                     'allocator_activity_during_advance': row.get('allocator_activity_during_advance', []),
                                     'allocator_activity_after_advance': row['allocator_activity_after_advance'],
                                     'work_prepared_marker': row['work_prepared_marker'],
                                     'work_done_marker': row['work_done_marker'],
                                     **logical,
                                     'advance': row['advance'], 'sites': normalized_sites,
                                     'backend_evidence': backend_evidence[compiler],
                                     'raw_artifacts': raw_artifacts,
                                     'reserve_64gib_present': row['reserve_vma_present'],
                                     'child_pid': row['child_pid']})
    if len(contexts) != 24:
        stop('internal matrix count mismatch')
    output = {'schema': 'compression-memory-advance-c66-v2',
              'product': '21d076782fa7366942353c1609618c8b67202fbd',
              'source_tree': 'ccfea930d10c9d0f1ac21b13c909d3853d2548ec',
              'compiler_revisions': {'bc58b9b': 'bc58b9b20bae1bdea09893579591d61b54f5f867',
                                     '66b077bf': '66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024'},
              'advance_verified': True,
              'runs': len(contexts), 'contexts': contexts}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(output, sort_keys=True, indent=2) + '\n')
    print(f'sealed {len(contexts)} functional advance contexts; sha256={sha(a.output)}')


if __name__ == '__main__':
    main()
