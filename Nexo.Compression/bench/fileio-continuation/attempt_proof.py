"""Comprobar identidades, llamadas, resultados y ausencias de un solo intento de la sonda."""
import ast
import json
import linecache
from pathlib import Path
import re
import sys

ROOT = Path.cwd()
if not __debug__ or not (ROOT / 'bench/fileio/resident_io.py').is_file():
    raise SystemExit('Desde Nexo.Compression y sin optimización.')
OLD = ROOT / 'bench/fileio-recovery'
sys.path.insert(0, str(OLD))
import resume_fileio as old

p, v, bank = old.p, old.v, old.bank
PHASE_LINES = {'exit': 221, 'release': 223, 'index': 225}
CHANNELS = {'stdout', 'stderr', 'trace'}
NEXO = ('worker', 'example')
EMPTY = v.sha(b'')
HEX = r'[0-9a-f]{64}'


def exact(observed, expected):
    """Las comparaciones por igualdad de Python no distinguen 0 de False."""
    assert encode(observed) == encode(expected)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def seal(value):
    return v.sha(encode(value))


def positive(number):
    assert type(number) is int and number > 0


def channel_data(folder, role, mode):
    assert folder.is_dir() and not folder.is_symlink()
    assert {path.name for path in folder.iterdir()} == CHANNELS
    for name in CHANNELS:
        path = folder / name
        assert path.is_file() and not path.is_symlink()
    assert (folder / 'stderr').read_bytes() == b''
    words = (folder / 'stdout').read_bytes().decode().strip().split()
    last = words.pop()
    assert last.isdecimal() and int(last) > 0
    if role == 'worker':
        interval = words.pop(0)
        assert interval.isdecimal() and int(words[0]) == int(mode == 'operation')
        assert (int(interval) == 0) == (mode == 'idle')
    trace, n = re.subn(r'\{ru_utime=.*?(ru_maxrss=\d+),.*?\}', r'{..., \1, ...}',
                       (folder / 'trace').read_bytes().decode())
    assert n == 1 and 'ru_utime' not in trace
    return dict(private=p.tree(folder), answer=' '.join(words), trace=trace, wait4=int(last))


def check_channels(folder, private, role, mode, observation):
    assert private.keys() == CHANNELS
    assert all(re.fullmatch(HEX, value) for value in private.values())
    assert private['stderr'] == EMPTY
    if folder is not None:
        exact(channel_data(folder, role, mode),
              dict(private=private, **{key: observation[key] for key in ('answer', 'trace', 'wait4')}))


def identities(data, setup, role, args, product):
    pid, parent = data['pid'], data['parent']
    positive(parent)
    positive(pid)
    assert isinstance(data['identity'], dict)
    assert pid != parent and data['identity'].keys() == {'launcher', 'child'}
    program = p.PROGRAMS[role]
    for who, number, name, argv in [('launcher', parent, 'launch', ['launch', program, *args]),
                                     ('child', pid, program, [program, *args])]:
        observed = data['identity'][who]
        status = observed['status']
        assert set(status) == set(p.ID) | {'Name'}
        for field in p.ID:
            positive(status[field])
        assert status['Name'] == name and status['Pid'] == status['Tgid'] == number
        assert status['Threads'] in ((1, 2) if who == 'child' and role in NEXO else (1,))
        assert observed['exe'] == setup['programs'][product]['bin/' + name] and observed['argv'] == argv
        if who == 'launcher':
            assert status['PPid'] not in (pid, parent)
        else:
            assert status['PPid'] == parent


def sole(text, pattern):
    found, = re.finditer(pattern, text, re.M)
    return found


