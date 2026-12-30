"""Controles adicionales de D con entradas desechables en la referencia de Image."""
import argparse
from hashlib import sha256
from itertools import product
from io import BytesIO
import os
from pathlib import Path
import re
from struct import pack
import subprocess
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from origin import FLAGS, INITIAL, PRODUCT, activate, check, digest, read, require, write

SOURCE = """use std.fs;
use std.cli;

fn Put(writer: move fs.Writer, data: view Bool) -> Result<(), I64> {
    var w = move writer;
    if data {
        edit w.WriteText("NEW")?;
    }
    return move w.Finish();
}

fn Try(name: view String, path: view Bool, append: view Bool, data: view Bool) -> Result<(), I64> {
    if path {
        let file = fs.Path.New(name)?;
        let writer = file.OpenWrite(append)?;
        return Put(move writer, data);
    }
    let writer = fs.OpenWrite(name, append)?;
    return Put(move writer, data);
}

fn Main() {
    Print(Try(cli.Get(0).Or(""), cli.Get(1).Or("") == "Path",
              cli.Get(2).Or("") == "1", cli.Get(3).Or("") == "1"));
}
"""
TRACE = 'openat,close,dup,read,write,newfstatat,statx,rename,renameat,renameat2,unlink,unlinkat'
OK = 'Ok(36)\n'
PRIOR = 'Err(Failure.File(-9203))\n'
DENIED = 'Err(Failure.File(-9202))\n'
FAILED = 'Err(Failure.File(-9299))\n'
QOI = '2fb398aef0880588ce2a767824cbea91968df27af3aee68b5a2d2997dccc1a62'


def bmp(reverse):
    header = pack('<2sI4xIIiiHHII16x', b'BM', 78, 54, 40, 3, 2 if reverse else -2,
                  1, 24, 0, 24)
    rows = [bytes((11 + 17*x + 37*y + 53*c) % 256 for x in range(3)
                  for c in (2, 1, 0)) + b'\x81\x80\x7f' for y in (0, 1)]
    return header + b''.join(rows[::-1] if reverse else rows)


def verify_image(data):
    expected = bytes((11 + 17*x + 37*y + 53*c) % 256
                     for y in range(2) for x in range(3) for c in range(3))
    with Image.open(BytesIO(data)) as image:
        require(image.size == (3, 2) and image.convert('RGB').tobytes() == expected, 'Píxeles')


def trace(path, cmd, paths, faults=()):
    def objects():
        return {p.name: (p.stat().st_dev, p.stat().st_ino) for p in paths if p.is_file()}

    def state():
        return {p.name: p.read_bytes().hex() for p in paths if p.is_file()}

    args = ['strace', '-f', '-yy', '-s', '128', '-o', 'trace.log', '-e', 'trace='+TRACE]
    for item in paths:
        args.extend(['-P', item])
    for fault in faults:
        args.extend(['-e', 'inject='+fault])
    before = state()
    previous = objects()
    p = subprocess.run([*args, *cmd], cwd=path, capture_output=True, text=True,
                       timeout=30, env={**os.environ, 'LC_ALL': 'C'})
    data = (path/'trace.log').read_text()
    require(p.returncode == 0 and not p.stderr, (cmd, p.returncode, p.stderr))
    retained = [[old, new] for old, a in previous.items() for new, b in objects().items() if a == b]
    return dict(before=before, after=state(), retained=retained, exit=p.returncode, stdout=p.stdout,
                stderr=p.stderr, trace=data.replace(str(path), '<caso>'), faults=list(faults))


def writers(out, engine, cmd):
    rows = {}
    for mode, occupied, append, data in product(('Path', 'String'), (0, 1), (0, 1), (0, 1)):
        key = f'{mode}-{occupied}-{append}-{data}'
        path = out/(engine+'-'+key)
        path.mkdir(mode=0o700)
        dst = path/'dest'
        if occupied:
            dst.write_bytes(b'PRI')
        result = trace(path, [*cmd, dst, mode, str(append), str(data)], [dst])
        rows[key] = result
        require(result['stdout'] == 'Ok(())\n', key)
        expected = b'PRI' * (occupied * append) + b'NEW' * data
        require(dst.read_bytes() == expected, key)
        require(result['retained'] == ([['dest', 'dest']] if occupied else []), key)
        opened, = [s for s in result['trace'].splitlines() if 'openat(' in s and '/dest"' in s]
        require('O_CREAT' in opened and 'O_EXCL' not in opened and
                ('O_APPEND' in opened) == bool(append) and ('O_TRUNC' in opened) != bool(append), key)
    return rows


