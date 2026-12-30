"""Registra entradas y salidas de los lotes sin modificar los programas originales."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import struct
latest = {}


def discrepancies(name, args, kw, work, proc):
    if Path(sys.argv[0]).name != 'differential.py':
        return []
    if name == 'stream':
        latest.clear()
        rows = proc.stdout.splitlines()
        if len(rows) == 200:
            data, offset = (work / 'cases.bin').read_bytes(), 0
            for row in rows:
                op, _, count, cuts = struct.unpack_from('<4I', data, offset)
                offset += 36 + 4 * cuts
                latest[op, data[offset:offset + count]] = row
                offset += count
            assert offset == len(data)
        return []
    if not latest:
        return []
    data, pos, answer = kw['input'], 0, 0
    differences = []
    while pos < len(data):
        op, n = struct.unpack_from('<BI', data, pos)
        raw = data[pos + 5:pos + 5 + n]
        used, size = struct.unpack_from('<iI', proc.stdout, answer)
        reply = latest.get((op, raw))
        if used >= 0 and reply and reply.startswith('err'):
            differences.append(dict(op=op, source=raw.hex(), status=reply, used=used,
                                    output=stamp(proc.stdout[answer + 8:answer + 8 + size])))
        pos += 5 + n
        answer += 8 + size
    assert pos == len(data) and answer == len(proc.stdout)
    return differences


real = subprocess.run
identities = {}


def fingerprint(path):
    with Path(path).open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def stamp(data):
    return [len(data), hashlib.sha256(data).hexdigest()]


def record(args, *other, **kw):
    if isinstance(args, (tuple, list)):
        name = Path(args[0]).name
        if name == 'nexo':
            active = Path(shutil.which('nexo')).resolve()
            assert active == Path(os.environ['NEXO_EXE']).resolve()
            assert fingerprint(active) == os.environ['NEXO_SHA']
        if name in ('oracle', 'oracle-rs', 'oracle-c', 'stream'):
            path = Path(args[0])
            if path not in identities:
                identities[path] = fingerprint(path)
            item = dict(script=Path(sys.argv[0]).name, tool=name, binary=identities[path])
            if name == 'stream':
                work = Path(kw['cwd'])
                item['input'] = stamp((work / 'cases.bin').read_bytes())
            else:
                item['engine'] = args[1] if len(args) > 1 else name
                item['input'] = stamp(kw['input'])
            proc = real(args, *other, **kw)
            diff = discrepancies(name, args, kw, work if name == 'stream' else None, proc)
            if diff:
                item['divergences'] = diff
            if name == 'stream':
                item['lines'] = proc.stdout
                item['output'] = stamp((work / 'actual.bin').read_bytes())
            else:
                item['output'] = stamp(proc.stdout)
            with open(os.environ['RECORD'], 'a') as log:
                print(json.dumps(item, sort_keys=True, separators=(',', ':')), file=log)
            return proc
    return real(args, *other, **kw)


subprocess.run = record
