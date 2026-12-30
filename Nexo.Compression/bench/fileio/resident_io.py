"""Cruce funcional de wait4, status y smaps para el mismo hijo, fuera de la prueba de tiempo."""
import argparse
from collections import Counter
import gzip
import gc
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import clients as c
from common import ENV, digest, dump, load, sha, tree
import measure

sys.path.insert(0, str(c.b.HERE.parent))
sys.path.insert(0, str(c.b.HERE.parent / 'diagnostico'))
import pages
import verify_migration as checks

PASSES = 2
EMPTY_REPEATS = 8
SIMPLE = ['-f', '-qq', '-v', '-e', 'signal=none',
          '-e', 'trace=mmap,munmap,mremap,mprotect,brk,madvise,exit_group,wait4',
          '-e', 'inject=exit_group:delay_enter=100ms:when=1+']
NEXO = ['-e', 'inject=madvise:delay_enter=120ms:when=1+']
LARGE = ['-e', 'inject=munmap:delay_enter=110ms:when=1+']
VIRTUAL = ('VmHWM', 'VmRSS', 'RssAnon', 'RssFile', 'RssShmem', 'VmSwap')
ID = ('Pid', 'PPid', 'Tgid', 'Threads')
FIELDS = ['wait4', *VIRTUAL, 'resident', 'anonymous', 'file', 'thread', 'main', 'heap', 'program', 'libraries',
          'end_minus_peak', 'peak_minus_current', 'current_minus_maps', 'anon_gap', 'file_gap']
PROGRAMS = {'worker': 'nexo-worker', 'example': 'consumer', 'control': 'control', 'launch': 'launch'}


def historical():
    first, again = (load(c.b.ORIGIN / k)['rss'] for k in ['alerts.json', 'again.json'])
    names = sorted({entry[0] for entry in first if entry in again})
    assert len(names) == 10 and all(c.selection()[name]['level'] == 1 for name in names)
    return names


def specs(work, product, key, mode):
    if mode == 'empty':
        return 'launch', ['empty']
    row = c.row_for(c.selection()[key], product)
    if row['mode'] == 'example':
        if mode == 'idle':
            io = load(work / product / 'report/B/io.json')
            return 'control', [str(int(row['opens'] == 2)), str(row['used']), str(row['made']), *io[key]['actions']]
        return 'example', ['gzip' if row['fmt'] == 2 else 'zlib', 'input', 'output']
    return 'worker', [row['mode'], str(int(row['operation'] == 'c')), str(row['fmt']), str(row['level']),
                      str(row['chunk']), str(row['repeat']), str(row['made']), '-1' if mode == 'idle' else '1', 'nexo']


def expected(key, product, mode, role):
    if mode == 'empty':
        return '', None
    row = c.row_for(c.selection()[key], product)
    if role == 'control':
        return f"{row['used']} {row['made']}", sha(bytes(row['made']))
    if role == 'example':
        output = load(c.b.ORIGIN / 'B/io.json')[key]['stdout'].strip()
        return output, row['output_sha']
    source = 0 if row['mode'] == 'file' else row['used'] // row['repeat']
    chunk = row['chunk'] if row['mode'] == 'file' else 0
    room = (row['made'] + 1 if row['mode'] == 'pre' else
            row['chunk'] if row['mode'] in ('flow', 'file') else 0)
    if mode == 'idle':
        return f'0 {source} {room} 0 0 0 0 {chunk}', None
    probe = 0
    if row['mode'] in ('own', 'pre'):
        probe = checks.material()[row['output_sha']][0]
    result = [1] + [row[k] for k in measure.FIELDS] + [probe]
    return ' '.join(map(str, result)), row['output_sha'] if row['mode'] == 'file' else None


def sequence(pilot):
    specs = c.selection()
    if pilot:
        for product in 'OW':
            yield 0, '-', product, 'empty'
        subset = [
            ('memoria.c.raw.P.-.nexo.1', 'O'),
            ('memoria.c.raw.R.-.nexo.1', 'V'),
            ('flujo64.c.zlib.P.-.nexo.1', 'W'),
            ('archivos.d.zlib.P.dynamic.nexo.-', 'V'),
            ('ejemplo.d.zlib.P.dynamic.nexo.-', 'G'),
            (next(k for k in specs if k.startswith('sumidero.')), 'K'),
            (next(k for k in specs if k.startswith('ram.') and '.c.' in k and '8.' in k and '128.' not in k), 'W'),
        ]
        for key, product in subset:
            for mode in ['idle', 'operation']:
                yield 0, key, product, mode
        return
    for rep in range(EMPTY_REPEATS):
        for product in c.PRODUCTS[::(-1 if rep % 2 else 1)]:
            yield rep, '-', product, 'empty'
    for rep in range(PASSES):
        for i, key in enumerate(sorted(specs)):
            products = c.versions(specs[key])
            for p in products[::(-1 if (rep + i) % 2 else 1)]:
                for mode in ['idle', 'operation']:
                    yield rep, key, p, mode


