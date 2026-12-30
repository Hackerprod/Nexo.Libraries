"""Inmovilizar las entradas, los scripts y la identidad de la campaña de archivo."""
import argparse
import json
import os
from pathlib import Path
import shutil

import clients as c
import baseline as b
from common import ROOT, compiler, digest, dump, git, load, script_hashes, sha, system, tree
import admission

SEEDS = {'C': 0x1951C507, 'D': 0x1951D507}
RSS_FIELDS = ('rss', 'idle', 'empty')
RULES = dict(target=250_000_000, warm=2, rounds=16, clock='time.Ticks',
             example_clock='CLOCK_MONOTONIC', threshold=[11, 10], rss=list(RSS_FIELDS),
             samples=7038, general=78, sink=16, memory_only=12, examples=3)


def manifest(owner):
    return c.HERE / ('prepared-' + owner.lower() + '.json')


def instruments():
    paths = [b.MIGRATION / k for k in script_hashes()]
    paths += [b.HERE / k for k in ['baseline.py']]
    paths += [ROOT / 'bench/diagnostico/pages.py']
    paths += [ROOT / 'bench' / name for name in ['verify_migration.py', 'verify_fileio.py', 'test_verify_fileio.py']]
    paths += sorted(p for p in c.HERE.iterdir() if p.suffix in ('.py', '.md', '.c'))
    paths += sorted((c.HERE / 'candidates').iterdir())
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def prepare(work, owner):
    c.bind()
    parent = git('rev-parse', 'HEAD')
    if owner == 'C':
        assert parent == c.CANDIDATES
    root = work / 'evidence/preparation'
    assert not manifest(owner).exists() and not root.exists()
    for relative in [*(product + '/report' for product in c.PRODUCTS), 'probes/report']:
        shutil.copytree(work / relative, root / relative)
    shutil.copy2(work / 'assets/report.json', root / 'sources.json')
    admission.verify(root)
    record = dict(parent=parent, owner=owner, origin=b.PRODUCT, correction=b.K,
                  review=b.REVIEW, comparison=b.FIRST, previous=c.REFERENCE, memory=c.REVIEW, candidates=c.CANDIDATES,
                  records=tree(root), scripts=instruments(), seed=SEEDS[owner], **RULES)
    dump(manifest(owner), record)
    print(len(record['records']), 'preparados y', len(record['scripts']), 'instrumentos')
    print(manifest(owner).name, digest(manifest(owner)))


def published(owner, revision):
    name = manifest(owner)
    archived = b.blob(revision, str(name.relative_to(ROOT)))
    assert archived == name.read_bytes()
    record = json.loads(archived)
    parent = git('rev-parse', revision + '^')
    assert record['parent'] == parent and record['owner'] == owner
    if owner == 'C':
        assert parent == c.CANDIDATES
    assert record['origin'] == b.PRODUCT and record['correction'] == b.K
    assert record['review'] == b.REVIEW and record['comparison'] == b.FIRST
    assert record['previous'] == c.REFERENCE and record['memory'] == c.REVIEW and record['candidates'] == c.CANDIDATES
    assert record['scripts'] == instruments()
    for path, want in record['scripts'].items():
        assert sha(b.blob(revision, path)) == want, path
    assert record['seed'] == SEEDS[owner] and {k: record[k] for k in RULES} == RULES
    return record


def live(work, owner, cpu):
    c.bind()
    revision = git('rev-parse', 'HEAD')
    sealed = published(owner, revision)
    root = work / 'evidence/preparation'
    assert tree(root) == sealed['records']
    assert tree(work / 'assets/sources') == load(root / 'sources.json')
    active = compiler('B')
    for product in c.PRODUCTS:
        side = work / product / 'B'
        assert (work / product / "assets/sources").resolve() == work / "assets/sources"
        report = root / product / 'report/B'
        assert active == load(report / 'compiler.json')
        assert tree(side / ROOT.name) == load(report / 'sources.json') == c.inventory(product)
        for relative, fingerprint in load(report / 'binaries.json').items():
            assert digest(side / relative) == fingerprint, relative
        if product != 'G':
            assert tree(side / 'sink') == load(report / 'sink.json')
        assert digest(report / 'io.json') == digest(work / product / 'report/B/io.json')
    machine = system(cpu)
    assert machine == dict(load(b.ORIGIN / 'system.json')['machine'], affinity=cpu)
    return dict(owner=owner, machine=machine, origin=b.PRODUCT, correction=b.K, candidates=c.CANDIDATES,
                bank=revision, seed=SEEDS[owner], preparation=digest(manifest(owner)), **RULES)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--owner', choices=SEEDS, required=True)
    args = parser.parse_args()
    prepare(b.owned(args.work), args.owner)
