"""Controles sin reloj sobre planificación, réplicas, acumuladores y huellas."""
from pathlib import Path
import sys

from common import load
from measure import (SIDES, INIT, SEEDS, alerts, chain, execute, plan, probe_bytes, repeat_keys, select,
                     timetable)


def main():
    work = Path(sys.argv[1]).resolve()
    report = work / 'report'
    selected = plan(report)
    for owner, seed in SEEDS.items():
        sequences = [list(timetable(selected, selected.keys(), seed, n)) for n in [0, 1]]
        assert all(len(sequence) == 18 * 106 for sequence in sequences)
        for key, meta in selected.items():
            for sequence in sequences:
                appearances = [p for r, k, p in sequence if r >= 2 and key == k]
                assert len(appearances) == 16
                assert sorted(appearances[0]) == sorted(appearances[1])
                for family in INIT if key.startswith('inicio.') else ('main',):
                    assert all(sum(items.index((family, side)) % 2 for items in appearances) == 8
                               for side in SIDES)
            for name in SIDES:
                side = work / name
                select(work, side, key, meta)
                mode = meta['mode']
                launch = side / 'bin/launch'
                if mode == 'example':
                    params = load(report / name / 'io.json')[key]
                    cmd = [launch, side / 'bin/control', int(meta['opens'] == 2), meta['used'],
                           meta['made'], *params['actions']]
                    used, made, rss = map(int, execute(side, *cmd).split())
                    assert [used, made] == [meta['used'], meta['made']] and rss > 0
                    output = side / 'current/output'
                    assert output.read_bytes() == bytes(made)
                    output.unlink()
                elif mode == 'init':
                    for family in INIT:
                        args = [side / family / 'worker', *key.split('.')[1].split('-'), -1,
                                meta['made'], meta['fnv']]
                        reply = list(map(int, execute(side, launch, *args).split()))
                        assert reply[:-1] == [0, 0, meta['used'], 0 if key.endswith('create') else 4096, 0, 0, 0]
                        assert reply[-1] > 0
                else:
                    args = [side / 'bin/nexo-worker', mode, int(meta['operation'] == 'c'),
                            meta['fmt'], meta['level'], meta['chunk'], meta['repeat'], meta['made'], -1, 'nexo']
                    reply = list(map(int, execute(side, launch, *args).split()))
                    assert reply[0:2] == [0, 0] and reply[-1] > 0
                    assert reply[2] == (0 if mode == 'file' else meta['used'] // meta['repeat'])
                    assert reply[3] == (meta['made'] + 1 if mode == 'pre' else
                                        meta['chunk'] if mode in ('flow', 'file') else 0)
                    assert reply[-2] == (meta['chunk'] if mode == 'file' else 0)
        rows = []
        for r, key, group in sequences[0]:
            for family, side in group:
                ns = 250000000 if side == 'A' else 275000000
                rows.append(dict(round=r, family=family, side=side, ns=ns, calls=10, key=key, rss=1024))
        assert alerts(rows) == dict(time=[], rss=[])
        for row in rows:
            if row['key'] == 'inicio.D-P' and row['family'] == 'classic' and row['side'] == 'B':
                row['ns'] += 1
            if row['key'] == 'ram.c.gzip.Z128.-.nexo.0' and row['side'] == 'B':
                row['rss'] += 4
        result = alerts(rows)
        assert len(result['time']) == 1 and len(result['rss']) == 2
        assert repeat_keys(result) == {'inicio.D-P', 'ram.c.gzip.Z8.-.nexo.0', 'ram.c.gzip.Z128.-.nexo.0'}
        assert chain('1', rows[0]) != chain('1', dict(rows[0], rss=0))
    assert probe_bytes(b'\x00\x01\xff', 6) == 512 and probe_bytes(b'\x00\x01\xff', 5) == 257
    print('Dos semillas, órdenes, umbrales exactos, control de memoria y del lanzador sin lotes de tiempo')


if __name__ == '__main__':
    main()
