"""Revisar cada subida de RSS de O en D con mapas del mismo hijo y controles aparte."""
import argparse
from collections import Counter
import gc
import gzip
import json
import os
from pathlib import Path
import re
import sys
import tempfile

if not __debug__:
    raise SystemExit('Faltan aserciones')

BENCH = Path.cwd().resolve() / 'bench'
sys.path[:0] = [str(BENCH), str(BENCH / 'fileio')]
import check_correction_memory as init
import resident_io as rss
from common import ENV, digest, dump, load, sha
import measure
import verify_migration as v


def selection(report):
    measured = load(report / 'selection.json')
    assert measured == v.selection()
    detected = set()
    for name in ('alerts', 'again'):
        detected.update(entry[0] for entry in load(report / (name + '.json'))['rss'])
    # Las diez subidas históricas se reexaminan incluso si la pareja de D no subió.
    detected.update(entry[0] for entry in load(BENCH / 'migration/results-c/decision.json')['persistent_rss'])
    detected.update(k for k in measured if k.startswith(('inicio.', 'ram.')))
    return {k: measured[k] for k in sorted(detected)}


def schedule(specs):
    for r in range(4):
        for side in ('BA' if r % 2 else 'AB'):
            yield r, '-', side, 'main', 'empty'
    for r in range(2):
        for i, (key, spec) in enumerate(specs.items()):
            choices = ['classic', 'checked'] if spec['mode'] == 'init' else ['main']
            for side in ('BA' if (i+r) % 2 else 'AB'):
                for family in choices[::1 if not r else -1]:
                    for mode in ['idle', 'operation']:
                        yield r, key, side, family, mode


def request(report, key, side, family, mode):
    if mode == 'empty':
        return 'launch', ['empty'], '', None, False
    row = load(report / 'selection.json')[key]
    if family != 'main':
        args, expected = init.footprint.request(key[7:], row, 'idle' if mode == 'idle' else 'three')
        return 'constructor', args, expected, None, False
    if row['mode'] == 'example':
        trace = load(report / side / 'io.json')[key]
        if mode == 'idle':
            args = ['0', str(row['used']), str(row['made']), *trace['actions']]
            return 'control', args, f"{row['used']} {row['made']}", sha(bytes(row['made'])), False
        return 'example', ['gzip' if row['fmt'] == 2 else 'zlib', 'input', 'output'], trace['stdout'].strip(), row['output_sha'], False
    parts = [row['mode'], int(row['operation'] == 'c'), row['fmt'], row['level'], row['chunk'],
             row['repeat'], row['made'], 1 if mode == 'operation' else -1, 'nexo']
    fast = False
    if mode == 'idle':
        src = 0 if row['mode'] == 'file' else row['used'] // row['repeat']
        size = row['made']+1 if row['mode'] == 'pre' else row['chunk'] if row['mode'] in ('flow', 'file') else 0
        answer = [0, src, size, 0, 0, 0, 0, row['chunk'] if row['mode'] == 'file' else 0]
    else:
        probe = v.material()[row['output_sha']][0] if row['mode'] in ('own', 'pre') else 0
        answer = [1, *(row[k] for k in ('used', 'made', 'fnv', 'opens', 'copies', 'copied')), probe]
        fast = row['operation'] == 'c' and row['level'] == 1
    return ('worker', list(map(str, parts)), ' '.join(map(str, answer)),
            row['output_sha'] if row['mode'] == 'file' and mode == 'operation' else None, fast)


def programs(report, side, family, role):
    files = load(report / side / 'binaries.json')
    if family == 'main':
        prog = 'bin/' + rss.PROGRAMS[role]
    else:
        prog = family + '/worker'
        files.update(load(report / side / 'init-build.json'))
    return {'bin/launch': files['bin/launch'], prog: files[prog]}, prog


def collect_one(work, report, specs, entry, dest):
    r, key, side, family, mode = entry
    role, args, answer, _, fast = request(report, key, side, family, mode)
    expected, executable = programs(report, side, family, role)
    root = work / side
    assert all(digest(root / rel) == checksum for rel, checksum in expected.items())
    programs_actual = [root / 'bin/launch', root / executable]
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        if mode != 'empty':
            src = measure.source(work, root, key, specs[key])
            assert digest(src) == specs[key]['input_sha']
            os.link(src, folder / 'input')
        if role == 'constructor':
            needed = init.required(key[7:], 'idle' if mode == 'idle' else 'three', r == 0)
            missed = []
            for _ in range(4):
                item = init.capture(folder, programs_actual, args, answer, r == 0)
                if set(item['captures']) == needed:
                    return dict(item, incomplete=missed)
                assert set(item['captures']) < needed
                missed.append(item)
            dump(dest / 'unresolved.json', missed)
            raise AssertionError('Falta una captura de memoria')
        gc.disable()
        try:
            return dict(rss.acquire(folder, programs_actual, args, role, mode, fast), entry=list(entry))
        finally:
            gc.enable()


