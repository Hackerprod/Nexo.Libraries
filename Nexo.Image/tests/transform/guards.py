"""Regresiones D1, D2 y D3 contra los verificadores reales. Sólo se mutan copias temporales."""

import json
from pathlib import Path
import shutil
import struct
import sys

import numpy as np

from cases import Case
from compare import compare, converted

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import contracts


def pixels():
    cases = [
        ([15], (2, 1, 1, 4), False, [15]),
        ([15, 0], (3, 90., 1, 1, 0), True, [15, 0]),
        ([255, 0, 0, 0], (2, 1, 1, 2), True, [0, 0]),
        ([15, 30], (10, 1, 1., 0., 0), False, [15, 30]),
        ([15, 0], (10, 1, 1., 2., 1), True, [15, 0]),
        ([15, 1], (4, 0, -100, 20, 127), True, [15, 1]),
        ([15, 1], (4, 0, 0, 0, 0), True, [15, 1]),
        ([7, 0], (9, 3, 1., 1), True, [0, 0]),
    ]
    for linear in (False, True):
        cases.extend([
            ([15], (6, 1., 0.), linear, [15]),
            ([15, 17], (7,), linear, [15, 17]),
            ([15, 15, 15], (7,), linear, [15, 15, 15]),
            ([15], (8, *(0.,)*4, 1., *(0.,)*4, 0), linear, [15]),
        ])
        for source, alpha, values in [([15], 255, [15.]), ([15, 0], 0, [15., -0.])]:
            case = Case('convert', np.array([[source]], 'u1'), [], 3, linear)
            raw = bytes([15, 15, alpha])+struct.pack('<'+'f'*len(values), *values)*2
            assert converted(case, raw, 0) == len(raw)
            for i in (0, 1):
                bad = bytearray(raw)
                bad[i] += 1
                try:
                    converted(case, bad, 0)
                except AssertionError:
                    pass
                else:
                    raise AssertionError(('Se aceptó un gris alterado', source, i, linear))
    for source, step, linear, expected in cases:
        src = np.array(source, 'u1').reshape(1, -1, len(expected))
        good = np.array(expected, 'u1').reshape(1, 1, -1)
        case = Case('guard', src, [step], 0, linear)
        assert compare(case, step, good, good) == 0
        bad = good.copy()
        bad[0, 0, 0] += 1
        try:
            compare(case, step, bad, good)
        except AssertionError as error:
            assert error.args[0]['c'] == 0
        else:
            raise AssertionError(('Se aceptó una mutación de un nivel', step))


def contracts_negative(tmp):
    path = tmp/'guard-source'
    path.mkdir(exist_ok=True)
    for src in [*contracts.ROOT.glob('*.n'), contracts.ROOT/'nexo.toml']:
        shutil.copy2(src, path)
    actual_root = contracts.ROOT
    inventory = contracts.inventory()
    original = (path/'image.n').read_text()
    anchor = '        return self.Run(steps, layers, policy);'
    header = '@derive(Format, PartialEq)\npub struct Rgb8'
    assert original.count(anchor) == original.count(header) == 1
    try:
        contracts.ROOT = path
        site = '        var scratch = NewWorkspace(need);'
        assert original.count(site) == 1
        for tag, text in [
            ('D2', original.replace(anchor, '        let _copy = core.FillList(U8(0), self.layout.ByteLen());\n'+anchor)),
            ('D3', original.replace(header, '@derive(Format)\npub struct Rgb8')),
            ('Run', original.replace(site, site+'\n        let _copy = core.FillList(U8(0), self.layout.ByteLen());')),
            ('extra', original+'\nfn Unlisted() -> I64 { return 1; }\n'),
        ]:
            (path/'image.n').write_text(original)
            contracts.inspect_one('', path, inventory)
            (path/'image.n').write_text(text)
            try:
                contracts.inspect_one('', path, inventory)
            except AssertionError:
                if tag != 'D3':
                    report = json.loads((path/'image.costs.json').read_text())
                    functions = {f['name']: f for f in report['functions']}
                    if tag == 'extra':
                        assert 'Unlisted' in functions
                        continue
                    key = 'View<P>.Apply' if tag == 'D2' else 'View<P>.Run'
                    alloc = functions[key]['allocations']
                    assert all(a['kind'] == 'grow_list' for a in alloc)
                    expected = inventory['']['allocations'][key][:]
                    expected.insert(0 if tag == 'D2' else 1, ['FillList<U8>', 'List<U8>.Reserve'])
                    assert [a['calls'] for a in alloc] == expected
                else:
                    doc = json.loads((path/'image.doc.json').read_text())
                    sig = contracts.signatures(doc)
                    assert sig['image.Rgb8#struct']['derives'] == ['Format']
                    assert 'image.Rgb8#impl' in sig
            else:
                raise AssertionError(f'No se detectó {tag}')
    finally:
        contracts.ROOT = actual_root
        (path/'image.n').write_text(original)


def verify(tmp):
    pixels()
    contracts_negative(tmp)
    print('D1, D2, D3, reserva adicional y función nueva detectados. Controles válidos admitidos.', flush=True)


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
