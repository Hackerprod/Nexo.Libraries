"""Inventarios explícitos de API, efectos, reservas y primitivas admitidas en 0.3.0."""

from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT/'tests'/'transform'
OLD = ('examples/consumer', 'examples/uses', 'tests/storage', 'tests/properties', 'bench/nexo', 'bench/apps')
NEW = ('examples/transform', 'tests/transform', 'bench/transform/nexo')
EFFECTS = {'no_io', 'no_suspend', 'no_block'}
FIXED = EFFECTS | {'no_alloc'}
COMPILER = 'bc58b9b20bae1bdea09893579591d61b54f5f867'
IMAGE = 'sha256:053fbac89aab3f56641e707e94ff3002117da59d9236f799dfb7647aec7e4642'
UI = 'sha256:f833ddea603cbdfe8ac63cde1823895320c454f9e609eda65fe20e6a2745dfc7'
# Las etiquetas corresponden a la semántica de la API, no sólo a la cabecera del
# informe genérico. Hay que inspeccionar las especializaciones por Nexo#73.
OWNED = {
    'View<P>.ToBuffer', 'View<P>.ToRgba8', 'New', 'rows.Compact', 'NewWorkspace',
    'View<P>.Run', 'View<P>.Apply', 'View<P>.Crop', 'View<P>.Orient',
    'View<P>.Resize', 'View<P>.Rotate', 'View<P>.Over', 'View<P>.ToGray8',
    'View<P>.ToGrayAlpha8', 'Buffer<P>.Transform',
}
DIRECT = {'View<P>.ToBuffer', 'View<P>.ToRgba8', 'New', 'rows.Compact', 'NewWorkspace',
          'View<P>.Run', 'View<P>.ToGray8', 'View<P>.ToGrayAlpha8', 'color.Table'}


def toolchain():
    source = Path(os.environ['NEXO_REF'])
    def git(*args):
        return subprocess.check_output(['git', '-C', source, *args], text=True).strip()
    assert git('rev-parse', 'HEAD') == COMPILER and not git('status', '--porcelain')
    info = json.loads(subprocess.check_output(['nexo', 'version', '--json']))
    assert info == dict(version='0.9.0', revision=COMPILER, dirty=False), info