def inspect(report, entry, record):
    r, key, side, family, mode = entry
    role, args, answer, output, fast = request(report, key, side, family, mode)
    images, prog = programs(report, side, family, role)
    assert record['answer'] == answer and record['wait4'] > 0
    parent, pid = record['parent'], record['pid']
    assert parent != pid and min(parent, pid) > 0
    log = rss.complete(record['trace'])
    assert re.search(rf'^{parent}\s+wait4\({pid},', log, re.M)
    assert re.search(rf'^{parent}\s+.*WEXITSTATUS\(s\) == 0.*\)\s+= {pid}$', log, re.M)
    if role == 'constructor':
        assert 'mremap(' not in log and record['args'] == args
        required = init.required(key[7:], 'idle' if mode == 'idle' else 'three', r == 0)
        assert set(record['captures']) == required and len(record['incomplete']) < 4
        for miss in record['incomplete']:
            assert set(miss['captures']) < required and miss['answer'] == answer and miss['args'] == args
            for name in miss['captures']:
                init.summarize(miss, name)
        return [[*entry, stage, parent, pid, *init.summarize(record, stage)] for stage in sorted(required)]
    assert record['entry'] == list(entry) and record['output'] == output
    assert log.count('ru_maxrss=') == 1 and f"ru_maxrss={record['wait4']}," in log
    identities = record['identity']
    for label, path, actual in [('launcher', 'bin/launch', parent), ('child', prog, pid)]:
        item = identities[label]
        assert images[path] == item['exe']
        assert item['status']['Pid'] == item['status']['Tgid'] == actual
        assert item['argv'] == (['launch'] if label == 'launcher' else []) + [Path(prog).name, *args]
    assert identities['child']['status']['PPid'] == parent
    needed = {'exit'}
    if role in ('worker', 'example'):
        needed.add('release')
    if fast:
        needed.add('index')
    assert needed <= record['captures'].keys() <= needed | {'large'}
    return [[*entry, stage, parent, pid, *rss.summarize(record, stage, role)] for stage in sorted(record['captures'])]


def verify(report, dest, work):
    system = load(report / 'system.json')
    assert system['owner'] == 'D'
    assert (report / 'SHA256SUMS').read_text() == v.sums(report)
    specs = selection(report)
    plan = list(schedule(specs))
    records = []
    setup = dict(report=digest(report / 'SHA256SUMS'), specs=sorted(specs), env=ENV,
                 count=len(plan), tools={Path(t.__file__).name: digest(Path(t.__file__)) for t in
                    [rss, rss.pages, init, init.footprint, measure]}, options=[rss.SIMPLE, rss.NEXO, rss.LARGE,
                    init.SIMPLE, init.DETAILED])
    if work:
        dest.mkdir(parents=True, exist_ok=True)
        if not (dest / 'setup.json').exists():
            dump(dest / 'setup.json', setup)
    assert load(dest / 'setup.json') == setup and rss.FIELDS == init.FIELDS
    v.material()
    gc.collect()
    for index, entry in enumerate(plan):
        path = dest / f'{index:04d}.json.gz'
        if work and not path.exists():
            raw = collect_one(work, report, specs, entry, dest)
            path.write_bytes(gzip.compress(json.dumps(dict(record=raw, entry=entry),
                             separators=(',', ':'), sort_keys=True).encode(), mtime=0))
        data = json.loads(gzip.decompress(path.read_bytes()))
        assert data['entry'] == list(entry)
        records.extend(inspect(report, entry, data['record']))
        if work and index % 20 == 0:
            print(index+1, '/', len(plan), entry, flush=True)
    assert len(list(dest.glob('*.json.gz'))) == len(plan)
    text = v.csv_table('round key side family mode phase parent pid ' + ' '.join(rss.FIELDS), records)
    if work:
        (dest / 'pages.tsv').write_text(text)
        (dest / 'SHA256SUMS').write_text(v.sums(dest))
    assert (dest / 'pages.tsv').read_text() == text
    assert (dest / 'SHA256SUMS').read_text() == v.sums(dest)
    print(len(plan), 'hijos', Counter(r[5] for r in records))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--collect', type=Path)
    args = p.parse_args()
    verify(args.report.resolve(), args.out.resolve(), args.collect.resolve() if args.collect else None)
