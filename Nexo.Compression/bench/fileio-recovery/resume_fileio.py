"""Conservar observaciones válidas y recuperar solo capturas incompletas fuera del reloj."""
from argparse import ArgumentParser
from collections import Counter
import gc
import gzip
import json
import linecache
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path.cwd() / 'bench'))
import verify_fileio as bank
import resident_io as p

v = bank.v
HERE = Path(__file__).resolve().parent
ORIGINAL = 113
MAX = 4
PHASE = {'release': r'madvise\(0x[0-9a-f]+, \d+, MADV_DONTNEED\)\s+= 0 \(DELAYED\)',
         'index': r'munmap\(0x[0-9a-f]+, 528384\)\s+= 0 \(DELAYED\)',
         'exit': r'exit_group\(0\)\s+= \?'}


def seal(directory):
    path = directory / 'record.sha256'
    data = ''.join(f'{value}  {name}\n' for name, value in v.files(directory).items() if name != path.name)
    if not path.exists():
        path.write_text(data)
    assert path.read_text() == data


def validate_failure(trace, missing, parent=None, pid=None):
    plain = p.complete(trace)
    assert '/workspace/' not in plain and 'ru_utime' not in plain
    rows = re.findall(r'^(\d+)\s+wait4\((\d+),.*?WEXITSTATUS\(s\) == 0.*?ru_maxrss=(\d+),.*?\)\s+= (\d+)$', plain, re.M)
    assert len(rows) == 1
    launch, observed, maximum, ended = [int(x) for x in rows[0]]
    assert observed == ended and launch != observed
    if parent is not None:
        assert launch == parent and observed == pid
    assert missing in PHASE
    assert re.search(r'^' + str(observed) + r'\s+exit_group\(0\)\s+= \?', plain, re.M)
    calls = re.findall(r'^(\d+)\s+' + PHASE[missing], plain, re.M)
    assert calls
    if missing == 'exit':
        assert str(observed) in calls
    else:
        assert any(int(tid) not in (launch, observed) for tid in calls)
    return maximum


def initial(root, setup, source, sequence, original_log):
    assert p.load(source / 'setup.json') == setup
    first = p.load(source / 'incident.json')
    assert first['entry'] == list(sequence[ORIGINAL]) == [0, 'archivos.c.zlib.P.-.nexo.1', 'W', 'operation']
    assert first['index'] == ORIGINAL and len(first['earlier']) == 13
    assert "assert 'release' in captures" in original_log and "'release': 1" in original_log
    assert "['exit', 'index', 'large']" in original_log
    validate_failure((source / 'incident.trace').read_text(), 'release')
    records = []
    assert len(list(source.glob('batch-*.json.gz'))) == 5
    for j in range(5):
        rows = json.loads(gzip.decompress((source / f'batch-{j:03d}.json.gz').read_bytes()))
        assert len(rows) == 20
        records.extend(rows)
    records.extend(first['earlier'])
    assert len(records) == ORIGINAL
    for entry, data in zip(sequence, records):
        p.examine(root, setup, entry, data)
    return records


def check_missed(root, setup, entry, incident):
    role, args, value, fast = p.mode_info(root, entry)
    assert incident['status'] == 0 and incident['stderr'] == '' and incident['entry'] == list(entry)
    assert incident['error'] == 'AssertionError' and incident['source'] == 'resident_io.py'
    data, missing = incident['partial'], incident['missing']
    assert missing in PHASE and missing not in data['captures']
    need = {'exit'}
    if role in ('worker', 'example'):
        need.add('release')
    if fast:
        need.add('index')
    assert need - data['captures'].keys() == {missing}
    assert data['entry'] == list(entry) and data['input'] == value
    assert (data['answer'], data['output']) == p.expected(entry[1], entry[2], entry[3], role)
    assert validate_failure(data['trace'], missing, data['parent'], data['pid']) == data['wait4']
    assert data['identity'] is not None
    for phase in data['captures']:
        p.summarize(data, phase, role)
    for label, binary, process in [('child', p.PROGRAMS[role], data['pid']), ('launcher', 'launch', data['parent'])]:
        identity = data['identity'][label]
        assert identity['status']['Pid'] == identity['status']['Tgid'] == process
        assert identity['status']['Name'] == binary
        assert identity['exe'] == setup['programs'][entry[2]]['bin/' + binary]
        assert identity['argv'] == (['launch', p.PROGRAMS[role], *args] if label == 'launcher' else [binary, *args])
    assert data['identity']['child']['status']['PPid'] == data['parent']


def capture_error(exc, here, directory, private, entry, value):
    tb = exc.__traceback__
    while tb.tb_next is not None:
        tb = tb.tb_next
    assert tb.tb_frame.f_code is p.acquire.__code__
    line = linecache.getline(p.acquire.__code__.co_filename, tb.tb_lineno).strip()
    missing, = [stage for stage in PHASE if f"'{stage}' in captures" in line]
    local = tb.tb_frame.f_locals
    partial = dict(pid=int(local['pid']), parent=int(local['parent']), identity=local['identity'],
                   temporary=local['temporary'], captures=local['captures'], trace=local['cleaned'],
                   answer=' '.join(local['word']), wait4=local['peak'],
                   output=v.digest(here / 'output') if (here / 'output').exists() else None,
                   entry=list(entry), input=value)
    assert not (here / 'output.part').exists()
    directory.mkdir()
    extra = private / directory.name
    extra.mkdir()
    (extra / 'stdout').write_text(local['reply'])
    (extra / 'stderr').write_text(local['error'])
    shutil.copyfile(here / 'trace', extra / 'trace')
    data = dict(entry=list(entry), source='resident_io.py', missing=missing, code=line,
                error=type(exc).__name__, detail=str(exc), status=local['proc'].returncode,
                stderr=local['error'], states=dict(local['states']), private=v.files(extra), partial=partial)
    p.dump(directory / 'details.json', data)
    seal(directory)
    return data


