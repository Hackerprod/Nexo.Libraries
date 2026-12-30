"""Mínimo #87 y diez alertas originales de Fast en los propios ejecutables de D."""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

if not __debug__:
    raise SystemExit('Faltan aserciones')

BENCH = Path.cwd().resolve() / 'bench'
sys.path[:0] = [str(BENCH / name) for name in ('diagnostico', 'migration')]
import counts
import layout
import pages
from common import COMPILERS, digest, dump, load, text
from original import bind


def gather_calls(work, dest):
    src = work / 'report'
    tool = load(src / 'system.json')
    assert tool['owner'] == 'D' and tool['seed'] == 0x1951d307
    records = {}
    dest.mkdir(parents=True)
    for side, (rev, sha) in COMPILERS.items():
        compiler = os.environ['NEXO_EXE_' + side]
        assert digest(compiler) == sha
        assert text('git', '-C', os.environ['NEXO_REF_' + side], 'rev-parse', 'HEAD') == rev
        assert json.loads(text(compiler, 'version', '--json')) == load(src / side / 'compiler.json')['cli']
        inputs = tool['inputs'][side]
        for tag in ('init-build', 'init'):
            assert digest(src / side / (tag + '.json')) == inputs[tag]
        init = load(src / side / 'init.json')
        artifacts = load(src / side / 'init-build.json')
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            for family in ('classic', 'checked'):
                tag = side + '.' + family
                worker = work / side / family / 'worker'
                assert digest(worker) == artifacts[family + '/worker']
                assert digest(worker.with_suffix('.c')) == artifacts[family + '/worker.c']
                name, body = counts.listing(worker, 'Work')
                counts.write_gz(dest / (tag + '.asm.gz'), body)
                for task in counts.CORES:
                    expected = init[task]
                    shutil.copyfile(work / side / 'inputs' / task, here / 'input')
                    assert digest(here / 'input') == expected['input_sha']
                    args = [*task.split('-'), '-2', str(expected['made']), str(expected['fnv'])]
                    acc = 3 * (expected['steps'] + expected['fnv']) % (1 << 32)
                    values = [0, 3, *(expected[k] for k in ('used', 'made', 'steps', 'fnv')), acc]
                    key = tag + '.' + task
                    records[key] = counts.analyze(dest, key, tag, worker, name, args, here,
                                                  ' '.join(map(str, values)))
            counts.minimal(side, src, dest, here, records)
    versions = {name: text(name, '--version').splitlines()[0] for name in ('valgrind', 'objdump')}
    assert versions['valgrind'] == 'valgrind-3.24.0'
    dump(dest / 'records.json', dict(owner='D', bank=tool['bank'], report=digest(src / 'SHA256SUMS'),
                                      records=records, versions=versions, options=counts.OPTIONS))


def cases(src, sink):
    # La selección se fija por las claves de C, todas las medidas se generan en D.
    names = load(BENCH / 'migration/results-c/decision.json')['persistent_rss']
    assert len(names) == 10 and all(x[1:] == ['main', 'A', 'main', 'B'] for x in names)
    plan = load(src / 'selection.json')
    selected = sorted({x[0] for x in names} | {'ram.c.gzip.Z128.-.nexo.1'})
    if sink:
        selected = [k for k in selected if plan[k]['mode'] == 'flow']
    assert len(selected) == (5 if sink else 11)
    return names, selected


def gather_memory(work, dest, sink):
    src = work / 'report'
    flags, keys = cases(src, sink)
    modes = load(src / 'selection.json')
    repetitions = 1 if sink else 3
    dest.mkdir(parents=True)
    dump(dest / 'index.json', dict(keys=keys, repeats=repetitions, selected=flags,
        report=digest(src / 'SHA256SUMS'), trace=pages.TRACE,
        frames={s: pages.prologues(work / s / 'bin/nexo-worker') for s in 'AB'}))
    for number, key in enumerate(keys):
        for repetition in range(repetitions):
            for side in ('BA' if (number+repetition) % 2 else 'AB'):
                with tempfile.TemporaryDirectory() as tmp:
                    row = pages.inspect(work, Path(tmp), side, key, modes[key], sink)
                file = dest / f'{key}.{side}.{repetition}.json.gz'
                file.write_bytes(gzip.compress(json.dumps(row, sort_keys=True).encode(), mtime=0))
        print(key, repetitions, flush=True)


def check(src, dest, write):
    data = load(dest / 'counts/records.json')
    assert data['bank'] == load(src / 'system.json')['bank']
    assert data['owner'] == 'D' and data['report'] == digest(src / 'SHA256SUMS')
    assert data['options'] == counts.OPTIONS
    counts.verify(dest / 'counts', write)
    for side in 'AB':
        builds = load(src / side / 'init-build.json')
        for family in ['classic', 'checked']:
            for task in counts.CORES:
                record = data['records'][f'{side}.{family}.{task}']
                assert record['binary'] == builds[f'{family}/worker']
    layout.verify(load(dest / 'layout.json'))
    for folder, sink in [('pages', False), ('flow', True)]:
        partition = dest / folder
        flags, keys = cases(src, sink)
        desc = load(partition / 'index.json')
        assert desc['keys'] == keys and desc['selected'] == flags and desc['report'] == data['report']
        pages.verify(partition, write)
        for path in partition.glob('*.json.gz'):
            capture = json.loads(gzip.decompress(path.read_bytes()))
            source = src / capture['side']
            assert capture['binary'] == load(source / 'binaries.json')['bin/nexo-worker']
            key = capture['key']
            assert key in keys
            case = load(source / 'cases.json')[key]
            assert capture['input_sha'] == case['input_sha'] and capture['output_sha'] == case['output_sha']
            expected = load(source / 'captures.json')[key][1:-1]
            if sink:
                expected[4:] = [0] * 4
            assert capture['response'] == expected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('dest', type=Path)
    p.add_argument('--collect', action='store_true')
    args = p.parse_args()
    output = args.dest.resolve()
    location = args.work.resolve()
    if args.collect:
        bind(location)
        gather_calls(location, output / 'counts')
        dump(output / 'layout.json', {side: layout.extract(location, side) for side in 'AB'})
        gather_memory(location, output / 'pages', False)
        gather_memory(location, output / 'flow', True)
    source = location if (location / "system.json").exists() else location / "report"
    check(source, output, args.collect)


if __name__ == '__main__':
    main()
