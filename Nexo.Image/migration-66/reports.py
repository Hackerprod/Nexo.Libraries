"""Informes completos de los 17 proyectos y controles de resolución en copia."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess as sp
import tempfile
import tomllib

from origin import FLAGS, HERE, INITIAL, TARGET, activate, check, digest, line, read, require, write

CORE = ('examples/consumer', 'examples/uses', 'tests/storage', 'tests/properties',
        'bench/nexo', 'bench/apps', 'examples/transform', 'tests/transform', 'bench/transform/nexo')
FORMATS = ('codecs', 'codecs/tests', 'codecs/tests/external', 'codecs/tests/space',
           'codecs/tests/io', 'codecs/bench/nexo', 'examples/flow')
PROJECTS = ('', *CORE, *FORMATS)
LOCKS = tuple(k for k in PROJECTS if k not in ('', 'codecs/tests/io'))
PROJECT = {'': 'image', 'codecs': 'codecs'}
ACTIVE_TEST_FILES = {
    'codecs/tests': ('main.n', 'parts.n', 'policy.n', 'promises.n', 'boundaries.n'),
    'codecs/tests/external': ('main.n', 'pair.n'),
    'codecs/tests/space': ('main.n', 'stream.n'),
    'codecs/tests/io': ('main.n',),
}
API = 'f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589'
CODECS = '48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413'


def clone(source, folder):
    for path in source.rglob('*'):
        if path.is_file() and (path.suffix == '.n' or path.name in ('nexo.lock', 'nexo.toml')):
            target = folder/path.relative_to(source)
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, target)
    return folder/'Nexo.Image'


def command(cwd, *args, failed=False, timeout=240):
    p = sp.run(args, cwd=cwd, capture_output=True, timeout=timeout)
    require(p.returncode > 0 if failed else p.returncode == 0,
            (cwd, args, p.returncode, p.stdout[-1024:], p.stderr[-2048:]))
    if failed:
        return (p.stdout+p.stderr).decode()
    require(not p.stderr, (cwd, args, p.stderr[:1024]))
    return p.stdout


def packages(image):
    with tempfile.TemporaryDirectory() as tmp:
        copy = clone(image.parent, Path(tmp))
        require(set(PROJECTS) == {str(p.parent.relative_to(copy)) if p.parent != copy else ''
                                  for p in copy.rglob('nexo.toml')}, 'Proyectos')
        hashes = {}
        for project in PROJECTS:
            path = copy/project
            manifest = tomllib.loads((path/'nexo.toml').read_text())
            version = '0.1.0' if project in CORE[:6] else '0.2.0' if project in CORE else '0.3.0'
            require(manifest['package']['version'] == version, project)
            lock = path/'nexo.lock'
            if project not in LOCKS:
                require(not lock.exists() and 'dependencies' not in manifest, project)
                continue
            original = lock.read_bytes()
            table = tomllib.loads(original.decode())
            require(table.keys() == {'format', 'package'} and table['format'] == 1, table)
            names = [x['name'] for x in table['package']]
            require(names == sorted(set(names)), names)
            for item in table['package']:
                base = (path/item['path']).resolve(strict=True)
                info = tomllib.loads((base/'nexo.toml').read_text())
                require(info['package']['version'] == item['version'] and
                        info['package']['name'] == item['name'] and
                        sorted(info.get('dependencies', {})) == item.get('dependencies', []), item)
            require(set(manifest['dependencies']) <= set(names), project)
            for _ in range(2):
                command(path, 'nexo', 'lock')
                require(lock.read_bytes() == original, ('Bloqueo distinto', project))
                command(path, 'nexo', 'lock', '--check')
            hashes[project] = digest(lock)
        manifest = copy/'codecs/nexo.toml'
        old = manifest.read_text()
        version = tomllib.loads(old)['dependencies']['compression']['version']
        manifest.write_text(old.replace(f'version = "{version}"', 'version = "0.0.1"'))
        rejected = command(copy/'codecs', 'nexo', 'lock', failed=True)
        require('compression' in rejected.lower(), rejected)
        manifest.write_text(old)
        command(copy/'codecs', 'nexo', 'lock', '--check')
        # Sólo el núcleo y su consumidor quedan en el segundo control.
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)/'Nexo.Image'
            root.mkdir()
            for path in [*image.glob('*.n'), image/'nexo.toml']:
                shutil.copyfile(path, root/path.name)
            consumer = root/CORE[0]
            shutil.copytree(image/CORE[0], consumer)
            for path in [root, consumer]:
                command(path, 'nexo', 'check')
            command(consumer, 'nexo', 'lock', '--check')
            output = command(consumer, 'nexo', 'run', '--no-hot').decode().strip()
            require(output == '[81, 9, 2, 83, 10, 4, 85]', output)
        return dict(locks=hashes, invalid_version=rejected.replace(tmp, '<copia>'), isolated=output)


def reports(image, out):
    for project in PROJECTS:
        path = image/project
        tag = project.replace('/', '-') or 'image'
        actions = {'check': ['check', '--json'], 'costs': ['check', '--costs', '--json'],
                   'trust': ['check', '--trust', '--json'], 'doc': ['doc', '--json'],
                   'fmt': ['fmt', '.', '--check']}
        if project in PROJECT:
            actions['private'] = ['doc', '--all', '--json']
        if project in LOCKS:
            actions['lock'] = ['lock', '--check']
        if project in ACTIVE_TEST_FILES:
            actions['test'] = ['test', '--json', *ACTIVE_TEST_FILES[project]]
        for label, args in actions.items():
            if label == 'fmt' and not project:
                roots = sorted(file.name for file in image.glob('*.n'))
                args = ['fmt', *roots, '--check']
            data = command(path, 'nexo', *args)
            (out/(tag+'.'+label)).write_bytes(data)
        print(project or 'image', 'informes verificados', flush=True)


def bmp(top=True, start=54):
    rows = [bytes((11+17*x+37*y+53*c) % 256 for x in range(3) for c in (2, 1, 0))+
            bytes([129, 128, 127]) for y in range(2)]
    header = struct.pack('<2sIIIIiiHHIIiiII', b'BM', start+24, 0, start, 40, 3,
                         -2 if top else 2, 1, 24, 0, 24, 0, 0, 0, 0)
    return header+bytes(start-54)+b''.join(rows if top else reversed(rows))


def clients(image, out):
    binaries = out/'clients'
    binaries.mkdir(exist_ok=True)
    source = binaries/'input.bmp'
    source.write_bytes(bmp())
    expected = bytes((11+17*x+37*y+53*c)%256 if c < 3 else 255
                     for y in range(2) for x in range(3) for c in range(4))
    audit = {}
    for project in PROJECTS:
        if project in PROJECT:
            continue
        tag = project.replace('/', '-')
        exe = binaries/tag
        path = image/project
        command(path, 'nexo', *FLAGS, f'{image.parent}=project', '-o', exe)
        modes = [()]
        if project == 'codecs/tests':
            modes.extend([('policy',), ('bounds',)])
        if project == 'codecs/tests/space':
            modes.append(('small',))
        if project == 'codecs/tests/io':
            modes = [('file', binaries/'transport.bin')]
        if project == 'codecs/tests/external':
            modes = [('read', 'bmp', source, binaries/'output.rgba', '3', '2', '4')]
        entries = []
        for mode in modes:
            reports = []
            for cmd in (['nexo', 'run', '--no-hot', *(['--'] if mode else [])], [exe]):
                if mode and mode[0] in ('read', 'file'):
                    dest = mode[3] if mode[0] == 'read' else mode[1]
                    dest.unlink(missing_ok=True)
                # Las dos comprobaciones de límites pertenecen también al corpus.
                # Se usa su registro íntegro sólo para esta misma invocación.
                prior = (out/'logs'/(mode[0]+'.json')
                         if project == 'codecs/tests' and mode and cmd[0] == 'nexo' else None)
                if prior and prior.is_file():
                    saved = read(prior)
                    require(saved['command'] == [*cmd, *mode] and saved['cwd'] == str(path) and
                            saved['verified'] and saved['exit'] == 0 and not saved['stderr'], prior)
                    b = saved['stdout']
                else:
                    b = command(path, *cmd, *mode, timeout=1800 if prior else 240).decode()
                if project == 'bench/nexo':
                    fields = b.split()
                    require(fields[:1]+fields[2:] == ['2', '1184', '4205', '4205', '0', '0']
                            and int(fields[1]) > 0, fields)
                    b = ' '.join(fields[:1]+['<ns>']+fields[2:])
                if mode and mode[0] in ('read', 'file'):
                    require(dest.read_bytes() == (expected if mode[0] == 'read' else b'\0\xff\n\rA'), tag)
                reports.append(b)
            require(reports[0] == reports[1], (tag, reports))
            entries.append(dict(mode=mode[0] if mode else '', stdout=reports[0]))
        audit[project] = dict(binary=digest(exe), cases=entries)
        print(project, entries, flush=True)
    write(out/'clients.json', audit)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('part', choices=['reports', 'clients'])
    a = p.parse_args()
    folder = a.folder.resolve()
    image = activate(folder)
    check(folder)
    out = folder/'reports'
    out.mkdir(exist_ok=True)
    if a.part == 'reports':
        reports(image, out)
        write(out/'packages.json', packages(image))
    else:
        clients(image, folder)
    check(folder)


if __name__ == '__main__':
    main()
