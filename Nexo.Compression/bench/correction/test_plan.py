"""Comprobar ambos órdenes, límites exactos y recuperación con datos ficticios fuera del banco."""
from pathlib import Path
import sys
import tempfile

import baseline as b
from common import dump, digest
import constructors as c
from measure import chain, encoded

sys.path.insert(0, str(b.HERE.parent))
import verify_correction as audit


def simulated(plan):
    for r, key, order in plan:
        for variant in order:
            yield dict(round=r, key=key, variant=variant, ns=250000000, calls=10, rss=1000,
                       position=order.index(variant))


def check(seed):
    keys = c.selection()
    assert keys == audit.selection()
    assert sorted(c.conditions()) == audit.PAIRS
    plans = []
    for t in [0, 1]:
        schedule = list(c.schedule(keys, seed, t))
        assert schedule == list(audit.sequence(seed, t)) and len(schedule) == 162
        for key in keys:
            groups = [g for r, k, g in schedule if k == key and r >= 2]
            assert all(groups[i] == groups[i + 1][::-1] for i in range(0, 16, 2))
            assert len(groups) == 16
            for a, z in audit.PAIRS:
                assert sum(group.index(a) < group.index(z) for group in groups) == 8
        plans.append(schedule)
        rows = list(simulated(schedule))
        assert len(rows) == 1296 and not any(c.alerts(rows).values())
        for row in rows:
            if row['variant'] == 'RKB' and row['key'] == 'inicio.S-create':
                row['ns'] += 25_000_000
        assert not c.alerts(rows)['time']
        expected = sorted([['inicio.S-create', 'RKB', ref] for ref in ['LKB', 'LOB', 'ROB', 'RKA']])
        for row in rows:
            if row['variant'] == 'RKB' and row['key'] == 'inicio.S-create':
                row['ns'] += 1
                row['rss'] += 1
        assert c.alerts(rows) == dict(time=expected, rss=expected, lower_above_one=expected)
    # Un fragmento incompleto no se interpreta como grupo ni se pierde.
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        dump(directory / 'system.json', dict(seed=seed))
        path = directory / 'main.jsonl'
        r, key, group = plans[0][0]
        samples = list(simulated([plans[0][0]]))
        item = dict(round=r, key=key, index=0, order=group, samples=samples)
        seal = chain(chain(digest(directory / 'system.json'), 'main'), item)
        line = encoded(dict(item, seal=seal)) + '\n'
        path.write_text(line + 'fragmento')
        assert c.prefix(path, directory, 'main', plans[0]) == (samples, 1, seal)
        assert path.read_text() == line
        suffix, = directory.glob('*.partial')
        assert suffix.read_text() == 'fragmento'
        path.write_text(line.replace('250000000', '250000001', 1))
        try:
            c.prefix(path, directory, 'main', plans[0])
        except AssertionError:
            pass
        else:
            raise AssertionError('Se admitió un grupo alterado')


if __name__ == '__main__':
    for owner, seed in audit.SEEDS.items():
        check(seed)
        print(owner, 'dos series de 1296 lotes simulados, orden, umbral y reanudación correctos')
