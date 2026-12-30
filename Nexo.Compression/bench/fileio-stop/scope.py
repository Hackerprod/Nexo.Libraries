"""Delimitar el caso de L por el corpus sellado y extraer las líneas del C ya emitido."""
from argparse import ArgumentParser
from collections import Counter
import gzip
import json
from pathlib import Path
import re

from verify_stop import HERE, ROOT, PRIMARY, KEY, p, v, provenance

TABLE = HERE / 'scope.tsv'
CODE = HERE / 'lines.json'


def census():
    selection = p.c.selection()
    assert selection == v.read(PRIMARY / 'selection.json') and len(selection) == 97
    old = set(p.historical())
    indexed, large, rows = Counter(), [], []
    for key, row in sorted(selection.items()):
        role, args, value, fast = p.mode_info(PRIMARY / 'preparation', (0, key, 'O', 'operation'))
        assert value == row['input_sha']
        if fast:
            indexed[row['mode']] += 1
        own = row['mode'] == 'own'
        # Umbral descriptivo de este ejecutable y esta traza, sin decidir la validez.
        if own and row['made'] > 131072:
            large.append(key)
        rows.append([key, row['mode'], role, row['operation'], row['level'], row['made'],
                     int(own and row['made'] > 131072), int(fast), int(key in old),
                     row['input_sha'], row['output_sha']])
    assert indexed == dict(file=12, flow=8, own=8)
    assert len(old) == 10 and not old.intersection(large)
    assert len(large) == 10
    candidates = {k for k in large if selection[k]['operation'] == 'c' and selection[k]['level'] == 1}
    assert candidates == {KEY, 'memoria.c.raw.R.-.nexo.1'}
    print('97 claves, 28 con índice, 10 históricas. Fast con resultado propio grande', sorted(candidates))
    return v.csv_table('key mode role operation level output_bytes own_above_131072 index historical input_sha output_sha',
                       rows)


def excerpt(work):
    result = {}
    programs = v.read(ROOT / 'matrix/setup.json')['programs']
    for variant in 'OKVW':
        side = work / variant / 'B/bin'
        code = side / 'nexo-worker.c'
        reference = programs[variant]
        assert v.digest(code) == reference['bin/nexo-worker.c']
        assert v.digest(side / 'nexo-worker') == reference['bin/nexo-worker']
        fields = {}
        lines = code.read_text().splitlines()
        for function in ('Run', 'Own', 'Encode', 'List_U8_Append'):
            start, = [i for i, s in enumerate(lines)
                      if re.match(r'^static .* f\d+_' + function + r'\(.*\)\{$', s)]
            end = lines.index('}', start)
            body = '\n'.join(lines[start:end+1]) + '\n'
            if function == 'Run':
                selected = r'_Own\(|_Digest\(|nx_drop_8\(&l44\)'
            elif function == 'Own':
                selected = r'_Encode\('
            elif function == 'Encode':
                selected = r'_NewEncoder\(|_FillList_U8\(|_List_U8_Append\(|l11.p=0;l11.n=l11.c=0;|nx_drop_78\('
                assert 'INT64_C(8192)' in body and body.count('_List_U8_Append(') == 1
            else:
                selected = r'nx_array_room\('
                assert 'sizeof(uint8_t)' in body
            snippets = {str(i + 1): lines[i] for i in range(start, end) if re.search(selected, lines[i])}
            assert snippets
            fields[function] = dict(lines=snippets, sha256=v.sha(body.encode()))
        fixed = {str(i + 1): text for i, text in enumerate(lines)
                 if 'return nx_realloc(p, nx_bytes(*c, each))' in text or
                 'static NX_APARTE void* nx_realloc(' in text or
                 'return realloc(old, n ? n : 1)' in text or
                 '#define nx_get_more(p, n) realloc(' in text or
                 re.match(r'^static void nx_drop_\d+\(nx_t_(Block|Writer|Encoder)\* a\)\{', text)}
        assert any('n + extra > *c * 2' in text for text in fixed.values())
        result[variant] = dict(worker=reference['bin/nexo-worker'], source=reference['bin/nexo-worker.c'],
                               functions=fields, runtime=fixed)
    assert '/workspace/' not in json.dumps(result)
    return result


def pilot():
    root = PRIMARY / 'preparation'
    path = root / 'probes/report/pilots/101231'
    assert (path / 'SHA256SUMS').read_text() == v.sums(path)
    entries = json.loads(gzip.decompress((path / 'batch-000.json.gz').read_bytes()))
    example, = (x for x in entries if x['entry'][1:] == ['memoria.c.raw.R.-.nexo.1', 'V', 'operation'])
    assert example['trace'].count('mremap(') == 4
    p.summarize(example, 'index', 'worker')
    print('El piloto de R conserva sus cuatro ampliaciones y su comprobación original.')


def main(work, write):
    provenance()
    table = census()
    pilot()
    if write:
        assert work is not None and not TABLE.exists() and not CODE.exists()
        actual = excerpt(work)
        TABLE.write_text(table)
        p.dump(CODE, actual)
    assert TABLE.read_text() == table
    known = v.read(CODE)
    for variant in 'OKVW':
        programs = v.read(PRIMARY / 'preparation' / variant / 'report/B/binaries.json')
        assert known[variant]['worker'] == programs['bin/nexo-worker']
        assert known[variant]['source'] == programs['bin/nexo-worker.c']
    if work:
        assert known == excerpt(work)
        print('Líneas y huellas cotejadas con los cuatro trabajadores y sus fuentes C completas.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, help='árbol privado con los cuatro preparados')
    parser.add_argument('--write', action='store_true', help='solo en una copia nueva sin los dos derivados')
    options = parser.parse_args()
    main(options.work, options.write)
