#!/usr/bin/env python3
"""Verifica cada miembro almacenado de la cápsula contra CAPSULE-INDEX.json."""
import argparse
import hashlib
import json
import tarfile

parser = argparse.ArgumentParser()
parser.add_argument('archive')
args = parser.parse_args()
with tarfile.open(args.archive, 'r:gz') as archive:
    index = json.load(archive.extractfile('CAPSULE-INDEX.json'))
    failures = []
    for record in index['entries']:
        member = archive.extractfile(record['path'])
        if member is None:
            failures.append((record['path'], 'missing'))
            continue
        data = member.read()
        if len(data) != record['stored_bytes']:
            failures.append((record['path'], 'length'))
        if hashlib.sha256(data).hexdigest() != record['stored_sha256']:
            failures.append((record['path'], 'sha256'))
        if b'/workspace/' in data or b'/home/agent' in data:
            failures.append((record['path'], 'private path prefix remains'))
    extra = set(archive.getnames()) - {'CAPSULE-INDEX.json'} - {r['path'] for r in index['entries']}
    if extra:
        failures.append(('unindexed archive members', sorted(extra)))
if failures:
    raise SystemExit(json.dumps(failures, indent=2))
print(f"verified {len(index['entries'])} files; normalization map: " +
      json.dumps(index['normalization'], sort_keys=True))
