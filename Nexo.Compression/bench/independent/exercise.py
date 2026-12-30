"""Pruebas de D en una copia preparada de O o de K, antes de los cronómetros."""
import argparse
import ast
from collections import Counter
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import struct
import zlib
import sys
import tempfile

if not __debug__:
    raise SystemExit('Sin aserciones no se puede comprobar la campaña.')

HERE = Path(__file__).resolve().parent
MIGRATION = (Path.cwd() / 'bench/migration').resolve()
sys.path.insert(0, str(MIGRATION))
from common import COMPILERS, ROOT, compiler, digest, dump, load, sha, tree

SEED = 0xd1951207
BUILD = {
    'opt': ['-O2'],
    'san': ['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer'],
    'plain': ['-O2', '-DNX_PLAIN'],
}
COLUMNS = ['flows', 'successes', 'allocs', 'calls', 'negative', 'empty', 'closed', 'draining']
FAMILIES = ('classic', 'checked')
MODES = ('short', 'python', 'long', 'ceilings')


def python_cases():
    assert zlib.ZLIB_RUNTIME_VERSION == '1.3.2'
    random = bytearray()
    x = SEED
    for _ in range(32768):
        x = (1664525*x + 1013904223) & 0xffffffff
        random.append(x >> 24)
    records = bytearray()
    for data in [b'', b'A', b'AB'*129, bytes(random)*3 + bytes(random[:17]), b'a'*65537,
                 b'abcqabcx'*33 + b'abracadabra'*257]:
        for fmt, bits in enumerate([-15, 15, 31]):
            for index, level in enumerate([0, 1, 6]):
                body = zlib.compress(data, level, wbits=bits)
                assert zlib.decompress(body, bits) == data
                records.extend(struct.pack('<5I', len(data), fmt, index, zlib.crc32(data), len(body)))
                records.extend(body)
    return bytes(records)




def stream_hash(command, temp):
    """Consumir cada registro, incluida la parte sin escribir de cada destino."""
    h = hashlib.sha256()
    count = 0
    with temp.open('xb') as err, subprocess.Popen(command, stdout=subprocess.PIPE, stderr=err) as proc:
        for data in iter(lambda: proc.stdout.read(1 << 20), b''):
            count += len(data)
            h.update(data)
        status = proc.wait(timeout=20)
    message = temp.read_text()
    assert not status, (status, message)
    totals = dict(zip(COLUMNS, map(int, message.split()), strict=True))
    return dict(summary=totals, digest=h.hexdigest(), length=count)


def check_table(raw, mode, record):
    if mode == "python":
        mode = "short"
        assert record["input_sha"] == sha(python_cases())
    rows = list(csv.DictReader(raw.decode().splitlines(), delimiter='\t'))
    totals = record['summary']
    assert [int(r['id']) for r in rows] == list(range(totals['flows']))
    assert len(rows) == dict(short=900, long=132, ceilings=6)[mode]
    heads = 96 * totals['calls']
    kinds = Counter(int(r['kind']) for r in rows)
    assert kinds[24] == totals['successes'] == dict(short=258, long=60, ceilings=4)[mode]
    assert totals['closed'] == 4 * len(rows)
    if mode == 'ceilings':
        assert heads == record['length']
        assert sum(int(r['calls']) for r in rows) == totals['calls']
        assert [(int(r['kind']), int(r['byte']), int(r['bit']), int(r['member'])) for r in rows] == [
            (24, 0, 0, 0), (24, 0, 0, 0), (4, 67108864, 0, 0),
            (24, 0, 0, 0), (24, 0, 0, 0), (5, 1171380, 6, 1)]
        assert [int(rows[i]['used']) for i in (0, 1)] == [(1 << 26)-1, 1 << 26]
        assert [int(rows[i]['made']) for i in (3, 4)] == [(1 << 28)-1, 1 << 28]
        assert int(rows[4]['used']) == 1171389
        return
    assert heads < record['length']
    assert totals['empty'] >= 2 * len(rows) and totals['draining'] > 0
    assert sum(int(r['steps']) for r in rows) + sum(totals[k] for k in ('empty', 'closed', 'draining')) == totals['calls']
    assert totals['negative'] == (372 if mode == 'short' else 0)
    assert sum(int(r['allocs']) for r in rows) + (1536 if mode == 'short' else 0) == totals['allocs']
    assert len({tuple(row[k] for k in ['data', 'format', 'writer', 'option', 'profile', 'test'])
                for row in rows}) == len(rows)
    if mode == 'short':
        assert totals["calls"] >= 287359
        assert totals['allocs'] == 5748
        assert {int(r['raw']) for r in rows} == {0, 1, 258, 98321, 65537, 3091}
        assert kinds == {24: 258, 10: 54, 9: 108, 4: 138, 5: 126,
                         6: 144, 13: 24, 11: 24, 21: 12, 23: 12}, kinds
    else:
        assert totals["calls"] >= 305498
        assert {int(r['raw']) for r in rows} == {(4 << 20) + 101}
        assert kinds == {24: 60, 5: 60, 13: 4, 21: 4, 23: 4}
    for r in rows:
        writing = bool(int(r['writer']))
        count = 5 if not writing else 2 if int(r['option']) else 4
        assert count == int(r['allocs'])
        assert int(r['byte']) >= 0 and 0 <= int(r['bit']) < 8
        if int(r['kind']) == 24:
            assert int(r['used' if writing else 'made']) == int(r['raw'])


