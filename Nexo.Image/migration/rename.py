"""Reproduce #88 con archivos desechables. El incumplimiento del contrato termina con estado 1."""
from pathlib import Path
import re
import sys

from origin import digest, require, write
from reports import bmp
from transport import EXISTING, FAILED, QOI, SUCCESS, probe, trace

MOVE = '''use std.fs;
use std.cli;
fn Main() {
    Print(fs.Rename(cli.Get(0).Or(""), cli.Get(1).Or("")));
}
'''


def check(folder):
    out = folder/'publication'
    out.mkdir(mode=0o700)
    example = folder/'source/Nexo.Image/examples/flow'
    native = (folder/'io-old/flow' if (folder/'io-old/flow').exists() else folder/'io/flow')
    source = out/'source.bmp'
    source.write_bytes(bmp())
    cases = {'move': probe(out, 'move', MOVE), 'flow': [
        ('native', [native, source]),
        ('interpreter', ['nexo', 'run', '--no-hot', example, '--', source]),
    ]}
    tests = {}
    failures = []
    for name, commands in cases.items():
        flow = name == 'flow'
        for engine, cmd in commands:
            stats = {}
            for mode in ('free', 'occupied', 'source', 'target', 'rename'):
                tag = f'{name}-{engine}-{mode}'
                path = out/tag
                path.mkdir(mode=0o700)
                src, dst = path/'new', path/'keep'
                if not flow:
                    src.write_bytes(b'NEW')
                if mode in ('occupied', 'source', 'target'):
                    dst.write_bytes(b'PRI')

                def state():
                    return {p.name: p.read_bytes().hex() for p in (src, dst) if p.is_file()}
                before = state()
                target = src if mode in ('source', 'rename') else dst if mode == 'target' else None
                inject = None
                if target:
                    syscall, nth = stats[mode]
                    inject = f'{syscall}:error=EIO:when={nth}'
                result, data = trace(out, tag, [*cmd, src, dst], path=target or (src, dst), inject=inject)
                after = state()
                tests[tag] = dict(before=before, stdout=result, after=after, injection=inject,
                                  target=target.name if target else None)
                require(data.count('(INJECTED)') == int(bool(inject)), tag)
                if mode == 'free':
                    require(result == (SUCCESS if flow else 'Ok(())\n') and not src.exists(), tag)
                    require(digest(dst) == QOI if flow else dst.read_bytes() == b'NEW', tag)
                    rename, = re.findall(r'\b(rename(?:at2?)?)\(', data)
                    stats['rename'] = (rename, 1)
                    # Con destino libre sólo se consulta el temporal hasta Move.
                    # Con destino ocupado hay dos consultas más durante la retirada.
                    for p, key in ((src, 'source'), (dst, 'target')):
                        calls = [m[1] for line in data.splitlines()
                                 if str(p) in line and (m := re.search(r'\b(newfstatat|statx)\(', line))]
                        require(calls, key)
                        stats[key] = (calls[-1], calls.count(calls[-1]))
                elif mode == 'occupied':
                    require(result == (EXISTING if flow else 'Err(-9203)\n') and before == after, tag)
                    require(not re.search(r'\brename(?:at2?)?\(', data), tag)
                elif mode == 'rename':
                    require(result == (FAILED if flow else 'Err(-9299)\n') and before == after, tag)
                elif result in (SUCCESS, 'Ok(())\n'):
                    require(not src.exists() and before != after, tag)
                    require(digest(dst) == QOI if flow else dst.read_bytes() == b'NEW', tag)
                    failures.append(tag)
                else:
                    require(result.startswith('Err(') and before == after, tag)
    report = dict(cases=tests, failures=failures, source=digest(out/'move.n'), bmp=digest(source),
                  move=digest(out/'move'), flow=digest(native))
    write(out/'report.json', report)
    if failures:
        raise AssertionError('#88, destino previo sustituido con EIO en metadatos', failures)


if __name__ == '__main__':
    check(Path(sys.argv[1]))
