"""Comparar planificador y auditor con datos sintéticos, sin iniciar procesos de producto."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import tempfile

import clients as c
from common import digest, dump, load
import seal_io as seal
import series_io as series
from measure import chain, encoded

sys.path.insert(0, str(c.HERE.parent))
import verify_fileio as check


def planning():
    assert seal.SEEDS == check.SEEDS and seal.RULES == check.RULES
    rows = c.selection()
    assert len(rows) == 97 and rows == check.selection()
    assert len([a for row in rows.values() for a in c.comparisons(row)]) == 594
    for key, row in rows.items():
        assert set(c.comparisons(row)) == set(check.contrast(key))
        for product in c.versions(row):
            assert c.row_for(row, product) == check.expected(key, product)
    for owner in ('C', 'D'):
        seed = seal.SEEDS[owner]
        for t in (0, 1):
            for enabled in [sorted(rows), sorted(rows)[::5]]:
                sequence = list(series.schedule(rows, enabled, seed, t))
                assert sequence == list(check.sequence(seed, t, enabled))
                assert sum(len(p) for r, k, p in sequence) == series.count(rows, enabled)
                for key in enabled:
                    use = [p for r, k, p in sequence if r >= 2 and k == key]
                    assert len(use) == 16 and all(use[i] == use[i + 1][::-1] for i in range(0, 16, 2))
                    for a, b in c.comparisons(rows[key]):
                        assert sum(p.index(a) < p.index(b) for p in use) == 8
    assert series.count(rows, rows) == seal.RULES['samples'] == 7038


def alterations():
    rows = c.selection()
    data = []
    work = defaultdict(list)
    for r, key, order in series.schedule(rows, rows, seal.SEEDS['C'], 0):
        for pos, product in enumerate(order):
            sample = dict(variant=product, position=pos, round=r, key=key, ns=300_000_000 if r >= 2 else 500_000_000,
                          calls=10, rss=1024, idle=512, empty=480)
            data.append(sample)
            if r >= 2:
                work[key, product].append(sample)

    def compare():
        flags = series.alerts(data)
        assert flags == check.flags_and_tables(work, 'main')[0]
        assert series.retest(flags) == check.repeat_keys(flags)
        return flags
    assert not any(compare().values())
    example = next(k for k in rows if k.startswith('ejemplo.'))
    ram = next(k for k in rows if k.startswith('ram.') and '128.' in k)
    for row in work[example, 'G']:
        row['ns'] = 330_000_000
    assert not compare()['time']
    for i, row in enumerate(work[example, 'G']):
        row['ns'] += int(i >= 8)
    flags = compare()
    assert flags['time'] == [[example, 'G', other] for other in 'OKVW']
    for row in work[ram, 'V']:
        row.update(ns=700_000_000, rss=1028, idle=516, empty=484)
    updated = compare()
    assert updated['time'] == flags['time']
    assert set(series.retest(updated)) == {example, ram, ram.replace('128.', '8.')}
    assert len(updated['scale']) == len(seal.RSS_FIELDS)
    for row in work[ram, 'V']:
        row.update(rss=1024)
    controls = compare()
    assert (ram in series.retest(controls)) == ('idle' in seal.RSS_FIELDS or 'empty' in seal.RSS_FIELDS)


def interruption():
    key = 'archivos.d.zlib.P.dynamic.nexo.-'
    planned = [(0, key, list('OKVW'))]
    cases = []
    with tempfile.TemporaryDirectory() as dest:
        folder = Path(dest)
        dump(folder / 'system.json', {'simulated': True})
        for product in c.PRODUCTS:
            spec = c.row_for(c.selection()[key], product)
            dump(folder / 'preparation' / product / 'report/B/io.json', {key: dict(opens=spec['opens'])})
            if product == 'G':
                continue
            values = {k: spec[k] for k in ('made', 'used', 'fnv', 'opens', 'copies', 'copied')}
            cases.append(dict(key=key, round=0, variant=product, position=len(cases), calls=1,
                              ns=250_000_000, rss=500, idle=300, empty=180, probe=0, file=spec['output_sha'],
                              control=[0, 0, 0, 65536, 0, 0, 0, 0, 65536, 300], **values))
        item = dict(round=0, key=key, order=list('OKVW'), index=0, samples=cases)
        file = folder / 'main.jsonl'

        def write():
            signature = chain(chain(digest(folder / 'system.json'), 'main'), item)
            file.write_text(encoded(dict(item, seal=signature)) + '\n')
            return signature

        expected = write()
        with file.open('ab') as fp:
            fp.write(b'{"partial":')
        assert series.resume(file, folder, 'main', planned) == (cases, 1, expected)
        assert file.read_bytes().endswith(b'\n')
        log = json.loads((folder / 'events.jsonl').read_text())
        assert log['event'] == 'incomplete' and (folder / log['stored']).read_bytes() == b'{"partial":'
        cases[-1]['copies'] = 1
        write()
        try:
            series.resume(file, folder, 'main', planned)
        except AssertionError:
            return
        raise AssertionError('Se reanudó con un recuento adulterado')



def synthetic():
    # Datos sintéticos, sin procesos ni tiempos reales. Solo en el directorio efímero de esta prueba.
    rows = c.selection()
    seed = seal.SEEDS['D']
    single = 'archivos.d.zlib.P.dynamic.nexo.-'
    tests = check.v.material()
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        dump(folder / 'system.json', dict(simulation=True))
        for product in c.PRODUCTS:
            report = {}
            for key, row in rows.items():
                if row['mode'] in ('example', 'file') and product in c.versions(row):
                    report[key] = dict(opens=c.row_for(row, product)['opens'], stdout='simulación')
            dump(folder / 'preparation' / product / 'report/B/io.json', report)
        active = sorted(rows)
        for t, label in enumerate(('main', 'repeat')):
            activity = list(series.schedule(rows, active, seed, t))
            head = chain(digest(folder / 'system.json'), label)
            observations = []
            series.save_event(folder, series=label, event='start', offset=0, total=len(activity))
            with (folder / (label + '.jsonl')).open('w') as dest:
                for i, (r, key, group) in enumerate(activity):
                    samples = []
                    for pos, product in enumerate(group):
                        row = c.row_for(rows[key], product)
                        mode = row['mode']
                        common = dict(key=key, variant=product, position=pos, round=r, calls=1, ns=250_000_000,
                                      rss=1500, idle=1000, empty=600, used=row['used'], made=row['made'])
                        if mode == 'example':
                            common.update(control=[row['used'], row['made'], 100000, 1000],
                                          children=[[250_000_000, 1500]], stdout='simulación', file=row['output_sha'])
                        else:
                            size = row['made'] + 1 if mode == 'pre' else row['chunk'] if mode in ('flow', 'file') else 0
                            probe = tests[row['output_sha']][0] if mode in ('pre', 'own') else 0
                            common.update(control=[0, 0, 0 if mode == 'file' else row['used'] // row['repeat'],
                                                   size, 0, 0, 0, 0, row['chunk'] if mode == 'file' else 0, 1000],
                                          fnv=row['fnv'], probe=probe, copies=row['copies'], copied=row['copied'],
                                          opens=row['opens'])
                            if mode == 'file':
                                common['file'] = row['output_sha']
                            if key == single and product == 'W':
                                common['ns'] = 275_000_001
                        samples.append(common)
                    entry = dict(index=i, key=key, round=r, order=group, samples=samples)
                    head = chain(head, entry)
                    print(encoded(dict(entry, seal=head)), file=dest)
                    observations.extend(samples)
            series.save_event(folder, series=label, event='finish', offset=len(activity))
            flags = series.alerts(observations)
            dump(folder / ('alerts.json' if not t else 'again.json'), flags)
            if t == 0:
                active = series.retest(flags)
                assert active == [single]
                dump(folder / 'replica.json', active)
        output, results = check.outputs(folder, 'D', check_profiles=False)
        assert len(output['positions.tsv'].splitlines()) == 1 + (97 + 1) * 18
        assert len(output['summary.tsv'].splitlines()) == 1 + 391 + 4
        assert len(output['ratios.tsv'].splitlines()) == 1 + 594 + 6
        assert results['time_failures'] == [[single, 'W', previous] for previous in 'OKV']
        assert results['profile_keys'] == [single]
        from test_verify_fileio import memory_cases
        memory_cases(folder, 'D')


if __name__ == '__main__':
    planning()
    alterations()
    interruption()
    synthetic()
    print('Plan de C y D, umbral exacto, RAM, reanudación y recálculo sintético correctos.')
