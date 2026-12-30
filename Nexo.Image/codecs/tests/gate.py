"""Verificador cerrado del producto 0.3.0 y sus consumidores. Python 3.12, Nexo bc58b9b."""

from copy import deepcopy
from collections import defaultdict
import json
import os
from pathlib import Path
import sys
import tempfile
import tomllib

from negative import ROOT, call, compile_cases, copy_sources, instance_probe, package_cases

sys.path.insert(0, str(ROOT/'tests'))
from contracts import EFFECTS, FIXED, IMAGE, UI, fingerprint, signatures, toolchain

CODECS = 'sha256:7a7efa794b893b8b4a26fb314e7aada5bb446d3feb4d093ca175f41f64897ab7'
COMPRESSION = 'sha256:54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9'
PACKAGES = {
    'codecs': (ROOT/'codecs', '0.3.0', CODECS),
    'compression': (ROOT.parent/'Nexo.Compression', '0.1.0', COMPRESSION),
    'image': (ROOT, '0.3.0', IMAGE),
    'ui': (ROOT.parent/'Nexo.UI', '0.1.0', UI),
}
CLIENT = ('image', 'codecs')
PROJECTS = {
    'codecs': ('codecs', ('image', 'compression')),
    'codecs/tests': ('codec_checks', CLIENT),
    'codecs/tests/external': ('interop', CLIENT),
    'codecs/tests/space': ('space', CLIENT),
    'codecs/tests/io': ('transport', ()),
    'codecs/bench/nexo': ('imagebench', CLIENT),
    'examples/flow': ('flow', (*CLIENT, 'ui')),
}
RESERVE = ['Owned', 'List<U8>.TryReserve']
GROWTH = {
    'Owned': [['List<U8>.TryReserve'], ['List<U8>.Push']],
    'DecodeAs': [RESERVE],
    'Decode': [['DecodeAs<Rgba8>', *RESERVE]],
    'Encode': [RESERVE],
}
TYPES = ['Gray8', 'GrayAlpha8', 'Rgb8', 'Rgba8', 'Sample']
GENERIC = {
    'Info.Layout', 'Start', 'Reader.Open', 'Decoder<P>.Advance', 'Decoder<P>.Feed',
    'Decoder<P>.Finish', 'DryRead', 'ReadInto', 'Verify', 'DecodeAs', 'DecodeInto',
    'Plan', 'NewEncoder', 'Encoder<P>.Plan', 'Encoder<P>.Advance', 'Encoder<P>.Feed',
    'Encoder<P>.Finish', 'Write', 'Count', 'ForView', 'Measure', 'Encode', 'EncodeInto',
    'internal.Geometry', 'internal.plan.Make',
}
API = '48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413'
INVENTORY = 'e39fd2fc77ea61d36aa20d43ecfb5429eb0f6fe7e30da736e1012d717c1ee11e'


def validate_packages(project):
    cwd = ROOT/project
    name, direct = PROJECTS[project]
    manifest = {'package': {'name': name, 'version': '0.3.0',
                            'root': 'codecs.n' if name == 'codecs' else 'main.n'}}
    packages = set(direct)
    if 'codecs' in packages:
        packages.update(('compression', 'image'))
    locked = []
    deps = {}
    for dep in sorted(packages):
        path, version, checksum = PACKAGES[dep]
        relative = Path(os.path.relpath(path, cwd)).as_posix()
        assert (cwd/relative).resolve(strict=True) == path
        item = dict(name=dep, path=relative, version=version, checksum=checksum)
        if dep == 'codecs':
            item['dependencies'] = ['compression', 'image']
        locked.append(item)
        if dep in direct:
            deps[dep] = dict(path=relative, version=version)
    if direct:
        manifest['dependencies'] = deps
        call(cwd, 'lock', '--check')
        got = tomllib.loads((cwd/'nexo.lock').read_text())
        assert got == dict(format=1, package=locked), (project, got)
    else:
        assert not (cwd/'nexo.lock').exists()
    assert tomllib.loads((cwd/'nexo.toml').read_text()) == manifest, project


def normalized(value):
    # Las posiciones y la redacción diagnóstica pueden cambiar sin variar la cadena.
    if isinstance(value, list):
        return [normalized(item) for item in value]
    if isinstance(value, dict):
        return {key: normalized(v) for key, v in value.items()
                if key not in ('start', 'end', 'line', 'column', 'message')}
    return value


def groups(items):
    result = defaultdict(list)
    for key, fn in items.items():
        label = '/'.join((fn['allocates'], fn['certainty'], ','.join(sorted(fn['promises'])) or '-'))
        result[label].append(key)
    return {label: sorted(names) for label, names in result.items()}


def check_costs(cost):
    assert not cost['errors']
    items = {f['name']: f for f in cost['functions']}
    assert len(items) == len(cost['functions'])
    for name, fn in items.items():
        promises = set(fn['promises'])
        assert promises - {'unrestricted'} <= set(fn['keeps']), name
        if 'no_alloc' in promises:
            assert fn['allocates'] == 'never' and fn['certainty'] == 'verified', name
            assert fn['max_allocations'] == 0 and not fn['allocations'], name
            assert all(u['allocates'] == 'never' for u in fn['uses']), name
    return items


