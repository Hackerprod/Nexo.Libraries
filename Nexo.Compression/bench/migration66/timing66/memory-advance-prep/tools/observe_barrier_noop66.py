#!/usr/bin/env python3
"""Capture the same warmed stdin/print protocol with no codec call."""
import argparse
import hashlib
import json
import os
import resource
import subprocess
from pathlib import Path


def fail(message):
    raise SystemExit('barrier-noop66: ' + message)


def events(path):
    try:
        lines = path.read_text().splitlines()
    except FileNotFoundError:
        return []
    out = []
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or fields[0] not in ('A', 'F', 'R', 'X'):
            continue
        out.append({'kind': fields[0], 'id': int(fields[1]),
                    'bytes': int(fields[2]), 'address': fields[3]})
    return out


def reserve_64gib_present(pid):
    for row in Path(f'/proc/{pid}/maps').read_text().splitlines():
        span = row.split(None, 1)[0]
        start, end = (int(piece, 16) for piece in span.split('-'))
        if end - start >= 68719476736 - (2 << 20):
            return True
    return False


def worker_sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def run(worker, preload, family, output, limit_as_bytes, read_marker,
        compiler, backend, probe_sha256, readelf_sha256):
    trace = output.with_suffix('.alloc')
    stdout_path = output.with_suffix('.stdout')
    stderr_path = output.with_suffix('.stderr')
    env = os.environ.copy()
    env.update({'LD_PRELOAD': str(preload), 'ALLOC_TRACE': str(trace),
                'CHECKED': '1' if family == 'checked' else '0'})
    def apply_limit():
        resource.setrlimit(resource.RLIMIT_AS, (limit_as_bytes, limit_as_bytes))
    proc = subprocess.Popen([str(worker)], env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            preexec_fn=apply_limit)
    transcript = []

    def line(prefix):
        raw = proc.stdout.readline()
        if not raw:
            fail(f'child exited before {prefix}; rc={proc.poll()} stderr={proc.stderr.read()}')
        cooked = raw.decode().rstrip('\n')
        transcript.append(cooked)
        if not cooked.startswith(prefix):
            fail(f'expected {prefix!r}, got {cooked!r}')
        return cooked

    def token():
        proc.stdin.write(b'\x01')
        proc.stdin.flush()

    line('WARMUP ')
    token()
    line('BEFORE ')
    baseline = events(trace)
    reserve_before = reserve_64gib_present(proc.pid)
    token()
    line('READY ')
    line('STATE SITE ')
    for _ in range(5):
        line('SITE ')
    sites = events(trace)
    reserve_after = reserve_64gib_present(proc.pid)
    token()
    line('READ-PREPARED ')
    before_read = events(trace)
    token()
    line(read_marker + ' ')
    after_read = events(trace)
    token()
    line('NOOP-ADVANCED ')
    line('STATE SNAP ')
    for _ in range(5):
        line('SNAP ')
    post_noop = events(trace)
    token()
    line('RELEASED ')
    before_exit = events(trace)
    token()
    rc = proc.wait(timeout=5)
    stderr = proc.stderr.read().decode()
    if rc != 0 or stderr:
        fail(f'child exit rc={rc} stderr={stderr}')
    record = {'schema': 'compression-barrier-noop-c66-v1', 'family': family,
              'compiler': compiler, 'backend': backend,
              'worker_sha256': worker_sha(worker), 'probe_sha256': probe_sha256,
              'readelf_sha256': readelf_sha256,
              'limit_as_bytes': limit_as_bytes,
              'reserve_64gib_before_state': reserve_before,
              'reserve_64gib_after_state': reserve_after,
              'read_call_executed': False,
              'exit_code': rc, 'baseline_events': baseline,
              'after_sites_events': sites, 'before_read_events': before_read,
              'after_read_events': after_read, 'after_noop_events': post_noop,
              'before_exit_events': before_exit, 'transcript': transcript}
    stdout_path.write_text('\n'.join(transcript) + '\n')
    stderr_path.write_text(stderr)
    record['stdout_sha256'] = hashlib.sha256(stdout_path.read_bytes()).hexdigest()
    record['stderr_sha256'] = hashlib.sha256(stderr_path.read_bytes()).hexdigest()
    record['alloc_sha256'] = hashlib.sha256(trace.read_bytes()).hexdigest()
    record['stdout_bytes'] = stdout_path.stat().st_size
    record['stderr_bytes'] = stderr_path.stat().st_size
    record['alloc_bytes'] = trace.stat().st_size
    output.write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('worker', type=Path)
    p.add_argument('--preload', type=Path, required=True)
    p.add_argument('--family', choices=('classic', 'checked'), required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--limit-as-bytes', type=int, required=True)
    p.add_argument('--read-marker', choices=('READ-DONE', 'READ-NOT-CALLED'), default='READ-NOT-CALLED')
    p.add_argument('--compiler', required=True)
    p.add_argument('--backend', choices=('own-default', 'c-gcc-override'), required=True)
    p.add_argument('--probe-sha256', required=True)
    p.add_argument('--readelf-sha256', required=True)
    a = p.parse_args()
    result = run(a.worker.resolve(), a.preload.resolve(), a.family, a.output.resolve(),
                 a.limit_as_bytes, a.read_marker, a.compiler, a.backend,
                 a.probe_sha256, a.readelf_sha256)
    if result['reserve_64gib_before_state'] or result['reserve_64gib_after_state']:
        fail('64 GiB reserve unexpectedly appears under the recorded RLIMIT_AS')
    print(json.dumps({'family': result['family'], 'exit_code': result['exit_code'],
                      'post-baseline-allocations': len(result['after_noop_events']) -
                      len(result['baseline_events'])}, sort_keys=True))


if __name__ == '__main__':
    main()
