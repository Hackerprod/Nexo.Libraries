"""Identidades, extracciones y registro de las comparaciones de 0.2.0."""
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import tarfile
import time
import zlib

if not __debug__:
    raise SystemExit('No se admite -O.')

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRODUCT = '21d076782fa7366942353c1609618c8b67202fbd'
EARLIER = '142e0be56c4ead06e9ec0c28fc455f3c37dfa58b'
TREE = 'ccfea930d10c9d0f1ac21b13c909d3853d2548ec'
MANIFEST = '3e3e971bb7c27ee05eb9381637c73978a4c2357316e93bbcc04f744848dfb390'
COMPILERS = {
    'A': ('bc58b9b20bae1bdea09893579591d61b54f5f867',
          'ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910'),
    'B': ('07ac8865adada732f82f264d90a5fce9d33709a0',
          '186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d'),
}
CLIENTS = ('tests/stream', 'examples/consumer', 'bench/nexo')
DEFAULT = [1 << 26, 1 << 28, 65536, 1024, 131072]
LARGE = [1 << 29, 1 << 29, 65536, 1024, 131072]
ENV = dict(PATH='/usr/bin:/bin', LC_ALL='C', TZ='UTC')


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def dump(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_name(path.name + '.part')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + '\n')
    tmp.replace(path)


def load(path):
    return json.loads(path.read_text())


def text(*cmd, cwd=ROOT, timeout=240):
    return subprocess.check_output(cmd, cwd=cwd, timeout=timeout, text=True).strip()


def git(*args):
    return text('git', *args)


def tree(root):
    return {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob('*')) if p.is_file()}


def sums(files):
    return ''.join(f'{files[name]}  ./{name}\n' for name in sorted(files))


def extract(where, revision=PRODUCT):
    assert not (where / ROOT.name).exists()
    assert git('rev-parse', PRODUCT + ':' + ROOT.name) == TREE
    archive = subprocess.check_output(['git', 'archive', revision, '--', ROOT.name], cwd=ROOT.parent)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(where, filter='data')
    folder = where / ROOT.name
    if revision == PRODUCT:
        files = tree(folder)
        assert len(files) == 175 and sha(sums(files).encode()) == MANIFEST
    return folder


def compiler(label):
    revision, expected = COMPILERS[label]
    path = Path(os.environ['NEXO_EXE']).resolve()
    source = Path(os.environ['NEXO_REF']).resolve()
    assert path == Path(shutil.which('nexo')).resolve() == Path(text('sh', '-c', 'command -v nexo')).resolve()
    assert digest(path) == expected and text('git', '-C', source, 'rev-parse', 'HEAD') == revision
    info = json.loads(text('nexo', 'version', '--json'))
    assert revision in info.values() and info['dirty'] is False and '0.9.0' in info.values(), info
    return dict(executable=path.name, sha256=expected, tree_revision=revision, cli=info)


def system(cpu):
    assert os.sched_getaffinity(0) == {cpu}
    cg = Path('/sys/fs/cgroup')
    stanza = Path('/proc/cpuinfo').read_text().split('\n\n')[cpu]
    fields = {k.strip(): v.strip() for k, v in (s.split(':', 1) for s in stanza.splitlines() if ':' in s)}
    limits = {k: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + k)))
              for k in ('AS', 'STACK', 'CPU', 'DATA', 'FSIZE', 'RSS')}
    assert limits['AS'][0] == resource.RLIM_INFINITY
    return dict(os=platform.platform(), machine=platform.machine(), libc=list(platform.libc_ver()),
                cpu=fields['model name'], flags=fields['flags'], affinity=cpu,
                cpu_max=(cg / 'cpu.max').read_text().strip(), memory_max=(cg / 'memory.max').read_text().strip(),
                limits=limits, pages=os.sysconf('SC_PAGE_SIZE'), python=platform.python_version(),
                zlib_python=zlib.ZLIB_RUNTIME_VERSION, monotonic=vars(time.get_clock_info('monotonic')),
                child_env=ENV, gcc=text('gcc', '--version').splitlines()[0],
                ar=text('ar', '--version').splitlines()[0], strace=text('strace', '--version').splitlines()[0])


def script_hashes():
    return {str(p.relative_to(HERE)): digest(p) for p in sorted(HERE.rglob('*'))
            if p.is_file() and p.suffix in ('.py', '.in', '.c', '.h', '.sh')
            and len(p.relative_to(HERE).parts) <= 2}
