"""Contratos de transporte y de publicación de un archivo completo. Sólo Linux."""
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess as sp
import sys

from instrument import replace
from origin import FLAGS, INITIAL, PRODUCT, TARGET, digest, read, require, write
from reports import bmp

PHOTO = 'a8ca6d734765703b09728ab47fe59f473d93ae3967fc24c7c0288c3c7adb7130'
SUCCESS = 'Ok(36)\n'
EXISTING = 'Err(Failure.File(-9203))\n'
FAILED = 'Err(Failure.File(-9299))\n'
QOI = '2fb398aef0880588ce2a767824cbea91968df27af3aee68b5a2d2997dccc1a62'
CONSOLE = '''fn Main() {
    for i in 0..<4096 {
        Print(i);
    }
}
'''
SINK = '''use std.fs;
use std.cli;

fn Main() {
    let path = cli.Get(0).Or("");
    Print(fs.WriteText(path, "abc"));
    Print(fs.AppendText(path, "z"));
    Print(fs.WriteBytes(path, [97, 98, 99]));
    Print(fs.AppendBytes(path, [122]));
}
'''
READ = '''use std.fs;
use std.console;
use std.cli;

fn Main() -> Result<(), I64> {
    let stdin = cli.Get(0).Or("") == "console";
    var file = fs.OpenRead("input.bin")?;
    var data: Bytes = [];
    edit data.TryReserve(4096)?;
    var offset = 0;
    var eof = 0;
    while eof < 2 {
        let want = if offset == 0 then 4093 else 65536;
        let n = if stdin then console.ReadBytes(edit data, want)? else (edit file.Read(edit data, want))?;
        AssertEq(n, Len(data));
        AssertEq(n <= want, true);
        AssertEq(data.Capacity() >= n, true);
        if n == 0 {
            AssertEq(offset, 69633);
            eof += 1;
        }
        for i in 0..<n {
            AssertEq(data[i], (offset + i).WrappingU8());
        }
        Print("{n} {Len(data)} {data.Capacity()}");
        offset += n;
    }
    return Ok(());
}
'''


def adapter(folder, image, photo):
    # Se altera la expectativa de los cambios #79–81, nunca el programa ni las entradas.
    script = image/'codecs/tests/io/run.py'
    src = script.read_text()
    for original, current in [
        ('sig = default and command!=INTERPRETER', 'sig = False'),
        ("subprocess.run(['nexo','check'],cwd=probe,check=True)",
         "result = execute(['nexo','check','--json'], cwd=probe)\n"
         "    assert result.returncode==1 and b'NX-E0413' in result.stdout+result.stderr,result"),
        ("expect([exe],'file',sink,preexec_fn=restrict(fds=4),stdout=ERROR)",
         "expect([exe],'file',sink,preexec_fn=restrict(fds=4),stdout=OK)"),
        ("r.stderr.count(b'(INJECTED)')==1", "r.stderr.count(b'(INJECTED)')==int(n==1)"),
        ("assert b'EIO' in r.stderr and sink.read_bytes()==DATA",
         "assert (b'EIO' in r.stderr)==(n==1) and sink.read_bytes()==DATA"),
        ('invalid(bmp,b\'Failure.File(-9299)\',preexec_fn=restrict(fds=5))',
         'invalid(bmp,b\'Failure.File(-9299)\',preexec_fn=restrict(fds=4))'),
    ]:
        src = replace(src, original, current)
    (folder/'io-adjusted.py').write_text(src)
    sys.argv = [str(script), str(folder/'io'), '--built', str(folder/'io-old'), '--photo', str(photo)]
    exec(compile(src, str(script), 'exec'), {'__file__': str(script), '__name__': '__main__'})


def trace(out, tag, command, *, path=None, inject=None):
    logfile = out/(tag+'.log')
    args = ['strace', '-f', '-yy', '-s', '96', '-e',
            'trace=openat,close,dup,read,write,newfstatat,statx,rename,renameat,renameat2,unlink,unlinkat',
            '-o', logfile]
    if path:
        for item in path if isinstance(path, tuple) else (path,):
            args.extend(['-P', item])
    if inject:
        args.extend(['-e', 'inject='+inject])
    r = sp.run([*args, *command], capture_output=True, text=True, cwd=out, timeout=28,
               env={**os.environ, 'LC_ALL': 'C'})
    require(r.returncode == 0 and not r.stderr, (r.args, r.returncode, r.stdout, r.stderr))
    data = logfile.read_text()
    logfile.write_text(data.replace(str(out), '<prueba>').replace(str(out.parent), '<lado>'))
    return r.stdout, data


