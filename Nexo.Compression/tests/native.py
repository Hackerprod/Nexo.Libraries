"""Construye exclusivamente las referencias del banco, fuera del producto."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

from matrix import ROOT

ARCHIVES = {
    'zlib': ('1.4', '02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584'),
    'libdeflate': ('1.27', 'fd87458fadf2cbac51d66762c81f41ed7c7a2bb42047f3c4e6cb74675bae9c72'),
}
CFLAGS = ['-O3', '-DNDEBUG', '-std=gnu11']
ZLIB = 'adler32 crc32 deflate inffast inflate inftrees trees zutil'.split()


def command(args, cwd=None, env=None):
    subprocess.run(args, check=True, timeout=300, cwd=cwd, env=env)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_c(work, archives):
    if sys.byteorder != 'little':
        raise RuntimeError('El banco de referencia requiere una máquina little-endian')
    out = Path(work).resolve()
    include, libs = [], []
    for name, (version, digest) in ARCHIVES.items():
        archive = Path(archives) / f'{name}.tar.gz'
        if sha(archive) != digest:
            raise ValueError(f'SHA-256 de {archive}')
        with tarfile.open(archive) as f:
            f.extractall(out, filter='data')
        source = out / f'{name}-{version}'
        sources = ([source / f'{unit}.c' for unit in ZLIB] if name == 'zlib' else
                   sorted((source / 'lib').rglob('*.c')))
        include += ['-I', source]
        objects = []
        for idx, file in enumerate(sources):
            obj = out / f'{name}_{idx}.o'
            command(['gcc', *CFLAGS, '-I', source, '-c', file, '-o', obj])
            objects.append(obj)
        lib = out / f'{name}.a'
        lib.unlink(missing_ok=True)
        command(['ar', 'rcs', lib, *objects])
        libs.append(lib)
    exe = out / 'oracle-c'
    command(['gcc', *CFLAGS, '-Wall', '-Wextra', *include, ROOT / 'tests/oracle.c', *libs, '-o', exe])
    return exe, include, libs


def build_rust(work, manifest, name):
    target = Path(os.environ.get('CARGO_TARGET_DIR', Path(work) / 'cargo-target')).resolve()
    command(['cargo', 'build', '--offline', '--locked', '--release', '--manifest-path',
             manifest, '--target-dir', target, '--bin', name])
    exe = Path(work).resolve() / name
    shutil.copy2(target / 'release' / name, exe)
    return exe
