"""Reconstruir la matriz y cada ordinal sin importar ni invocar el recolector."""
from argparse import ArgumentParser
import gzip
import json
from pathlib import Path

from attempt_proof import assess, encode, exact, p, seal, v
from baseline_completion import SOURCE, start


def events(stream):
    prior = None
    for line in stream:
        row = json.loads(line)
        assert line == encode(row) + b'\n' and set(row) == {'event', 'previous', 'sha256'}
        assert row['previous'] == prior
        prior = v.sha(encode({'event': row['event'], 'previous': prior}))
        assert row['sha256'] == prior
        yield row['event']


def take(feed, kind):
    record = next(feed, None)
    if record is None or record.get('kind') != kind:
        raise ValueError('Falta el suceso esperado ' + kind)
    return record


def history(feed, base):
    exact(take(feed, 'header'), dict(kind='header', data=base.header))
    index, ordinal = 0, 1
    for prior in base.prior:
        actual = take(feed, 'archive')
        exact(actual, dict(kind='archive', data=prior))
        exact([prior['index'], prior['ordinal'], prior['entry']], [index, ordinal, base.jobs[index]])
        if prior['kind'] == 'interrupted':
            assert index in (113, 117, 191) and ordinal == 1
            ordinal += 1
        else:
            assert prior['kind'] == 'accepted' and prior['record'] == seal(base.previous[index])
            index, ordinal = index + 1, 1
    assert (index, ordinal, len(base.prior)) == ((191, 2, 194) if base.owner == 'C' else (0, 1, 0))
    group = base.previous[20 * (index // 20):]
    exact(take(feed, 'boundary'), dict(kind='boundary', index=index, ordinal=ordinal,
                                     prefix=[seal(item) for item in group]))
    return index, ordinal, [seal(item) for item in group]


def trial(feed, base, index, ordinal, prefix, raw=None):
    assert 1 <= ordinal <= 4 and len(prefix) == index % 20
    entry = base.jobs[index]
    role, _, source, fast = p.mode_info(base.root, entry)
    exact(take(feed, 'start'), dict(kind='start', index=index, ordinal=ordinal, entry=entry,
                                    input=source, prefix=prefix))
    row = take(feed, 'result')
    assert set(row) == {'kind', 'data'}
    body = row['data']
    record = body['record']
    name = f'{index:04d}-{ordinal}'
    missing = assess(base.root, base.setup, entry, body, None if raw is None else raw / name)
    # Derivar la decisión de las capturas. No tomarla del suceso escrito por quien lanzó el hijo.
    required = ['exit']
    if role in ('worker', 'example'):
        required.append('release')
    if fast:
        required.append('index')
    absent = [name for name in required if name not in record['captures']]
    exact(absent, missing)
    if absent:
        assert body['error'] is not None and ordinal < 4
        exact(take(feed, 'retry'), dict(kind='retry', missing=absent, prefix=prefix))
        return None
    assert body['error'] is None
    updated = prefix + [seal(record)]
    exact(take(feed, 'accept'), dict(kind='accept', prefix=updated))
    return record


def compare_block(path, number, expected):
    name = f'batch-{number:03d}.json.gz'
    actual = path / name
    assert not actual.is_symlink() and actual.is_file()
    block = json.loads(gzip.decompress(actual.read_bytes()))
    exact(block, expected)


def audit(base, matrix, journal, raw=None):
    assert set(journal.iterdir()) == {journal / 'events.jsonl.gz', journal / 'SHA256SUMS'}
    assert (journal / 'SHA256SUMS').read_text() == v.sums(journal)
    expected = {'setup.json', 'SHA256SUMS', 'pages.tsv'} | {f'batch-{i:03d}.json.gz' for i in range(81)}
    assert {path.name for path in matrix.iterdir()} == expected
    assert not any(path.is_symlink() for root in (matrix, journal) for path in root.iterdir())
    exact(v.read(matrix / 'setup.json'), base.setup)
    p.verify(base.folder, matrix, base.owner)
    assert len(base.jobs) == 1604
    with gzip.open(journal / 'events.jsonl.gz', 'rb') as stream:
        feed = events(stream)
        index, ordinal, prefix = history(feed, base)
        for number in range(index // 20):
            filename = f'batch-{number:03d}.json.gz'
            assert (matrix / filename).read_bytes() == (SOURCE / filename).read_bytes()
            compare_block(matrix, number, base.previous[number * 20:(number + 1) * 20])
        block = base.previous[20 * (index // 20):]
        attempts = len(base.prior)
        names = set()
        while index < len(base.jobs):
            name = f'{index:04d}-{ordinal}'
            assert name not in names
            names.add(name)
            result = trial(feed, base, index, ordinal, prefix, raw)
            attempts += 1
            if result is None:
                ordinal += 1
                continue
            block.append(result)
            prefix.append(seal(result))
            index += 1
            ordinal = 1
            if index % 20 == 0 or index == 1604:
                assert len(block) == (4 if index == 1604 else 20)
                compare_block(matrix, (index - 1) // 20, block)
                prefix, block = [], []
        if raw is not None:
            assert {path.name for path in raw.iterdir()} == names
            assert all(path.is_dir() and not path.is_symlink() for path in raw.iterdir())
        exact(take(feed, 'closed'), dict(kind='closed', attempts=attempts, accepted=index,
                                         matrix=v.digest(matrix / 'SHA256SUMS')))
        assert next(feed, None) is None
        assert not block and index == 1604
    print('Matriz y registro concordantes', base.owner, index, 'hijos válidos,',
          attempts, 'intentos y', attempts - index, 'interrupciones. Grupos', 81)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('matrix', type=Path)
    parser.add_argument('journal', type=Path)
    parser.add_argument('--owner', required=True, choices=('C', 'D'))
    parser.add_argument('--method', required=True)
    parser.add_argument('--private', type=Path, help='raíz privada de la preparación de este revisor')
    args = parser.parse_args()
    info = v.read(args.matrix / 'setup.json')
    old = args.private / 'memory-private' if args.private and args.owner == 'C' else None
    origin = start(args.folder.resolve(strict=True), args.owner, info['cpu'], args.method, raw=old)
    channels = args.private / 'continuation/private' if args.private else None
    audit(origin, args.matrix, args.journal, channels)