def simple(out, io, new):
    path = out/'close.bin'
    data = b'\0\xff\n\rA'
    path.write_bytes(bytes(9))
    result = {}
    cmd = [io, 'file', path]
    for n in (0, 1, 2):
        tag = f'file-{n}'
        actual, log = trace(out, tag, ['prlimit', '--nofile=4:4', '--', *cmd] if n == 0 else cmd,
                            path=path, inject=f'close:error=EIO:when={n}' if n else None)
        require(actual == ('Err(-9299)\n' if n == 1 or n == 0 and not new else 'Ok(())\n'), actual)
        require(log.count('(INJECTED)') == int(n == 1 or n == 2 and not new), log)
        require(('dup(' in log) != new and path.read_bytes() == data, log)
        if n:
            require(log.count('close(') == (1 if new else 2), log)
        result[tag] = actual
    return result


def flow_cases(out, flow, new):
    from PIL import Image
    src, tmp, dst = (out/x for x in ('source.bmp', 'private.tmp', 'target.qoi'))
    cmd = [flow, src, tmp, dst]
    result = {}
    original = b'original'
    pixels = bytes((11+17*x+37*y+53*c)%256 for y in range(2) for x in range(3) for c in range(3))

    def case(tag, expected, *, previous=False, limit=None, wire=None, path=None, inject=None):
        if previous:
            dst.write_bytes(original)
        else:
            dst.unlink(missing_ok=True)
        src.write_bytes(wire or bmp())
        launch = ['prlimit', f'--nofile={limit}:{limit}', '--', *cmd] if limit else cmd
        reply, log = trace(out, tag, launch, path=path, inject=inject)
        if expected == 'header':
            require('Kind.HeaderLimit' in reply and '65537' in reply or
                    'Kind.HeaderLimit' in reply and 'Field.Offset' in reply, reply)
        else:
            require(reply == expected, (tag, reply, expected, log[-700:]))
        require(not tmp.exists(), tag)
        if expected == SUCCESS:
            require(digest(dst) == QOI and not previous, tag)
            with Image.open(dst) as photo:
                require(photo.convert('RGB').tobytes() == pixels, tag)
        elif previous:
            require(dst.read_bytes() == original, tag)
        else:
            require(not dst.exists(), tag)
        if inject:
            if expected == EXISTING:
                require('(INJECTED)' not in log and not re.search(r'\brename(?:at2?)?\(', log), log)
            else:
                require(log.count('(INJECTED)') == 1 and 'EIO' in log, log)
        result[tag] = reply
        return log

    for n in (4, 5, 6):
        for previous in (False, True):
            success = n >= 6 or new and n == 5
            expected = FAILED if not success else EXISTING if previous else SUCCESS
            log = case(f'limit-{n}-{int(previous)}', expected, previous=previous, limit=n)
            if n == 5 and not previous:
                filtered = [s for s in log.splitlines() if str(tmp) in s]
                if new:
                    opened = [s for s in filtered if 'openat(' in s]
                    require(len(opened) == 2 and 'O_WRONLY' in opened[0] and 'O_RDONLY' in opened[1],
                            filtered)
                    require(not any('dup(' in s for s in filtered), filtered)
                    require([int(re.search(r'close\((\d+)', s)[1]) for s in filtered
                             if 'close(' in s] == [4, 3], filtered)
                    require([int(s.split(' = ')[-1]) for s in filtered if 'write(' in s] == [22, 6, 8], filtered)
                    require([int(s.split(' = ')[-1]) for s in filtered if 'read(' in s] == [36, 0], filtered)
                    require(any('rename' in s for s in filtered), filtered)
                else:
                    require(any('dup(4' in s and 'EMFILE' in s for s in filtered), filtered)
    opposite = case('order', 'Err(Failure.Order)\n', wire=bmp(False), limit=5)
    require(not any(str(tmp) in s and 'openat(' in s for s in opposite.splitlines()), opposite)
    case('offset65536', SUCCESS, wire=bmp(start=65536))
    case('offset65537', 'header', wire=bmp(start=65537))
    normal = case('reference', SUCCESS, path=tmp)
    events = [s for s in normal.splitlines() if str(tmp) in s]
    rename = next(re.search(r'(rename(?:at2?)?)\(', s)[1] for s in events if 'rename' in s)
    # SizeOf consulta el tamaño tras cerrar el escritor. Open comprueba después
    # el tipo antes de releer. El último stat pertenece a Move, probado aparte.
    reader = next(i for i, s in enumerate(events) if 'openat(' in s and 'O_RDONLY' in s)
    closed = max(i for i, s in enumerate(events[:reader]) if 'close(' in s)
    calls = [(i, match[1]) for i, s in enumerate(events)
             if (match := re.search(r'(newfstatat|statx)\(', s))]
    sizes = [(i, name) for i, name in calls if closed < i < reader]
    require(len(sizes) == 2 and calls[-1][0] > reader, events)
    offset, kind = sizes[0]
    ordinal = sum(name == kind and i <= offset for i, name in calls)
    # El ordinal se calcula sobre el archivo y la syscall de la traza positiva.
    failures = [('read', src, 'read', 1), ('write', tmp, 'write', 1),
                ('finish', tmp, 'close', 1), ('verify', tmp, 'read', 1),
                ('size', tmp, kind, ordinal), ('rename', tmp, rename, 1)]
    for name, path, syscall, n in failures:
        for previous in (False, True):
            expected = EXISTING if name == 'rename' and previous else FAILED
            case(name+str(int(previous)), expected, previous=previous, path=path,
                 inject=f'{syscall}:error=EIO:when={n}')
    second = case('second', SUCCESS, path=tmp, inject='close:error=EIO:when=2')
    target = second.index('(INJECTED)')
    reader = next(second.index(s) for s in second.splitlines() if 'openat(' in s and 'O_RDONLY' in s)
    require((reader < target) == new, 'El segundo cierre corresponde a otro descriptor')
    return result


