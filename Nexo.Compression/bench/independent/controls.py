"""Comprobar con un segundo lector los contratos, trazas, depósitos y discrepancias de D."""
import argparse
import csv
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import sys

if not __debug__:
    raise SystemExit('Se requieren las aserciones')

BENCH = Path.cwd() / 'bench'
sys.path[:0] = [str(BENCH / 'correction'), str(BENCH / 'migration')]
import baseline
from common import digest, dump, load, sha
import contracts
import maps
import readback_api
import control_io
from decisions import certify
from exercise import SEED, normalized, verify_states

HOLD = 39317504
WIDTHS = {'D': [36, 12, 4, 4, 4], 'W': [36, 12, 4, 4, 4],
          'F': [68, 132, 516, 36], 'S': [36, 36]}
KINDS = ('InvalidArgument InvalidState OutOfRange SizeOverflow InputLimit OutputLimit BlockLimit '
         'MemberLimit HeaderLimit Truncated TrailingData InvalidHeader DictionaryRequired ReservedBlock '
         'StoredLength InvalidTree InvalidRepeat MissingEndCode InvalidCode InvalidDistance HeaderCrc '
         'AdlerMismatch CrcMismatch SizeMismatch').split()
PROMISES = ['no_alloc', 'no_io', 'no_block', 'no_suspend']


def acquisitions(trace, classical=False):
    """Llevar una pila de intervalos vivos y cotejar la llamada que devuelve cada uno."""
    lines = trace.splitlines()
    first = next(i for i, s in enumerate(lines) if f'mmap(NULL, {HOLD},' in s)
    started = {int(m[1], 16) for line in lines[:first] if
               (m := re.search(r'mmap\(.*\)\s+= (0x[\da-f]+)$', line))}
    stack, events, endings, limits = [], [], set(), set()
    for line in lines[first:]:
        if match := re.search(r'mmap\(NULL, (\d+), .*\)\s+= (0x[0-9a-f]+|-1 ENOMEM .+)$', line):
            length = int(match[1])
            if match[2].startswith('-'):
                events.append(('deny', length))
            else:
                address = int(match[2], 16)
                assert address % 4096 == length % 4096 == 0
                assert all(address+length <= a or a+n <= address for a, n in stack)
                stack.append((address, length))
                events.append(('buy', length))
        elif match := re.search(r'munmap\((0x[0-9a-f]+), (\d+)\)\s+= 0$', line):
            address, length = int(match[1], 16), int(match[2])
            if not stack:
                assert address in started and length == 4096
                started.remove(address)
            else:
                assert stack.pop() == (address, length)
                events.append(('release', length))
        elif match := re.search(r'brk\(.*\)\s+= (0x[\da-f]+)$', line):
            limits.add(match[1])
        elif match := re.search(r'exited with (\d+)', line):
            endings.add(int(match[1]))
        else:
            raise AssertionError(line)
    assert len(limits) <= 1 and endings == {101 if classical else 0}
    assert bool(stack) == classical
    return events


def failed(trace, sizes, slot, family):
    classical = family == 'classic'
    repetitions = dict(classic=1, checked=4, client=4, extra=3)[family]
    client = [68, 4] if family == 'client' else []
    def acquire(seq):
        return [('buy', s*1024) for s in seq]
    def free(seq):
        return [('release', s*1024) for s in reversed(seq)]
    hoped = [('buy', HOLD)]
    if family == 'extra':
        hoped.extend(acquire([68]))
    for _ in range(repetitions):
        prefix = client + sizes[:slot]
        hoped.extend(acquire(prefix))
        hoped.extend([('deny', sizes[slot]*1024), ('deny', 1048576)] * (2 if classical else 4))
        if not classical:
            hoped.extend(free(prefix))
    if family == 'extra':
        hoped.extend(free([68]))
    if not classical:
        hoped.extend([('release', HOLD), *acquire(sizes), *free(sizes)])
    assert acquisitions(trace, classical) == hoped
    return repetitions


