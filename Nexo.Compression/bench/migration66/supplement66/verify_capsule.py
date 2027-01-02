#!/usr/bin/env python3
"""Verify every normalized member in evidence.tar.gz against capsule-index.json."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

if len(sys.argv) != 2:
    raise SystemExit('usage: python3 verify_capsule.py evidence.tar.gz')
root = Path(__file__).resolve().parent
index = json.loads((root / 'capsule-index.json').read_text())
expected = {row['member']: row for row in index['members']}
seen = set()
with tarfile.open(sys.argv[1], 'r:gz') as archive:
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
print(f'OK: verified {len(seen)} members; index SHA-256 {hashlib.sha256((root / "capsule-index.json").read_bytes()).hexdigest()}')