def probe(out, name, source):
    path = out/(name+'.n')
    path.write_text(source)
    sp.run(['nexo', *FLAGS, f'{out}=project', path.name, '-o', out/name], cwd=out, check=True)
    return [('native', [out/name]), ('interpreter', ['nexo', 'run', '--no-hot', path.name])]


def probes(out, new):
    result = {}
    path = out/'text.bin'
    path.touch()
    for engine, cmd in probe(out, 'save', SINK):
        for bad in (False, True):
            tag = f'save-{engine}-{int(bad)}'
            response, log = trace(out, tag, [*cmd, path], path=path, inject='close:error=EIO:when=1+' if bad else None)
            require(path.read_bytes() == b'abcz' and log.count('(INJECTED)') == (4 if bad else 0), tag)
            require(response == ('Err(-9299)\n' if bad and new else 'Ok(())\n')*4, response)
            result[tag] = response
    for engine, cmd in probe(out, 'print', CONSOLE):
        rd, wr = os.pipe()
        os.close(rd)
        try:
            r = sp.run(cmd, cwd=out, stdout=wr, stderr=sp.PIPE, restore_signals=True, timeout=20)
        finally:
            os.close(wr)
        require(r.returncode == (-signal.SIGPIPE if new or engine == 'native' else 1),
                (engine, r.returncode, r.stderr))
        result['print-'+engine] = r.returncode
    data = out/'input.bin'
    data.write_bytes(bytes(range(256))*272+b'\0')
    for engine, cmd in probe(out, 'read', READ):
        for mode in ('file', 'console'):
            with data.open('rb') as f:
                r = sp.run([*cmd, mode], cwd=out, stdin=f, capture_output=True, text=True, timeout=45)
            require(not r.returncode and not r.stderr, (r.stdout, r.stderr))
            chunks = [tuple(map(int, x.split())) for x in r.stdout.splitlines()]
            require(sum(k for k, _, _ in chunks) == 69633 and [v[0] for v in chunks[-2:]] == [0, 0],
                    chunks)
            if new or engine == 'native':
                require(min(cap for _, _, cap in chunks) >= 4096 and max(cap for _, _, cap in chunks) > 4096,
                        chunks)
            else:
                require(chunks[-1][2] == 0, chunks)
            result['read-'+engine+'-'+mode] = chunks
    return result


def main(folder, photo):
    require(digest(photo) == PHOTO, 'Foto')
    image = folder/'source/Nexo.Image'
    new = read(folder/'local.json')['revision'] == TARGET
    historical = read(folder/'sources.json')['commit'] == PRODUCT
    if new and historical:
        adapter(folder, image, photo)
    bin_path = folder/('io-old' if new and historical else 'io')
    out = folder/'transport'
    out.mkdir()
    api = runpy.run_path(str(image/"codecs/tests/io/run.py"))
    api["closed"](out, api["INTERPRETER"], False)
    data = dict(simple=simple(out, bin_path/'iocheck', new),
                flow=flow_cases(out, bin_path/'flow', new), probes=probes(out, new))
    write(out/'report.json', data)
    print('Cierres de archivo, límites, publicación, SIGPIPE y lecturas comprobados.')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