def states(work, side, output):
    build = load(work / 'report' / side / 'init-build.json')
    home = work / side
    zlib = work / 'assets/bin'
    if work.name == 'K':
        zlib = work.parent / 'O/assets/bin'
    zlib_sha = load(work / 'report/assets.json')['workers']['zlib.a']
    assert digest(zlib / 'zlib.a') == zlib_sha
    dest = home / 'states-d'
    dest.mkdir(exist_ok=True)
    source_python = dest / "python.bin"
    source_python.write_bytes(python_cases())
    out = output / side / 'states'
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    for family in FAMILIES:
        source = home / family
        hashes = {name: digest(source / name) for name in ('worker.c', 'names.h', 'worker')}
        assert all(sha == build[family + '/' + name] for name, sha in hashes.items())
        for kind, flags in BUILD.items():
            key = family + '-' + kind
            binary = dest / key
            opts = ['-std=gnu11', *flags, '-DNX_AUDIT', '-DCHECKED=' + str(int(family == 'checked'))]
            cmd = ['gcc', *opts, '-I', source, '-I', zlib / 'zlib-1.4', HERE / 'states.c',
                   zlib / 'zlib.a', '-o', binary, '-lm', '-pthread']
            subprocess.run(cmd, cwd=dest, check=True, timeout=240)
            record = dict(sources=hashes, harness=digest(HERE / 'states.c'),
                          executable=digest(binary), flags=opts, zlib=zlib_sha, modes={})
            for mode in (('ceilings',) if kind == 'plain' else ("short", "python", "long")):
                log = dest / (key + '-' + mode + '.err')
                table = dest / (key + '-' + mode + '.tsv')
                args = ['prlimit', '--core=0', '--cpu=150']
                if mode == 'ceilings':
                    args.append('--as=100663296')
                args.extend(['--', binary, mode, table])
                if mode == "python":
                    args.append(source_python)
                item = stream_hash(args, log)
                if mode == "python":
                    item["input_sha"] = digest(source_python)
                raw = table.read_bytes()
                item['tsv'] = sha(raw)
                dump(dest / (key + '-' + mode + '.json'), dict(identity=record, stats=item))
                check_table(raw, mode, item)
                compressed = out / (mode + '.tsv.gz')
                if compressed.exists():
                    assert gzip.decompress(compressed.read_bytes()) == raw
                else:
                    compressed.write_bytes(gzip.compress(raw, mtime=0))
                record['modes'][mode] = item
                print(side, key, mode, item, flush=True)
            results[key] = record
            dump(out / 'checks.json', results)
    verify_states(out)


def verify_states(out):
    mapping = load(out / 'checks.json')
    assert set(mapping) == {f'{p}-{v}' for p in FAMILIES for v in BUILD}
    records = {}
    for mode in MODES:
        variants = [v['modes'][mode] for v in mapping.values() if mode in v['modes']]
        assert len(variants) == (2 if mode == 'ceilings' else 4)
        for row in variants:
            assert row == variants[0]
        raw = gzip.decompress((out / (mode + '.tsv.gz')).read_bytes())
        assert sha(raw) == row['tsv']
        check_table(raw, mode, row)
        records[mode] = row
    for name, item in mapping.items():
        options = BUILD[name.split('-')[-1]]
        assert item['flags'] == ['-std=gnu11', *options, '-DNX_AUDIT', '-DCHECKED=' + str(int(name.startswith('checked')))]
        assert item['harness'] == digest(HERE / 'states.c')
    return records


