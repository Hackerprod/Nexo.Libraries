"""Proyección verificable de clientes de archivo sobre el cierre K, sin cambiar el núcleo."""
from functools import lru_cache
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'correction'))
import baseline as b
from common import ROOT, digest, git, load, sha, tree

REFERENCE = '187edd234b09d03e07ab1c09031115cc637dbe48'
PRECISION = 'b8184b190381d2174e99eea63e1bacdf4c71cc8b'
REVIEW = '0def18556853b1f0ec5d9d5dc973fb0849edd6a9'
DATA = '4af735098bca0db39669ff558ea7cc8e780eb672'
BANK = '0ee345a954abadf176f7283597e27c10b4776e1f'
CANDIDATES = 'bb84fbd34aa827c11805eb8a36e197ee7a019db5'
CLIENTS = {'worker': 'bench/nexo/main.n', 'example': 'examples/consumer/main.n'}
PRODUCTS = 'OKVWG'
CLOSURE = b.HERE / 'results-c/preparation'
TEMPLATES = {f'{v}-{k}.n.in' for v in 'VWG' for k in CLIENTS if (v, k) != ('G', 'worker')}
CANDIDATE_PATH = 'bench/fileio/candidates'
SIZES = [0, 1, 1024, 65535, 65536]


def template(product, role):
    assert product in PRODUCTS[2:] and role in CLIENTS
    if product == 'G' and role == 'worker':
        product = 'W'
    return HERE / 'candidates' / f'{product}-{role}.n.in'


@lru_cache
def inventory(product):
    assert product in tuple(PRODUCTS)
    if product in 'OK':
        return b.inventory(product)
    return b.inventory('K') | {path: digest(template(product, name)) for name, path in CLIENTS.items()}


def bind():
    assert CANDIDATES and git('rev-parse', CANDIDATES) == CANDIDATES
    for parent, child in [(b.K, BANK), (BANK, DATA), (DATA, REFERENCE), (REFERENCE, PRECISION), (PRECISION, REVIEW), (REVIEW, CANDIDATES)]:
        assert git('rev-parse', child + '^') == parent
    files = tree(HERE / 'candidates')
    assert set(files) == TEMPLATES and len(set(files.values())) == 5
    changes = git('diff', '--name-only', REVIEW, CANDIDATES, '--', '.').splitlines()
    assert set(changes) == {f'{ROOT.name}/{CANDIDATE_PATH}/{name}' for name in TEMPLATES}
    for name in TEMPLATES:
        assert sha(b.blob(CANDIDATES, f'{CANDIDATE_PATH}/{name}')) == files[name]
    for product in 'VW':
        assert {k for k, v in inventory(product).items() if v != inventory('K')[k]} == set(CLIENTS.values())
    assert {k for k, v in inventory('G').items() if v != inventory('W')[k]} == {CLIENTS['example']}
    for product in 'OK':
        assert load(CLOSURE / product / 'report/B/sources.json') == inventory(product)
    return files


def row_for(row, product):
    if product in 'OK' or row['mode'] not in ('file', 'example'):
        return row
    return dict(row, opens=2 if product in 'WG' else row['opens'], copies=0, copied=0)


def counters(original, row, product):
    values = original[5:8]
    if product in 'OK' or row['mode'] not in ('file', 'flow'):
        return values
    if product == 'V':
        return [values[0], 0, 0]
    return [2 if row['mode'] == 'file' else 1, 0, 0]


def selection():
    rows = {key: row for key, row in load(b.ORIGIN / 'selection.json').items() if row['mode'] != 'init'}
    assert len(rows) == 97 and sum(r['mode'] == 'example' for r in rows.values()) == 3
    assert sum(r['mode'] == 'sink' for r in rows.values()) == 16
    assert sum(r['phase'] == 'ram' for r in rows.values()) == 12
    assert sum(r['mode'] == 'file' for r in rows.values()) == 28
    return rows


def versions(row):
    return PRODUCTS if row['mode'] == 'example' else PRODUCTS[:-1]


def comparisons(row):
    for index, candidate in enumerate(versions(row)):
        for baseline in versions(row)[:index]:
            yield candidate, baseline
