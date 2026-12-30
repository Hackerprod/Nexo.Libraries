"""Ejemplo real, reproducción de #88 y límites de las guardas de publicación."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import subprocess

import clients as c
from common import ROOT, compiler, digest, dump, load, text
from controls import DATA

HERE = Path(__file__).resolve().parent
TRACE = 'openat,read,write,close,newfstatat,statx,rename,renameat,renameat2,unlink,unlinkat,dup,truncate'
PATHS = ('data', 'out', 'out.part', 'missing')
FILE, EMPTY, DIRECTORY, LINK = '505249', '', 'directory', 'link'
A, PRI = '41', FILE
OK = 'bytes=1 crc32=3554254475\n'
OCCUPIED = 'el destino o su temporal ya existen'
SIZE = 'el temporal tiene un tamaño inesperado'
TRUNC = 'códec Kind.Truncated, byte 8, bit 0, miembro 0'
FIELDS = {'program', 'engine', 'before', 'after', 'trace', 'inject', 'control', 'change',
          'status', 'stdout', 'stderr'}


def seed(path, kind):
    if kind == LINK:
        path.symlink_to('missing')
    elif kind == DIRECTORY:
        path.mkdir()
        (path / 'token').write_bytes(bytes.fromhex(FILE))
    elif kind is not None:
        path.write_bytes(bytes.fromhex(kind))


def state(path):
    if not path.is_symlink() and not path.exists():
        return None
    stats = path.lstat()
    if path.is_symlink():
        assert os.readlink(path) == 'missing'
        kind = LINK
    elif path.is_dir():
        assert [p.name for p in path.iterdir()] == ['token']
        assert (path / 'token').read_bytes().hex() == FILE
        kind = DIRECTORY
    else:
        kind = path.read_bytes().hex()
    return [kind, stats.st_dev, stats.st_ino, stats.st_mtime_ns]


def snapshot(folder):
    assert {f.name for f in folder.iterdir()} <= set(PATHS)
    return {k: state(folder / k) for k in PATHS}


def values(data):
    assert data.keys() == set(PATHS)
    for p in data.values():
        assert p is None or (type(p) is list and len(p) == 4 and type(p[0]) is str
                             and all(type(v) is int and v >= 0 for v in p[1:]))
    return tuple(p[0] if (p := data[k]) else None for k in PATHS)


def inject(engine, failures, sentinel):
    actual, args = {}, []
    for name, n, path, err in failures:
        if name == 'stat':
            name = 'statx' if engine == 'interp' else 'newfstatat'
        actual.setdefault((name, err), []).append((n, path))
    expected = {}
    for (call, err), tries in actual.items():
        assert len(tries) in (1, 2)
        locations = str(tries[0][0])
        if len(tries) == 2:
            assert tries[1][0] > tries[0][0]
            locations += '+' + str(tries[1][0] - tries[0][0])
        args.append(f'{call}:error={err}:when=' + ('99' if sentinel else locations))
        if not sentinel:
            for ordinal, path in tries:
                expected[call, ordinal] = (path, err)
    return args, expected


def run(base, folder, name, program, engine, initial, args, control, change):
    temp = folder / name
    temp.mkdir(mode=0o700, parents=True)
    for leaf, kind in zip(PATHS, initial, strict=True):
        seed(temp / leaf, kind)
    before = snapshot(temp)
    if program in ('rename', 'detail'):
        side = base / 'probes' / program
        binary = side / 'exe'
    else:
        side = base / program / 'B'
        binary = side / 'bin/consumer'
    project = side / ROOT.name / 'examples/consumer'
    cmd = [binary] if engine == 'native' else ['nexo', 'run', '--no-hot', '.']
    if program == 'rename':
        cmd.extend([temp / 'out.part', temp / 'out'])
    else:
        cmd.extend(['zlib', temp / 'data', temp / 'out'])
    log = folder / (name + '.trace')
    env = os.environ.copy()
    if change:
        env.update(TEST_OUTPUT=str(temp / 'out.part'), TEST_AFTER=change,
                   TEST_DESTINATION=str(temp / 'out'), LD_PRELOAD=str(folder / 'after_close.so'))
    proc = subprocess.run(['strace', '-f', '-qq', '-y', '-o', log, '-e', 'trace=' + TRACE,
                           *(a for x in PATHS for a in ('-P', temp / x)),
                           *(a for spec in args for a in ('-e', 'inject=' + spec)), *cmd],
                          cwd=project, env=env, capture_output=True, text=True, timeout=60)

    def clean(s):
        return s.replace(str(temp) + '/', '').replace(str(project), '$project')

    lines = [clean(re.sub(r'^\d+\s+', '', s)) for s in log.read_text().splitlines()]
    assert all('/workspace/' not in line for line in lines)
    return dict(program=program, engine=engine, before=before, after=snapshot(temp), trace=lines,
                inject=args, control=control, change=change, status=proc.returncode,
                stdout=clean(proc.stdout), stderr=clean(proc.stderr))


def check_trace(engine, lines, expected):
    assert type(lines) is list and lines
    counts, found = {}, {}
    for line in lines:
        call = line.split('(', 1)[0]
        assert call in TRACE.split(','), line
        assert call != ('statx' if engine == 'native' else 'newfstatat')
        counts[call] = counts.get(call, 0) + 1
        if '(INJECTED)' in line:
            key = (call, counts[call])
            path, err = expected[key]
            assert f'= -1 {err} ' in line and (f'"{path}"' in line or f'<{path}>' in line), (key, line)
            found[key] = path, err
    assert expected == found, (expected, found)
    assert counts.get('statx' if engine == 'interp' else 'newfstatat', 0) > 0
    return counts


def suite(base, folder, saved=None):
    entries = {}

    def test(label, *, before=(None, None), after=None, failures=(), control=False, change=None,
             error=None, cleanup=None, unopened=False, trunc=False, detail=None):
        key = f'{engine}-{program}-{label}'
        assert key not in entries
        source = None if program == 'rename' else (DATA[:-1] if trunc else DATA).hex()
        initial = source, *before, None
        final = before if after is None else after
        if len(final) == 2:
            final = *final, None
        args, expected = inject(engine, failures, control)
        if saved is not None:
            assert key in saved, key
            item = saved[key]
        else:
            item = run(base, folder, key, program, engine, initial, args, control, change)
        assert item.keys() == FIELDS
        assert (item['program'], item['engine'], item['inject'], item['change']) == (program, engine, args, change)
        assert item['control'] is control and type(item['status']) is int
        assert values(item['before']) == initial and values(item['after']) == (source, *final), (key, item, final)
        for path, old, new in zip(PATHS, initial, (source, *final), strict=True):
            if old == new:
                assert item['before'][path] == item['after'][path], (key, path)
        if program == 'rename' and not error or before[1] == LINK:
            assert item['before']['out.part'] == item['after']['out']
        if before[0] == LINK:
            assert item['before']['out'][2] != item['after']['out'][2]
        lines = item['trace']
        counts = check_trace(engine, lines, expected)
        if unopened:
            assert not set(counts) - {'statx', 'newfstatat'}, (key, lines)
        renamed = [s for s in lines if s.startswith('rename')]
        deleted = [s for s in lines if s.startswith('unlink')]
        assert all(s.startswith('rename("out.part", "out")') for s in renamed)
        assert all(s.startswith('unlink("out.part")') for s in deleted)
        if cleanup is not None:
            assert len(deleted) == cleanup, (key, deleted)
        stderr = item['stderr']
        if change:
            assert stderr.count('after close\n') == 1
            stderr = stderr.replace('after close\n', '')
        if error is None:
            assert (item['status'], item['stdout'], stderr) == (0, '' if program == 'rename' else OK, ''), (key, item)
            assert len(renamed) == 1 and renamed[0].endswith('= 0') and not deleted
        else:
            assert item['status'] == 1 and error in stderr and stderr.startswith('error: '), (key, item)
            assert all('= -1 ' in s for s in renamed)
            if program == 'detail':
                assert detail is not None
                assert item['stdout'] == f'Extract={detail} detail=' + stderr.removeprefix('error: '), (key, item)
            else:
                assert not item['stdout']
        entries[key] = item
        return stderr

    for engine in ('native', 'interp'):
        stat = 'newfstatat' if engine == 'native' else 'statx'

        def check(label, **kwargs):
            result = test(label, **kwargs)
            return result, entries[f'{engine}-{program}-{label}']['trace']

        def fault(call, n, path, err='EIO'):
            return (call, n, path, err)

        def metadata(n, path, err='EIO'):
            return fault('stat', n, path, err)

        # #88 aislado. Nunca se usa un destino fuera de esta carpeta.
        program = 'rename'
        occupied = PRI, A
        test('present', before=occupied, error='-9203', cleanup=0)
        test('free', before=(None, A), after=(A, None))
        for n, path in ((1, 'out.part'), (2, 'out')):
            failures = [metadata(n, path)]
            test(f'control-{n}', before=occupied, failures=failures, control=True, error='-9203', cleanup=0)
            test(f'overwritten-{n}', before=occupied, failures=failures, after=(A, None))

        for program in ('O', 'G'):
            _, lines = check('free', after=(A, None))
            paths = ['out', 'out.part', 'out.part', 'data']
            if program == 'G':
                paths += ['out.part', 'out']
            else:
                paths += ['out.part']
            assert [s.split('"')[1] for s in lines if s.startswith(stat + '(')] == paths + ['out.part', 'out']
            for n, leaf in enumerate(('out', 'out.part'), 1):
                faults = [metadata(n, leaf)]
                test(f'empty-sentinel-{n}', failures=faults, control=True, after=(A, None))
                if program == 'G':
                    test(f'free-fail-{n}', failures=faults, error='-9299', unopened=True)
                else:
                    test(f'free-fail-{n}', failures=faults, after=(A, None))

            for kind, contents in (('prior', FILE), ('empty', EMPTY), ('dir', DIRECTORY)):
                for where, prior in [('out', (contents, None)), ('part', (None, contents)),
                                     ('both', (contents, contents))]:
                    tag = kind + '-' + where
                    test(tag, before=prior, error=OCCUPIED, unopened=True)
                    for n, path in ([(1, 'out'), (2, 'out.part')] if where == 'part' else [(1, 'out')]):
                        failures = [metadata(n, path)]
                        test(tag + f'-sentinel-{n}', before=prior, failures=failures,
                             control=True, error=OCCUPIED, unopened=True)
                        if program == 'G':
                            test(tag + f'-EIO-{n}', before=prior, failures=failures, error='-9299', unopened=True)
                            test(tag + f'-EACCES-{n}', before=prior, failures=[metadata(n, path, 'EACCES')],
                                 error='-9202', unopened=True)
                        elif where == 'both' or (where == 'part' and n == 1):
                            test(tag + f'-EIO-{n}', before=prior, failures=failures, error=OCCUPIED, unopened=True)
                        elif where == 'out':
                            test(tag + '-EIO', before=prior, failures=failures, error='-9203', cleanup=1)
                        elif kind == 'dir':
                            test(tag + '-EIO', before=prior, failures=failures, error='-9204', cleanup=0)
                        else:
                            _, damaged = check(tag + '-EIO', before=prior, failures=failures, after=(A, None))
                            assert any('O_TRUNC' in s and '"out.part"' in s for s in damaged)
            if program == 'O':
                for n, path in [(6, 'out.part'), (7, 'out')]:
                    test(f'overwrite-{n}', before=(PRI, None), after=(A, None),
                         failures=[metadata(1, 'out'), metadata(n, path)])
                continue

            for n, path, allow in [(3, 'out.part', True), (4, 'data', True), (5, 'out.part', False),
                                   (6, 'out', False), (7, 'out.part', True), (8, 'out', True)]:
                failures = [metadata(n, path)]
                test(f'late-sentinel-{n}', failures=failures, control=True, after=(A, None))
                if allow:
                    test(f'late-EIO-{n}', failures=failures, after=(A, None))
                else:
                    err, lines = check(f'late-EIO-{n}', failures=failures, error='-9299', cleanup=1)
                    assert f': {path} (-9299)' in err
                    close_index, = [j for j, s in enumerate(lines) if s.startswith('close(') and '<out.part>' in s]
                    assert close_index < next(j for j, s in enumerate(lines) if '(INJECTED)' in s)
            for n, path in [(1, 'out'), (2, 'out.part')]:
                test('dangling-' + path, before=(LINK, None) if n == 1 else (None, LINK),
                     after=(A, None, None) if n == 1 else (LINK, None, A))
            for err, code in [('EACCES', '-9202'), ('EIO', '-9299')]:
                failures = [fault('openat', 1, 'out.part', err)]
                test('open-' + err + '-sentinel', failures=failures, control=True, after=(A, None))
                _, lines = check('open-' + err, failures=failures, error=code, cleanup=0)
                assert not any(s.startswith(('write(', 'rename')) for s in lines)
            test('lose', change='lose', error='-9201', cleanup=2)
            test('shorten', change='shorten', error=SIZE, cleanup=1)
            test('occupy', change='occupy', error=OCCUPIED, after=(PRI, None), cleanup=1)

        # El duplicado solo imprime el entero y el texto privado en la frontera de Main.
        answers = {}
        for program in ('G', 'detail'):
            for operation, call, n, path, content in [('read', 'read', 1, 'data', EMPTY),
                                                      ('write', 'write', 1, 'out.part', EMPTY),
                                                      ('codec', None, None, None, A),
                                                      ('close', 'close', 2, 'out.part', A),
                                                      ('rename', 'rename', 1, 'out.part', A)]:
                first = [fault(call, n, path)] if call else []
                if first:
                    test(operation + '-control', failures=first, control=True, after=(A, None))
                why, code = (TRUNC, -1) if operation == 'codec' else (f': {path} (-9299)', -9299)
                prior = None
                for double in (False, True) if operation in ('read', 'write', 'codec') else (False,):
                    faults = first + ([fault('close', 2, 'out.part')] if double else [])
                    for secondary in (None, 'EACCES', 'EIO'):
                        later = [fault('unlink', 1, 'out.part', secondary)] if secondary else []
                        tag = f'{operation}-close{int(double)}-delete{secondary}'
                        msg, lines = check(tag, failures=faults + later, error=why, detail=code, cleanup=1,
                                           after=(None, content if secondary else None), trunc=operation == 'codec')
                        if prior is None:
                            prior = msg
                        assert prior == msg and msg == answers.setdefault(tag, msg)
                        sequence = [s for s in lines if s.startswith(('close(', 'unlink(')) and 'out.part' in s]
                        assert len(sequence) == 2 and sequence[0].startswith('close(') and sequence[1].startswith('unlink(')
                        assert ('(INJECTED)' in sequence[0]) == (double or operation == 'close')
                        assert ('(INJECTED)' in sequence[1]) == bool(secondary)
                # Con fracaso real previo, 99 no llega a interceptar el borrado.
                failures = first + [fault('unlink', 99, 'out.part')]
                if operation == 'codec':
                    test('delete-control', failures=failures, control=True, error=why,
                         detail=code, cleanup=1, trunc=True)
    assert saved is None or entries == saved
    return entries


def compressed(entries):
    data = json.dumps(entries, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return gzip.compress(data, mtime=0)


def verify(report):
    entries = json.loads(gzip.decompress((report / 'cases.json.gz').read_bytes()))
    assert compressed(suite(None, None, entries)) == (report / 'cases.json.gz').read_bytes()
    return len(entries)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--verify', action='store_true')
    args = p.parse_args()
    base = c.b.owned(args.work)
    report = base / 'probes/report'
    if not args.verify:
        folder = base / 'probes/guards'
        folder.mkdir(mode=0o700)
        assert compiler('B') == load(base / 'G/report/B/compiler.json')
        text('gcc', '-Wall', '-Wextra', '-fPIC', '-shared', '-o', folder / 'after_close.so', HERE / 'after_close.c')
        dump(report / 'helper.json', {'library': digest(folder / 'after_close.so')})
        entries = suite(base, folder)
        (report / 'cases.json.gz').write_bytes(compressed(entries))
    print(verify(report), 'ensayos de publicación')


if __name__ == '__main__':
    main()
