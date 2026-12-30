"""Cruzar wait4 con status y smaps en el mismo hijo sin usar un objetivo cronometrado."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import verify_correction as checker
import footprint
import pages
from common import ENV, digest, dump, load, text

b = checker.b
v = checker.v
N = 8
REFERENCE = '4af735098bca0db39669ff558ea7cc8e780eb672'
FAMILIES = sorted(checker.ORDERS[0])
SIMPLE = ['-f', '-qq', '-e', 'signal=none', '-e', 'trace=mmap,munmap,mprotect,madvise,mremap,write,wait4',
          '-e', 'inject=madvise:delay_enter=50ms:when=1+']
DETAILED = ['-e', 'inject=munmap:delay_enter=50ms:when=1+', '-e', 'inject=write:delay_enter=50ms:when=1+']
STATUS = ('VmHWM', 'VmRSS', 'RssAnon', 'RssFile', 'RssShmem', 'VmSwap')
FIELDS = ['wait4', *STATUS, 'resident', 'anonymous', 'file', 'thread', 'main', 'heap', 'program',
          'libraries', 'end_minus_peak', 'peak_minus_current', 'current_minus_maps', 'anon_gap', 'file_gap']


def paths(folder, variant):
    family, product, compiler = variant
    return folder / product / compiler, Path(b.FAMILIES[family]) / 'worker'


def binaries(folder, variant):
    family, product, compiler = variant
    source = folder / 'preparation' / product / 'report' / compiler
    return dict(launcher=load(source / 'binaries.json')['bin/launch'],
                worker=load(source / 'init-build.json')[b.FAMILIES[family] + '/worker'])


def metadata(folder, owner, cpu):
    system = load(folder / 'system.json')
    assert system['owner'] == owner
    if owner == 'C':
        assert b.git('rev-parse', REFERENCE + '^') == system['bank']
        assert v.show(REFERENCE, 'bench/correction/results-c/SHA256SUMS') == (folder / 'SHA256SUMS').read_bytes()
    return dict(sha256=digest(folder / 'SHA256SUMS'), owner=owner, comparison_c=REFERENCE, measured=system['bank'],
                seed=system['seed'], samples=N, environment=ENV, strace=system['machine']['strace'],
                repeated=SIMPLE, additional=DETAILED, cpu=cpu, script=digest(Path(__file__)),
                binaries={name: binaries(folder, name) for name in FAMILIES})


def observe(proc, stamp, state):
    report = (proc / 'status').read_text()
    status = {key: int(value) for key, value in re.findall(r'^(\w+):\s+(\d+) kB$', report, re.M)
              if key in STATUS}
    assert len(status) == len(STATUS)
    content = (proc / 'smaps').read_text()
    addr = int(state[1], 16) if stamp == 'index' else 0
    return dict(status=status, maps=pages.snapshot(content, addr), syscall=state[:4])


def phase(state, detailed):
    if len(state) < 4 or not state[1].startswith('0x'):
        return None
    number, first, size = int(state[0]), int(state[1], 16), int(state[2], 16)
    if number == 28 and size > 250 << 20 and int(state[3], 16) == 4:
        return 'release'
    if detailed:
        if number == 1 and first == 1:
            return 'output'
        if number == 11 and size == pages.SIZE:
            return 'index'
        if number == 11 and size == 1052672:
            return 'input'


def capture(here, tools, args, expected, detailed):
    trace = here / 'trace'
    trace.unlink(missing_ok=True)
    opts = SIMPLE + (DETAILED if detailed else [])
    runner = subprocess.Popen(['strace', *opts, '-o', trace, *tools, *args], cwd=here, env=ENV,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    parent = None
    pid = None
    captures = {}
    transient = 0
    try:
        for _ in range(5000):
            try:
                runner.wait(timeout=.002)
                break
            except subprocess.TimeoutExpired:
                pass
            try:
                if not pid:
                    match = re.search(r'^(\d+)\s+wait4\((\d+),', trace.read_text(), re.M)
                    if not match:
                        continue
                    parent, candidate = map(int, match.groups())
                    if not re.search(r'^' + str(candidate) + r'\s+mmap\(', trace.read_text(), re.M):
                        continue
                    pid = candidate
                proc = Path('/proc') / str(pid)
                for status in (proc / 'task').glob('*/syscall'):
                    state = status.read_text().split()
                    key = phase(state, detailed)
                    if key and key not in captures:
                        observed = observe(proc, key, state)
                        if status.read_text().split()[:4] == state[:4]:
                            captures[key] = observed
                if not detailed and 'release' in captures:
                    break
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                # /proc puede cambiar durante exec y al retirarse cada hilo.
                # Sigue siendo obligatorio obtener todas las fases completas.
                transient += 1
        stdout, stderr = runner.communicate(timeout=12)
        assert runner.returncode == 0 and not stderr, (stderr, stdout)
    finally:
        if runner.poll() is None:
            runner.kill()
            runner.wait()
    answer, peak = stdout.strip().rsplit(None, 1)
    assert answer == expected and int(peak) > 0
    data = trace.read_text()
    assert pid and parent, (args, pid, parent, sorted(captures), data[-800:])
    assert f'wait4({pid},' in data
    # Conservar el retorno y la identidad de wait4. El uso de CPU que strace
    # imprime en esa llamada no forma parte de esta comprobación de memoria.
    data = re.sub(r'\{ru_utime=.*?\.\.\.\}', '{...}', data)
    assert '/workspace/' not in data
    return dict(parent=parent, pid=pid, transient=transient, args=args, answer=answer, wait4=int(peak), captures=captures, trace=data)


def summarize(record, stamp):
    contents = record['captures'][stamp]
    status = contents['status']
    entries = contents['maps']
    assert status.keys() == set(STATUS)
    assert status['VmRSS'] == status['RssAnon'] + status['RssFile'] + status['RssShmem']
    assert not status['VmSwap'] and not status['RssShmem']
    assert status['VmHWM'] >= status['VmRSS'] and record['wait4'] > 0
    assert all(m['region'] == m['Size'] and 0 <= m['Anonymous'] <= m['Rss'] <= m['Size'] for m in entries)
    assert phase(contents['syscall'], True) == stamp
    if stamp == 'index':
        index, = [m for m in entries if m['contains_index']]
        assert index['name'] == 'anonymous' and index['Rss'] >= pages.SIZE // 1024
    if stamp == 'release':
        assert len([m for m in entries if m['name'] == 'anonymous' and m['Size'] == 262144]) == 1
    resident = sum(m['Rss'] for m in entries)
    anonymous = sum(m['Anonymous'] for m in entries)
    mapped = resident - anonymous
    thread = sum(m['Rss'] for m in entries if m['name'] == 'anonymous' and m['Size'] == 262144)
    main = sum(m['Rss'] for m in entries if m['name'] == '[stack]')
    heap = sum(m['Rss'] for m in entries if m['name'] in ['[heap]', 'anonymous']) - thread
    program = sum(m['Rss'] for m in entries if m['name'] == 'worker')
    libs = resident - thread - main - heap - program
    assert min(heap, libs, thread) >= 0 and min(main, program) > 0
    end_diff = record['wait4'] - status['VmHWM']
    peak_diff = status['VmHWM'] - status['VmRSS']
    current_diff = status['VmRSS'] - resident
    anon_gap = status['RssAnon'] - anonymous
    file_gap = status['RssFile'] - mapped
    assert current_diff == anon_gap + file_gap
    assert end_diff + peak_diff + current_diff == record['wait4'] - resident
    return [record['wait4'], *(status[k] for k in STATUS), resident, anonymous, mapped,
            thread, main, heap, program, libs, end_diff, peak_diff, current_diff, anon_gap, file_gap]


def sequence():
    for i in range(N):
        for j, (key, spec) in enumerate(sorted(checker.selection().items())):
            for mode in ['idle', 'three']:
                order = checker.ORDERS[(i // 2 + j) % 4]
                for variant in order[::(-1 if (i + j) % 2 else 1)]:
                    yield i, key[7:], spec, mode, variant


def required(task, mode, detailed):
    stages = {'release'}
    if detailed:
        stages.add('output')
        if mode == 'three' and task.startswith('F-'):
            stages.add('index')
        if task in ('F-P', 'S-P'):
            stages.add('input')
    return stages


def obtain(work, folder, out, owner):
    assert not out.exists()
    cpu, = os.sched_getaffinity(0)
    description = metadata(folder, owner, cpu)
    assert text('strace', '--version').splitlines()[0] == description['strace']
    for variant, identity in description['binaries'].items():
        root, tool = paths(work, variant)
        assert identity == dict(launcher=digest(root / 'bin/launch'), worker=digest(root / tool))
    dump(out / 'setup.json', description)
    with tempfile.TemporaryDirectory() as tmp:
        here = Path(tmp)
        rows = []
        for i, task, spec, mode, variant in sequence():
            if i and len(rows) == 144:
                store(out, i - 1, rows)
                rows = []
            root, tool = paths(work, variant)
            source = root / 'inputs' / task
            assert digest(source) == spec['input_sha']
            shutil.copyfile(source, here / 'input')
            args, expected = footprint.request(task, spec, mode)
            launch = root / 'bin/launch'
            stages = required(task, mode, i == 0)
            incomplete = []
            for attempt in range(4):
                record = capture(here, [launch, root / tool], args, expected, i == 0)
                if stages == set(record['captures']):
                    break
                assert set(record['captures']) < stages
                incomplete.append(record)
                print('Fase no observada', i, task, mode, variant, sorted(stages - record['captures'].keys()), flush=True)
            else:
                dump(out / 'incomplete.json', incomplete)
                raise AssertionError('Faltan capturas del mismo hijo')
            rows.append(dict(task=task, mode=mode, variant=variant, incomplete=incomplete, **record))
            if i == 0 and len(rows) % 16 == 0:
                print(task, 'capturas detalladas', Counter(k for r in rows[-16:] for k in r['captures']), flush=True)
        store(out, N - 1, rows)


def store(dest, i, rows):
    assert len(rows) == 144
    data = json.dumps(rows, separators=(',', ':'), sort_keys=True).encode()
    (dest / f'round-{i}.json.gz').write_bytes(gzip.compress(data, mtime=0))
    print('Control sin reloj', i, len(rows), flush=True)


def verify(folder, out, owner, write=False):
    setup = load(out / 'setup.json')
    expected_setup = metadata(folder, owner, setup['cpu'])
    if expected_setup['script'] != setup['script']:
        # El lector de la primera captura de C esperaba una llamada sin
        # interrupción. Se conserva completo junto a los registros originales.
        assert owner == 'C' and setup['script'] == '8c47cb45326989366024e437cd50689b167eec980878d8ef06c0b3c5c4f46c55'
        earlier = gzip.decompress((out / 'collector.py.gz').read_bytes())
        assert v.sha(earlier) == setup['script']
        current = Path(__file__).read_bytes()
        assert earlier.split(b'def verify(')[0] == current.split(b'def verify(')[0]
        assert earlier.rsplit(b'if __name__ ==', 1)[1] == current.rsplit(b'if __name__ ==', 1)[1]
        expected_setup['script'] = setup['script']
    assert setup == expected_setup
    raw = []
    for i in range(N):
        raw.extend(json.loads(gzip.decompress((out / f'round-{i}.json.gz').read_bytes())))
    counts = Counter()
    rows = []
    for expected, record in zip(sequence(), raw, strict=True):
        i, task, spec, mode, variant = expected
        assert (task, mode, variant) == (record['task'], record['mode'], record['variant'])
        assert (record['args'], record['answer']) == footprint.request(task, spec, mode)
        trace = record['trace']
        assert re.search(r'^' + str(record['parent']) + r'\s+wait4\(' + str(record['pid']) + ',', trace, re.M)
        assert 'WEXITSTATUS(s) == 0' in trace and 'mremap(' not in trace
        # strace puede separar la entrada de la salida al intercalar hilos.
        state = record['captures']['release']['syscall']
        assert state[0] == '28' and int(state[3], 16) == 4
        start = rf'^(\d+)\s+madvise\({state[1]}, {int(state[2], 16)}, MADV_DONTNEED'
        pause = r'(?: <unfinished \.\.\.>\n(?:[^\n]*\n)*?^\1\s+<\.\.\. madvise resumed>)?'
        call = re.search(start + pause + r'\)\s+= 0 \(DELAYED\)$', trace, re.M)
        assert call and int(call[1]) != record['parent']
        stages = required(task, mode, i == 0)
        assert set(record['captures']) == stages
        assert len(record['incomplete']) < 4
        for trial in record['incomplete']:
            assert set(trial['captures']) < stages
            assert (trial['args'], trial['answer']) == footprint.request(task, spec, mode)
            assert trial['wait4'] > 0 and f"wait4({trial['pid']}," in trial['trace']
            for stamp in trial['captures']:
                summarize(trial, stamp)
            counts['incomplete'] += 1
        for stamp in sorted(record['captures']):
            values = summarize(record, stamp)
            rows.append([i, task, mode, variant, stamp, *values])
            counts[stamp] += 1
    assert counts['release'] == 144 * N
    columns = 'round task mode variant stage ' + ' '.join(FIELDS)
    tab = v.csv_table(columns, rows)
    if write:
        (out / 'status.tsv').write_text(tab)
        (out / 'SHA256SUMS').write_text(v.sums(out))
    assert (out / 'status.tsv').read_text() == tab
    assert (out / 'SHA256SUMS').read_text() == v.sums(out)
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--owner', choices=checker.SEEDS, required=True)
    parser.add_argument('--collect', type=Path)
    args = parser.parse_args()
    result = args.folder.resolve()
    checker.identity(result, args.owner, full=False)
    assert (result / 'SHA256SUMS').read_text() == v.sums(result)
    if args.collect:
        obtain(b.owned(args.collect), result, args.out, args.owner)
    print(verify(result, args.out, args.owner, bool(args.collect)))
