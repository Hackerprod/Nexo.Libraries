#!/usr/bin/env python3
"""Strict verifier for the C-specific allocator/capacity evidence manifest."""
import hashlib
import json
from pathlib import Path
import re
import sys

if not __debug__:
    raise SystemExit('No se admite Python -O/-OO.')

PRODUCT = '21d076782fa7366942353c1609618c8b67202fbd'
TREE = 'ccfea930d10c9d0f1ac21b13c909d3853d2548ec'
COMPILERS = {
    'A': ('bc58b9b20bae1bdea09893579591d61b54f5f867',
          'ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910'),
    'B': ('66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024',
          '7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7'),
}
ROUTES = {
    'D1': 32768, 'D2': 8672, 'D3': 1024, 'D4': 1328, 'D5': 318,
    'S1': 32768, 'S2': 32774,
    'F1': 65536, 'F2': 131072, 'F3': 524288, 'F4': 32774,
}
SITES = {
    'D1': ('reader.ring', 1), 'D2': ('reader.literal_tree', 8),
    'D3': ('reader.distance_tree', 8), 'D4': ('reader.aux_tree', 8),
    'D5': ('reader.lengths', 1), 'S1': ('store.data', 1),
    'S2': ('store.queue', 1), 'F1': ('fast.data', 1),
    'F2': ('fast.tokens', 4), 'F3': ('fast.index', 8),
    'F4': ('fast.queue', 1),
}
PROBE_SOURCE = Path(__file__).with_name('memory-state-probe-captured.n')
CELLS = {(compiler, family, limit, route)
         for compiler in COMPILERS for family in ('classic', 'checked')
         for limit in ('unlimited', 'rlimit') for route in ROUTES}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def artifact(root, record, field):
    item = record.get(field)
    require(isinstance(item, dict) and isinstance(item.get('path'), str)
            and isinstance(item.get('sha256'), str), f'missing artifact metadata: {field}')
    path = (root / item['path']).resolve()
    require(path.is_relative_to(root.resolve()), f'artifact escapes evidence root: {field}')
    require(path.is_file() and sha(path) == item['sha256'], f'artifact missing or hash mismatch: {field}')
    return path