def pressure(path):
    # Primer análisis mediante el lector del banco y segundo directamente desde strace.
    maps.regular(path)
    maps.extra(path)
    for family in ('classic', 'checked'):
        data = {k: v for k, v in load(path / 'init-build.json').items()
                if k.startswith(family + '/') and k.endswith('.trace')}
        maps.three(path, family, data)
    data = json.loads(gzip.decompress((path / 'traces/pressure.json.gz').read_bytes()))
    counters = Counter()
    with (path / 'compat/pressure.tsv').open() as f:
        rows = list(csv.reader(f, delimiter='\t'))[1:]
    assert len(rows) == 44
    for program, state, attached, position, limit, wanted, n, released, code in rows:
        route = 'classic' if program != 'checked' else 'client' if attached == '1' else 'checked'
        suffix = dict(classic='', client='+', checked='!')[route]
        trace = data[f'{program}-{state}{suffix}-{limit}.trace']
        size = WIDTHS[state]
        i = int(position)-1
        assert size[i] == int(wanted)
        count = failed(trace, size, i, route)
        assert count == int(n)
        counters[route] += count
        if route != 'classic':
            assert code == '0' and int(released) == (i + 2*int(attached))*count
            counters['freed'] += i * count
            counters['client_freed'] += 2 * int(attached)*count
            counters['rebuilt'] += 1
        else:
            assert code == '101' and released == '-'
    data = json.loads(gzip.decompress((path / 'traces/extra.json.gz').read_bytes()))
    for item in load(path / 'extra.json')['cases']:
        route = item['route']
        i = item['position'] - 1
        trace = data[f"extra-{route}!-{item['limit_KiB']}.trace"]
        count = failed(trace, WIDTHS[route[0]], i, 'extra')
        counters['extra'] += count
        counters['extra_freed'] += i*count
        counters['extra_rebuilt'] += 1
    assert counters == dict(classic=22, checked=44, client=44, freed=136, client_freed=88, rebuilt=22,
                            extra=144, extra_freed=243, extra_rebuilt=48)
    return dict(counters)


def api(path, product, previous):
    base = path / 'routine/package'
    info = load(base / 'doc.json')
    assert (info['name'], info['version']) == ('compression', '0.2.0')
    assert [module['name'] for module in info['modules']] == ['compression', 'compression.binary']
    items = [v for mod in info['modules'] for v in mod['items']]
    assert len(items) == 29
    enums = {item['name']: [x['name'] for x in item['members']] for item in items if item['kind']=='enum'}
    assert enums['Kind'] == KINDS and enums['InitError'] == ['InvalidArgument', 'ReserveFailed']
    assert len(info['modules'][1]['items']) == 8
    if product == 'O':
        for name, value in dict(doc='84b449e1f3ea4319e90d8511400a06a2a9f7ae0a74e9aaa2b6249dbef7ca493e',
                                costs='722002ddc6ff868442bf959e45c83c7402f32348dfe706118a1b9f0ddeda10b6',
                                trust='752d2505c9236f52edf2533d7b68dd038b11dc4a0d302dabab7e23e4405eb85c').items():
            assert digest(base / (name + '.json')) == value
    else:
        assert previous
        delta = contracts.compare(previous / 'routine/package', base)
        assert delta == load(path / 'contracts.json')
        for client in ('stream', 'consumer', 'nexo'):
            a, b = (p / 'routine' / client for p in [previous, path])
            assert contracts.costs(a / 'costs.json') == contracts.costs(b / 'costs.json')
            assert load(a / 'trust.json') == load(b / 'trust.json')
    costs = contracts.costs(base / 'costs.json')
    assert len(costs) == (119 if product == 'O' else 112)
    for k, f in costs.items():
        if k in contracts.EXPOSED or k in ('DefaultLimits', 'EncodedBound', 'Adler32', 'Crc32') or (
                k.startswith('binary.') and k != 'binary.Check') or k in (
                'Encoder.Feed', 'Encoder.Finish', 'Decoder.Feed', 'Decoder.Finish'):
            assert set(f['promises']) == set(PROMISES)
            assert (f['allocates'], f['max_allocations'], f['certainty']) == ('never', 0, 'verified')
    for family in ('New', 'TryNew'):
        for kind in ('Encoder', 'Decoder'):
            f = costs[family + kind]
            assert set(f['promises']) == set(PROMISES[1:])
            assert (f['allocates'], f['max_allocations'], f['certainty']) == ('maybe', None, 'estimated')
            if family == 'TryNew':
                assert any(v['calls'][-1].endswith('TryReserve') for v in f['allocations'])
    generic = costs['engine.TryFill']
    assert generic['certainty'] == 'unknown'
    assert {x['types']: x['allocates'] for x in generic['uses']} == dict.fromkeys(['U8', 'U32', 'I64'], 'maybe')
    trust = load(base / 'trust.json')
    assert [m['name'] for m in trust['modules']] == ['std.prelude']
    assert not trust['modules'][0]['links']
    assert {f['symbol'] for f in trust['functions']} == {'list_room', 'list_append', 'mem_capacity', 'mem_try_room'}
    clients = {}
    for name in ['stream', 'consumer', 'nexo', 'package']:
        folder = path / 'routine' / name
        trusted = load(folder / 'trust.json')
        proved = load(folder / 'costs.json')
        assert not trusted['errors'] and not proved['errors']
        clients[name] = dict(functions=len(proved['functions']), symbols=sorted(
            [f['symbol'] for f in trusted['functions']]), costs=digest(folder / 'costs.json'),
            trust=digest(folder / 'trust.json'))
    return dict(clients=clients, kinds=enums, api_count=len(items), api=digest(base / 'doc.json'))