def verify_map(trace, tid, release, key):
    """Identificar por dirección la reserva del índice y su devolución en ese hilo."""
    allocation = sole(trace, rf'^{tid} mmap\(NULL, 528384, PROT_READ\|PROT_WRITE, '
                       r'MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\)\s+= (0x[0-9a-f]+)$')
    returned = sole(trace, rf'^{tid} munmap\((0x[0-9a-f]+), 528384\)\s+= 0 \(DELAYED\)$')
    assert allocation[1] == returned[1] and allocation.start() < returned.start() < release.start()
    assert len(re.findall(r'^\d+ munmap\(0x[0-9a-f]+, 528384\)', trace, re.M)) == 1
    start = int(allocation[1], 16)
    chain = re.findall(rf'^{tid} mremap\((0x[0-9a-f]+), (\d+), (\d+), MREMAP_MAYMOVE\)'
                       r'\s+= (0x[0-9a-f]+)$', trace, re.M)
    assert len(chain) == trace.count('mremap(')
    if chain:
        assert key == 'memoria.c.raw.R.-.nexo.1' and key not in p.historical() and len(chain) == 4
        current = chain[0][0]
        before = sole(trace, rf'^{tid} mmap\(NULL, 135168, PROT_READ\|PROT_WRITE, '
                      rf'MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\)\s+= {current}$')
        for i, (old_address, n, size, new) in enumerate(chain):
            assert old_address == current and int(n) == 4096 + (131072 << i)
            assert int(size) == 4096 + (262144 << i)
            for address, length in [(old_address, n), (new, size)]:
                point = int(address, 16)
                assert point + int(length) <= start or start + 528384 <= point
            current = new
        after = sole(trace, rf'^{tid} munmap\({current}, 2101248\)\s+= 0 \(DELAYED\)$')
        assert before.start() < after.start() < release.start()
    return allocation[1]


def calls(data, role, fast, missing):
    trace = p.complete(data['trace'])
    assert not any(s in trace for s in ('<unfinished', 'resumed>', 'ru_utime', '/workspace/', 'WIFSIGNALED'))
    assert trace.count('ru_maxrss=') == trace.count('wait4(') == 1
    pid, parent, peak = data['pid'], data['parent'], data['wait4']
    positive(peak)
    wait = sole(trace, rf'^{parent} wait4\({pid},\s*\[\{{WIFEXITED\(s\) && WEXITSTATUS\(s\) == 0\}}\], '
                 rf'0, \{{\.\.\., ru_maxrss={peak}, \.\.\.\}}\)\s+= {pid}$')
    exit_child = sole(trace, rf'^{pid} exit_group\(0\)\s+= \?$')
    exit_parent = sole(trace, rf'^{parent} exit_group\(0\)\s+= \?$')
    assert trace.count('exit_group(') == 2 and exit_child.start() < wait.start() < exit_parent.start()
    for stage in missing:
        assert old.validate_failure(data['trace'], stage, parent, pid) == peak
    threads = {int(line.split()[0]) for line in trace.splitlines()} - {pid, parent}
    if role not in NEXO:
        assert not threads
        return None
    tid, = threads
    positive(tid)
    for phase, capture in data['captures'].items():
        assert capture['tid'] == (pid if phase == 'exit' else tid)
    # Un solo hilo adicional. Vincular su madvise a la pila reservada por este hijo.
    stack = sole(trace, rf'^{pid} mmap\(NULL, 268439552, PROT_NONE, .*MAP_STACK, -1, 0\)\s+= (0x[0-9a-f]+)$')
    candidates = re.finditer(rf'^{tid} madvise\((0x[0-9a-f]+), (\d+), MADV_DONTNEED\)\s+= (.*)$', trace, re.M)
    release, = (row for row in candidates if int(row[2]) > 250 << 20)
    assert release[3] == '0 (DELAYED)'
    assert int(release[2]) > 250 << 20 and int(release[2]) <= 268439552 and release[1] == stack[1]
    assert stack.start() < release.start() < exit_child.start()
    if 'release' in data['captures']:
        state = data['captures']['release']['syscall']
        assert state[1] == release[1] and int(state[2], 16) == int(release[2])
    if fast:
        address = verify_map(trace, tid, release, data['entry'][1])
        if 'index' in data['captures']:
            assert data['captures']['index']['syscall'][1] == address
    return tid


