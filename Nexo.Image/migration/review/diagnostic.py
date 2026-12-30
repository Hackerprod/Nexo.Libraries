"""Verifica las predicciones, las reservas y los bucles de D sin cronometrar ni compilar."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

from contract import reference
from counts import ALLOC
from replay import CALENDAR, NAME, N0, C, line, digest, require

HERE = Path(__file__).resolve().parent
ORACLE = '8109860f705afeb40a871fe00723ce88bf05d499ab5aa11dde0792e32be16e69'


def load(path):
    return json.loads(path.read_bytes())


def collect(root):
    results = {}
    for side in 'LR':
        folder = root/side
        info = {name: load(folder/f'review-{name}.json') for name in ('counts', 'oracle', 'contract')}
        for what, mask in [('bank', 'bank.json'), ('vector', 'diag/vector.json'),
                           ('pilot', 'pilots-*.json'), ('series', 'controls-*.json')]:
            path, = folder.glob(mask)
            info[what] = digest(path.read_bytes())
        results[side] = info
    raw = line(results)
    require(all(s not in raw for s in (b'/workspace/', b'/home/', b'/tmp/')), 'Ruta privada')
    return raw


def verify_counts(info, side, builds, vector):
    counts = info['counts']
    compiled = counts['programs']
    for family in 'ATF':
        record = compiled[family]
        require(record['original'] == builds['binaries'][family+'.c'] != record['checked'], family)
        expected = {name: len(ranges)*2 for name, ranges in builds['inspection'][family]['regions'].items()}
        if family == 'T':
            expected['f187_Repeat'] = int(side == 'R')
        require(record['sites'] == expected, ('Anclas', family))
    require([row['key'] for row in counts['rows']] == NAME, 'Trabajos')
    for row, n in zip(counts['rows'], N0, strict=True):
        key = row['key']
        sample = info['oracle'][key][0]
        require(row['report'] == sample['report'] and row['cycles'] == n and
                row['dumps'] == ({} if key.startswith('A') else sample['dumps']), ('Respaldo', key))
        steps = (1024 if key in ('A0', 'A5') else 2) if key.startswith('A') else 1
        amount = steps*ALLOC.get(key, 0)
        require(row['operations'] == n*steps and row['count'] == n*amount, ('Contador', key))
        marked = '@repeat 230400\n'*(n+1) if key == 'Tg' else ''
        warm = f'@review {amount}\n' if key.startswith('A') else ''
        require(row['stderr'] == marked+warm+f'@review {n*amount}\n', ('Anotación', key))
    for family in ('app', 'A'):
        known = vector[family+'_loops']
        own = counts['assembly'][family]
        require(set(own) == set(known), 'Bucles')
        for name, block in own.items():
            want = known[name]
            for field, other in (('count', 'length'), ('symbol', 'function'), ('first', 'first'),
                                 ('last', 'last'), ('opcodes', 'opcodes')):
                require(block[field] == want[other], (family, name, field))


def verify(observations):
    data = json.loads(gzip.decompress(observations.read_bytes()))
    vector = json.loads(gzip.decompress((HERE.parent/'vector.json.gz').read_bytes()))
    require(digest((C/'calendar.json').read_bytes()) == CALENDAR, 'Parámetros')
    plan = load(C/'calendar.json')
    builds = load(C/'series/environment.json')['builds']
    controls = {kind: load(C/kind/'controls.json') for kind in ('pilot', 'series')}
    require(set(data) == {'L', 'R'} and data['L']['contract']['lock'] == data['R']['contract']['lock'],
            'Lados o bloqueo del consumidor')
    for side in 'LR':
        info = data[side]
        require(info['bank'] == digest(line(builds[side])) and
                info['vector'] == digest(line(vector[side])), 'Construcción o vectorización')
        require(digest(line(info['oracle'])) == ORACLE and set(info['oracle']) == set(NAME), 'Modelo')
        for kind in ('pilot', 'series'):
            require(info[kind] == digest(line(controls[kind])), 'Identidad de controles de contenido')
        for key, n0 in zip(NAME, N0, strict=True):
            n = plan['calibration'][key]['n']
            for index, length in enumerate((n0, n, 2*n)):
                out = info['oracle'][key][index]
                comparison = controls['series' if index else 'pilot'][key][str(length)]
                require(out['report'] == comparison['report'] and out['dumps'] == comparison['dumps'] and
                        out['steps'] == comparison['model'].get('steps', {}), (key, index))
        probed = info['contract']
        require(probed['source'] == digest((HERE/'contract.n.txt').read_bytes()), 'Consumidor')
        for mode in ('native', 'interpreter'):
            require(probed['engines'][mode] == '\n'.join(reference())+'\n', (side, mode))
        effects = probed['costs']
        require(effects['allocates'] == 'never' and effects['certainty'] == 'verified' and
                set(effects['promises']) == {'no_io', 'no_block', 'no_suspend', 'no_alloc'}, 'Coste')
        verify_counts(info, side, builds[side], vector[side])
        for fault in ('tg', 'a7', 'reserva'):
            forged = deepcopy(info)
            test = forged['counts']
            if fault == 'tg':
                row, = [r for r in test['rows'] if r['key'] == 'Tg']
                row['stderr'] = row['stderr'].replace('230400', '230399', 1)
            if fault == 'a7':
                test['assembly']['A']['A7']['count'] += 1
            if fault == 'reserva':
                test['rows'][4]['count'] = 0
            try:
                verify_counts(forged, side, builds[side], vector[side])
            except ValueError:
                verify_counts(info, side, builds[side], vector[side])
            else:
                raise ValueError('Alteración aceptada en '+fault)
        print(side, 'consumidor, 35 trabajos a tres longitudes, reservas y bucles verificados.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    if args.save:
        raw = collect(args.save)
        with args.observations.open('xb') as dest:
            with gzip.GzipFile(filename='', mode='wb', fileobj=dest, mtime=0) as output:
                output.write(raw)
    verify(args.observations)
