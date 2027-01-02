#!/usr/bin/env python3
"""Observe 64 KiB taco headers around one child-local Nexo state lifetime."""
import argparse
import json
import os
import resource
import struct
import subprocess
import sys
from pathlib import Path

SLAB = 65536
HEAD = 64
SITES = {
    'D': [('reader.ring', 32768), ('reader.literal_tree', 8672),
          ('reader.distance_tree', 1024), ('reader.aux_tree', 1328),
          ('reader.lengths', 318)],
    'S': [('store.data', 32768), ('store.queue', 32774)],
    'F': [('fast.data', 65536), ('fast.tokens', 131072),
          ('fast.index', 524288), ('fast.queue', 32774)],
}


def fail(message):
    raise SystemExit(message)


def parse_map(line):
    parts = line.split(None, 5)
    start, end = (int(x, 16) for x in parts[0].split('-'))
    return start, end, parts[1], (parts[5] if len(parts) == 6 else '')


def read_process_map(pid):
    maps = []
    for line in Path(f'/proc/{pid}/maps').read_text().splitlines():
        start, end, perms, name = parse_map(line)
        maps.append((start, end, perms, name))
    return maps


def slab_snapshot(pid):
    maps = read_process_map(pid)
    span_size = 68719476736
    reserve_map = any(end - start >= span_size - (2 << 20) for start, end, _, _ in maps)
    found = {}
    if reserve_map:
        fd = os.open(f'/proc/{pid}/mem', os.O_RDONLY)
        try:
            for start, end, perms, name in maps:
                if not perms.startswith('rw') or end - start > (256 << 20):
                    continue
                try:
                    data = os.pread(fd, end - start, start)
                except OSError:
                    continue
                if len(data) != end - start:
                    continue
                base = (start + SLAB - 1) & -SLAB
                while base + HEAD <= end:
                    offset = base - start
                    head = data[offset:offset + HEAD]
                    nxt, prev, free = struct.unpack_from('<QQQ', head, 0)
                    used, made, most, size = struct.unpack_from('<IIII', head, 24)
                    heap = struct.unpack_from('<Q', head, 40)[0]
                    full, cold = head[48], head[49]
                    valid = (
                        size >= 16 and size <= SLAB - HEAD and size % 16 == 0
                        and most == (SLAB - HEAD) // size
                        and used <= made <= most
                        and full in (0, 1) and cold in (0, 1)
                        and (free == 0 or base + HEAD <= free < base + SLAB
                             and (free - base - HEAD) % size == 0)
                        and (nxt == 0 or nxt % SLAB == 0)
                        and (prev == 0 or prev % SLAB == 0)
                        and heap != 0
                    )
                    if valid:
                        free_next = (struct.unpack_from('<Q', data, free - start)[0]
                                     if free else 0)
                        found[base] = {'base': base, 'size': size, 'used': used,
                                       'made': made, 'most': most, 'free': free,
                                       'free_next': free_next, 'full': full, 'cold': cold,
                                       'map': name or 'anonymous'}
                    base += SLAB
        finally:
            os.close(fd)
    large_maps = [{'start': hex(start), 'end': hex(end), 'bytes': end - start,
                   'perms': perms, 'name': name}
                  for start, end, perms, name in maps if end - start >= (16 << 20)]
    return {'slabs': found, 'reserve_vma_present': reserve_map,
            'large_maps': large_maps,
            'rw_mapping_count': sum(perms.startswith('rw') for _, _, perms, _ in maps)}


def used_delta(before, after, size):
    a = sum(x['used'] for x in before['slabs'].values() if x['size'] == size)
    b = sum(x['used'] for x in after['slabs'].values() if x['size'] == size)
    return b - a


def allocation_address(before, after, size):
    if used_delta(before, after, size) != 1:
        b = [(hex(x['base']), x['used'], x['free']) for x in before['slabs'].values()
             if x['size'] == size]
        a = [(hex(x['base']), x['used'], x['free']) for x in after['slabs'].values()
             if x['size'] == size]
        fail(f'class {size}: expected one live allocation delta, got {used_delta(before, after, size)}; '
             f'reserve_vma={after["reserve_vma_present"]} large_maps={after["large_maps"]} '
             f'before={b} after={a}')
    old, new = before['slabs'], after['slabs']
    candidates = []
    for base, slab in new.items():
        if slab['size'] != size:
            continue
        previous = old.get(base)
        if previous is None:
            if slab['used'] == 1:
                candidates.append(base + HEAD)
        elif slab['used'] == previous['used'] + 1:
            if previous['free'] and previous['free_next'] == slab['free']:
                candidates.append(previous['free'])
    if len(candidates) != 1:
        fail(f'class {size}: allocation address transition is ambiguous: {candidates}')
    return candidates[0]


