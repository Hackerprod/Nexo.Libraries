#!/usr/bin/env python3
"""Verify every normalized member in evidence.tar.gz against capsule-index.json."""
import hashlib
import json
from pathlib import Path
import argparse
import tarfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('capsule', type=Path)
parser.add_argument('--index', type=Path, default=Path(__file__).resolve().parent / 'capsule-index.json')
args = parser.parse_args()
index = json.loads(args.index.read_text())
rows = index.get('members')
if not isinstance(rows, list) or len(rows) != 711:
    raise SystemExit('incremental C supplement must index exactly 711 members')
names = [row.get('member') for row in rows if isinstance(row, dict)]
if (len(names) != len(rows) or any(not isinstance(name, str) for name in names)
        or len(set(names)) != len(names)):
    raise SystemExit('capsule index contains invalid or duplicate member names')
expected = {row['member']: row for row in rows}
seen = set()
with tarfile.open(args.capsule, 'r:gz') as archive:
    for member in archive.getmembers():
        if not member.isfile() or member.name not in expected or member.name in seen:
            raise SystemExit(f'unexpected or duplicate capsule member: {member.name}')
        data = archive.extractfile(member).read()
        row = expected[member.name]
        if len(data) != row['stored_bytes'] or hashlib.sha256(data).hexdigest() != row['stored_sha256']:
            raise SystemExit(f'content mismatch: {member.name}')
        seen.add(member.name)
missing = set(expected) - seen
if missing:
    raise SystemExit(f'missing members: {sorted(missing)[:5]}')
print(f'OK: verified {len(seen)} members; index SHA-256 {hashlib.sha256(args.index.read_bytes()).hexdigest()}')
