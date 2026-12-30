"""Aísla las diferencias del compilador antes de usar referencias de verificación actualizadas."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from origin import HERE, INITIAL, TARGET, MANIFEST, digest, read, require, signature, write
from reports import CORE, FORMATS, PROJECT, PROJECTS


def report(folder, name, label):
    path = folder/'reports'/((name.replace('/', '-') or 'image')+'.'+label)
    return json.loads(path.read_bytes())


def ordered(items):
    rows = {v['name']: v for v in items}
    require(len(rows) == len(items), 'Nombres duplicados')
    return rows


def cost_changes(before, after):
    left, right = (ordered(items['functions']) for items in (before, after))
    require(list(left) == list(right), 'Orden de funciones')
    result = {}
    for name, fn in left.items():
        new = right[name]
        if fn == new:
            continue
        require(set(fn) == set(new), name)
        keys = [k for k in fn if fn[k] != new[k]]
        require(set(keys) <= {'keeps', 'allocations'}, (name, keys))
        if 'keeps' in keys:
            require('no_block' in fn['keeps'] and
                    [s for s in fn['keeps'] if s != 'no_block'] == new['keeps'], name)
        if 'allocations' in keys:
            for x, y in zip(fn['allocations'], new['allocations'], strict=True):
                if x == y:
                    continue
                require(dict(x, calls=y['calls']) == y, (name, x, y))
                a, b = x['calls'], y['calls']
                require((a[-2:] == ['SaveBytes', 'Open'] and b == a[:-1]) or
                        (a[-2:] == ['Path.ReadBytes', 'LoadBytes'] and
                         b[-2:] == ['WriteBytes', 'SaveBytes'] and a[:-2] == b[:-2]), (a, b))
        result[name] = {k: [fn[k], new[k]] for k in keys}
    return result


def trust_changes(before, after):
    left, right = (ordered(obj['functions']) for obj in (before, after))
    require(set(left) <= set(right) and set(right)-set(left) <= {'std.fs.RawFinish'}, 'Primitivas')
    require([k for k in right if k in left] == list(left), 'Orden de confianza')
    result = {}
    for name, fn in right.items():
        if left.get(name) == fn:
            continue
        require(name in ('std.fs.RawFinish', 'std.console.RawWrite', 'std.console.RawWriteBytes',
                         'std.console.RawFlush', 'std.prelude.RawWriteError'), name)
        if name == 'std.fs.RawFinish':
            require(fn['signature'] == '@extern("file_finish") fn RawFinish(file: edit RawFile) -> I64'
                    and fn['why'] == 'Cierra un archivo y dice si eso ha fallado'
                    and fn['effects'] == ['alloc', 'io', 'block'] and fn['symbol'] == 'file_finish', fn)
            if name in left:
                require(left[name] == dict(fn, signature=fn['signature'].replace('edit', 'view'),
                                           why='Pregunta por el fallo de lo que se escribió antes'), name)
        else:
            require(fn['effects'] == ['io', 'block'] and left[name] == dict(fn, effects=['io']), name)
        result[name] = [left.get(name), fn]
    return result


def validate(left, right):
    for root, revision in [(left, INITIAL), (right, TARGET)]:
        require(read(root/'sources.json')['sha256'] == MANIFEST and
                read(root/'local.json')['revision'] == revision, 'Pareja')
    image = left/'source/Nexo.Image'
    sys.path.insert(0, str(image/'codecs/tests'))
    import gate
    import contracts
    core = contracts.inventory()
    previous = json.loads((image/'codecs/tests/inventory.json').read_text())
    require(signature(previous) == gate.INVENTORY, 'Inventario de formatos')
    changes = {}
    fingerprints = {}
    target = {}
    counters = Counter()
    for name in PROJECTS:
        versions = []
        for root in (left, right):
            entries = [report(root, name, k) for k in ('costs', 'trust', 'doc')]
            cost, trust, doc = entries
            require(not cost['errors'] and not trust['errors'], name)
            if name in FORMATS:
                result = gate.classify(name, *entries)
                if root == left:
                    require(result == previous[name], name)
                else:
                    target[name] = result
                if root == right:
                    counters['functions'] += len(cost['functions'])
                    for fn in cost['functions']:
                        if fn['certainty'] == 'unknown':
                            counters['unknown'] += 1
                            for u in fn['uses']:
                                counters[u['allocates']] += 1
            elif root == left:
                require(contracts.classify(cost, trust) == core[name], name)
            versions.append([gate.normalized(cost), gate.normalized(trust), doc])
        (cost1, trust1, doc1), (cost2, trust2, doc2) = versions
        require(doc1 == doc2, name)
        for x, y in ((cost1, cost2), (trust1, trust2)):
            require({k: v for k, v in x.items() if k != 'functions'} ==
                    {k: v for k, v in y.items() if k != 'functions'}, ('Metadatos', name))
        cost = cost_changes(cost1, cost2)
        trust = trust_changes(trust1, trust2)
        require(name not in PROJECT or not cost and not trust, 'Producto')
        changes[name] = dict(cost=cost, trust=trust)
        fingerprints[name] = [[signature(item) for item in data] for data in versions]
    costs = [r for project in changes.values() for r in project['cost'].values()]
    trust = [r for project in changes.values() for r in project['trust'].values()]
    require(len(costs) == 33 and sum('keeps' in c for c in costs) == 23 and
            sum(bool(v['cost']) for v in changes.values()) == 15, 'Diferencias de coste')
    require(len(trust) == 18 and sum(bool(v['trust']) for v in changes.values()) == 10 and
            sum(a is None for a, b in trust) == 6, 'Diferencias de confianza')
    require(counters == Counter(functions=259, unknown=7, maybe=7, never=45), counters)
    return dict(changes=changes, fingerprints=fingerprints, formats=target, counters=counters)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('left', type=Path)
    p.add_argument('right', type=Path)
    p.add_argument('--output', type=Path, help='Sólo para revisión del inventario inicial de migración.')
    a = p.parse_args()
    data = validate(a.left.resolve(), a.right.resolve())
    if a.output:
        write(a.output, data)
    else:
        require(read(HERE/'reference.json') == data, 'Cambió una diferencia revisada')
    print('33 costes, 18 primitivas, 17 proyectos', signature(data))
