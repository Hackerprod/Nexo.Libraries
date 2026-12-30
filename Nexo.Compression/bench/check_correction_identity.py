"""Contraste de 32 hijos con identidad y rusage visibles en el mismo proceso."""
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

import check_correction_memory as memory
from common import ENV, digest, dump, load, text

b, v = memory.b, memory.v
STAGES = {'F-P': 'input', 'S-P': 'input', 'F-empty': 'index', 'S-empty': 'release'}
TRACE = ['-f', '-qq', '-v', '-s', '256', '-e', 'signal=none',
         '-e', 'trace=munmap,madvise,write,wait4']
PAUSE = '200ms'


def recorded_status(proc):
    fields = {}
    for line in (proc / 'status').read_text().splitlines():
        k, _, val = line.partition(':')
        if k in ('Pid', 'Tgid', 'PPid', 'Threads'):
            fields[k] = int(val)
        if k == 'Name':
            fields[k] = val.strip()
    assert set(fields) == {'Pid', 'Tgid', 'PPid', 'Threads', 'Name'}
    return fields


def process(proc, command, args):
    cmdline = (proc / 'cmdline').read_bytes().decode().split('\0')
    assert cmdline == [*map(str, command), *args, '']
    assert (proc / 'exe').samefile(command[0])
    return dict(identity=recorded_status(proc), program=digest(proc / 'exe'),
                command=[*(p.name for p in command), *args])


def acquire(here, launch, worker, task, args):
    stage = STAGES[task]
    paused = 'madvise' if stage == 'release' else 'munmap'
    trace = here / 'trace'
    trace.unlink(missing_ok=True)
    cmd = ['strace', *TRACE, '-e', f'inject={paused}:delay_enter={PAUSE}:when=1+',
           '-o', trace, launch, worker, *args]
    child = subprocess.Popen(cmd, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=here, text=True)
    observation = None
    ids = None
    try:
        for _ in range(8000):
            try:
                child.wait(timeout=.003)
                break
            except subprocess.TimeoutExpired:
                pass
            try:
                if not ids:
                    if not trace.exists():
                        continue
                    ids = re.search(r'^(\d+)\s+wait4\((\d+),', trace.read_text(), re.M)
                    if not ids:
                        continue
                    parent, pid = ids.groups()
                proc = Path('/proc') / pid
                for state in (proc / 'task').glob('*/syscall'):
                    entry = state.read_text().split()
                    if memory.phase(entry, True) != stage:
                        continue
                    event = memory.observe(proc, stage, entry)
                    thread = recorded_status(state.parent)
                    program = process(proc, [worker], args)
                    program_parent = process(Path('/proc') / parent, [launch, worker], args)
                    if state.read_text().split()[:4] == entry[:4]:
                        observation = dict(stage=stage, worker=program, launcher=program_parent,
                                           thread=thread, captures={stage: event})
                        break
                if observation:
                    break
            except (ProcessLookupError, FileNotFoundError, PermissionError):
                pass
        out, error = child.communicate(timeout=15)
        assert child.returncode == 0 and not error
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    original = trace.read_text()
    assert observation and 'ru_maxrss=' in original, (task, observation is None, original[-1300:])
    # Conservar el campo ru_maxrss íntegro sin los tiempos de CPU incidentales.
    filtered, n = re.subn(r'\{ru_utime=.*?(ru_maxrss=\d+),.*?\}', r'{..., \1, ...}', original)
    assert n == 1 and '/workspace/' not in filtered and 'ru_utime' not in filtered
    answer, peak = out.strip().rsplit(None, 1)
    return dict(answer=answer, wait4=int(peak), trace=filtered, **observation)


def schedule():
    for task in STAGES:
        spec = memory.checker.selection()['inicio.' + task]
        for variant in memory.FAMILIES:
            yield task, spec, variant


def metadata(folder, owner, cpu):
    return dict(primary=digest(folder / 'SHA256SUMS'), owner=owner, host=load(folder / 'system.json')['machine'],
                reference=memory.REFERENCE, cpu=cpu, environment=ENV, trace=TRACE, hold=PAUSE,
                steps=STAGES, identity_reader=digest(Path(__file__)), map_reader=digest(Path(memory.__file__)))


