"""Reproducir las concesiones y bajas desde las trazas, sin reservar memoria del códec."""
from collections import deque
import csv
import gzip
import json
import re
import sys

from common import ROOT, load, sha

sys.path.insert(0, str(ROOT / 'tests/init'))
import pressure as p
sys.path.pop(0)


def traces(folder, family, expected):
    data = json.loads(gzip.decompress((folder / 'traces' / (family + '.json.gz')).read_bytes()))
    assert {k: sha(v.encode()) for k, v in data.items()} == expected
    assert all(v and '/workspace/' not in v for v in data.values())
    return data


def events(data, program, mode, limit):
    key = f'{program}-{mode}-{limit}.trace'
    rows = deque(p.events(data.pop(key).splitlines()))
    return rows, p.take(rows, 'map', p.HELD)


def calibration(data, program, floor):
    assert floor % 4 == 0 and 40960 < floor <= 65536
    rejected = data.pop(f'{program}-hold-{floor - 4}.trace')
    assert next(p.events(rejected.splitlines())) == ('deny', p.HELD, None)
    p.finish(*events(data, program, 'hold', floor))
    rows, held = events(data, program, 'probe', floor)
    p.rejected(rows, 44, 4)
    p.finish(rows, held)


def regular(folder):
    data = traces(folder, 'pressure', load(folder / 'compat/traces.json'))
    lines = load(folder / 'compat/log.json')[1]['stdout']
    ids = re.findall(r'^(base|classic|checked) ([0-9a-f]{64}) mínimo (\d+) KiB$', lines, re.M)
    assert [row[0] for row in ids] == ['base', 'classic', 'checked']
    rows = []
    for program, _, limit in ids:
        floor = int(limit)
        calibration(data, program, floor)
        recover = program == 'checked'
        for state, sizes in p.SIZES.items():
            for mode in ('o', 'z', 'm', 'c') if recover else ('',):
                stream, held = events(data, program, state + mode, 65536)
                p.release(stream, p.acquire(stream, (p.CLIENT if mode == 'c' else []) + sizes))
                p.finish(stream, held)
            if recover:
                for i in range(5):
                    p.finish(*events(data, program, state + str(i), floor))
            for mode in ('!', '+') if recover else ('',):
                for i, size in enumerate(sizes):
                    prefix = (p.CLIENT if mode == '+' else []) + sizes[:i]
                    limit = floor + sum(prefix)
                    stream, held = events(data, program, state + mode, limit)
                    count = 4 if recover else 1
                    for _ in range(count):
                        owned = p.acquire(stream, prefix)
                        p.rejected(stream, size, 4 if recover else 2)
                        if recover:
                            p.release(stream, owned)
                    if recover:
                        p.finish(stream, held, sizes)
                    else:
                        assert not stream
                    rows.append([program, state, int(mode == '+'), i + 1, limit, size, count,
                                 len(prefix) * count if recover else '-', 0 if recover else 101])
    with (folder / 'compat/pressure.tsv').open() as stream:
        assert list(csv.reader(stream, delimiter='\t'))[1:] == [list(map(str, row)) for row in rows]
    assert len(rows) == 44 and not data


def extra(folder):
    report = load(folder / 'extra.json')
    data = traces(folder, 'extra', report['traces'])
    floor = report['minimum_KiB']
    calibration(data, 'extra', floor)
    matrix = []
    cases = []
    for state in 'DWSF':
        sizes = p.SIZES['D' if state == 'W' else state]
        for fmt in '012':
            route = state + fmt
            for mode in 'cCtT':
                negative = mode.isupper()
                stream, held = events(data, 'extra', route + mode, floor if negative else 65536)
                if not negative:
                    for _ in range(32):
                        p.release(stream, p.acquire(stream, sizes))
                p.finish(stream, held)
                matrix.append(dict(name=route + mode, invalid=negative, calls=31 if negative else 32,
                                   allocations=0 if negative else 32 * len(sizes)))
            stream, held = events(data, 'extra', route + '+', 65536)
            client = p.acquire(stream, [68])
            for _ in range(3):
                p.release(stream, p.acquire(stream, sizes))
            p.release(stream, client)
            p.finish(stream, held)
            for i, size in enumerate(sizes):
                limit = floor + 68 + sum(sizes[:i])
                stream, held = events(data, 'extra', route + '!', limit)
                client = p.acquire(stream, [68])
                for _ in range(3):
                    owned = p.acquire(stream, sizes[:i])
                    p.rejected(stream, size, 4)
                    p.release(stream, owned)
                p.release(stream, client)
                p.finish(stream, held, sizes)
                cases.append(dict(route=route, position=i + 1, size_KiB=size, limit_KiB=limit,
                                  denied=3, freed=3 * i, recovered=1))
    assert len(matrix) == 48 and matrix == report['routes']
    assert len(cases) == 48 and cases == report['cases'] and not data


def three(folder, family, expected):
    data = traces(folder, family, expected)
    assert len(data) == 9
    for state, sizes in p.SIZES.items():
        for task in ['create', 'empty', 'P']:
            value = data.pop(f'{family}/{state}-{task}.trace')
            records = []
            for line in value.splitlines():
                if m := re.search(r'mmap\(NULL, (\d+), .*?\)\s+= (0x\w+)$', line):
                    records.append((int(m[1]), m[2]))
                elif m := re.search(r'munmap\((0x\w+), (\d+)\)\s+= 0$', line):
                    records.append((-int(m[2]), m[1]))
                else:
                    records.append((0, ''))
            seq = [size * 1024 for size in sizes]
            order = (seq + [-s for s in reversed(seq)]) * 3
            all_sizes = [s for s, addr in records]
            start, = [i for i in range(len(records)) if all_sizes[i:i + len(order)] == order]
            n = len(seq)
            for i in range(start, start + len(order), n * 2):
                addresses = [addr for _, addr in records[i:i + n]]
                assert len(set(addresses)) == n
                assert addresses[::-1] == [addr for _, addr in records[i + n:i + 2 * n]]
    assert not data
