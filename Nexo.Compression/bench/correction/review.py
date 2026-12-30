"""Verificar las comprobaciones funcionales y la identidad de los dos preparados."""
import argparse
from pathlib import Path
import sys

import baseline as b
import contracts
from common import CLIENTS, ROOT, digest, dump, load, sha, sums, tree
import history
import mechanism
import footprint
import generator
import maps
import observations


def compiler_evidence(path, name):
    report = load(path / 'compiler.json')
    assert report == load(b.ORIGIN / name / 'compiler.json')
    assert load(path / 'identity.json') == dict(active=report, tested={s: int(s != name) for s in 'AB'})


def locks(folder, files, product):
    old = b.original()
    expected = [(client, ['lock', '--check'], 0, old[client + '/nexo.lock']) for client in CLIENTS]
    if product == 'K':
        for client in CLIENTS:
            rel = client + '/nexo.lock'
            expected.extend([(client, ['lock', '--check'], 1, old[rel]),
                             (client, ['lock'], 0, files[rel]),
                             (client, ['lock', '--check'], 0, files[rel])])
    records = load(folder / 'locks.json')
    assert [(r['client'], r['args'], r['status'], r['lock']) for r in records] == expected
    assert all(x['output'] for x in records if x['status'])


def verify_base(folder, name, product):
    compiler_evidence(folder, name)
    files = b.inventory(product)
    assert load(folder / 'sources.json') == files
    locks(folder, files, product)
    old = b.ORIGIN / name
    assert load(folder / 'init.json') == load(old / 'init.json')
    for doc in ['addresses.tsv', 'capacity.tsv']:
        assert digest(folder / doc) == digest(old / doc)
    builds = load(folder / 'init-build.json')
    assert builds.keys() == load(old / 'init-build.json').keys()
    template = b.blob(b.PRODUCT, 'bench/init/worker.n.in')
    assert template.count(b'compression.New') == 2
    for label, family in b.FAMILIES.items():
        code = template if label == 'L' else template.replace(b'compression.New', b'compression.TryNew')
        assert builds[f'{family}/{ROOT.name}/bench/nexo/main.n'] == sha(code)
        if product == 'O':
            for k in (family + '/worker', family + '/worker.c'):
                assert builds[k] == load(old / 'init-build.json')[k], k
        maps.three(folder, family, {k: v for k, v in builds.items() if k.startswith(family + '/') and k.endswith('.trace')})
    binaries = load(folder / 'binaries.json')
    assert binaries.keys() == load(old / 'binaries.json').keys()
    assert load(folder / 'cases.json') == load(old / 'cases.json')
    assert load(folder / 'io.json') == load(old / 'io.json')
    baseline = load(old / 'captures.json')
    captures = load(folder / 'captures.json')
    assert set(captures) == set(baseline) and len(captures) == 425
    for key, sample in captures.items():
        assert sample[1:-1] == baseline[key][1:-1], key
    if product == 'O':
        assert binaries == load(old / 'binaries.json')
        return
    assert contracts.validate(folder.parent, name) == load(folder / 'contracts.json')
    for path in ['engine.Min', *sorted(contracts.EXPOSED)]:
        record = load(folder / 'privacy' / (path + '.json'))
        assert record['command'] == ['nexo', 'check'] and record['rc'] == 1 and 'NX-E1308' in record['reply']
        assert record['client'] == sha(contracts.privacy_client(path).encode())
    assert load(folder / 'compat/adapter.json') == load(old / 'compat/adapter.json')
    maps.extra(folder)
    maps.regular(folder)


def verify(work, root=ROOT, write=False):
    # Se ejecutan las mismas comprobaciones directas sobre la proyección de K,
    # una vez acreditado el SHA de los 175 objetos y las once diferencias.
    inventory = b.inventory('K')
    for product in 'OK':
        for name in 'AB':
            verify_base(work / product / 'report' / name, name, product)
    report = work / 'K/report'
    generator.verify(work)
    previous = observations.ROOT, observations.MANIFEST
    try:
        observations.ROOT = root
        observations.MANIFEST = sha(sums(inventory).encode())
        proofs = observations.inspect(report, True)
    finally:
        observations.ROOT, observations.MANIFEST = previous
    assert proofs == load(b.ORIGIN / 'divergences.json') and sum(map(len, proofs)) == 145
    # Coincidencia de todos los lotes, además de las explicaciones. Se
    # excluye solo la huella binaria que cambia al compilar el producto.
    for side in 'AB':
        assert observations.cross(report / side) == observations.cross(b.ORIGIN / side)
    if write:
        dump(report / 'divergences.json', proofs)
    assert proofs == load(report / 'divergences.json')
    history.verify(work / 'history')
    mechanism.verify(work)
    footprint.verify(work)
    print('Dos productos, dos compiladores, 425 salidas por trabajador y 145 discrepancias explicadas.')


def finish(work):
    # La herramienta histórica normaliza la ruta aleatoria de Cargo, prueba
    # las identidades intercambiadas y busca rutas privadas en los registros.
    import finalize_checks
    import emitted
    for name in 'AB':
        folder = work / 'O/report' / name
        target = folder / 'traces'
        target.mkdir(exist_ok=True)
        for family in b.FAMILIES.values():
            builds = load(folder / 'init-build.json')
            traces = {k: v for k, v in builds.items() if k.startswith(family + '/') and k.endswith('.trace')}
            emitted.compress_traces(work / 'O' / name / family, family, target, traces)
    proposed = work / 'K/A' / ROOT.name
    assert tree(proposed) == b.inventory('K')
    observations.ROOT = proposed
    observations.MANIFEST = sha(sums(b.inventory('K')).encode())
    sys.argv = [sys.argv[0], str(work / 'K')]
    finalize_checks.main()
    verify(work, proposed, True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    finish(b.owned(p.parse_args().work))