def programs(path):
    probes = path / 'probes'
    errors = {}
    for key in ['reserve-Encoder', 'reserve-Decoder', 'reserve-assert', 'private-field',
                'private-engine', 'OrErr-I64', 'OrErr-compression.InitError']:
        data = load(probes / (key + '.json'))
        found = re.findall(r'error\[(NX-E\d+)\]', data['reply'])
        assert data['rc'] == 1
        if 'reserve' in key:
            assert found == ['NX-E0412'] and 'TryReserve' in data['reply']
        elif 'private' in key:
            assert 'NX-E1308' in found
        else:
            assert sorted(found) == ['NX-E0412', 'NX-E0413', 'NX-E0415']
        errors[key] = found
    for key in ['MapErr-I64', 'MapErr-compression.InitError', 'concrete-I64',
                'concrete-compression.InitError', 'init-enum', 'reserve-ok']:
        for suffix in ['', '-build', '-interp', '-native']:
            assert load(probes / (key + suffix + '.json'))['rc'] == 0
    arth, steps, jobs, out = (gzip.decompress((probes / (key + '.gz')).read_bytes())
                              for key in ['arithmetic', 'steps', 'jobs', 'actual'])
    for engine in ['interp', 'native']:
        assert sha(arth) == load(probes / ('arithmetic-' + engine + '.json'))['stdout']
        assert sha(steps) == load(probes / ('trace-' + engine + '.json'))['stdout']
    assert len(arth.splitlines()) == 8192 + 150
    assert b'Some(0)' in steps
    rows = [line for line in steps.decode().splitlines() if line.startswith(('ok ', 'err '))]
    assert len(rows) == 76
    total = sum(int(line.split()[-1]) for line in rows if line.startswith('ok '))
    assert total == len(out)
    return dict(negative=errors, arithmetic=sha(arth), steps=sha(steps), jobs=sha(jobs), actual=sha(out))


