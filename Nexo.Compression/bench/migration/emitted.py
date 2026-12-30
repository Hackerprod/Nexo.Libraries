"""Comparar cuerpos de C, perfiles de tamaño, mapas y reservas al adaptar prefijos."""
import argparse
import gzip
import json
from pathlib import Path
import re

from common import HERE, ROOT, compiler, digest, dump, load, sha, text


def bodies(source, names):
    result = {}
    for name in names:
        expr = r'^static [^\n;{}]*? (f\d+_' + name + r')\([^\n;]*\)\{.*?^\}'
        match, = list(re.finditer(expr, source, re.MULTILINE | re.DOTALL))
        result[name] = match[0]
    return result


def save(side, role, path):
    source = path.read_text()
    name, = re.findall(r'^static [^\n;{}]*? (f\d+_Save)\([^\n;]*\)\{', source, re.MULTILINE)
    folder = side / 'emitted' / role
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / 'output'
    output.unlink(missing_ok=True)
    extra = ['-DEXAMPLE'] if role == 'example' else []
    text('gcc', '-O2', '-std=gnu11', '-DNX_AUDIT', '-I', path.parent, f'-DFILE_SOURCE="{path.name}"',
         '-DSAVE=' + name, *extra, HERE / 'save.c', '-o', 'audit', '-lm', '-pthread', cwd=folder)
    rows = [list(map(int, s.split())) for s in text('./audit', cwd=folder).splitlines()]
    data = b''.join(bytes(i % 251 for i in range(n)) for n in [1, 1024, 65535, 65536])
    assert output.read_bytes() == data
    assert [x[0] for x in rows] == [0, 1, 1024, 65535, 65536]
    assert [x[1] for x in rows] == [0] + [rows[-1][1] + 1] * 3 + [rows[-1][1]]
    return dict(sha=digest(folder / 'audit'), output=digest(output), counts=rows)


def compress_traces(folder, kind, target, expected):
    files = {k: (folder / Path(k).name).read_text() for k in expected}
    for name, value in files.items():
        assert sha(value.encode()) == expected[name] and '/workspace/' not in value
    data = json.dumps(files, separators=(',', ':'), sort_keys=True).encode()
    (target / (kind + '.json.gz')).write_bytes(gzip.compress(data, mtime=0))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=('A', 'B'))
    args = p.parse_args()
    side = args.work.resolve() / args.side
    report = args.work.resolve() / 'report' / args.side
    assert compiler(args.side) == load(report / 'compiler.json')
    target = report / 'traces'
    target.mkdir(exist_ok=True)
    compress_traces(side / 'extra', 'extra', target, load(report / 'extra.json')['traces'])
    compress_traces(side / 'pressure', 'pressure', target, load(report / 'compat/traces.json'))
    for family in ['classic', 'checked']:
        maps = {k: v for k, v in load(report / 'init-build.json').items()
                if k.startswith(family + '/') and k.endswith('.trace')}
        assert len(maps) == 9
        compress_traces(side / family, family, target, maps)
    result = {}
    example, bench = side / 'bin/consumer.c', side / 'bin/nexo-worker.c'
    for role, path in [('example', example), ('worker', bench), ('classic', side / 'classic/worker.c'),
                       ('checked', side / 'checked/worker.c')]:
        exe = path.with_suffix('')
        line = text('size', exe).splitlines()[1].split()
        result[role] = dict(binary=digest(exe), emitted=digest(path),
                            sections=dict(zip(['text', 'data', 'bss'], map(int, line[:3]))))
        if role in ('example', 'worker'):
            result[role]['save'] = save(side, role, path)
    copier = side / 'contracts' / ROOT.name / 'tests/stream/copia.c'
    tests = bodies(copier.read_text(), ['Copia'])
    tests.update(bodies((side / 'classic/worker.c').read_text(),
                        ['CopyBytes', 'Crc', 'Tree_Build', 'Writer_Seal', 'InitReader', 'InitWriter',
                         'NewDecoder', 'NewEncoder', 'TryNewDecoder', 'TryNewEncoder', 'Raw_Copy']))
    result['bodies'] = {k: sha(value.encode()) for k, value in tests.items()}
    (target / 'bodies.json.gz').write_bytes(gzip.compress(json.dumps(tests, sort_keys=True).encode(), mtime=0))
    dump(report / 'emitted.json', result)
    print(args.side, {r: result[r]['save']['counts'] for r in ['worker', 'example']})


if __name__ == '__main__':
    main()