def release_check(live, released, size, pointer):
    if used_delta(live, released, size) != -1:
        fail(f'class {size}: release did not decrement exactly one live slot')
    slab = released['slabs'].get(pointer & -SLAB)
    if slab is None or slab['size'] != size or slab['free'] != pointer:
        fail(f'class {size}: released address is not the new free-list head')


def validate_site_rows(route, reserve_vma, rows):
    expected = dict(SITES[route])
    if len(rows) != len(expected) or {row['site']: row['requested_bytes'] for row in rows} != expected:
        fail(f'{route}: observed site labels/requests differ from contract')
    addresses = []
    for row in rows:
        try:
            address = int(row['address'], 16)
        except (KeyError, TypeError, ValueError):
            fail(f'{route}: malformed observed address for {row.get("site")}')
        if address == 0 or row.get('acquired') is not True or row.get('released') is not True:
            fail(f'{route}: allocation lifecycle/address is incomplete for {row.get("site")}')
        addresses.append(address)
        request = row['requested_bytes']
        klass = ((request + 15) // 16) * 16
        if reserve_vma and request <= 1024:
            if row.get('allocator') != 'own-64k-taco' or row.get('slab_class_bytes') != klass:
                fail(f'{route}: wrong small-allocation path or class for {row["site"]}')
        elif row.get('allocator') != 'malloc-or-calloc' or row.get('slab_class_bytes') is not None:
            fail(f'{route}: wrong direct-allocation path for {row["site"]}')
    if len(set(addresses)) != len(addresses):
        fail(f'{route}: two simultaneously live sites share a backing address')


def validate_stability(route, initial, stable):
    def compact(rows):
        return [(name, request, fields['len'], fields['capacity'], fields['width'])
                for name, request, fields in rows]
    if compact(initial) != compact(stable):
        fail(f'{route}: Len/Capacity/width changed between live barriers')


def malloc_events(path):
    try:
        lines = path.read_text().splitlines()
    except FileNotFoundError:
        return []
    events = []
    for line in lines:
        parts = line.split()
        if len(parts) == 4 and parts[0] in ('A', 'F', 'R', 'X'):
            try:
                events.append((parts[0], int(parts[1]), int(parts[2]), int(parts[3], 16)))
            except ValueError:
                fail(f'malformed malloc observer event: {line}')
    return events


def active_allocations(events):
    live = {}
    for kind, identity, size, pointer in events:
        if kind == 'A':
            live[identity] = (size, pointer)
        elif kind == 'F':
            live.pop(identity, None)
        elif kind == 'R' and identity in live:
            live[identity] = (size, pointer)
    return live


def read_until(proc, prefix, records):
    while True:
        line = proc.stdout.readline()
        if not line:
            fail(f'child exited before {prefix!r}; rc={proc.poll()} stderr={proc.stderr.read()}')
        records.append(line.rstrip('\n'))
        if line.startswith(prefix):
            return line.rstrip('\n')


def observe(worker, route, checked, preload, trace_path, limit_as_bytes=None):
    env = os.environ.copy()
    env.update({'ROUTE': route + '1', 'CHECKED': '1' if checked else '0'})
    env.update({'LD_PRELOAD': str(preload), 'ALLOC_TRACE': str(trace_path)})
    def apply_limit():
        if limit_as_bytes is not None:
            resource.setrlimit(resource.RLIMIT_AS, (limit_as_bytes, limit_as_bytes))
    proc = subprocess.Popen([str(worker)], env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, bufsize=1,
                            preexec_fn=apply_limit if limit_as_bytes is not None else None)
    records = []
    read_until(proc, 'BEFORE ', records)
    before = slab_snapshot(proc.pid)
    events_before = malloc_events(trace_path)
    ready = read_until(proc, 'READY ', records)
    expected_count = len(SITES[route])
    site_lines = [ready]
    while sum(line.startswith('SITE ') for line in site_lines) < expected_count:
        line = proc.stdout.readline()
        if not line:
            fail(f'child exited before initial site snapshot; rc={proc.poll()}')
        cooked = line.rstrip('\n')
        site_lines.append(cooked)
        records.append(cooked)
    snap_lines = []
    while sum(line.startswith('SNAP ') for line in snap_lines) < expected_count:
        line = proc.stdout.readline()
        if not line:
            fail(f'child exited before stable site snapshot; rc={proc.poll()}')
        cooked = line.rstrip('\n')
        snap_lines.append(cooked)
        records.append(cooked)
    live = slab_snapshot(proc.pid)
    events_live = malloc_events(trace_path)
    released_marker = read_until(proc, 'RELEASED ', records)
    released = slab_snapshot(proc.pid)
    events_released = malloc_events(trace_path)
    rc = proc.wait(timeout=5)
    stderr = proc.stderr.read()
    if rc != 0 or stderr:
        fail(f'child failed rc={rc} stderr={stderr}')

    def parse_sites(lines, kind):
        parsed = []
        for line in lines:
            if not line.startswith(kind + ' '):
                continue
            raw_name = line.split()[1]
            name = {'S.data': 'store.data', 'F.data': 'fast.data'}.get(raw_name, raw_name)
            fields = dict(part.split('=', 1) for part in line.split()[2:] if '=' in part)
            if not {'request_bytes', 'len', 'capacity', 'width'} <= set(fields):
                fail(f'missing size fields in {line}')
            parsed.append((name, int(fields['request_bytes']), fields))
        return parsed

    parsed_sites = parse_sites(site_lines, 'SITE')
    stable_sites = parse_sites(snap_lines, 'SNAP')
    validate_stability(route, parsed_sites, stable_sites)
    expected = dict(SITES[route])
    if {name: request for name, request, _ in parsed_sites} != expected:
        fail(f'{route}: Nexo site labels/requests differ from contract: {parsed_sites}')

    rows = []
    for name, request, fields in parsed_sites:
        klass = ((request + 15) // 16) * 16
        if live['reserve_vma_present'] and request <= 1024:
            address = allocation_address(before, live, klass)
            release_check(live, released, klass, address)
            allocator = 'own-64k-taco'
        else:
            prior_ids = set(active_allocations(events_before))
            active_now = active_allocations(events_live)
            allocations = [(identity, pointer) for identity, (size, pointer) in active_now.items()
                           if identity not in prior_ids and size == request]
            if len(allocations) != 1:
                fail(f'{name}: expected one live malloc/calloc allocation of {request} bytes, got {allocations}; '
                     f'prior_ids={sorted(prior_ids)} active_now={active_now}')
            identity, address = allocations[0]
            frees = [x for x in events_released[len(events_live):]
                     if x[0] == 'F' and x[1] == identity and x[3] == address and x[2] == request]
            if len(frees) != 1:
                fail(f'{name}: allocation {hex(address)} was not freed exactly once')
            allocator = 'malloc-or-calloc'
        rows.append({'site': name, 'requested_bytes': request,
                     'slab_class_bytes': klass if allocator == 'own-64k-taco' else None,
                     'address': hex(address), 'len': int(fields['len']),
                     'capacity': int(fields['capacity']), 'element_width': int(fields['width']),
                     'allocator': allocator, 'acquired': True, 'released': True})

    validate_site_rows(route, live['reserve_vma_present'], rows)

    negative_class = 3008
    negative_delta = (used_delta(before, live, negative_class) if live['reserve_vma_present']
                      else sum(x[0] == 'A' and x[2] == 3000
                               for x in events_live[len(events_before):]))
    return {
        'child_pid': proc.pid, 'route': route, 'family': 'checked' if checked else 'classic',
        'reserve_vma_present': live['reserve_vma_present'],
        'sites': rows,
        'calibration': {'positive': {'detected': bool(rows), 'events': ['acquire', 'release']},
                        'negative': {'request_bytes': 3000, 'delta': negative_delta,
                                     'detected': negative_delta != 0}},
        'transcript': records,
        'stable_sites': [{'site': name, 'requested_bytes': request,
                          'len': int(fields['len']), 'capacity': int(fields['capacity']),
                          'element_width': int(fields['width'])}
                         for name, request, fields in stable_sites],
        'live_allocations_before': before['slabs'],
        'live_allocations_after': live['slabs'],
        'live_allocations_released': released['slabs'],
        'malloc_events_before': events_before,
        'malloc_events_live': events_live,
        'malloc_events_released': events_released,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--route', choices=('D', 'S', 'F'), required=True)
    parser.add_argument('--checked', action='store_true')
    parser.add_argument('--preload', type=Path, required=True)
    parser.add_argument('--limit-as-bytes', type=int)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--stdout-output', type=Path)
    parser.add_argument('--stderr-output', type=Path)
    args = parser.parse_args()
    trace = args.output.resolve().with_suffix('.alloc')
    result = observe(args.worker.resolve(), args.route, args.checked,
                     args.preload.resolve(), trace, args.limit_as_bytes)
    if result['calibration']['negative']['detected']:
        fail('negative unrelated-size control was attributed')
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    if args.stdout_output:
        args.stdout_output.write_text('\n'.join(result['transcript']) + '\n')
    if args.stderr_output:
        args.stderr_output.write_text('')
    print(json.dumps({'child_pid': result['child_pid'], 'route': result['route'],
                      'family': result['family'], 'sites': len(result['sites']),
                      'reserve_vma_present': result['reserve_vma_present'],
                      'positive': 'passed', 'negative': 'passed'}, sort_keys=True))


if __name__ == '__main__':
    main()