def resume(work, folder, previous, dest, logs, private):
    cpu, = os.sched_getaffinity(0)
    setup = p.describe(folder, 'C', cpu, False)
    root = folder / 'preparation'
    jobs = list(p.sequence(False))
    assert len(jobs) == 1604
    assert not dest.exists() and not private.exists()
    dest.mkdir()
    private.mkdir()
    prior = dest / 'incidents' / f'{ORIGINAL:04d}-1'
    shutil.copytree(previous, prior)
    log = (logs / 'memory.log').read_text().replace(str(p.c.ROOT), '$package')
    assert '/workspace/' not in log
    (prior / 'observer.log').write_text(log)
    shutil.copyfile(logs / 'memory.rc', prior / 'observer.rc')
    assert (prior / 'observer.rc').read_text() == '1\n'
    seal(prior)
    for product in p.c.PRODUCTS:
        actual = work / product / 'B'
        assert p.tree(actual / p.c.ROOT.name) == p.c.inventory(product)
        for key, want in setup['programs'][product].items():
            assert p.digest(actual / key) == want
    p.dump(dest / 'setup.json', setup)
    p.dump(dest / 'resume.json', dict(reader=v.digest(Path(__file__)), plan=v.digest(HERE / 'io-resume-plan.md'),
                                     first=ORIGINAL, maximum=MAX, prior=v.digest(prior / 'record.sha256')))
    p.checks.material()
    completed = initial(root, setup, prior, jobs, log)
    for j in range(5):
        name = f'batch-{j:03d}.json.gz'
        shutil.copyfile(prior / name, dest / name)
    group = completed[100:]
    gc.collect()
    print(len(completed), 'observaciones validadas y conservadas', flush=True)
    for i in range(ORIGINAL, len(jobs)):
        entry = jobs[i]
        role, args, value, fast = p.mode_info(root, entry)
        rep, key, product, mode = entry
        side = work / product / 'B'
        binaries = [side / 'bin/launch', side / 'bin' / p.PROGRAMS[role]]
        for attempt in range(2 if i == ORIGINAL else 1, MAX + 1):
            with tempfile.TemporaryDirectory(dir=side) as temporary:
                here = Path(temporary)
                if value:
                    src = p.measure.source(work, side, key, p.c.selection()[key])
                    assert p.digest(src) == value
                    os.link(src, here / 'input')
                try:
                    gc.disable()
                    try:
                        data = p.acquire(here, binaries, args, role, mode, fast)
                    finally:
                        gc.enable()
                except AssertionError as exc:
                    name = f'{i:04d}-{attempt}'
                    try:
                        incident = capture_error(exc, here, dest / 'incidents' / name, private, entry, value)
                        check_missed(root, setup, entry, incident)
                    except Exception:
                        p.dump(private / 'stopped.json', dict(index=i, earlier=group, error=str(exc)))
                        if (here / 'trace').exists():
                            shutil.copyfile(here / 'trace', private / 'stopped.trace')
                        raise
                    print('Captura incompleta', name, entry, incident['missing'], flush=True)
                    assert attempt < MAX
                    continue
                data.update(entry=list(entry), input=value)
                try:
                    p.examine(root, setup, entry, data)
                except Exception:
                    p.dump(private / 'stopped.json', dict(index=i, earlier=group, item=data))
                    raise
                group.append(data)
                break
        if len(group) == 20 or i + 1 == len(jobs):
            path = dest / f'batch-{i // 20:03d}.json.gz'
            assert not path.exists()
            raw = json.dumps(group, sort_keys=True, separators=(',', ':')).encode()
            path.write_bytes(gzip.compress(raw, mtime=0))
            group.clear()
            print(i + 1, '/', len(jobs), flush=True)
    p.verify(folder, dest, 'C', write=True)


def verify(folder, dest):
    p.verify(folder, dest, 'C')
    root = folder / 'preparation'
    setup = v.read(dest / 'setup.json')
    assert not setup['pilot']
    prior = dest / 'incidents' / f'{ORIGINAL:04d}-1'
    assert v.read(dest / 'resume.json') == dict(reader=v.digest(Path(__file__)), plan=v.digest(HERE / 'io-resume-plan.md'),
                                                first=ORIGINAL, maximum=MAX, prior=v.digest(prior / 'record.sha256'))
    jobs = list(p.sequence(False))
    original = initial(root, setup, prior, jobs, (prior / 'observer.log').read_text())
    for i in range(6):
        name = f'batch-{i:03d}.json.gz'
        now = json.loads(gzip.decompress((dest / name).read_bytes()))
        previous = original[i * 20:(i + 1) * 20]
        assert previous == now[:len(previous)]
    assert (prior / 'observer.rc').read_text() == '1\n'
    attempts = Counter()
    for item in sorted((dest / 'incidents').iterdir()):
        assert (item / 'record.sha256').is_file()
        seal(item)
        index, attempt = map(int, item.name.split('-'))
        attempts[index] += 1
        assert ORIGINAL <= index < len(jobs) and attempts[index] == attempt < MAX
        if item != prior:
            check_missed(root, setup, jobs[index], v.read(item / 'details.json'))
    print('Intentos interrumpidos verificados', sum(attempts.values()))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--collect', type=Path, nargs=4, metavar=('WORK', 'PREVIOUS', 'LOGS', 'PRIVATE'))
    params = parser.parse_args()
    if params.collect:
        work, previous, logs, private = params.collect
        resume(work, params.folder, previous, params.dest, logs, private)
    verify(params.folder, params.dest)