def normalized(path):
    for line in gzip.decompress(path.read_bytes()).splitlines():
        item = json.loads(line)
        assert re.fullmatch('[0-9a-f]{64}', item.pop('binary'))
        yield item


def independent(work, side, output):
    """Usar la herramienta de cruces sobre dos consumidores recién compilados."""
    root = work / side / ROOT.name
    dest = output / side / 'seed'
    dest.mkdir(parents=True, exist_ok=True)
    identities = {}
    for paired in [False, True]:
        key = 'paired' if paired else 'direct'
        record = work / side / ('supplement-' + key + '.jsonl')
        assert not record.exists()
        with tempfile.TemporaryDirectory() as tmp:
            trial = Path(tmp) / ROOT.name
            shutil.copytree(root, trial)
            stream = trial / 'tests/stream'
            main = stream / 'main.n'
            if paired:
                body = main.read_text()
                for obj in ('Decoder', 'Encoder'):
                    needle = f'compression.New{obj}('
                    assert body.count(needle) == 1
                    body = body.replace(needle, f'Pair{obj}(')
                main.write_text(body + '\n' + (trial / 'tests/init/pair.n.in').read_text())
            for cmd in (['lock', '--check'], ['check'], ['fmt', '.', '--check']):
                subprocess.run(['nexo', *cmd], check=True, timeout=120, cwd=stream)
            assert digest(trial / 'tests/differential.py') == digest(root / 'tests/differential.py')
            env = dict(os.environ, PYTHONPATH=str(MIGRATION / 'record'), RECORD=str(record),
                       NEXO_SHA=COMPILERS[side][1])
            cmd = [sys.executable, '-B', 'tests/differential.py', os.environ['ARCHIVES'], '--seed', hex(SEED)]
            p = subprocess.run(cmd, cwd=trial, env=env, timeout=900, capture_output=True)
            (work / side / ('supplement-' + key + '.log')).write_bytes(p.stdout + p.stderr)
            assert not p.returncode, p.stderr.decode(errors='replace')[-4096:]
            text = p.stdout.decode()
            found, = re.findall('10000 mutaciones · (.*)', text)
            decisions = ast.literal_eval(found)
            assert sum(decisions.values()) == 10000 and '1024 entradas · 4 familias' in text
            path = dest / (key + '.jsonl.gz')
            raw = record.read_bytes()
            path.write_bytes(gzip.compress(raw, mtime=0))
            identities[key] = dict(seed=SEED, stdout=text, decisions=decisions,
                                   source=digest(main), lock=digest(stream / 'nexo.lock'),
                                   differential=digest(trial / 'tests/differential.py'),
                                   observations=sha(raw), record=digest(MIGRATION / 'record/sitecustomize.py'))
            print(side, key, text, flush=True)
    assert list(normalized(dest / 'direct.jsonl.gz')) == list(normalized(dest / 'paired.jsonl.gz'))
    dump(dest / 'checks.json', identities)


def proof(work, side, output):
    stream = work / side / ROOT.name
    assert tree(stream) == load(work / 'report' / side / 'sources.json')
    src = work / 'report' / side / 'cross'
    sys.path.insert(0, str(stream / 'tests'))
    from decisions import certify
    reports = {}
    for seed, path in [('0x19501952', src / 'seed1.jsonl.gz'),
                       ('0xd1950202', src / 'seed2.jsonl.gz'),
                       (hex(SEED), output / side / 'seed/direct.jsonl.gz')]:
        reports[seed] = certify(path)
        print(side, seed, Counter(r['cause'] for r in reports[seed]['cases']), flush=True)
    dump(output / side / 'proof.json', reports)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices='AB')
    p.add_argument('output', type=Path)
    p.add_argument('steps', nargs='+', choices=['states', 'cross', 'proof'])
    args = p.parse_args()
    work = args.work.resolve()
    report = work / 'report' / args.side
    destination = args.output.resolve()
    assert compiler(args.side) == load(report / 'compiler.json')
    for name in args.steps:
        fn = dict(states=states, cross=independent, proof=proof)[name]
        fn(work, args.side, destination)
        assert tree(work / args.side / ROOT.name) == load(report / 'sources.json')


if __name__ == '__main__':
    main()