def read_status(proc, fields):
    data = {}
    for line in (proc / 'status').read_text().splitlines():
        key, _, value = line.partition(':')
        if key == 'Name':
            data['Name'] = value.strip()
        if key in fields:
            parts = value.split()
            if key in VIRTUAL:
                assert parts[1:] == ['kB']
            data[key] = int(parts[0])
    assert data.keys() == set(fields) | {'Name'}
    return data


def inspect_process(proc, cmd, args):
    assert (proc / 'exe').samefile(cmd[0])
    assert (proc / 'cmdline').read_bytes().decode().split('\0') == [*map(str, cmd), *args, '']
    return dict(status=read_status(proc, ID), exe=digest(proc / 'exe'),
                argv=[*(item.name for item in cmd), *args])


def phase(state):
    if len(state) < 4 or not state[1].startswith('0x'):
        return None
    call, size = int(state[0]), int(state[2], 16)
    if call == 231 and int(state[1], 16) == 0:
        return 'exit'
    if call == 28 and size > 250 << 20 and int(state[3], 16) == 4:
        return 'release'
    if call == 11 and size == pages.SIZE:
        return 'index'
    if call == 11 and size >= 1 << 20:
        return 'large'


def snapshot(proc, task, stage, state):
    record = read_status(proc, ID + VIRTUAL)
    tid = int(task.parent.name)
    maps = pages.snapshot((proc / 'smaps').read_text(), int(state[1], 16) if stage == 'index' else 0)
    current = task.read_text().split()
    if current[:4] != state[:4]:
        return None
    return dict(tid=tid, syscall=state[:4], status=record, maps=maps)


