"""Verificar los lotes registrados, las discrepancias y los datos previos al reloj."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
import sys

from common import (COMPILERS, DEFAULT, LARGE, MANIFEST, ROOT, digest, dump, load,
                    sha, sums)


def distance(raw, cursor):
    # Contar el historial por bloque, incluidos los almacenados. Leer hasta la
    # primera referencia imposible y exigir el mismo cursor, incluidos extras.
    from blockscan import Reader, LIT, DISTS
    from streams import LENGTH, LBITS, DIST, DBITS
    reader = Reader(raw)
    history = 0
    while reader.pos < 8 * len(raw):
        final, kind = reader.read(1), reader.read(2)
        if kind == 0:
            reader.read(-reader.pos % 8)
            size = reader.read(16)
            assert reader.read(16) == 65535 - size
            history += size
            reader.pos += 8 * size
        else:
            assert kind in (1, 2)
            lit, dist = (LIT, DISTS) if kind == 1 else reader.trees()
            while True:
                sym = reader.sym(lit)
                if sym == 256:
                    break
                if sym < 256:
                    history += 1
                    continue
                i = sym - 257
                length = LENGTH[i] + reader.read(LBITS[i])
                j = reader.sym(dist)
                d = DIST[j] + reader.read(DBITS[j])
                if d > history:
                    assert cursor == reader.pos <= len(raw) * 8
                    return dict(block=kind, cursor=cursor, distance=d, history=history, length=length)
                history += length
        assert not final
    raise AssertionError('Sin distancia inválida')


def explain(item):
    from differential import reserved_alias
    from matrix import Result
    from readers import python_read
    raw = bytes.fromhex(item['source'])
    op = item['op']
    _, kind, offset, bit, member, dictionary = item['status'].split()
    err = Result(kind.removeprefix('Kind.'), *map(int, (offset, bit, member, dictionary)))
    position = 8 * err.at + err.bit
    assert item['used'] == len(raw) and python_read(op, raw) is None
    if item['engine'] == 'oracle-rs':
        assert err.kind == 'InvalidDistance' and op == 1
        return dict(reason='history', **distance(raw, position))
    if item['engine'] == 'oracle':
        assert op == 5 and err.kind == 'InvalidHeader' and raw[3] & 224
        assert (err.at, err.bit, err.member) == (4, 0, 1)
        return dict(reason='flags', reserved=raw[3] & 224, cursor=position)
    assert item['engine'] == 'libdeflate' and err.kind == 'InvalidCode'
    # Los cambios de un solo bit y sus bytes se vuelven a verificar en el
    # ensayo original. Repetir aquí la validación estructural y de integridad.
    for start in [position - 8, position - 1]:
        if start < 0:
            continue
        for candidate in ([0xC5] if start == position - 8 else
                          [1 - (raw[start >> 3] >> (start % 8) & 1)]):
            corrected = bytearray(raw)
            width = position - start
            for i in range(width):
                byte, bitno = divmod(start + i, 8)
                bitval = (candidate >> (width - 1 - i)) & 1
                corrected[byte] = (corrected[byte] & ~(1 << bitno)) | (bitval << bitno)
            answer = python_read(op, bytes(corrected))
            if answer and [len(answer[1]), sha(answer[1])] == item['output']:
                reason = reserved_alias(op, raw, err, answer)
                return dict(reason=reason, cursor=position, changed_start=start)
    raise AssertionError((item['status'], position))


def oracle_records(path):
    for line in gzip.decompress(path.read_bytes()).splitlines():
        item = json.loads(line)
        binary = item.pop('binary')
        assert re.fullmatch('[0-9a-f]{64}', binary)
        yield item


def cross(side):
    proofs, batches = [], {}
    for key in ['matrix', 'writer', 'readers', 'pair', 'seed1', 'seed2']:
        records = list(oracle_records(side / 'cross' / (key + '.jsonl.gz')))
        stream = [r for r in records if r['tool'] == 'stream']
        batches[key] = records
        assert stream and all(x['input'][0] > 0 for x in stream)
        for row in stream:
            size = 0
            for line in row['lines'].splitlines():
                tag, *fields = line.split()
                if tag == 'ok':
                    used, n = map(int, fields)
                    assert used >= 0 and n >= 0
                    size += n
                else:
                    assert tag == 'err' and len(fields) == 5 and fields[0].startswith('Kind.')
                    offset, bit, member, number = map(int, fields[1:])
                    assert min(offset, member) >= 0 and 0 <= bit <= 7 and 0 <= number < 2**32
                    assert not number or fields[0] == 'Kind.DictionaryRequired'
            assert size == row['output'][0]
        if key.startswith('seed'):
            differences = []
            for record in records:
                for item in record.get('divergences', []):
                    reason = explain(dict(item, engine=record['engine']))
                    differences.append(dict(reason, source=sha(bytes.fromhex(item['source'])),
                                            engine=record['engine'], status=item['status']))
            expected = {'oracle': 1, 'oracle-rs': 62 if key == 'seed1' else 75,
                        'libdeflate': 1 if key == 'seed1' else 5}
            assert Counter(x['engine'] for x in differences) == expected
            proofs.append(differences)
    # La primera operación de paired.py son los cortes dobles de IDAT.
    assert batches['pair'][0]['lines'] == 'ok 14 6\n' * 90
    assert batches['pair'][1:] == sum((batches[k] for k in
                                      ['matrix', 'readers', 'writer', 'seed1', 'seed2']), [])
    return proofs, batches


def memory(folder):
    def rows(path):
        with path.open() as stream:
            return list(csv.reader(stream, delimiter='\t'))[1:]
    captured = rows(folder / 'capacity.tsv')
    long = [r for r in rows(folder / 'addresses.tsv') if r[3] != '1']
    short = [r for r in rows(folder / 'addresses.tsv') if r[3] == '1']
    historic = rows(ROOT / 'bench/init/results/capacity.tsv')
    assert sorted(captured) == sorted(r for r in historic if r[0] != 'base')
    assert len(long) == 24 and sum(int(r[5]) for r in long) == 1206162
    assert sum(int(r[4]) for r in long) == 88
    for x, y in zip(captured, long, strict=True):
        assert x[:-1] == y[:6] + y[7:] and y[6] == '0'
    for group in ['classic', 'checked']:
        edge = [r for r in short if r[0] == group]
        assert len(edge) == 6 and [sum(int(r[k]) for r in edge) for k in [4, 5, 6]] == [22, 38, 15]
        assert {(r[1], r[2]) for r in edge} == {(s, t) for s in 'DSF' for t in ['ok', 'reject']}
    pressure = rows(folder / 'compat/pressure.tsv')
    assert len(pressure) == 44 and sum(r[-1] == '101' for r in pressure) == 22
    assert sum(int(r[7]) for r in pressure if r[0] == 'checked') == 136 + 88
    assert sum(int(r[6]) for r in pressure if r[0] == 'checked') == 88
    extra = load(folder / 'extra.json')
    assert len(extra['cases']) == 48 and len(extra['routes']) == 48
    assert [sum(r[k] for r in extra['cases']) for k in ['denied', 'freed', 'recovered']] == [144, 243, 48]
    assert all(r['calls'] == (31 if r['invalid'] else 32) for r in extra['routes'])
    limits = load(folder / 'limits.json')
    assert limits['rlimit_as'] == 128 << 20 and limits['results'][:6] == limits['results'][6:]
    for i, row in enumerate(limits['results'][:6]):
        output, delta, calls, used, made, status, *detail = row.split()
        assert output == ('true' if i % 2 else 'false') and int(delta) == i // 2 - 1 and int(calls) > 0
        if int(delta) <= 0:
            assert status == 'Status.End'
            if i % 2:
                assert int(made) == (1 << 28) + int(delta)
            else:
                assert int(used) == (1 << 26) + int(delta) and int(made) == int(used) - 2048 * 5
        else:
            assert status == ('Kind.OutputLimit' if i % 2 else 'Kind.InputLimit')
            assert detail == (['260917', '5', '0'] if i % 2 else ['67108864', '0', '0'])


def inputs(report, name, folder):
    site = load(folder / 'compiler.json')
    assert (site['tree_revision'], site['sha256']) == COMPILERS[name]
    assert site['cli'] == dict(version='0.9.0', dirty=False, revision=site['tree_revision'])
    origin = load(folder / 'sources.json')
    assert len(origin) == 175 and sha(sums(origin).encode()) == MANIFEST
    for path in ['bench/results/cases.json', 'bench/init/results/cases.json', 'bench/nexo/nexo.lock',
                 'bench/init/worker.n.in', 'tests/stream/nexo.lock', 'examples/consumer/nexo.lock']:
        assert digest(ROOT / path) == origin[path]
    init = load(folder / 'init.json')
    assert init == load(ROOT / 'bench/init/results/cases.json')
    builds = load(folder / 'init-build.json')
    original = (ROOT / 'bench/init/worker.n.in').read_bytes()
    for family in ('classic', 'checked'):
        code = original if family == 'classic' else original.replace(b'compression.New', b'compression.TryNew')
        assert builds[family + '/Nexo.Compression/bench/nexo/main.n'] == sha(code)
    assets = load(report / 'assets.json')
    assert assets['corpus'] == load(ROOT / 'bench/results/corpus.json')
    historical = load(ROOT / 'bench/results/cases.json')
    expected = {key: dict(row, limits=DEFAULT if row['mode'] == 'own' else LARGE)
                for key, row in historical.items() if row['engine'] == 'nexo'}
    assert len(expected) == 425 and load(folder / 'cases.json') == expected
    traces, captures = load(folder / 'io.json'), load(folder / 'captures.json')
    assert len(traces) == 31 and captures.keys() == expected.keys()
    for key, row in expected.items():
        mode = row['mode']
        source = row['data'][0] if row['phase'] == 'ram' else row['data']
        if row['operation'] == 'd':
            source += '.' + ('raw', 'zlib', 'gzip')[row['fmt']] + '.' + row['variant']
        assert assets['sources'][source] == row['input_sha']
        elapsed, count, used, made, fnv, opened, copies, copied, probe, rss = captures[key]
        assert elapsed > 0 and count == 1 and rss > 0
        assert [used, made, fnv] == [row[k] for k in ['used', 'made', 'fnv']]
        if mode == 'flow':
            assert opened > 0 and 0 <= copies < opened and not probe
            assert made == copied + row['chunk'] * (opened - 1 - copies)
        else:
            assert [opened, copies, copied] == [row[k] for k in ['opens', 'copies', 'copied']]
        if mode == 'file':
            trace = traces[key]
            actions = trace['actions']
            assert trace['opens'] == opened and not probe
            writes = [int(a[1:]) for a in actions if a[0] == 'w']
            assert sum(int(a[1:]) for a in actions if a[0] == 'r') == used
            assert sum(writes) == made and opened == 2 + len(writes)
            assert copies == sum(w < 65536 for w in writes)
            assert copied == sum(w for w in writes if w < 65536)
    return expected


def inspect(report, full=False):
    left, right = report / 'A', report / 'B'
    for key in ['sources.json', 'cases.json', 'io.json', 'capacity.tsv', 'addresses.tsv', 'init.json']:
        assert digest(left / key) == digest(right / key), key
    for name in 'AB':
        folder = report / name
        expected = inputs(report, name, folder)
        if full:
            memory(folder)
            assert not any(row['rc'] for row in load(folder / 'routine/log.json'))
            assert load(folder / 'probes/idat.json')['results'] == {
                'AdlerMismatch': 720, 'InputLimit': 720, 'TrailingData': 360, 'ok': 1080}
            for test in ['arithmetic', 'trace']:
                a, b = [load(folder / 'probes' / f'{test}-{engine}.json') for engine in ('interp', 'native')]
                assert a['rc'] == b['rc'] == 0 and a['stdout'] == b['stdout']
            files = load(folder / 'files.json')
            assert len(files) == 33
            for prefix in ['native-after-close-', 'interp-after-close-', 'strace-close-']:
                for k in [1, 2, 3]:
                    observation = files[prefix + str(k)]
                    error = name == 'B' and k < 3
                    assert observation['rc'] == int(error)
                    assert observation['output'] == (None if error else sha(b'A'))
                    assert observation['part'] == (sha(b'') if error and k == 1 else None)
    if full:
        for key in ['arithmetic.gz', 'actual.gz', 'jobs.gz', 'steps.gz']:
            assert digest(left / 'probes' / key) == digest(right / 'probes' / key)
        sys.path.insert(0, str(ROOT / 'tests'))
        proofs, batches = cross(left)
        assert (proofs, batches) == cross(right)
        return proofs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    p.add_argument('--partial', action='store_true')
    p.add_argument('--write', action='store_true')
    args = p.parse_args()
    proofs = inspect(args.report, not args.partial)
    if not args.partial:
        path = args.report / 'divergences.json'
        if args.write:
            dump(path, proofs)
        assert load(path) == proofs
    print('Comprobados los controles previos', 'parciales' if args.partial else 'completos')


if __name__ == '__main__':
    main()