def missing_phases(role, mode, fast, captures):
    expected = ['exit']
    if role in NEXO:
        expected.append('release')
    if fast:
        expected.append('index')
    optional = {'large'} if role in NEXO and mode == 'operation' else set()
    assert captures.keys() <= set(expected) | optional
    return [phase for phase in expected if phase not in captures]


def assertion_line(phase):
    return linecache.getline(p.acquire.__code__.co_filename, PHASE_LINES[phase]).strip()


def incident(root, setup, entry, item, channels=None):
    """Comprobar todas las pruebas antes de declarar recuperable una interrupción."""
    role, args, value, fast = p.mode_info(root, entry)
    assert item['error'] == 'AssertionError' and item['source'] == 'resident_io.py'
    exact(item['status'], 0)
    assert item['stderr'] == ''
    data = item['partial']
    exact(item['entry'], entry)
    exact(data['entry'], entry)
    assert data['input'] == value
    assert (data['answer'], data['output']) == p.expected(*entry[1:], role)
    identities(data, setup, role, args, entry[2])
    check_channels(channels, item['private'], role, entry[3], data)
    missing = missing_phases(role, entry[3], fast, data['captures'])
    assert missing and missing[0] == item['missing']
    first = missing[0]
    assert item['code'] == assertion_line(first)
    states = item['states']
    assert states.keys() <= set(PHASE_LINES) | {'large'} and data['captures'].keys() <= states.keys()
    for count in states.values():
        positive(count)
    assert type(data['temporary']) is int and data['temporary'] >= 0
    args6 = [] if first == 'release' else [args[:6]]
    expected = (role, entry[3], *args6, sorted(data['captures']), states, data['trace'][-650:])
    exact(ast.literal_eval(item['detail']), expected)
    if len(missing) == 1:
        old.check_missed(root, setup, entry, item)
    for phase in data['captures']:
        p.summarize(data, phase, role)
    calls(data, role, fast, missing)
    return missing


def assess(root, setup, entry, result, channels):
    """Ningún resultado devuelto por acquire puede convertirse después en reintento."""
    required = {'record', 'tracer', 'private', 'status', 'stderr', 'states', 'error', 'input',
                'output', 'part', 'active'}
    assert set(result) == required
    role, args, source, fast = p.mode_info(root, entry)
    observed = result['record']
    exact(observed['entry'], entry)
    assert observed['input'] == result['input'] == source
    assert observed['output'] == result['output'] and result['part'] is False
    assert result['active'] is ((entry[3] == 'operation') if role == 'worker' else None)
    positive(result['tracer'])
    identities(observed, setup, role, args, entry[2])
    assert result['tracer'] == observed['identity']['launcher']['status']['PPid']
    assert type(result['status']) is int and result['status'] == 0 and result['stderr'] == ''
    states = result['states']
    assert states.keys() <= set(PHASE_LINES) | {'large'} and observed['captures'].keys() <= states.keys()
    for count in states.values():
        positive(count)
    assert type(observed['temporary']) is int and observed['temporary'] >= 0
    error = result['error']
    if error is None:
        check_channels(channels, result['private'], role, entry[3], observed)
        p.examine(root, setup, entry, observed)
        assert not missing_phases(role, entry[3], fast, observed['captures'])
        return []
    assert set(error) == {'source', 'frame', 'line', 'code', 'missing', 'error', 'detail'}
    assert error['frame'] == p.acquire.__name__ == 'acquire'
    exact(error['line'], PHASE_LINES[error['missing']])
    item = dict(**error, entry=list(entry), partial=observed, status=result['status'], stderr=result['stderr'],
                private=result['private'], states=states)
    return incident(root, setup, entry, item, channels)
