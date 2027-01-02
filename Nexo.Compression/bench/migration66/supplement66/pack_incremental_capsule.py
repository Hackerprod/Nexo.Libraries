#!/usr/bin/env python3
"""Rebuild a portable capsule with the verified incremental-limit records."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile


PRIVATE_PREFIX = re.compile(rb'/workspace/[^"\n]*?/tmp/fijo66/[^/"\n]+/limits66/incremental-build-v1/')
ADDED = (
    'limits/incremental-builds.json',
    'limits/incremental-limits.n',
    'limits/incremental-digest.n',
    'limits/stream-boundaries.json',
    'limits/stream-integrity.json',
    'limits/stream-progress-raw.json',
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fail(message):
    raise SystemExit(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--index-output', type=Path, required=True)
    args = parser.parse_args()
    package = args.package.resolve()
    old_tar = package / 'evidence.tar.gz'
    if args.output.exists() or args.index_output.exists():
        fail('refusing to overwrite capsule output')
    old_index = json.loads((package / 'capsule-index.json').read_text())
    rows = {row['member']: row for row in old_index['members']}
    if len(rows) != len(old_index['members']):
        fail('old index has duplicate member names')
    members = {}
    with tarfile.open(old_tar, 'r:gz') as archive:
        for info in archive.getmembers():
            if not info.isfile() or info.name not in rows or info.name in members:
                fail(f'unexpected old capsule member: {info.name}')
            members[info.name] = archive.extractfile(info).read()
    if set(members) != set(rows):
        fail('old capsule is incomplete relative to its index')

    new_rows = dict(rows)
    for name in ADDED:
        raw = (package / name).read_bytes()
        stored = raw
        normalized_source = False
        if name in ('limits/stream-boundaries.json', 'limits/stream-progress-raw.json'):
            found = PRIVATE_PREFIX.findall(raw)
            if found and (len(found) != 8 or len(set(found)) != 1):
                fail(f'{name}: expected eight identical worker path prefixes, found {len(found)}')
            if found:
                stored = PRIVATE_PREFIX.sub(b'<TMP_C>/limits66/incremental-build-v1/', raw)
                normalized_source = True
            elif b'<TMP_C>/limits66/incremental-build-v1/' not in raw:
                fail(f'{name}: expected raw worker paths or the canonical portable prefix')
        if b'/workspace/' in stored or b'/home/agent/' in stored or b'/tmp/fijo66/' in stored:
            fail(f'{name}: private path remains after normalization')
        if name in members:
            if members[name] != stored:
                fail(f'{name}: loose source differs from the indexed published member')
            row = rows[name]
            if len(stored) != row['stored_bytes'] or sha(stored) != row['stored_sha256']:
                fail(f'{name}: published member does not match existing source index')
            continue
        if stored != raw and not normalized_source:
            fail(f'{name}: cannot reconstruct raw source hash from already normalized input')
        members[name] = stored
        new_rows[name] = {
            'member': name,
            'normalized': stored != raw,
            'source': ('<TMP_C>/limits66/incremental-build-v1/' + Path(name).name
                       if stored != raw else '<PACKAGE>/supplement66/' + name),
            'source_bytes': len(raw),
            'source_sha256': sha(raw),
            'stored_bytes': len(stored),
            'stored_sha256': sha(stored),
        }

    output, index_output = args.output.resolve(), args.index_output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    index_output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as stream:
        with gzip.GzipFile(fileobj=stream, mode='wb', filename='', mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as archive:
                for name in sorted(members):
                    data = members[name]
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    info.mode = 0o644
                    info.uid = info.gid = 0
                    info.uname = info.gname = ''
                    info.mtime = 0
                    archive.addfile(info, io.BytesIO(data))
    index_data = (json.dumps({'members': [new_rows[name] for name in sorted(new_rows)]},
                             sort_keys=True, indent=2) + '\n').encode()
    index_output.write_bytes(index_data)

    expected = set(new_rows)
    seen = set()
    with tarfile.open(output, 'r:gz') as archive:
        for info in archive.getmembers():
            if not info.isfile() or info.name not in expected or info.name in seen:
                fail(f'new capsule has unexpected or duplicate member: {info.name}')
            stored = archive.extractfile(info).read()
            row = new_rows[info.name]
            if len(stored) != row['stored_bytes'] or sha(stored) != row['stored_sha256']:
                fail(f'new capsule mismatch: {info.name}')
            seen.add(info.name)
    if seen != expected:
        fail('new capsule has missing members')
    print(f'OK: {len(seen)} members; tar sha256={sha(output.read_bytes())}')
    print(f'index sha256={sha(index_data)}')


if __name__ == '__main__':
    main()
