"""Contratos de K frente a los de O, función por función."""
import argparse
from collections import Counter
from pathlib import Path
import shutil

import baseline as b
from common import CLIENTS, ROOT, compiler, digest, dump, load, tree
import functional
import probes

DELETED = {f'engine.{mod}.TryNew{name}' for mod, name in b.INIT.items()}
EXPOSED = {f'engine.{mod}.Init{name}' for mod, name in b.INIT.items()}
CHECKED = {'TryNewDecoder', 'TryNewEncoder'}
PROMISES = ['no_io', 'no_block', 'no_suspend']


def positions(value, keys=('line',)):
    if isinstance(value, list):
        return [positions(v, keys) for v in value]
    if isinstance(value, dict):
        return {k: positions(v, keys) for k, v in value.items() if k not in keys}
    return value


def signatures(data):
    found = {}
    for m in data['modules']:
        for item in m['items']:
            for entry in [item, *item.get('members', [])]:
                if entry['kind'] == 'fn':
                    key = entry['path'].removeprefix('compression.')
                    assert key not in found
                    found[key] = entry['signature']
    return found


def costs(path):
    data = positions(load(path), ('line', 'column', 'start', 'end'))
    assert not data['errors']
    result = {f['name']: f for f in data['functions']}
    assert len(result) == len(data['functions'])
    return result


def compare(old, new):
    before, after = (positions(load(p / 'doc.json')) for p in (old, new))
    assert after == before and sum(len(m['items']) for m in after['modules']) == 29
    origin, current = (positions(load(p / 'internal.json')) for p in (old, new))
    expected = positions(origin)
    for m in expected['modules']:
        m['items'] = [v for v in m['items'] if v['path'].removeprefix('compression.') not in DELETED]
        for item in m['items']:
            if item['path'].removeprefix('compression.') in EXPOSED:
                item['signature'] = 'pub ' + item['signature']
    assert current == expected
    a, z = signatures(origin), signatures(current)
    prior, result = (costs(p / 'costs.json') for p in (old, new))
    assert len(prior) == 119 and len(result) == 112 and set(result) == prior.keys() - DELETED
    assert set(a) == set(prior) and set(z) == set(result)
    assert Counter((f['allocates'], f['certainty']) for f in result.values()) == {
        ('never', 'verified'): 90, ('maybe', 'estimated'): 18,
        ('always', 'verified'): 3, ('maybe', 'unknown'): 1}
    for name, f in result.items():
        if name not in CHECKED:
            assert f == prior[name], name
            continue
        assert dict(f, allocations=[]) == dict(prior[name], allocations=[])
        assert (f['allocates'], f['certainty'], f['max_allocations'], f['promises']) == (
            'maybe', 'estimated', None, PROMISES)
        types = (['U8', 'I64', 'I64', 'I64', 'U8'] if name == 'TryNewDecoder'
                 else ['U8', 'U32', 'I64', 'U8'])
        assert [x['calls'] for x in f['allocations']] == [
            [f'TryFill<{t}>', f'List<{t}>.TryReserve'] for t in types], f
        assert all(x['kind'] == 'grow_list' and x['certainty'] == 'estimated' and x['repeats']
                   for x in f['allocations'])
    for name in EXPOSED | {f'{s}.{op}' for s in ['Decoder', 'Encoder'] for op in ['Feed', 'Finish']}:
        f = result[name]
        assert (f['allocates'], f['certainty'], f['max_allocations'], f['promises']) == (
            'never', 'verified', 0, ['no_alloc', *PROMISES])
    helper = result['engine.TryFill']
    assert helper['certainty'] == 'unknown'
    assert {u['types']: u['allocates'] for u in helper['uses']} == dict.fromkeys(['U8', 'U32', 'I64'], 'maybe')
    assert [v['calls'] for v in helper['allocations'] if v['kind'] == 'grow_list'] == [
        ['List<T>.TryReserve'], ['List<T>.Push']]
    assert load(old / 'trust.json') == load(new / 'trust.json')
    trust = load(new / 'trust.json')
    assert not trust['errors'] and all(m['library'] and not m['links'] for m in trust['modules'])
    assert {v['symbol'] for v in trust['functions']} == {'list_room', 'mem_capacity', 'list_append', 'mem_try_room'}
    return {name: dict(old=a[name], new=z.get(name), status=(
        'removed' if name in DELETED else 'visible-in-engine' if name in EXPOSED else
        'direct-reserves' if name in CHECKED else 'unchanged'),
        old_cost=prior[name], new_cost=result.get(name)) for name in sorted(prior)}


def validate(report, name):
    old = b.ORIGIN / name / 'routine'
    new = report / name / 'routine'
    delta = compare(old / 'package', new / 'package')
    for rel in CLIENTS:
        client = Path(rel).name
        assert load(new / client / 'trust.json') == load(old / client / 'trust.json'), client
        assert costs(new / client / 'costs.json') == costs(old / client / 'costs.json'), client
    return delta


def privacy_client(path):
    # En los inicializadores que solo necesitan valores del preludio se
    # intenta la llamada además de importar el símbolo.
    call = {
        'engine.Min': 'Print(Min(1, 2));',
        'engine.huffman.InitTree': 'Drop(InitTree(9, 512, []));',
        'engine.search.InitBlock': 'Drop(InitBlock([], [], []));',
        'engine.emit.InitQueue': 'Drop(InitQueue([]));',
    }.get(path, '')
    return f'use compression.{path};\nfn Main() {{ {call} }}\n'


def routine(work, name):
    report = work / 'report'
    side = work / name
    root = side / ROOT.name
    source = load(report / name / 'sources.json')
    assert tree(root) == source
    assert compiler(name) == load(report / name / 'compiler.json')
    functional.WORK = work
    functional.OUTPUT = report / name / 'routine'
    command = functional.command
    for rel in ('', *CLIENTS):
        folder = root / rel
        out = functional.OUTPUT / (folder.name if rel else 'package')
        if rel:
            command(folder, 'nexo', 'lock', '--check')
            assert digest(folder / 'nexo.lock') == source[rel + '/nexo.lock']
        command(folder, 'nexo', 'check')
        if not rel:
            command(folder, 'nexo', 'doc', '--json', target=out / 'doc.json')
            command(folder, 'nexo', 'doc', '--all', '--json', target=out / 'internal.json')
        for flag in ['costs', 'trust']:
            command(folder, 'nexo', 'check', '--' + flag, '--json', target=out / (flag + '.json'))
        command(folder, 'nexo', 'test')
        command(folder, 'nexo', 'test', '--doc')
        command(folder, 'nexo', 'fmt', '.', '--check')
        if rel:
            command(folder, 'nexo', 'build', '--no-hot', '-o', side / ('checked-' + folder.name))
    dest = side / 'privacy' / ROOT.name
    shutil.copytree(root, dest)
    probes.OUT = report / name / 'privacy'
    for path in ['engine.Min', *sorted(EXPOSED)]:
        body = privacy_client(path)
        probes.client(dest / 'tests/stream', path, body, ['NX-E1308', 'engine'])
    assert tree(root) == source
    dump(report / name / 'contracts.json', validate(report, name))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('side', choices=['A', 'B'])
    args = parser.parse_args()
    routine(b.owned(args.work) / 'K', args.side)
