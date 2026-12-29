"""Compilación identificada y control de los 29 caminos antes de cualquier medición."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

from design import HERE, ROOT, REVISION, THREADS, digest, manifest, require, sources

FLAGS = ['--no-hot', '--stack', '8']
TOOLS = ('N', 'R', 'O', 'launch')


def command(*args, cwd=HERE):
    return subprocess.check_output(args, text=True, cwd=cwd, timeout=360).strip()


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n')


def launcher(folder):
    # Parte del lanzador archivado. El descriptor del PID es ajeno a stdout/stderr.
    text = (ROOT/'bench/launch.c').read_text()
    for before, after in [
        ('long kib = number(argv[3], 0, 1L << 30);',
         'long kib = 0;\n    int pipefd = (int)number(argv[3], 3, 1L << 30);'),
        ('if (pid == 0) {', 'if (pid == 0) {\n        close(pipefd);'),
        ('    alarm(seconds);', '''    alarm(seconds);
    if (dprintf(pipefd, "%d\\n", (int)pid) < 0) kill(pid, SIGKILL);
    close(pipefd);''')
    ]:
        require(text.count(before) == 1, before)
        text = text.replace(before, after)
    (folder/'launch.c').write_text(text)
    command('gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
            folder/'launch.c', '-o', folder/'launch')


def identity(revision, development):
    if development:
        return 'development'
    available = (ROOT.parent/'.git').exists()
    if not revision and available:
        revision = command('git', 'rev-parse', 'HEAD')
    require(revision and re.fullmatch('[a-f0-9]{40}', revision), 'Falta el SHA de la exportación')
    if available:
        for path, expected in sources().items():
            ref = subprocess.check_output(['git', 'show', f'{revision}:Nexo.Image/{path}'], cwd=ROOT)
            require(sha256(ref).hexdigest() == expected, f'Cambió {path} desde {revision}')
    return revision


def loops(path):
    text = path.read_text()
    found = {}
    for fmt in ['Gray8', 'GrayAlpha8', 'Rgb8', 'Rgba8', 'local']:
        suffix = '_Local' if fmt == 'local' else '_Batch_'+fmt
        begin = re.search(r'^static [^\n]+ f\d+'+suffix+r'\(nx_t_Job\*[^\n]*\{$', text, re.M)
        require(begin, 'Falta la función '+fmt)
        body = text[begin.start():text.index('\n}', begin.end())]
        parts = body.split('nx_time_ticks()')
        require(len(parts) == 3, 'Relojes '+fmt)
        batch = parts[1]
        calls = ['_ApplyLocal('] if fmt == 'local' else ['_'+fmt+'_Run(', '_Destination_'+fmt+'(', '_Sample(']
        require(all(name in batch for name in calls) and '_Barrier(' not in batch, 'Lote '+fmt)
        require(any(batch.index(label+':') < batch.rindex('goto '+label+';')
                    for label in re.findall(r'goto (B\d+);', batch) if label+':' in batch), 'Bucle '+fmt)
        found[fmt] = {'calls': calls, 'sha256': sha256(batch.encode()).hexdigest()}
    return found


def build(folder, include, revision):
    folder.mkdir(parents=True, exist_ok=True)
    require(not folder.is_relative_to(ROOT), 'Usa una carpeta temporal fuera del paquete')
    ref = Path(os.environ['NEXO_REF'])
    require(command('git', 'rev-parse', 'HEAD', cwd=ref) == REVISION, 'Revisión de Nexo')
    require((HERE/'rust/Cargo.lock').read_bytes() == (ROOT/'bench/rust/Cargo.lock').read_bytes(), 'Cargo.lock')
    (folder/'manifest.csv').write_bytes(manifest())
    launcher(folder)
    nx = HERE/'nexo'
    for args in [('lock', '--check'), ('fmt', '.', '--check'), ('check',)]:
        command('nexo', *args, cwd=nx)
    for option in ('trust', 'costs'):
        value = json.loads(command('nexo', 'check', '--'+option, '--json', cwd=nx))
        require(not value['errors'], option)
        if option == 'trust':
            require(all(m['library'] and not m['links'] for m in value['modules']), option)
        else:
            f = next(f for f in value['functions'] if f['name'] == 'Destination')
            require(f['allocates'] == 'never' and len(f['uses']) == 4
                    and all(u['allocates'] == 'never' for u in f['uses']), f)
    command('nexo', 'build', *FLAGS, '--emit-c', '-o', folder/'nexo.c', cwd=nx)
    command('nexo', 'build', *FLAGS, '-o', folder/'N', cwd=nx)
    require(command('nexo', 'run', '--no-hot', cwd=nx) == command(folder/'N', cwd=nx), 'Ejemplo Nexo')
    target = Path(os.environ.get('CARGO_TARGET_DIR', folder/'target')).resolve()/'transform'
    require(not target.is_relative_to(ROOT), 'El target de Cargo debe ser externo')
    rust = ['cargo', 'build', '--release', '--locked', '--offline']
    command(*rust, '--target-dir', target, cwd=HERE/'rust')
    shutil.copy2(target/'release/transform-check', folder/'R')
    cpp = ['g++', '-std=c++17', '-O3', '-DNDEBUG', 'opencv.cpp',
           '-l:libopencv_core.so.410', '-l:libopencv_imgproc.so.410']
    command(*cpp, '-I'+str(include), '-o', folder/'O')
    versions = {k: command(k, '--version').splitlines()[0] for k in ('nexo', 'rustc', 'cargo', 'gcc', 'g++')}
    versions['opencv'] = command(folder/'O')
    versions['python'] = sys.version.split()[0]
    require(versions['opencv'].startswith('4.10.0 1 0 '), versions['opencv'])
    libs = {}
    for e in TOOLS:
        for lib in re.findall(r' => (/[^ ]+)', command('ldd', folder/e)):
            libs[Path(lib).name] = digest(Path(lib))
    locks = tomllib.loads((HERE/'rust/Cargo.lock').read_text())['package']
    headers = {str(p.relative_to(include)): digest(p) for p in sorted((include/'opencv2').rglob('*')) if p.is_file()}
    require('opencv2/imgproc.hpp' in headers and 'opencv2/core.hpp' in headers, 'Cabeceras OpenCV')
    from model import verify, np
    versions['numpy'] = np.__version__
    write(folder/'check.json', verify(folder))
    info = dict(revision=revision, nexo=REVISION, versions=versions, nexo_exe=digest(Path(shutil.which('nexo'))),
                emitted=loops(folder/'nexo.c'), flags={'N': FLAGS, 'R': rust, 'O': cpp}, sources=sources(), libraries=libs, cargo=locks,
                headers=sha256(json.dumps(headers, sort_keys=True).encode()).hexdigest(),
                sha256={p: digest(folder/p) for p in (*TOOLS, 'nexo.c', 'launch.c', 'manifest.csv', 'check.json')})
    write(folder/'build.json', info)
    print(f'29 rutas verificadas en {revision}.', flush=True)


def verify_build(folder, dev=False):
    meta = json.loads((folder/'build.json').read_text())
    require(dev or meta['revision'] != 'development', 'Compilación provisional')
    require(meta['sources'] == sources() and meta['nexo'] == REVISION, 'Cambió el código o el compilador')
    for name, expected in meta['sha256'].items():
        require(digest(folder/name) == expected, name)
    require((folder/'manifest.csv').read_bytes() == manifest(), 'Calendario')
    return meta


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--include', type=Path, default=Path('/usr/include/opencv4'))
    parser.add_argument('--revision', help='SHA íntegro al trabajar desde git archive')
    parser.add_argument('--development', action='store_true', help='Prueba sin serie publicable')
    args = parser.parse_args()
    require(sys.version_info[:3] == (3, 12, 14) and __debug__, 'Python 3.12.14 sin -O')
    os.environ.update(THREADS)
    build(args.folder.resolve(), args.include.resolve(), identity(args.revision, args.development))