def library(items):
    assert len(items) == 144 and GROWTH.keys() <= items.keys()
    for name, fn in items.items():
        if name in GROWTH:
            assert set(fn['promises']) == set(fn['keeps']) == EFFECTS, name
            assert fn['allocates'] == 'maybe' and fn['certainty'] == 'estimated', name
            assert all(a['kind'] == 'grow_list' for a in fn['allocations']), name
            assert [a['calls'] for a in fn['allocations']] == GROWTH[name], name
        else:
            assert set(fn['promises']) == FIXED, name


def concrete(items, names):
    for name in names:
        fn = items[name]
        assert fn['uses'] == [dict(types=p, allocates=fn['allocates']) for p in TYPES], name


def classify(project, cost, trust, doc):
    assert not trust['errors'] and trust['nexo'] == '0.9.0'
    assert all(m['library'] and m['name'].startswith('std.') and not m['links']
               and m['declared'] is None and m['package'] is None for m in trust['modules'])
    assert all(f['kind'] == 'runtime' and f['name'].startswith('std.') for f in trust['functions'])
    assert doc['name'] == PROJECTS[project][0] and doc['version'] == '0.3.0'
    items = check_costs(cost)
    api = {}
    for module in doc['modules']:
        rows = signatures({'modules': [module]})
        assert not api.keys() & rows.keys()
        api.update(rows)
    if project == 'codecs':
        library(items)
        assert [m['name'] for m in doc['modules']] == ['codecs', 'codecs.bmp', 'codecs.qoi']
        assert len(api) == 172 and fingerprint(api) == API
    else:
        assert not api
    if project == 'codecs/tests':
        concrete(items, ('promises.Fixed', 'promises.Owned'))
        assert set(items['promises.Fixed']['promises']) == FIXED
        assert set(items['promises.Owned']['promises']) == EFFECTS
        assert [a['calls'] for a in items['promises.Owned']['allocations']] == [
            ['Encode', *RESERVE], ['DecodeAs', *RESERVE]]
    return {'functions': groups(items), 'api': fingerprint(api),
            'symbols': sorted({f['symbol'] for f in trust['functions']}),
            'cost': fingerprint(normalized(items)), 'trust': fingerprint(normalized(trust))}


def inspect_one(project, expected):
    cwd = ROOT/project
    validate_packages(project)
    call(cwd, 'check')
    cost = json.loads(call(cwd, 'check', '--costs', '--json'))
    trust = json.loads(call(cwd, 'check', '--trust', '--json'))
    doc = json.loads(call(cwd, 'doc', '--json'))
    result = classify(project, cost, trust, doc)
    assert result == expected, (project, [k for k in result if result[k] != expected[k]])
    call(cwd, 'fmt', '.', '--check')
    call(cwd, 'test')
    call(cwd, 'test', '--doc')
    print(project, len(cost['functions']), 'funciones verificadas', flush=True)
    return cost, trust, doc


def guards(original, expected):
    def check(reports):
        assert classify('codecs', *reports) == expected

    for mutation in ('direct', 'extra', 'missing', 'helper', 'effects', 'link', 'symbol', 'api'):
        check(original)
        reports = deepcopy(original)
        cost, trust, doc = reports
        fn = next(f for f in cost['functions'] if f['name'] == 'Decode')
        if mutation == 'direct':
            fn['allocations'][0]['calls'] = ['List<U8>.TryReserve']
        if mutation == 'extra':
            fn['allocations'] *= 2
        if mutation == 'missing':
            fn['allocations'] = []
        if mutation == 'helper':
            cost['functions'].append(dict(fn, name='OtherHelper'))
        if mutation == 'effects':
            fn['promises'].remove('no_io')
        if mutation == 'link':
            trust['modules'][0]['links'].append('extra')
        if mutation == 'symbol':
            trust['functions'][0]['symbol'] += '_other'
        if mutation == 'api':
            doc['modules'][0]['items'][0]['derives'].remove('PartialEq')
        try:
            check(reports)
        except AssertionError:
            continue
        raise AssertionError(f'Se aceptó la mutación {mutation}')


def in_package(baseline, probe):
    original = check_costs(baseline)
    extended = check_costs(probe)
    product = {name: f for name, f in extended.items() if not name.startswith('promises.')}
    library(product)
    assert {key for key in product if product[key]['uses']} == GENERIC
    concrete(product, GENERIC)
    for key in original:
        before = dict(original[key], uses=[])
        after = dict(product[key], uses=[])
        assert normalized(before) == normalized(after), key


def verify():
    if not __debug__:
        raise RuntimeError('Se requieren aserciones habilitadas')
    toolchain()
    approved = json.loads(Path(__file__).with_name('inventory.json').read_text())
    assert fingerprint(approved) == INVENTORY and PROJECTS.keys() == approved.keys()
    reports = {key: inspect_one(key, approved[key]) for key in PROJECTS}
    guards(reports['codecs'], approved['codecs'])
    with tempfile.TemporaryDirectory() as work:
        base = copy_sources(Path(work))
        compile_cases(base/'codecs/tests/client')
        package_cases(base)
        in_package(reports['codecs'][0], instance_probe(base/'codecs'))
    print('172 firmas, 25 genéricos × 5 tipos, 8 mutaciones y 8 rechazos de compilación verificados.')


if __name__ == '__main__':
    verify()