def fingerprint(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'))+'\n'
    return sha256(raw.encode()).hexdigest()


def inventory():
    """El diagnóstico cambió en #73. La referencia procede de la publicación 0.2.0."""
    path = SPEC/'inventory.json'
    assert sha256(path.read_bytes()).hexdigest() == '89715cfa12480f08b27b3c76aa5d366b1edd977d0b225ab3a831ee8a2a14ab1b'
    approved = json.loads(path.read_text())
    assert fingerprint(approved) == '8cbfc3c9bcf0fbb92f516483a605c62f99b16be968cb1e940321980de5167587'
    routes = approved['']['allocations']
    output = ['FillList<U8>', 'List<U8>.Reserve']
    routes['View<P>.Run'] = [['NewWorkspace', *output], output]
    for key in ('View<P>.Apply', 'Buffer<P>.Transform'):
        routes[key] = [['View<P>.Run', *output]]
    for name in ('Crop', 'Orient', 'Resize', 'Rotate', 'Over'):
        routes['View<P>.'+name] = [['View<P>.Apply', 'View<P>.Run', *output]]
    assert fingerprint(approved) == '023149198be9daf141a33b06ddd497eec01106b522c58085e54f54f2d7148b6c'
    return approved


def signatures(doc):
    def walk(items):
        for item in items:
            yield f"{item['path']}#{item['kind']}", {k: item[k] for k in ('kind', 'signature', 'params', 'returns',
                                                        'contract', 'derives', 'private_fields') if k in item}
            yield from walk(item.get('members', []))
    rows = list(walk(doc['modules'][0]['items']))
    indexed = dict(rows)
    assert len(indexed) == len(rows), 'Clave de firma duplicada'
    return indexed


def classify(cost, trust):
    result = defaultdict(list)
    for fn in cost['functions']:
        promise = ','.join(sorted(fn['promises']))
        result[promise or '-'].append(fn['name'])
    direct = {fn['name']: [a['calls'] for a in fn['allocations']] for fn in cost['functions']
              if fn['name'] in OWNED | DIRECT}
    return {'allocations': direct, 'symbols': sorted({fn['symbol'] for fn in trust['functions']}),
            'contracts': {p: sorted(names) for p, names in sorted(result.items())}}


def inspect_one(project, out, expectations):
    cwd = ROOT/project
    name = project.replace('/', '-') or 'image'
    def capture(*args):
        proc = subprocess.run(['nexo', *args], cwd=cwd, text=True, capture_output=True, timeout=120)
        if proc.returncode:
            raise ValueError((project, args, proc.stdout, proc.stderr))
        return proc.stdout
    expected = '0.1.0' if project in OLD else '0.2.0' if project in NEW else '0.3.0'
    manifest = tomllib.loads((cwd/'nexo.toml').read_text())
    assert manifest['package']['version'] == expected, manifest
    if not project:
        assert manifest == {'package': {'name': 'image', 'root': 'image.n', 'version': '0.3.0'}}
    checksum = None
    if project:
        capture('lock', '--check')
        locks = tomllib.loads((cwd/'nexo.lock').read_text())['package']
        assert len(locks) == len(manifest['dependencies'])
        for item in locks:
            dependency = item['name']
            assert dependency in {'image', 'ui'}
            assert item['path'] == manifest['dependencies'][dependency]['path']
            if dependency == 'ui':
                assert item['checksum'] == UI and item['version'] == '0.1.0'
            else:
                assert item['version'] == '0.3.0' and item['checksum'] == IMAGE and (cwd/item['path']).resolve() == ROOT
                checksum = item['checksum']
        assert checksum
    capture('check')
    def read(label, *args):
        raw = capture(*args, '--json')
        (out/f'{name}.{label}.json').write_text(raw)
        return json.loads(raw)
    trust = read('trust', 'check', '--trust')
    cost = read('costs', 'check', '--costs')
    doc = read('doc', 'doc')
    assert doc['version'] == expected
    assert not cost['errors'] and not trust['errors']
    assert all(m['library'] and not m['links'] for m in trust['modules'])
    assert all(f['kind'] == 'runtime' and f['name'].startswith('std.') for f in trust['functions'])
    classified = classify(cost, trust)
    assert classified == expectations[project], (project, classified)
    items = {fn['name']: fn for fn in cost['functions']}
    assert len(items) == len(cost['functions'])
    for key, fn in items.items():
        is_test = key.split('.')[-1].startswith('Test')
        promises = set(fn['promises'])
        if not project and not is_test:
            if key in OWNED:
                assert promises == EFFECTS, fn
            # Los atajos delegan todas sus reservas. Una asignación local en un
            # atajo cambia su inventario aunque la firma siga sin prometer no_alloc.
            if key in (OWNED - DIRECT) | {'View<P>.Run'}:
                assert fn['allocates'] == 'maybe', fn
                assert all(a['kind'] == 'grow_list' for a in fn['allocations']), fn
            if key in DIRECT:
                assert fn['allocates'] != 'never', fn
                assert all(a['kind'] in {'grow_list', 'call'} for a in fn['allocations']), fn
            if key in OWNED or key == 'color.Table':
                continue
            assert promises in (FIXED, set()), fn
            assert set(fn['keeps']) >= FIXED, fn
        elif 'no_alloc' not in promises:
            continue
        assert fn['allocates'] == 'never' and fn['certainty'] == 'verified', fn
        assert not fn['allocations'] and all(u['allocates'] == 'never' for u in fn['uses']), fn
    if not project:
        assert OWNED | DIRECT <= items.keys()
        previous = json.loads((SPEC/'api-01.json').read_text())
        assert len(previous) == 97
        current = signatures(doc)
        assert len(current) == 200
        assert fingerprint(current) == 'f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589'
        assert len(items) == 198 and sum('no_alloc' in fn['promises'] for fn in items.values()) == 144
        assert {k: current[k] for k in previous} == previous
        for key, val in previous.items():
            if val['kind'] in ('enum', 'trait'):
                prefix = key.split('#')[0]+'.'
                assert {n for n in current if n.startswith(prefix)} == {n for n in previous if n.startswith(prefix)}
        assert (ROOT/'color.n').read_text().count('comptime Table()') == 1
    if project == 'tests/transform':
        for key in ['contracts.Borrowed', 'contracts.Make']:
            uses = items[key]['uses']
            assert {u['types'] for u in uses} == {'Gray8', 'GrayAlpha8', 'Rgb8', 'Rgba8'}
            assert all((u['allocates'] == 'never') == key.endswith('Borrowed') for u in uses)
    return checksum


def verify(out):
    toolchain()
    approved = inventory()
    assert set(approved) == {'', *OLD, *NEW}
    sums = {inspect_one(project, out, approved) for project in ('', *OLD, *NEW)}
    assert len(sums) == 2 and None in sums
    print('API, instancias, efectos y bloqueos verificados.', (sums-{None}).pop(), flush=True)
