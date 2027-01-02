"""Verifica el registro D y extrae las comparaciones que sustentan el dictamen."""
import json
from pathlib import Path
from checks import roots

def main():
    rows = list(map(json.loads, Path('checks.jsonl').read_text().splitlines()))
    seen = {row['label']: row for row in rows}
    def ok(label):
        assert seen[label]['code'] == 0, label
        return seen[label]['stdout']

    def error(label, code, name):
        result = seen[label]
        assert result['code'] == 1, label
        messages = json.loads(result['stdout'])
        assert messages[0]['code'] == code and messages[0]['file'] == name, result

    for profile in ('base','pair'):
        for relative in roots:
            ok(f'{profile} exact lock {relative}')
        for label, count in [('TestBlue', 1), ('example', 1),
                             ('D matrix test --json delta.n --filter TestDelta', 5),
                             ('D H1 test --json main.n --filter TestDeltaH1', 1)]:
            result = json.loads(ok(f'{profile} {label}'))
            assert result['passed'] == count and result['failed'] == 0
        for variant, code, file in [('compression.binary','NX-E1311','compression_binary.n'),
                                    ('codecs.internal','NX-E1308','codecs_internal.n')]:
            error(f'{profile} namespace {variant}', code, file)
        assert ok(f'{profile} isolated run') == 'codec-público\n'
        assert ok(f'{profile} D ELF execute') == 'Q1 Q2 B1 B2 B3\n'
        ok(f'{profile} fmt main')
    for relative in roots:
        assert seen[f'stale lock {relative}']['code'] == 1
        error(f'stale check {relative}', 'NX-E1311', 'nexo.lock')
        ok(f'regenerated lock {relative}')
        assert seen[f'regenerated exact {relative}']['equal']
        for profile in ('base', 'pair'):
            fingerprints = {(x['lock_sha256'], x['manifest_sha256']) for x in rows
                            if x['label'] == f'graph {profile} {relative}'}
            assert len(fingerprints) == 1
    for x in ('C hashes', 'historical gate', 'historical bench', 'base verifier historical',
              'pair verifier pair', 'pair verifier default root', 'image consumer lock',
              'image consumer check', 'image consumer binary', 'C fmt pair'):
        ok(x)
    assert 'PASS pair examples/flow' in ok('wrong tree pair verifier')
    assert 'PASS pair examples/flow' in ok('missing compression pair verifier')
    error('wrong tree direct check', 'NX-E1311', 'nexo.toml')
    error('missing compression codecs', 'NX-E1321', 'nexo.toml')
    assert seen['wrong tree direct lock']['code'] == 1
    assert ok('image consumer run') == '[81, 9, 2, 83, 10, 4, 85]\n'
    for crossed in ('base verifier pair', 'pair verifier historical'):
        assert seen[crossed]['code'] == 1
    assert json.loads(ok('C TestPair'))['passed'] == 5
    assert json.loads(ok('pair C H1 test --json main.n --filter TestH1'))['passed'] == 1
    assert seen['pair C H1 exact lock']['comparison']
    for surface in ('check', 'costs', 'trust', 'doc',
                    'D matrix check delta.n --costs --json', 'D matrix check delta.n --trust --json'):
        assert ok('base '+surface) == ok('pair '+surface)
    helper_docs = [json.loads(ok(x+' doc helpers')) for x in ('base', 'pair')]
    assert [doc.pop('version') for doc in helper_docs] == ['0.1.0', '0.2.0']
    assert helper_docs[0] == helper_docs[1]
    costs = {
        'costs': ['DecodeInto','EncodeInto'],
        'compression costs': ['binary.'+x for x in ['ReadLittleU16','ReadLittleU32','ReadBigU32',
                                                     'WriteLittleU16','WriteLittleU32','WriteBigU32']],
        'D matrix check delta.n --costs --json': ['DecodeChecked','EncodeChecked'],
    }
    contracts = {}
    operations = ('Decode', 'DecodeAs', 'Encode', 'Owned')
    for profile in ('base', 'pair'):
        contracts[profile] = {}
        for scope, names in costs.items():
            all_functions = json.loads(ok(f'{profile} {scope}'))['functions']
            functions = {fn['name']: fn for fn in all_functions}
            selection = {name: functions[name] for name in names}
            for data in selection.values():
                assert data['allocates'] == 'never' and data['certainty'] == 'verified'
                assert data['max_allocations'] == 0 and data['allocations'] == []
                assert set(data['promises']) == set(data['keeps']) == {'no_alloc','no_io','no_block','no_suspend'}
            if scope == 'costs':
                owned = {name: functions[name] for name in operations}
                assert all('no_alloc' not in fn['promises'] for fn in owned.values())
                contracts[profile]['owned'] = owned
            contracts[profile][scope] = dict(count=len(all_functions), selection=selection)
    assert [contracts[x]['compression costs']['count'] for x in ('base','pair')] == [102,119]
    elf = [seen[x] for x in ('C reconstructed ELF', 'D independent ELF')]
    for item in elf:
        assert item['no_load_diff']
        assert item['complete_size_equal'] and item['changed_overlap_sections'] == ['.strtab'], item
        assert len(item['profiles'][0]['loads']) == 4
    c = Path('pair/Nexo.Image/docs/pareja-03-c')
    c_hashes = [x['sha256'] for x in json.loads((c / 'elf-builds.json').read_text())]
    assert c_hashes == [x['sha256'] for x in elf[0]['profiles']]
    assert elf[0]['changed_overlap_bytes'] == 115
    summary = {'contracts': contracts, 'elf': elf,
               'rss': [seen[f'{p} D {x} execute'] for p in ('base','pair') for x in ('ELF','baseline')]}
    Path('comparaciones.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')

if __name__ == '__main__':
    main()
