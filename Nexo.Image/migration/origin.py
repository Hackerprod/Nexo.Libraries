"""Exporta los objetos Git exactos, identifica la herramienta y aísla las salidas."""
from hashlib import file_digest, sha256
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import shlex
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PRODUCT = '4b106d596b30fe6e8f5576d7a9dccdbd8a33837d'
TREES = {'Nexo.Image': 'c8f13a339b4da78b6486463e561d846a733c3304',
         'Nexo.UI': '2abcbf9a1dc0f6e2fbbe4b93dfea0cd6ed06e048',
         'Nexo.Compression': '0f768de9496bd7f22a1340e5b82bb2478cbef882'}
MANIFEST = '76a27941d7d7233332a9aab8f740518f59ed400d77a58cac3681bc82aef4109c'
INITIAL = 'bc58b9b20bae1bdea09893579591d61b54f5f867'
TARGET = '07ac8865adada732f82f264d90a5fce9d33709a0'
BINARIES = {INITIAL: 'ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910',
            TARGET: '186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d'}
THREADS = ('GOMAXPROCS', 'VIPS_CONCURRENCY', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
           'RAYON_NUM_THREADS', 'MALLOC_ARENA_MAX', 'CARGO_BUILD_JOBS')
FLAGS = ['build', '--no-hot', '--stack', '8', '--map-path']
QOI = '7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a'


def require(good, reason):
    if not good:
        raise ValueError(reason)


def line(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                       allow_nan=False) + '\n').encode()


def read(path):
    b = path.read_bytes()
    v = json.loads(b)
    require(line(v) == b, f'JSON canónico en {path}')
    return v