def acquire(folder, binaries, args, role, mode, fast):
    tracefile = folder / 'trace'
    options = SIMPLE.copy()
    if role in ('worker', 'example'):
        options.extend(NEXO)
        if mode == 'operation':
            options.extend(LARGE)
    launcher, program = binaries
    proc = subprocess.Popen(['strace', *options, '-o', tracefile, launcher, program, *args],
                            cwd=folder, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    ids = None
    captures = {}
    identity = None
    temporary = 0
    states = Counter()
    try:
        for _ in range(16000):
            try:
                proc.wait(timeout=.0015)
                break
            except subprocess.TimeoutExpired:
                pass
            try:
                if not ids:
                    if not tracefile.exists():
                        continue
                    ids = re.search(r'^(\d+)\s+wait4\((\d+),', tracefile.read_text(), re.MULTILINE)
                    if not ids:
                        continue
                    parent, pid = ids.groups()
                child = Path('/proc') / pid
                for task in (child / 'task').glob('*/syscall'):
                    state = task.read_text().split()
                    stage = phase(state)
                    if stage:
                        states[stage] += 1
                    if not stage or stage in captures:
                        continue
                    if stage == 'index' and not fast:
                        continue
                    if stage == 'large' and (task.parent.name == pid or mode != 'operation'):
                        continue
                    if not identity:
                        identity = dict(launcher=inspect_process(Path('/proc') / parent, binaries, args),
                                        child=inspect_process(child, [program], args))
                    observed = snapshot(child, task, stage, state)
                    if observed:
                        captures[stage] = observed
                if 'exit' in captures:
                    break
            except (ProcessLookupError, FileNotFoundError, PermissionError):
                temporary += 1
        reply, error = proc.communicate(timeout=40)
        assert proc.returncode == 0 and not error, (proc.returncode, error)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    word = reply.strip().split()
    peak = int(word.pop())
    if role == 'worker':
        # Solo se conserva el trabajo comprobado. El intervalo interno se descarta.
        assert (int(word[0]) == 0) == (mode == 'idle')
        word.pop(0)
    text = tracefile.read_text()
    cleaned, n = re.subn(r'\{ru_utime=.*?(ru_maxrss=\d+),.*?\}', r'{..., \1, ...}', text)
    assert n == 1 and '/workspace/' not in cleaned and 'ru_utime' not in cleaned
    assert ids and identity and 'exit' in captures, (role, mode, args[:6], sorted(captures), dict(states), cleaned[-650:])
    if role in ('worker', 'example'):
        assert 'release' in captures, (role, mode, sorted(captures), dict(states), cleaned[-650:])
    if fast:
        assert 'index' in captures, (role, mode, args[:6], sorted(captures), dict(states), cleaned[-650:])
    output = folder / 'output'
    assert not (folder / 'output.part').exists()
    return dict(pid=int(pid), parent=int(parent), identity=identity, temporary=temporary, captures=captures,
                trace=cleaned, answer=' '.join(word), wait4=peak, output=digest(output) if output.exists() else None)


def mode_info(root, entry):
    r, key, product, mode = entry
    role, args = specs(root, product, key, mode)
    if mode == 'empty':
        return role, args, None, False
    row = c.selection()[key]
    fast = mode == 'operation' and row['operation'] == 'c' and row['level'] == 1
    return role, args, row['input_sha'], fast


def describe(folder, owner, cpu, pilot):
    base = folder if pilot else folder / 'preparation'
    if not pilot:
        report = load(folder / 'system.json')
        assert report['owner'] == owner
        assert (folder / 'SHA256SUMS').read_text() == checks.sums(folder)
    return dict(owner=owner, cpu=cpu, pilot=pilot, passes=PASSES, empty=EMPTY_REPEATS,
                environment=ENV, options=[SIMPLE, NEXO, LARGE], original=historical(),
                collector=digest(Path(__file__)), parser=digest(Path(pages.__file__)),
                primary=None if pilot else digest(folder / 'SHA256SUMS'),
                programs={p: load(base / p / 'report/B/binaries.json') for p in c.PRODUCTS})






def complete(trace):
    """Los procesos pueden intercalar la entrada y el retorno de una llamada."""
    pending, lines = {}, []
    for text in trace.splitlines():
        pid, line = text.split(None, 1)
        if line.endswith('<unfinished ...>'):
            assert pid not in pending
            pending[pid] = line.removesuffix('<unfinished ...>').rstrip()
            continue
        if line.startswith('<... '):
            label, tail = line.split(' resumed>', 1)
            prefix = pending.pop(pid)
            assert prefix.startswith(label[5:] + '(')
            line = prefix + (' ' if prefix.endswith(',') else '') + tail
        lines.append(pid + ' ' + line)
    assert not pending
    return '\n'.join(lines)


def verify_index(entries, trace, address, key):
    if 'mremap(' not in trace:
        pages.classify(entries, trace)
        return
    # A diferencia de los diez históricos, R en memoria completa agranda el
    # resultado dinámico. Distinguirlo por dirección, incluso al coincidir tamaños.
    assert key == 'memoria.c.raw.R.-.nexo.1' and key not in historical()
    assert re.search(r'mmap\(NULL, 268439552, PROT_NONE, .*MAP_STACK', trace)
    assert re.search(r'mprotect\(0x[0-9a-f]+, 268435456, PROT_READ\|PROT_WRITE\)\s+= 0', trace)
    stack, = [m for m in entries if m['name'] == 'anonymous' and m['Size'] == 262144 and m['access'] == 'rw-p']
    assert 0 < stack['Rss'] < 262144
    index, = [m for m in entries if m['contains_index']]
    assert index['name'] == 'anonymous' and index['Rss'] >= pages.SIZE // 1024
    start = int(address, 16)
    assert re.search(r'mmap\(NULL, 528384, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\) = '
                     + address + r'\b', trace)
    assert re.search(r'munmap\(' + address + r', 528384\)\s+= 0', trace)
    chain = re.findall(r'mremap\((0x[0-9a-f]+), (\d+), (\d+), MREMAP_MAYMOVE\)\s+= (0x[0-9a-f]+)', trace)
    assert len(chain) == trace.count('mremap(') == 4
    address = chain[0][0]
    assert re.search(r'mmap\(NULL, 135168, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\) = '
                     + address + r'\b', trace)
    for i, (old, n, size, new) in enumerate(chain):
        assert old == address and int(n) == 4096 + (131072 << i)
        assert int(size) == 4096 + (262144 << i)
        for position, length in [(old, n), (new, size)]:
            left = int(position, 16)
            assert left + int(length) <= start or start + pages.SIZE <= left
        address = new
    assert re.search(r'munmap\(' + address + r', 2101248\)\s+= 0', trace)
def summarize(item, stage, role):
    capture = item['captures'][stage]
    status, entries = capture['status'], capture['maps']
    pid, tid, parent = item['pid'], capture['tid'], item['parent']
    assert status['Pid'] == status['Tgid'] == pid and status['PPid'] == parent
    assert status['Name'] == PROGRAMS[role] and status['Threads'] in (1, 2)
    assert stage == phase(capture['syscall'])
    if stage == 'exit':
        assert tid == pid
    else:
        assert tid not in (pid, parent) and status['Threads'] == 2
    trace = complete(item['trace'])
    if stage == 'exit':
        assert re.search(rf'^{tid}\s+exit_group\(0\)', trace, re.M)
    else:
        address, size = capture['syscall'][1], int(capture['syscall'][2], 16)
        function = 'madvise' if stage == 'release' else 'munmap'
        assert re.search(rf'^{tid}\s+{function}\({address}, {size}[,)]', trace, re.M)
    assert status['VmHWM'] >= status['VmRSS'] and item['wait4'] > 0
    assert not status['RssShmem'] and not status['VmSwap']
    assert status['VmRSS'] == status['RssAnon'] + status['RssFile'] + status['RssShmem']
    assert all(x['region'] == x['Size'] and 0 <= x['Anonymous'] <= x['Rss'] <= x['Size'] for x in entries)
    if stage == 'index':
        verify_index(entries, trace, capture['syscall'][1], item['entry'][1])
    if stage == 'release':
        assert sum(x['name'] == 'anonymous' and x['Size'] == 262144 for x in entries) == 1
    resident = sum(x['Rss'] for x in entries)
    anonymous = sum(x['Anonymous'] for x in entries)
    file = resident - anonymous
    thread = sum(x['Rss'] for x in entries if x['name'] == 'anonymous' and x['Size'] == 262144)
    main = sum(x['Rss'] for x in entries if x['name'] == '[stack]')
    heap = sum(x['Rss'] for x in entries if x['name'] in ('anonymous', '[heap]')) - thread
    program = sum(x['Rss'] for x in entries if x['name'] == PROGRAMS[role])
    other = resident - thread - main - heap - program
    assert min(heap, other, thread) >= 0 and min(main, program) > 0
    end_gap = item['wait4'] - status['VmHWM']
    peak_gap = status['VmHWM'] - status['VmRSS']
    now_gap = status['VmRSS'] - resident
    anon_gap = status['RssAnon'] - anonymous
    file_gap = status['RssFile'] - file
    assert now_gap == anon_gap + file_gap
    assert end_gap + peak_gap + now_gap == item['wait4'] - resident
    return [item['wait4'], *(status[k] for k in VIRTUAL), resident, anonymous, file, thread,
            main, heap, program, other, end_gap, peak_gap, now_gap, anon_gap, file_gap]


def examine(root, meta, entry, data):
    role, args, input_sha, fast = mode_info(root, entry)
    r, key, product, mode = entry
    assert data['entry'] == list(entry) and data['input'] == input_sha
    assert (data['answer'], data['output']) == expected(key, product, mode, role)
    parent, pid = data['parent'], data['pid']
    assert parent != pid and min(parent, pid) > 0
    program = PROGRAMS[role]
    identities = data['identity']
    for ident, name, address in [('launcher', 'launch', parent), ('child', program, pid)]:
        proc = identities[ident]
        assert proc['exe'] == meta['programs'][product]['bin/' + name]
        assert proc['status']['Name'] == name and proc['status']['Pid'] == proc['status']['Tgid'] == address
        assert proc['argv'] == (['launch', program, *args] if ident == 'launcher' else [program, *args])
    assert identities['child']['status']['PPid'] == parent and identities['launcher']['status']['Threads'] == 1
    trace = complete(data['trace'])
    assert re.search(rf'^{parent}\s+wait4\({pid},', trace, re.M)
    assert re.search(rf'^{parent}\s+.*WEXITSTATUS\(s\) == 0.*ru_maxrss={data["wait4"]},.*\)\s+= {pid}$', trace, re.M)
    assert trace.count('ru_maxrss=') == 1 and 'ru_utime' not in trace and '/workspace/' not in trace
    required = {'exit'}
    if role in ('worker', 'example'):
        required.add('release')
    if fast:
        required.add('index')
    assert required <= data['captures'].keys() <= required | {'large'}
    rows = []
    for stage in sorted(data['captures']):
        row = summarize(data, stage, role)
        rows.append([r, key, product, mode, stage, parent, pid, data['captures'][stage]['tid'], *row])
    return rows


def obtain(work, folder, dest, owner, pilot):
    cpu, = os.sched_getaffinity(0)
    root = work if pilot else folder / 'preparation'
    report = describe(folder, owner, cpu, pilot)
    dest.mkdir()
    dump(dest / 'setup.json', report)
    for product in c.PRODUCTS:
        actual = work / product / 'B'
        assert tree(actual / c.ROOT.name) == c.inventory(product)
        for key, want in report['programs'][product].items():
            assert digest(actual / key) == want
    checks.material()
    gc.collect()
    all_cases = list(sequence(pilot))
    assert len(all_cases) == (16 if pilot else 1604)
    group = []
    for i, entry in enumerate(all_cases):
        role, args, value, fast = mode_info(root, entry)
        rep, key, product, mode = entry
        side = work / product / 'B'
        binaries = [side / 'bin/launch', side / 'bin' / PROGRAMS[role]]
        with tempfile.TemporaryDirectory(dir=side) as tmp:
            here = Path(tmp)
            if value:
                src = measure.source(work, side, key, c.selection()[key])
                assert digest(src) == value
                os.link(src, here / 'input')
            try:
                gc.disable()
                try:
                    data = acquire(here, binaries, args, role, mode, fast)
                finally:
                    gc.enable()
                data.update(entry=list(entry), input=value)
                examine(root, report, entry, data)
                group.append(data)
            except BaseException:
                dump(dest / 'incident.json', dict(index=i, entry=entry, earlier=group))
                if (here / 'trace').exists():
                    raw = (here / 'trace').read_text()
                    filtered = re.sub(r'\{ru_utime=.*?(ru_maxrss=\d+),.*?\}', r'{..., \1, ...}', raw)
                    (dest / 'incident.trace').write_text(filtered)
                raise
        if len(group) == 20 or i + 1 == len(all_cases):
            path = dest / f'batch-{i // 20:03d}.json.gz'
            raw = json.dumps(group, sort_keys=True, separators=(',', ':')).encode()
            path.write_bytes(gzip.compress(raw, mtime=0))
            group.clear()
            print(i + 1, '/', len(all_cases), flush=True)


def verify(folder, dest, owner, write=False):
    reader = load(dest / 'setup.json')
    pilot = reader['pilot']
    assert type(pilot) is bool
    assert reader == describe(folder, owner, reader['cpu'], pilot)
    root = folder if pilot else folder / 'preparation'
    entries = list(sequence(pilot))
    paths = sorted(dest.glob('batch-*.json.gz'))
    assert len(paths) == (len(entries) + 19) // 20
    records = []
    for j, path in enumerate(paths):
        assert path.name == f'batch-{j:03d}.json.gz'
        data = json.loads(gzip.decompress(path.read_bytes()))
        assert len(data) == min(len(entries) - 20 * j, 20)
        for k, observed in enumerate(data):
            records.extend(examine(root, reader, entries[20 * j + k], observed))
    table = checks.csv_table('pass key product mode phase parent pid tid ' + ' '.join(FIELDS), records)
    if write:
        (dest / 'pages.tsv').write_text(table)
        (dest / 'SHA256SUMS').write_text(checks.sums(dest))
    assert (dest / 'pages.tsv').read_text() == table
    assert (dest / 'SHA256SUMS').read_text() == checks.sums(dest)
    print(len(entries), 'hijos', dict(Counter(row[4] for row in records)))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--owner', required=True, choices=['C', 'D'])
    p.add_argument('--collect', type=Path)
    p.add_argument('--pilot', action='store_true')
    args = p.parse_args()
    reference = args.reference.resolve(strict=True)
    target = args.output.resolve()
    if args.collect:
        active = c.b.owned(args.collect)
        assert not args.pilot or active == reference
        obtain(active, reference, c.b.owned(target), args.owner, args.pilot)
    verify(reference, target, args.owner, write=bool(args.collect))
