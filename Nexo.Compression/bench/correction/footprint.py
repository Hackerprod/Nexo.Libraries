"""Memoria residente de los trabajadores antes de liberar la pila del hilo, sin reloj de rendimiento."""
import argparse
import gzip
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import baseline as b
from common import ENV, compiler, digest, load
import mechanism
import pages

TRACE = ['-f', '-qq', '-e', 'trace=mmap,mremap,munmap,brk,mprotect,madvise,write',
         '-e', 'inject=madvise:delay_enter=50ms:when=1+']


def capture(folder, binary, args, expected):
    trace = folder / 'maps.log'
    trace.unlink(missing_ok=True)
    child = subprocess.Popen(['strace', *TRACE, '-o', trace, binary, *args], env=ENV, cwd=folder,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    pid = None
    entry = None
    try:
        for _ in range(500):
            try:
                child.wait(timeout=.005)
                break
            except subprocess.TimeoutExpired:
                pass
            if not pid:
                if not trace.exists() or not trace.stat().st_size:
                    continue
                pid = trace.read_text().split()[0]
                assert pid.isdigit()
            proc = Path('/proc') / pid
            try:
                for status in (proc / 'task').glob('*/syscall'):
                    state = status.read_text().split()
                    # SYS_madvise en Linux x86-64. El escritor puede
                    # vaciar stdout cuando el hilo ya ha desaparecido.
                    if (len(state) > 3 and state[0] == '28' and int(state[2], 16) > 250 << 20
                            and int(state[3], 16) == 4):
                        entry = pages.snapshot((proc / 'smaps').read_text(), 0)
                        break
            except (ProcessLookupError, FileNotFoundError):
                pass
            if entry:
                break
        stdout, stderr = child.communicate(timeout=15)
        assert child.returncode == 0 and not stderr and stdout.strip() == expected, (stderr, stdout)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    assert entry, (args, trace.read_text()[-500:])
    return dict(maps=entry, trace=trace.read_text(), response=expected, args=args)


def run(work, side):
    assert compiler(side) == load(work / 'K/report' / side / 'compiler.json')
    dest = work / 'mechanism' / side
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for product in 'OK':
            base = work / product / side
            report = work / product / 'report' / side
            manifest = load(report / 'init-build.json')
            for family, role in b.FAMILIES.items():
                records = {}
                binary = base / role / 'worker'
                assert digest(binary) == manifest[role + '/worker']
                for task, spec in load(report / 'init.json').items():
                    source = base / 'inputs' / task
                    assert digest(source) == spec['input_sha']
                    shutil.copyfile(source, folder / 'input')
                    for mode in ['idle', 'three']:
                        args, expected = request(task, spec, mode)
                        data = capture(folder, binary, args, expected)
                        records[task + '.' + mode] = dict(binary=digest(binary), **data)
                output = dest / (product + side + family + '.rss.json.gz')
                output.write_bytes(gzip.compress(json.dumps(records, sort_keys=True).encode(), mtime=0))


def request(task, spec, mode):
    args, expected = mechanism.spec(task)
    if mode == 'idle':
        args[2] = '-1'
        room = 0 if task.endswith('create') else 4096
        expected = f"0 0 {spec['used']} {room} 0 0 0"
    return args, expected


def summarize(observation):
    maps = observation['maps']
    trace = observation['trace']
    assert re.search(r'mmap\(NULL, 268439552, PROT_NONE, .*MAP_STACK', trace)
    assert re.search(r'mprotect\(0x[0-9a-f]+, 268435456, PROT_READ\|PROT_WRITE\)\s+= 0', trace)
    assert re.search(r'write\(1, ', trace) and 'mremap(' not in trace
    stack_base, = re.findall(r'mmap\(NULL, 268439552, PROT_NONE, .*MAP_STACK.*?= (0x[0-9a-f]+)', trace)
    assert re.search(r'madvise\(' + stack_base + r', 268[0-9]{6}, MADV_DONTNEED\)\s+= 0 \(DELAYED\)', trace)
    assert re.search(r'munmap\(' + stack_base + r', 268439552\)\s+= 0', trace)
    assert all(row['Size'] == row['region'] and 0 <= row['Rss'] <= row['Size'] for row in maps)
    stack, = [row for row in maps if row['name'] == 'anonymous' and row['region'] == 262144 and row['access'] == 'rw-p']
    primary, = [row for row in maps if row['name'] == '[stack]']
    binary = sum(row['Rss'] for row in maps if row['name'] == 'worker')
    heap = sum(row['Rss'] for row in maps if row['name'] in ('[heap]', 'anonymous')) - stack['Rss']
    total = sum(row['Rss'] for row in maps)
    assert binary > 0 and stack['Rss'] > 0 and heap >= 0
    return [stack['Rss'], primary['Rss'], binary, heap, total]


def verify(work, write=False):
    data = [['product', 'compiler', 'family', 'task', 'mode', 'thread_KiB', 'main_KiB',
             'worker_KiB', 'heap_and_anonymous_KiB', 'total_KiB']]
    for product in 'OK':
        for side in 'AB':
            report = work / product / 'report' / side
            manifest = load(report / 'init-build.json')
            for family, role in b.FAMILIES.items():
                source = work / 'mechanism' / side / (product + side + family + '.rss.json.gz')
                records = json.loads(gzip.decompress(source.read_bytes()))
                assert len(records) == 18
                for task, case in sorted(load(report / 'init.json').items()):
                    for mode in ['idle', 'three']:
                        record = records[task + '.' + mode]
                        assert record['binary'] == manifest[role + '/worker']
                        assert (record['args'], record['response']) == request(task, case, mode)
                        data.append([product, side, family, task, mode, *summarize(record)])
    assert len(data) == 145
    table = work / 'mechanism/rss.tsv'
    if write:
        table.write_text(mechanism.tab(data))
    assert table.read_text() == mechanism.tab(data)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('action', choices=['A', 'B', 'tables', 'verify'])
    args = p.parse_args()
    work = b.owned(args.work)
    if args.action in ('A', 'B'):
        run(work, args.action)
    else:
        verify(work, args.action == 'tables')