def write(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_bytes(line(value))
    temporary.replace(path)


def signature(value):
    return sha256(line(value)).hexdigest()


def digest(path):
    with Path(path).open('rb') as fp:
        return file_digest(fp, 'sha256').hexdigest()


def inventory(folder):
    result = {}
    require(folder.is_dir() and not folder.is_symlink(), folder)
    for path in sorted(folder.rglob('*')):
        require(not path.is_symlink(), path)
        if not path.is_dir():
            require(path.is_file(), path)
            result[path.relative_to(folder).as_posix()] = digest(path)
    return result


def capture(*cmd, cwd=REPO):
    return sp.check_output(cmd, cwd=cwd, text=True, timeout=120).strip()


def git(*args, cwd=REPO):
    return capture('git', '--no-optional-locks', *args, cwd=cwd)


def tree(commit, folder):
    return git('rev-parse', '--verify', f'{commit}:{folder}')


def export(folder, commit):
    require(len(commit) == 40 and git('rev-parse', '--verify', commit+'^{commit}') == commit, commit)
    roots = {key: tree(commit, key) for key in TREES}
    require(roots['Nexo.UI'] == TREES['Nexo.UI'], 'Cambió UI')
    if commit == PRODUCT:
        require(roots == TREES, roots)
    folder.mkdir()
    expected = {}
    rows = git('-c', 'core.quotePath=false', 'ls-tree', '-r', commit, '--', *TREES).splitlines()
    with sp.Popen(['git', 'cat-file', '--batch'], cwd=REPO, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
        for row in rows:
            fields, name = row.split('\t', 1)
            mode, kind, oid = fields.split()
            require(mode in ('100644', '100755') and kind == 'blob' and name not in expected, row)
            path = folder/name
            require(path.resolve().is_relative_to(folder), name)
            proc.stdin.write((oid+'\n').encode())
            proc.stdin.flush()
            actual, what, size = proc.stdout.readline().decode().split()
            require((actual, what) == (oid, kind), name)
            data = proc.stdout.read(int(size))
            require(len(data) == int(size) and proc.stdout.read(1) == b'\n', name)
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
            if mode == '100755':
                path.chmod(0o755)
            expected[name] = sha256(data).hexdigest()
        proc.stdin.close()
        require(proc.wait(timeout=30) == 0, 'git cat-file')
    if commit == PRODUCT:
        require(len(expected) == 613 and signature(expected) == MANIFEST, signature(expected))
    require(inventory(folder) == expected, 'Exportación')
    return dict(commit=commit, trees=roots, files=expected, sha256=signature(expected))


def compiler(revision, binary=None):
    root = Path(os.environ['NEXO_REF']).resolve()
    exe = Path(binary or shutil.which('nexo')).resolve()
    info = json.loads(capture(exe, 'version', '--json'))
    require(info == dict(version='0.9.0', revision=revision, dirty=False), info)
    require(digest(exe) == BINARIES[revision], 'Ejecutable no fijado para la serie')
    require(git('rev-parse', 'HEAD', cwd=root) == revision and
            not git('status', '--porcelain', cwd=root), 'Árbol del compilador')
    return dict(binary=digest(exe), path='<bin>/'+exe.name, version=info,
                std=inventory(root/'compilador/std'), rt=inventory(root/'compilador/rt'))


def identity(revision, binary=None):
    require(__debug__ and sys.version_info[:3] == (3, 12, 14), 'Python 3.12.14 sin -O')
    require(platform.machine() == 'x86_64' and sys.platform == 'linux', 'Plataforma')
    require(not any(os.getenv(k) for k in ('LD_PRELOAD', 'CFLAGS', 'CPPFLAGS', 'LDFLAGS',
                                           'CARGO_ENCODED_RUSTFLAGS', 'RUSTFLAGS')), 'Banderas')
    require(capture('gcc', '-dumpfullversion') == '14.2.0', 'GCC')
    tools = {'python': sys.executable, 'gcc': 'gcc', 'ld': 'ld', 'objdump': 'objdump',
             'go': 'go', 'rust': 'rustc', 'cargo': 'cargo'}
    host = {}
    for k, cmd in tools.items():
        path = Path(shutil.which(cmd)).resolve()
        ver = capture(cmd, 'version' if k == 'go' else '--version')
        host[k] = dict(name=path.name, sha256=digest(path), version=ver)
    return dict(compiler=compiler(revision, binary), host=host, libc=platform.libc_ver()[1],
                target=capture('gcc', '-dumpmachine'), flags=[*FLAGS, '<raíz>=project'])


def activate(folder):
    env = read(folder/'local.json')
    tool = Path(env['binary'])
    require(tool == Path(shutil.which('nexo')).resolve() and
            env['root'] == str(Path(os.environ['NEXO_REF']).resolve()), 'Rutas activas')
    require(read(folder/'tools.json') == identity(env['revision']), 'Herramienta o estándar')
    os.environ.update({k: '1' for k in THREADS}, PYTHONDONTWRITEBYTECODE='1',
                      GIT_OPTIONAL_LOCKS='0', NEXO_CACHE='no', CARGO_NET_OFFLINE='true')
    for name in ('TMPDIR', 'CARGO_HOME', 'CARGO_TARGET_DIR', 'GOCACHE', 'GOPATH', 'XDG_CACHE_HOME'):
        path = folder/name.lower()
        path.mkdir(exist_ok=True)
        os.environ[name] = str(path)
    # Los paquetes exportados no necesitan repositorio de trabajo. Sólo se
    # redirigen las consultas al histórico lanzadas desde su propia raíz.
    directory = folder/'commands'
    directory.mkdir(exist_ok=True)
    helpers = {'git': shutil.which('git'), 'nexo': str(tool)}
    for cmd in helpers:
        path = directory/cmd
        if cmd == 'nexo':
            q = shlex.quote
            source = f'from origin import dispatch; dispatch("nexo", {str(tool)!r}, {str(folder)!r})'
            path.write_text('#!/bin/sh\n' +
                f'if [ "$1" = build ]; then PYTHONPATH={q(str(HERE))} {q(sys.executable)} -B -c {q(source)} "$@" || exit 1; fi\n' +
                f'exec {q(str(tool))} "$@"\n')
            path.chmod(0o700)
            continue
        path.write_text(f'#!{sys.executable} -B\n'+
            f'import os, sys\nsys.path.insert(0, {str(HERE)!r})\n'+
            f'from origin import dispatch\ndispatch({cmd!r}, {helpers[cmd]!r}, {str(folder)!r})\n')
        path.chmod(0o700)
    os.environ['PATH'] = str(directory)+os.pathsep+os.environ['PATH']
    return folder/'source/Nexo.Image'


def dispatch(cmd, path, name):
    args = sys.argv[1:]
    folder = Path(name)
    if cmd == 'git':
        if args[:1] == ['-C'] and Path(args[1]).resolve() == folder/'source':
            args[1] = str(REPO)
        elif Path.cwd().is_relative_to(folder/'source') and args[:1] != ['-C']:
            args = ['-C', str(REPO), *args]
    elif 'build' in args:
        local = read(folder/'local.json')
        require(compiler(local['revision'], path) == read(folder/'tools.json')['compiler'],
                'Identidad anterior a build')
        with (folder/'builds.jsonl').open('ab') as log:
            log.write(line(dict(cwd=str(Path.cwd()), command=[path, *args], revision=local['revision'],
                                sha256=BINARIES[local['revision']])))
        return
    os.execv(path, [path, *args])


def check(folder):
    source = read(folder/'sources.json')
    require(inventory(folder/'source') == source['files'] and
            signature(source['files']) == source['sha256'], 'Cambió la exportación')
    local = read(folder/'local.json')
    require(read(folder/'tools.json') == identity(local['revision'], local['binary']), 'Entorno')
    return source


def prepare(folder, revision, commit):
    folder.mkdir(parents=True)
    tool = identity(revision)
    write(folder/'tools.json', tool)
    write(folder/'local.json', dict(revision=revision, root=str(Path(os.environ['NEXO_REF']).resolve()),
                                    binary=str(Path(shutil.which('nexo')).resolve())))
    write(folder/'sources.json', export(folder/'source', commit))
    print(revision, commit, check(folder)['sha256'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('revision', choices=BINARIES)
    p.add_argument('--commit', default=PRODUCT)
    a = p.parse_args()
    prepare(a.folder.resolve(), a.revision, a.commit)
