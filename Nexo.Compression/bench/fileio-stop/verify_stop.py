"""Reproducir la parada de C fuera de línea. El índice 447 debe seguir rechazado."""
from argparse import ArgumentParser
from collections import Counter
import gzip
from pathlib import Path
import re
import shutil
import sys
import tempfile
import traceback

sys.path.insert(0, str(Path.cwd() / 'bench/fileio-continuation'))
from attempt_proof import CHANNELS, assess, exact, p, seal, v
from baseline_completion import SOURCE, start
import verify_completion as audit

HERE = Path(__file__).resolve().parent
ROOT = HERE / 'partial-c'
PRIMARY = HERE.parent / 'fileio/results-c'
METHOD = '90115bfb90528729baa91073d8341ed115c8d841'
STOP = 'f149404b2ac797388590a1ab3f5cd32d000f11d9'
FAIL = "assert key == 'memoria.c.raw.R.-.nexo.1' and key not in historical()"
KEY = 'memoria.c.raw.L.-.nexo.1'


def reject(action, function='verify_index', line=FAIL):
    try:
        action()
    except AssertionError as exc:
        final = traceback.extract_tb(exc.__traceback__)[-1]
        assert Path(final.filename).resolve() == Path(p.__file__).resolve()
        assert final.name == function and final.line == line
    else:
        raise RuntimeError('No se reprodujo el rechazo original')


def provenance():
    manifest = ROOT / 'SHA256SUMS'
    assert v.digest(manifest) == '22cb433fb4840727ddaed3481f49d4abf12c10b09a83d7dd3c19517090bbfd5c'
    assert manifest.read_bytes() == v.show(STOP, 'bench/fileio-stop/partial-c/SHA256SUMS')
    assert manifest.read_text() == v.sums(ROOT)
    assert len(p.tree(ROOT)) == 39
    for record in ('channels', 'negative', 'preflight', 'public', 'published', 'collect'):
        assert (ROOT / (record + '-1.rc')).read_text() == ('1\n' if record == 'collect' else '0\n')
    assert FAIL in (ROOT / 'collect-1.txt').read_text()
    assert v.digest(ROOT / 'journal/events.jsonl.gz') == (
        '372b4bf014a8803268ad34b97a5375b6ad3d4402ebd801ea07e50c9de1281a0d')


def trace_facts(data):
    """Describir únicamente las direcciones observadas en 447. No sustituye a verify_index."""
    exact([data['parent'], data['pid'], data['wait4']], [619272, 619277, 2972])
    assert data['answer'] == '1 1081344 329048 1647421835 0 0 0 50'
    assert data['trace'] == (ROOT / '447.trace').read_text()
    trace = p.complete(data['trace'])
    tid = 619286
    captures = data['captures']
    assert set(captures) == {'exit', 'index', 'large', 'release'}
    for stage in ('exit', 'large', 'release'):
        p.summarize(data, stage, 'worker')
    reject(lambda: p.summarize(data, 'index', 'worker'))
    index = captures['index']
    assert index['tid'] == tid and index['syscall'][:3] == ['11', '0x7ef08cb95000', '0x81000']
    assert index['status']['Pid'] == index['status']['Tgid'] == 619277
    assert index['status']['PPid'] == 619272 and index['status']['Threads'] == 2
    assert [captures[s]['status']['VmHWM'] for s in ('index', 'release', 'exit')] == [3096, 2972, 2972]
    region, = (m for m in index['maps'] if m['contains_index'])
    assert region['name'] == 'anonymous' and region['Size'] == region['Rss'] == 1576
    other, = (m for m in index['maps'] if m['name'] == 'anonymous' and m['Size'] == 516)
    assert other['Rss'] == 324 and not other['contains_index']
    lines = [row.split(' ', 1)[1] for row in trace.splitlines() if row.startswith(str(tid) + ' ')]
    selected = [re.sub(r'\s+= ', ' = ', row) for row in lines if
                re.match(r'mmap\(NULL, (1085440|135168|528384),|mremap\(|munmap\(0x\w+, (1085440|135168|528384)\)', row)]
    assert trace.count('mremap(') == 2
    incoming = '0x7ef08cc16000'
    tokens = '0x7f009cf29000'
    table = '0x7ef08cb95000'
    out = ['0x7ef08cb74000', '0x7ef08cb33000', '0x7ef08cab2000']
    lengths = [135168, 266240, 528384]
    acquired = [(incoming, 1085440), (tokens, 135168), (table, 528384), (out[0], lengths[0])]
    released = [(table, 528384), (tokens, 135168), (out[-1], lengths[-1]), (incoming, 1085440)]
    expected = [f'mmap(NULL, {size}, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS, -1, 0) = {address}'
                for address, size in acquired]
    expected += [f'mremap({out[k]}, {lengths[k]}, {lengths[k+1]}, MREMAP_MAYMOVE) = {out[k+1]}'
                 for k in range(2)]
    expected += [f'munmap({address}, {size}) = 0 (DELAYED)' for address, size in released]
    assert selected == expected
    assert int(table, 16) + 528384 == int(incoming, 16)
    for address, size in zip(out, lengths, strict=True):
        left = int(address, 16)
        for fixed, length in acquired[:3]:
            right = int(fixed, 16)
            assert left + size <= right or right + length <= left
    print('447 conserva cuatro fases y dos mremap separados de la dirección del índice. Rechazo reproducido.')


