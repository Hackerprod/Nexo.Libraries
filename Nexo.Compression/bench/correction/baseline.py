"""Referencias inmutables del apéndice y proyección del producto sobre la entrega original."""
from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MIGRATION = HERE.parent / 'migration'
sys.path.insert(0, str(MIGRATION))
from common import CLIENTS, MANIFEST, PRODUCT, ROOT, git, load, sha, sums

ORIGIN = MIGRATION / 'results-c'
FIRST = 'eac86ce638547c506bbd1c55633185b41cb501ab'
REVIEW = '0d6f60cb058e686e10dc11bc940299edf759f221'
# Se fija tras aprobar el ensayo privado y antes de medir.
K = '5409fb7797b78ed788fa7381a33e2c0b0f1bd89f'
OLD_LOCK = '0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7'
INIT = dict(reader='Reader', inflate='Raw', dynamic='Tables', huffman='Tree',
            writer='Writer', search='Block', emit='Queue')
SOURCES = ['compression.n', *(f'engine/{name}.n' for name in INIT)]
LOCKS = [f'{name}/nexo.lock' for name in CLIENTS]
CHANGES = set(SOURCES + LOCKS)
FAMILIES = {'L': 'classic', 'R': 'checked'}


def blob(revision, name):
    return subprocess.check_output(['git', 'show', revision + ':' + ROOT.name + '/' + name],
                                   cwd=ROOT.parent, timeout=60)


@lru_cache
def original():
    files = load(ORIGIN / 'A/sources.json')
    assert files == load(ORIGIN / 'B/sources.json')
    assert len(files) == 175 and sha(sums(files).encode()) == MANIFEST
    return files


def project(changes):
    assert set(changes) == CHANGES and all(sha(v) != original()[k] for k, v in changes.items())
    for mod, name in INIT.items():
        path = f'engine/{mod}.n'
        code = blob(PRODUCT, path).decode()
        code = code.replace('use package.InitError;\n', '').replace('use package.engine.TryFill;\n', '')
        code, n = re.subn(r'^pub fn TryNew' + name + r'\(.*?^}\n\nfn Init' + name + r'\(',
                          'pub fn Init' + name + '(', code, flags=re.S | re.M)
        assert n == 1 and changes[path] == code.encode(), path
    # Ninguna diferencia en funciones clásicas, firmas, validación inicial o cuerpo del avance.
    def common(code):
        pattern = (r'(^pub fn TryNew(?:Encoder|Decoder)\([^\n]+\n'
                   r'    engine\.Validate\(limits\)\.OrErr\(InitError\.InvalidArgument\)\?;\n).*?^}')
        result, n = re.subn(pattern, r'\1}', code.decode(), flags=re.S | re.M)
        assert n == 2
        return result
    assert common(changes['compression.n']) == common(blob(PRODUCT, 'compression.n'))
    locks = {changes[k] for k in LOCKS}
    assert len(locks) == 1
    lock, = locks
    value, = re.findall(rb'checksum = "sha256:([a-f0-9]{64})"', lock)
    assert value != OLD_LOCK.encode()
    assert all(lock.replace(value, OLD_LOCK.encode()) == blob(PRODUCT, k) for k in LOCKS)
    return original() | {k: sha(v) for k, v in changes.items()}


@lru_cache
def inventory(product):
    if product == 'O':
        return original()
    assert product == 'K' and K and git('rev-parse', K) == K
    assert git('rev-parse', K + '^') == REVIEW
    changed = git('diff', '--name-only', REVIEW, K, '--', '.').splitlines()
    assert set(changed) == {ROOT.name + '/' + k for k in CHANGES}, changed
    # En las copias de ensayo se proyectan los archivos de los 175 originales.
    # Confirmar la igualdad de *cada* objeto, también las entradas y clientes.
    entries = git('ls-tree', '-r', K, '--', '.').splitlines()
    listing = {line.split('\t')[1]: line.split()[2] for line in entries}
    baseline = git('ls-tree', '-r', PRODUCT, '--', '.').splitlines()
    same = {line.split('\t')[1]: line.split()[2] for line in baseline}
    assert set(same) == set(original())
    assert {k for k in same if listing.get(k) != same[k]} == CHANGES
    assert not [k for k in listing.keys() - same.keys() if k.endswith(('.n', '.lock', '.toml'))]
    return project({k: blob(K, k) for k in CHANGES})


def owned(root):
    path = Path(root).resolve()
    assert path.is_absolute() and path != ROOT and ROOT not in path.parents
    return path
