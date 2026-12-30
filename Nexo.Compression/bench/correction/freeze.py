"""Cerrar preparados e instrumentos antes de iniciar una serie de constructores."""
import argparse
import json
import os
from pathlib import Path
import shutil

import baseline as b
from common import COMPILERS, ROOT, digest, dump, git, load, script_hashes, sha, system, text, tree

SEEDS = {'C': 0x1951C407, 'D': 0x1951D407}
CLOCK = dict(target=250_000_000, warm=2, rounds=16, clock='time.Ticks', threshold=[11, 10],
             mandatory_repeat=True)


def manifest_path(owner):
    return b.HERE / ('prepared-' + owner.lower() + '.json')


def instruments():
    frozen = load(b.ORIGIN / 'system.json')['scripts']
    assert frozen == script_hashes() and len(frozen) == 23
    paths = [b.MIGRATION / path for path in frozen]
    paths.extend(b.HERE.parent / path for path in ['diagnostico/counts.py', 'diagnostico/pages.py', 'verify_migration.py',
                                                  'verify_correction.py', 'test_verify_correction.py'])
    paths.extend(sorted(b.HERE.glob('*.py')))
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def set_up(work, owner):
    import review
    import generator
    parent = git('rev-parse', 'HEAD')
    if owner == 'C':
        assert parent == b.K
    directory = work / 'evidence' / 'preparation'
    assert not manifest_path(owner).exists()
    for rel in ['O/report', 'K/report', 'mechanism', 'history']:
        shutil.copytree(work / rel, directory / rel)
    review.verify(directory)
    generator.verify(directory, owner)
    data = dict(owner=owner, parent=parent, origin=b.PRODUCT, correction=b.K, review=b.REVIEW,
                comparison=b.FIRST, scripts=instruments(), records=tree(directory),
                seed=SEEDS[owner], **CLOCK)
    dump(manifest_path(owner), data)
    print(len(data['records']), 'preparados y', len(data['scripts']), 'instrumentos')
    print(manifest_path(owner).name, digest(manifest_path(owner)))


def published(owner, revision):
    approved = manifest_path(owner)
    stored = b.blob(revision, str(approved.relative_to(ROOT)))
    assert stored == approved.read_bytes()
    record = json.loads(stored)
    assert record['owner'] == owner and git('rev-parse', revision + '^') == record['parent']
    if owner == 'C':
        assert record['parent'] == b.K
    assert record['scripts'] == instruments()
    for path, want in record['scripts'].items():
        assert sha(b.blob(revision, path)) == want, path
    assert record['origin'] == b.PRODUCT and record['correction'] == b.K
    assert record['comparison'] == b.FIRST and record['review'] == b.REVIEW
    assert record['seed'] == SEEDS[owner] and all(record[k] == v for k, v in CLOCK.items())
    return record


def live(work, owner, cpu):
    revision = git('rev-parse', 'HEAD')
    manifest = published(owner, revision)
    root = work / 'evidence/preparation'
    assert tree(root) == manifest['records']
    assets = load(root / 'O/report/assets.json')
    for product in 'OK':
        assert tree(work / product / 'assets/sources') == assets['sources']
    for relative, fingerprint in assets['workers'].items():
        assert digest(work / 'O/assets/bin' / relative) == fingerprint
    for label, (ref, exe) in COMPILERS.items():
        path = Path(os.environ['NEXO_EXE_' + label]).resolve()
        assert digest(path) == exe and text('git', '-C', os.environ['NEXO_REF_' + label], 'rev-parse', 'HEAD') == ref
        version = json.loads(text(path, 'version', '--json'))
        assert version == dict(version='0.9.0', dirty=False, revision=ref)
        for product in 'OK':
            actual = work / product / label
            report = root / product / 'report' / label
            assert tree(actual / ROOT.name) == load(report / 'sources.json') == b.inventory(product)
            assert load(report / 'compiler.json')['cli'] == version
            for key in ['binaries.json', 'init-build.json']:
                for file, fingerprint in load(report / key).items():
                    assert digest(actual / file) == fingerprint, file
            for key, row in load(report / 'init.json').items():
                assert digest(actual / 'inputs' / key) == row['input_sha']
    machine = system(cpu)
    assert machine == dict(load(b.ORIGIN / 'system.json')['machine'], affinity=cpu)
    return dict(owner=owner, machine=machine, origin=b.PRODUCT, correction=b.K, bank=revision,
                seed=SEEDS[owner], preparation=digest(manifest_path(owner)), **CLOCK)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--owner', choices=SEEDS, required=True)
    args = parser.parse_args()
    set_up(b.owned(args.work), args.owner)