def original(out, engine, cmd):
    rows = {}

    def trial(key, *, temp=False, occupied=False, reverse=False, truncated=False,
              inject=(), unreachable=False, expected=OK, remove=False):
        path = out/(engine+'-'+key)
        path.mkdir(mode=0o700)
        src, tmp, dst = [path/k for k in ('src', 'tmp', 'dst')]
        source = bmp(reverse)
        verify_image(source)
        src.write_bytes(source[:-1] if truncated else source)
        if temp:
            tmp.write_bytes(b'PRI')
        if occupied:
            dst.write_bytes(b'OLD')
        result = trace(path, [*cmd, src, tmp, dst], [tmp, dst], inject)
        rows[key] = result
        require(result['trace'].count('(INJECTED)') == (0 if unreachable else len(inject)), key)
        require(src.read_bytes() == (source[:-1] if truncated else source), key)
        actual = result['stdout']
        if expected == 'data':
            require(actual.startswith('Err(Failure.Data(') and
                    re.search(r'Kind.Truncated.*77.*-1.*Field.Padding.*0', actual), (key, actual))
        else:
            require(actual == expected, (key, actual, expected))
        if expected == OK:
            require(digest(dst) == QOI, key)
            verify_image(dst.read_bytes())
            if temp:
                require(result['retained'] == [['tmp', 'dst']], key)
        else:
            require(dst.exists() == occupied and (not occupied or dst.read_bytes() == b'OLD'), key)
            if occupied:
                require(['dst', 'dst'] in result['retained'], key)
        require(bool(re.search(r'\bunlink(?:at)?\(', result['trace'])) == remove, key)
        if expected == DENIED:
            require(tmp.read_bytes() == (out/(engine+'-clean')/'dst').read_bytes()[:28], key)
        elif expected == 'Err(Failure.Temporary)\n':
            require(tmp.read_bytes() == b'PRI', key)
        else:
            require(not tmp.exists(), key)
        return result['trace']

    clean = trial('clean')
    metadata = 'newfstatat' if engine == 'native' else 'statx'
    calls = [s for s in clean.splitlines() if metadata+'(' in s]
    require('/tmp"' in calls[0] and '/tmp"' in calls[-2] and '/dst"' in calls[-1], calls)
    failed = [metadata+':error=EIO:when=1']
    trial('prior', temp=True, expected='Err(Failure.Temporary)\n')
    opened = trial('prior-eio', temp=True, inject=failed)
    require('O_TRUNC' in opened and 'rename' in opened, opened)
    erased = trial('prior-order', temp=True, inject=failed, reverse=True,
                   expected='Err(Failure.Order)\n', remove=True)
    require('O_WRONLY' not in erased, erased)
    trial('both-eio', temp=True, occupied=True, inject=failed, expected=PRIOR, remove=True)
    trial('occupied', occupied=True, expected=PRIOR, remove=True)
    for name, nth in (('source', len(calls)-1), ('target', len(calls))):
        log = trial('move-'+name, occupied=True, inject=[f'{metadata}:error=EIO:when={nth}'])
        hit, = [s for s in log.splitlines() if '(INJECTED)' in s]
        require(('/tmp"' if name == 'source' else '/dst"') in hit, hit)
        require(('"/' in hit or '"<caso>/' in hit) and 'rename' in log, log)
        if name == 'source':
            require(sum(metadata+'(' in s for s in log.splitlines()) == len(calls)-1, log)
    trial('unreachable', inject=[f'{metadata}:error=EIO:when={len(calls)+1}'], unreachable=True)
    for occupied in (False, True):
        tag = 'truncated-'+str(int(occupied))
        log = trial(tag, truncated=True, occupied=occupied, expected='data', remove=True)
        unlink, = re.findall(r'\b(unlink(?:at)?)\(', log)
        trial(tag+'-denied', truncated=True, occupied=occupied,
              expected=DENIED, inject=[unlink+':error=EACCES:when=1'], remove=True)
        trial('write-'+str(int(occupied)), occupied=occupied, expected=FAILED,
              inject=['write:error=EIO:when=1'], remove=True)
    trial('restored')
    return rows


def main(folder):
    image = activate(folder)
    source = check(folder)
    require(source['commit'] == PRODUCT, 'Se requiere el producto original')
    old = read(folder/'local.json')['revision'] == INITIAL
    out = folder/'review-files'
    out.mkdir(mode=0o700)
    unit = out/'open.n'
    unit.write_text(SOURCE)
    subprocess.run(['nexo', 'check', unit.name], cwd=out, check=True)
    subprocess.run(['nexo', *FLAGS, f'{out}=project', unit.name, '-o', 'open'], cwd=out, check=True)
    flow = folder/('io' if old else 'io-old')/'flow'
    answer = dict(source=digest(unit), native=digest(out/'open'), flow=digest(flow),
                  bmp=sha256(bmp(False)).hexdigest(), engines={})
    for engine in ('native', 'interpreter'):
        launch = (lambda binary, program: [binary] if engine == 'native' else
                  ['nexo', 'run', '--no-hot', program, '--'])
        small = writers(out, engine, launch(out/'open', unit))
        extra = original(out, engine, launch(flow, image/'examples/flow'))
        answer['engines'][engine] = dict(open=small, flow=extra)
        print(engine, len(small), 'aperturas y', len(extra), 'controles de conversión')
    require(source == check(folder), 'Fuentes alteradas')
    write(folder/'review-files.json', answer)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    main(parser.parse_args().folder.resolve())