def cross(folder, extra):
    evidence = load(extra / 'proof.json')
    paths = [('0x19501952', folder / 'cross/seed1.jsonl.gz'),
             ('0xd1950202', folder / 'cross/seed2.jsonl.gz'),
             (hex(SEED), extra / 'seed/direct.jsonl.gz')]
    for seed, path in paths:
        assert certify(path) == evidence[seed]
    assert [len(evidence[k]['cases']) for k in ('0x19501952', '0xd1950202')] == [64, 81]
    data = load(extra / 'seed/checks.json')
    assert list(normalized(paths[2][1])) == list(normalized(extra / 'seed/paired.jsonl.gz'))
    assert data['direct']['stdout'] == data['paired']['stdout']
    assert sum(data['direct']['decisions'].values()) == 10000
    for family in ('direct', 'paired'):
        raw = gzip.decompress((extra / 'seed' / (family + '.jsonl.gz')).read_bytes())
        assert sha(raw) == data[family]['observations']
    return dict(proof=sha((extra / 'proof.json').read_bytes()), differences={k: x['counts'] for k,x in evidence.items()},
                new_seed=hex(SEED), accepted=data['direct']['decisions']['ok'])


def validate(report, support, product, earlier=None):
    answers = {}
    for side in 'AB':
        path = report / side
        extra = support / side
        assert load(path / 'sources.json') == baseline.inventory(product)
        prior = earlier / side if earlier else None
        records = verify_states(extra / 'states')
        answers[side] = dict(api=api(path, product, prior), pressure=pressure(path), states=records,
                             probes=programs(path), oracles=cross(path, extra))
        answers[side]["checked"]=readback_api.control(path,extra,product)
        if product == 'O':
            original=BENCH/'migration/results-c'/side
            for name,form in [('api',api(original,'O',None)),('probes',programs(original)),
                              ('pressure',pressure(original))]:
                assert form==answers[side][name], (side,name)
            for name,form in [('files',readback_api.check_eio(original)),
                              ('stdio',readback_api.check_stdio(original))]:
                assert form==answers[side]['checked'][name], (side,name)
            clients=readback_api.check_clients(original,'O')
            assert clients.pop('extra_package_run')==(side=='B')
            assert answers[side]['checked']['consumers']==dict(clients,extra_package_run=False)
            reports=load(extra/'proof.json')
            for index,seed in enumerate(('0x19501952','0xd1950202'),1):
                assert reports[seed]==certify(original/'cross'/f'seed{index}.jsonl.gz')
        if prior:
            for k in ['cases.json', 'io.json', 'init.json', 'capacity.tsv', 'addresses.tsv', 'stdio.json']:
                assert digest(path / k) == digest(prior / k), (side, k)
            assert load(path / 'binaries.json').keys() == load(prior / 'binaries.json').keys()
    assert answers["A"]["checked"]["math"] == answers["B"]["checked"]["math"]
    for key in ['states', 'oracles', 'probes', 'pressure']:
        assert answers['A'][key] == answers['B'][key]
    assert list(normalized(support / 'A/seed/direct.jsonl.gz')) == list(normalized(support / 'B/seed/direct.jsonl.gz'))
    return answers


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    p.add_argument('support', type=Path)
    p.add_argument('product', choices=['O', 'K'])
    p.add_argument('--previous', type=Path)
    p.add_argument('--comparison', type=Path)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    assert (args.product == 'K') == bool(args.previous) == bool(args.comparison)
    validation_path=None if args.check else args.report.parent
    control_io.get(args.report,args.support,args.product,validation_path)
    result = validate(args.report, args.support, args.product, args.previous)
    if args.comparison:
        prior = load(args.comparison / 'controls.json')
        for side in 'AB':
            assert prior[side]["checked"]["math"] == result[side]["checked"]["math"]
            for field in ('states', 'oracles', 'probes', 'pressure'):
                assert prior[side][field] == result[side][field], field
            assert list(normalized(args.comparison / side / 'seed/direct.jsonl.gz')) == list(
                normalized(args.support / side / 'seed/direct.jsonl.gz'))
    summary = args.support / 'controls.json'
    if not args.check:
        dump(summary, result)
    assert load(summary) == result
    print('Producto', args.product, 'dos compiladores y ambas familias', result['B']['oracles'])


if __name__ == '__main__':
    main()