def check_site(row):
    sites = row.get('sites')
    require(isinstance(sites, list) and sites, f'no site records for {row["key"]}')
    seen = set()
    wanted, width = SITES[row['route']]
    matching = []
    for site in sites:
        for field in ('name', 'address', 'requested_bytes', 'len', 'capacity', 'element_width',
                      'allocator', 'acquired', 'released'):
            require(field in site, f'{row["key"]}: missing site field {field}')
        address = str(site['address']).lower()
        require(re.fullmatch(r'0x[0-9a-f]+', address) is not None and int(address, 16) != 0,
                f'{row["key"]}: malformed backing address')
        require(type(site['capacity']) is int and type(site['len']) is int
                and type(site['element_width']) is int
                and site['capacity'] >= site['len'] >= 0 and site['element_width'] == width,
                f'{row["key"]}: invalid Len/Capacity/width for {site["name"]}')
        require(type(site['requested_bytes']) is int and site['requested_bytes'] >= 0
                and site['acquired'] is True and site['released'] is True,
                f'{row["key"]}: incomplete allocation lifecycle for {site["name"]}')
        expected_width_source = ('literal-8-in-captured-probe' if site['name'] == 'fast.index'
                                 else 'mem.SizeOf-in-captured-probe')
        require(site.get('element_width_source') == expected_width_source,
                f'{row["key"]}: width provenance is missing or misstated for {site["name"]}')
        require(site['allocator'] in ('own-64k-taco', 'malloc-or-calloc'),
                f'{row["key"]}: unknown allocator route for {site["name"]}')
        if site['name'] == wanted:
            require(site['requested_bytes'] == ROUTES[row['route']],
                    f'{row["key"]}: request size mismatch for {wanted}')
            matching.append(site)
        if address in seen and site.get('simultaneously_live', False):
            raise SystemExit(f'{row["key"]}: duplicate live allocation address {address}')
        if site.get('simultaneously_live', False):
            seen.add(address)
    require(len(matching) == 1, f'{row["key"]}: missing or repeated observed site {wanted}')
    require(matching[0]['len'] * width == ROUTES[row['route']],
            f'{row["key"]}: observed initialized length does not match nominal bytes')
    require(matching[0]['capacity'] * width >= ROUTES[row['route']],
            f'{row["key"]}: effective capacity is below the nominal request')
    reserve = row['reserve_64gib']
    allocator = matching[0].get('allocator')
    request = ROUTES[row['route']]
    if reserve['result'] == 'mapped' and request <= 1024:
        require(allocator == 'own-64k-taco' and matching[0].get('slab_class_bytes') ==
                ((request + 15) // 16) * 16,
                f'{row["key"]}: small request did not use its observed taco class')
    elif reserve['result'] == 'absent-under-rlimit' and request <= 1024:
        require(allocator == 'malloc-or-calloc'
                and row.get('fallback') == 'nx_spot_heap_big/malloc(n)'
                and row.get('fallback_request_bytes') == request,
                f'{row["key"]}: denied small route has no observed malloc fallback')
    else:
        require(allocator == 'malloc-or-calloc' and row.get('fallback') is None,
                f'{row["key"]}: request did not follow the direct large allocation route')


def validate(path):
    path = Path(path).resolve()
    root = path.parent
    data = json.loads(path.read_text())
    require(data.get('schema') == 'nexo-compression-memory-c66-v1', 'wrong memory evidence schema')
    require(data.get('product') == PRODUCT and data.get('source_tree') == TREE, 'wrong product/tree identity')
    scope = data.get('capture_scope')
    require(isinstance(scope, dict)
            and scope.get('dimensions_independent_reread') is False
            and scope.get('active_address_snapshots') == 1
            and scope.get('advance_observed') is False
            and isinstance(scope.get('limitations'), list)
            and 'fast.index width was emitted as literal 8, not measured with mem.SizeOf' in scope['limitations'],
            'capture scope is missing or overstates the historical probe')
    compilers = data.get('compilers')
    require(isinstance(compilers, dict) and set(compilers) == set(COMPILERS), 'compiler set is incomplete')
    for label, identity in COMPILERS.items():
        item = compilers[label]
        require((item.get('revision'), item.get('sha256')) == identity, f'{label}: compiler identity mismatch')
    workers = data.get('workers')
    require(isinstance(workers, dict) and set(workers) == set(COMPILERS), 'worker build records are incomplete')
    for label, item in workers.items():
        expected_backend = 'c-gcc-default' if label == 'A' else 'own-default'
        require(isinstance(item, dict) and re.fullmatch(r'[0-9a-f]{64}', item.get('sha256', '') or '')
                and item.get('backend') == expected_backend and item.get('cc_override') is None
                and item.get('flags') == ['--no-hot', '--stack', '8']
                and item.get('checked_values') == ['0', '1']
                and item.get('role') == 'only worker used for the 24 publication contexts'
                and item.get('build_environment', {}).get('NEXO_CACHE') == 'no'
                and item.get('build_environment', {}).get('NEXO_REF') == COMPILERS[label][0]
                and item.get('build_environment', {}).get('NEXO_CC') == 'unset'
                and item.get('build_argv') == ['$COMPILER', 'build', '--no-hot', '--stack', '8',
                                               'main.n', '-o', f'$TEMP/{label}-pressure.worker'],
                f'{label}: worker build/backend record is invalid')
        lock = artifact(root, item, 'lock')
        require(sha(lock) == item['lock']['sha256'], f'{label}: worker lock hash mismatch')
    preparation = data.get('preparation_workers')
    require(isinstance(preparation, dict) and set(preparation) == set(COMPILERS),
            'preparation worker records are incomplete')
    for label, item in preparation.items():
        expected_backend = 'c-gcc-default' if label == 'A' else 'own-default'
        require(isinstance(item, dict) and re.fullmatch(r'[0-9a-f]{64}', item.get('sha256', '') or '')
                and item.get('flags') == []
                and item.get('backend') == expected_backend
                and item.get('role') == 'early probe only; not referenced by any publication row',
                f'{label}: preparation worker record is invalid')
    observer = data.get('observer')
    require(isinstance(observer, dict) and observer.get('method') == 'nx-heap-header-child-barrier'
            and isinstance(observer.get('runtime_sources'), dict)
            and set(observer['runtime_sources']) == set(COMPILERS),
            'runtime header observer identity is missing')
    for compiler, runtime in observer['runtime_sources'].items():
        wanted_runtime = {'rt/nx_core.h'} if compiler == 'A' else {'rt/heap.n', 'rt/nx_pages.h'}
        require(isinstance(runtime, dict) and runtime.get('tree') == COMPILERS[compiler][0]
                and isinstance(runtime.get('source_sha256'), dict)
                and set(runtime['source_sha256']) == wanted_runtime,
                f'{compiler}: runtime source identity is incomplete')
        for rel, value in runtime['source_sha256'].items():
            require(re.fullmatch(r'[0-9a-f]{64}', value or '') is not None,
                    f'{compiler}: observer source hash missing: {rel}')
    calibration = data.get('observer_calibration')
    require(isinstance(calibration, dict), 'observer positive/negative calibration is missing')
    positive, negative = calibration.get('positive'), calibration.get('negative')
    require(isinstance(positive, dict) and positive.get('expected') is True
            and positive.get('detected') is True and positive.get('child_pid', 0) > 0
            and positive.get('events') == ['acquire', 'release'],
            'observer positive control did not detect the exact lifecycle')
    require(isinstance(negative, dict) and negative.get('expected') is False
            and negative.get('detected') is False and negative.get('child_pid', 0) > 0
            and negative.get('events') == [],
            'observer negative control attributed an unrelated site')
    artifact(path.parent, calibration, 'positive_raw')
    artifact(path.parent, calibration, 'negative_raw')
    source_snapshot = artifact(path.parent, observer, 'source_snapshot')
    source_data = json.loads(source_snapshot.read_text())
    require(isinstance(source_data.get('files'), dict), 'runtime source snapshot index is malformed')
    origins = source_data.get('origins')
    require(isinstance(origins, dict) and set(origins) == set(COMPILERS),
            'runtime source origin records are incomplete')
    for compiler, runtime in observer['runtime_sources'].items():
        indexed = source_data['files'].get(compiler)
        require(isinstance(indexed, dict) and set(indexed) == set(runtime['source_sha256']),
                f'{compiler}: runtime snapshot source set mismatch')
        for rel, expected_sha in runtime['source_sha256'].items():
            entry = indexed[rel]
            require(isinstance(entry, dict) and isinstance(entry.get('path'), str)
                    and entry.get('sha256') == expected_sha,
                    f'{compiler}: source snapshot index disagrees for {rel}')
            src = artifact(path.parent, {'source': entry}, 'source')
            require(sha(src) == expected_sha, f'{compiler}: runtime source bytes mismatch for {rel}')
        origin = origins[compiler]
        require(isinstance(origin, dict) and origin.get('revision') == runtime['tree']
                and origin.get('repository') in ('Nexo-bc58b9b', 'Nexo-66b077bf')
                and origin.get('license') == 'Apache-2.0'
                and re.fullmatch(r'[0-9a-f]{64}', origin.get('license_sha256', '') or '') is not None,
                f'{compiler}: runtime source attribution/license is incomplete')
        license_path = path.parent / 'source' / compiler / 'LICENSE'
        require(license_path.is_file() and sha(license_path) == origin['license_sha256'],
                f'{compiler}: runtime source license hash mismatch')
    rows = data.get('runs')
    require(isinstance(rows, list) and len(rows) == len(CELLS), 'memory run matrix is partial or duplicated')
    observed = set()
    for row in rows:
        key_tuple = (row.get('compiler'), row.get('family'), row.get('limit'), row.get('route'))
        require(key_tuple in CELLS and key_tuple not in observed, f'invalid or repeated memory cell: {key_tuple}')
        observed.add(key_tuple)
        expected = ROUTES[row['route']]
        require(isinstance(row.get('key'), str) and row['key'] == '/'.join(key_tuple),
                f'run key is not canonical: {key_tuple}')
        require(row.get('execution_kind') == 'native-child' and type(row.get('child_pid')) is int
                and row['child_pid'] > 0 and isinstance(row.get('argv'), list)
                and row['argv'], f'{row["key"]}: execution provenance is missing or simulated')
        expected_generator = 'c-gcc' if row['compiler'] == 'A' else 'own'
        expected_backend = 'c-gcc-default' if row['compiler'] == 'A' else 'own-default'
        require(row.get('generator') == expected_generator and row.get('backend') == expected_backend,
                f'{row["key"]}: generator/backend label does not match its pinned compiler')
        for field in ('worker_sha256', 'config_sha256', 'probe_sha256'):
            require(re.fullmatch(r'[0-9a-f]{64}', row.get(field, '') or '') is not None,
                    f'{row["key"]}: missing {field}')
        require(row['probe_sha256'] == sha(PROBE_SOURCE),
                f'{row["key"]}: probe source differs from this verifier revision')
        require(row['worker_sha256'] == workers[row['compiler']]['sha256'],
                f'{row["key"]}: worker SHA differs from the recorded build')
        require(row.get('nominal_request_bytes') == expected, f'{row["route"]}: nominal size mismatch')
        require(row.get('exit_code') == 0,
                f'{row["route"]}/{row["family"]}/{row["limit"]}: unexpected child exit code')
        require(row.get('logical_limit_bytes') == (65536 if row['route'].startswith('D') else 1048576),
                f'{row["route"]}: wrong logical payload limit')
        require(type(row.get('logical_max_bytes')) is int
                and 0 <= row['logical_max_bytes'] <= row['logical_limit_bytes'],
                f'{row["route"]}: logical payload exceeds contract limit')
        reserve = row.get('reserve_64gib')
        require(isinstance(reserve, dict) and reserve.get('requested_bytes') == 68719542272
                and reserve.get('usable_span_bytes') == 68719476736
                and reserve.get('result') in ('mapped', 'absent-under-rlimit'),
                f'{row["route"]}: 64 GiB reservation map result missing')
        if row['limit'] == 'rlimit':
            require(reserve['result'] == 'absent-under-rlimit',
                    f'{row["route"]}: pressure map still contains 64 GiB reservation')
        else:
            require(reserve['result'] == 'mapped', f'{row["route"]}: unlimited map lacks 64 GiB reservation')
        syscall = reserve.get('syscall_trace')
        if syscall is not None:
            require(isinstance(syscall, dict) and reserve.get('errno') == 12
                    and syscall.get('result') == 'ENOMEM'
                    and syscall.get('requested_bytes') == reserve['requested_bytes'],
                    f'{row["key"]}: syscall corroboration does not show exact ENOMEM request')
            artifact(root, reserve, 'syscall_trace')
        require(row.get('live_allocations_at_exit') == 0, f'{row["route"]}: live allocations remain')
        artifact(root, row, 'stdout')
        artifact(root, row, 'stderr')
        artifact(root, row, 'trace')
        for field in ('config', 'probe'):
            path_artifact = artifact(root, row, field)
            require(sha(path_artifact) == row[field + '_sha256'],
                    f'{row["key"]}: {field} artifact hash is not bound to its execution record')
        artifact(root, row, 'capture')
        check_site(row)
    require(observed == CELLS, 'memory matrix is missing one or more compiler/family/limit/route cells')
    counts = {name: sum(row.get('generator') == name for row in rows) for name in ('c-gcc', 'own')}
    require(counts == {'c-gcc': 44, 'own': 44},
            f'generator/backend row counts are not 44 C/GCC and 44 own: {counts}')
    expected_syscall_rows = {(compiler, 'checked', 'rlimit', route)
                             for compiler in COMPILERS for route in ROUTES}
    actual_syscall_rows = {(row['compiler'], row['family'], row['limit'], row['route'])
                           for row in rows if row['reserve_64gib'].get('syscall_trace') is not None}
    require(actual_syscall_rows == expected_syscall_rows,
            'strace corroboration must cover exactly the 22 checked pressure site rows')
    return {'schema': data['schema'], 'runs': len(rows), 'compiler_cells': len(COMPILERS),
            'routes': len(ROUTES), 'status': 'raw artifacts and lifecycle records verified within stated single-snapshot scope'}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: memory66.py <memory66.json>')
    print(json.dumps(validate(sys.argv[1]), sort_keys=True))