def collect(work, folder, dest, owner):
    assert not dest.exists()
    cpu, = os.sched_getaffinity(0)
    setup = metadata(folder, owner, cpu)
    assert setup['host']['strace'] == text('strace', '--version').splitlines()[0]
    dump(dest / 'setup.json', setup)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        here = Path(tmp)
        for task, spec, variant in schedule():
            root, tool = memory.paths(work, variant)
            launch = root / 'bin/launch'
            binary = root / tool
            expected = memory.binaries(folder, variant)
            assert expected == dict(launcher=digest(launch), worker=digest(binary))
            shutil.copyfile(root / 'inputs' / task, here / 'input')
            assert digest(here / 'input') == spec['input_sha']
            args, want = memory.footprint.request(task, spec, 'three')
            assert args[2] == '-2' and want.startswith('0 3 ')
            result = acquire(here, launch, binary, task, args)
            assert result['answer'] == want
            rows.append(dict(task=task, variant=variant, input=spec['input_sha'], **result))
            data = json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()
            (dest / 'processes.json.gz').write_bytes(gzip.compress(data, mtime=0))
            print(task, variant, 'identificado', flush=True)


def examine(folder, item, expected):
    task, spec, variant = expected
    assert (item['task'], item['variant'], item['input']) == (task, variant, spec['input_sha'])
    args, answer = memory.footprint.request(task, spec, 'three')
    assert args[2] == '-2' and answer.startswith('0 3 ') and item['answer'] == answer
    assert item['worker']['command'] == ['worker', *args]
    assert item['launcher']['command'] == ['launch', 'worker', *args]
    expected_programs = memory.binaries(folder, variant)
    for name in ('worker', 'launcher'):
        assert item[name]['program'] == expected_programs[name]
    root, child, thread = item['launcher']['identity'], item['worker']['identity'], item['thread']
    parent, pid, tid = root['Pid'], child['Pid'], thread['Pid']
    assert min(parent, pid, tid) > 0 and len({parent, pid, tid}) == 3
    assert root['Name'] == 'launch' and root['Tgid'] == parent and root['Threads'] == 1
    assert child['Name'] == 'worker' and child['Tgid'] == thread['Tgid'] == pid
    assert child['PPid'] == thread['PPid'] == parent and child['Threads'] == thread['Threads'] == 2
    trace = item['trace']
    assert re.search(rf'^{parent}\s+wait4\({pid},', trace, re.M)
    assert re.search(rf'^{parent}\s+.*WEXITSTATUS\(s\) == 0.*ru_maxrss={item["wait4"]},.*\)\s+= {pid}$', trace, re.M)
    assert trace.count('ru_maxrss=') == 1
    for who, line in [(pid, answer), (parent, str(item['wait4']))]:
        assert re.search(rf'^{who}\s+write\(1, "{re.escape(line)}\\n", {len(line) + 1}\)', trace, re.M)
    phase = item['stage']
    assert phase == STAGES[task] and list(item['captures']) == [phase]
    state = item['captures'][phase]['syscall']
    address, size = state[1], int(state[2], 16)
    operation = 'madvise' if phase == 'release' else 'munmap'
    option = ', MADV_DONTNEED' if phase == 'release' else ''
    opening = rf'^{tid}\s+{operation}\({address}, {size}{option}'
    split = rf'(?: <unfinished \.\.\.>\n(?:[^\n]*\n)*?^{tid}\s+<\.\.\. {operation} resumed>)?'
    assert re.search(opening + split + r'\)\s+= 0 \(DELAYED\)$', trace, re.M)
    measured = memory.summarize(item, phase)
    return [task, variant, phase, parent, pid, tid, *measured]


def verify(folder, dest, owner, write=False):
    setup = load(dest / 'setup.json')
    assert setup == metadata(folder, owner, setup['cpu'])
    raw = json.loads(gzip.decompress((dest / 'processes.json.gz').read_bytes()))
    data = [examine(folder, item, expected) for item, expected in zip(raw, schedule(), strict=True)]
    assert len(data) == 32 and len({r[4] for r in data}) == 32
    table = v.csv_table('task variant phase parent pid tid ' + ' '.join(memory.FIELDS), data)
    if write:
        (dest / 'identity.tsv').write_text(table)
        (dest / 'SHA256SUMS').write_text(v.sums(dest))
    assert (dest / 'identity.tsv').read_text() == table
    assert (dest / 'SHA256SUMS').read_text() == v.sums(dest)
    return Counter(row[2] for row in data)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--owner', choices=memory.checker.SEEDS, required=True)
    p.add_argument('--collect', type=Path)
    args = p.parse_args()
    folder = args.folder.resolve()
    memory.checker.identity(folder, args.owner, full=False)
    assert (folder / 'SHA256SUMS').read_text() == v.sums(folder)
    if args.collect:
        collect(b.owned(args.collect), folder, args.out, args.owner)
    print(verify(folder, args.out, args.owner, bool(args.collect)))