def terminal(base, feed, prefix, raw):
    launch = audit.take(feed, 'start')
    answer = audit.take(feed, 'result')
    stop = audit.take(feed, 'stop')
    assert next(feed, None) is None
    exact(v.read(ROOT / '447.json'), dict(start=launch, result=answer, stop=stop))
    entry = base.jobs[447]
    assert entry == (0, KEY, 'O', 'operation') and KEY not in p.historical()
    exact(launch, dict(kind='start', index=447, ordinal=1, entry=entry,
                       prefix=prefix, input=p.c.selection()[KEY]['input_sha']))
    exact(stop, dict(kind='stop', index=447, ordinal=1, prefix=prefix, cause='AssertionError',
                     private=stop['private']))
    body = answer['data']
    assert body['status'] == 0 and body['error'] is None and not body['stderr']
    assert body['record']['output'] is None and body['part'] is False
    assert body['private'] == {k: stop['private'][k] for k in CHANNELS}
    assert stop['private']['trace'] == stop['private']['directory/trace']
    assert stop['private']['directory/input'] == launch['input']
    reject(lambda: audit.trial(iter([launch, answer, stop]), base, 447, 1, prefix))
    reject(lambda: p.examine(base.root, base.setup, entry, body['record']))
    reject(lambda: assess(base.root, base.setup, entry, body, None))
    if raw is not None:
        private = raw / '0447-1'
        assert p.tree(private) == stop['private']
        assert FAIL in (private / 'exception.txt').read_text()
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp)
            for key in CHANNELS:
                shutil.copyfile(private / key, copy / key)
            reject(lambda: assess(base.root, base.setup, entry, body, copy))
    trace_facts(body['record'])


def verify(work):
    provenance()
    base = start(PRIMARY, 'C', 4, METHOD, raw=work / 'memory-private' if work else None)
    raw = work / 'continuation/private' if work else None
    matrix = ROOT / 'matrix'
    exact(v.read(matrix / 'setup.json'), base.setup)
    assert len(list(matrix.glob('batch-*.json.gz'))) == 22
    reject(lambda: p.verify(PRIMARY, matrix, 'C'), 'verify', 'assert len(paths) == (len(entries) + 19) // 20')
    for number in range(9):
        name = f'batch-{number:03d}.json.gz'
        assert (matrix / name).read_bytes() == (SOURCE / name).read_bytes()
    if work:
        for folder in ['matrix', 'journal']:
            assert p.tree(work / 'continuation' / folder) == p.tree(ROOT / folder)
    with gzip.open(ROOT / 'journal/events.jsonl.gz', 'rb') as stream:
        feed = audit.events(stream)
        index, attempt, prefix = audit.history(feed, base)
        assert (index, attempt, len(prefix)) == (191, 2, 11)
        group = base.previous[180:]
        new, names, moved = Counter(), set(), []
        while index < 447:
            names.add(f'{index:04d}-{attempt}')
            record = audit.trial(feed, base, index, attempt, prefix, raw)
            if record is None:
                assert (index, attempt) == (281, 1)
                attempt += 1
                continue
            new[attempt] += 1
            if 'mremap(' in record['trace']:
                moved.append(record['entry'])
            group.append(record)
            prefix.append(seal(record))
            index, attempt = index + 1, 1
            if index % 20 == 0:
                audit.compare_block(matrix, index // 20 - 1, group)
                group, prefix = [], []
        assert new == {1: 254, 2: 2} and len(names) == 257
        assert len(group) == len(prefix) == 7
        assert moved == [[0, 'memoria.c.raw.L.-.nexo.0', b, 'operation'] for b in 'WVKO']
        if raw:
            assert {entry.name for entry in raw.iterdir()} == names | {'0447-1'}
        terminal(base, feed, prefix, raw)
    print('452 intentos, 447 aceptados, cuatro incompletos y una lectura rechazada. Sin reanudación.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, help='preparación privada y canales originales de C')
    args = parser.parse_args()
    verify(args.work.resolve(strict=True) if args.work else None)
