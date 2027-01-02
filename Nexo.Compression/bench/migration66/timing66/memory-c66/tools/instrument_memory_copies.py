#!/usr/bin/env python3
"""Expose private list dimensions in two disposable, identical package copies.

This tool is intentionally separate from Nexo.Compression. It never edits the
worktree package. Inputs must be fresh extractions of the exact original
0.2.0 package for A and B; the copy roots must contain compression.n.
"""
import argparse
import hashlib
from pathlib import Path


PATCHES = {
    'compression.n': [
        ('mod engine;\n', 'pub mod engine;\n'),
    ],
    'engine/huffman.n': [
        ('extend Tree {\n',
         'extend Tree {\n'
         '    pub fn ProbeEntriesLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.entries.Len(); }\n'
         '    pub fn ProbeEntriesCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.entries.Capacity(); }\n'),
    ],
    'engine/dynamic.n': [
        ('extend Tables {\n',
         'extend Tables {\n'
         '    pub fn ProbeLiteralLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.Literals.ProbeEntriesLen(); }\n'
         '    pub fn ProbeLiteralCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.Literals.ProbeEntriesCapacity(); }\n'
         '    pub fn ProbeDistanceLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.Distances.ProbeEntriesLen(); }\n'
         '    pub fn ProbeDistanceCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.Distances.ProbeEntriesCapacity(); }\n'
         '    pub fn ProbeAuxLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.auxiliary.ProbeEntriesLen(); }\n'
         '    pub fn ProbeAuxCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.auxiliary.ProbeEntriesCapacity(); }\n'
         '    pub fn ProbeLengthsLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.lengths.Len(); }\n'
         '    pub fn ProbeLengthsCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.lengths.Capacity(); }\n'),
    ],
    'engine/inflate.n': [
        ('extend Raw {\n',
         'extend Raw {\n'
         '    pub fn ProbeRingLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.ring.Len(); }\n'
         '    pub fn ProbeRingCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.ring.Capacity(); }\n'
         '    pub fn ProbeLiteralLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeLiteralLen(); }\n'
         '    pub fn ProbeLiteralCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeLiteralCapacity(); }\n'
         '    pub fn ProbeDistanceLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeDistanceLen(); }\n'
         '    pub fn ProbeDistanceCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeDistanceCapacity(); }\n'
         '    pub fn ProbeAuxLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeAuxLen(); }\n'
         '    pub fn ProbeAuxCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeAuxCapacity(); }\n'
         '    pub fn ProbeLengthsLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeLengthsLen(); }\n'
         '    pub fn ProbeLengthsCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.tables.ProbeLengthsCapacity(); }\n'),
    ],
    'engine/emit.n': [
        ('extend Queue {\n',
         'extend Queue {\n'
         '    pub fn ProbeBufferLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.data.Len(); }\n'
         '    pub fn ProbeBufferCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.data.Capacity(); }\n'),
    ],
    'engine/search.n': [
        ('extend Block {\n',
         'extend Block {\n'
         '    pub fn ProbeIndexLen(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.index.Len(); }\n'
         '    pub fn ProbeIndexCapacity(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend { return self.index.Capacity(); }\n'),
    ],
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patch_root(root):
    root = root.resolve()
    if not (root / 'compression.n').is_file():
        raise SystemExit(f'not a package copy: {root}')
    before = {}
    for rel, rules in PATCHES.items():
        path = root / rel
        original = path.read_text()
        before[rel] = hashlib.sha256(original.encode()).hexdigest()
        updated = original
        for old, new in rules:
            count = updated.count(old)
            if count != 1:
                raise SystemExit(f'{root}: expected one safe insertion point in {rel}, found {count}')
            updated = updated.replace(old, new, 1)
        path.write_text(updated)
    return before


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--a-copy', type=Path, required=True)
    p.add_argument('--b-copy', type=Path, required=True)
    args = p.parse_args()
    a, b = args.a_copy.resolve(), args.b_copy.resolve()
    if a == b or a in b.parents or b in a.parents:
        raise SystemExit('A and B must be distinct, non-nested package copies')
    rels = list(PATCHES)
    for rel in rels:
        if digest(a / rel) != digest(b / rel):
            raise SystemExit(f'input copies differ before patch: {rel}')
    a_before = patch_root(a)
    b_before = patch_root(b)
    if a_before != b_before:
        raise SystemExit('the same instrumentation did not start from byte-identical sources')
    for rel in rels:
        if digest(a / rel) != digest(b / rel):
            raise SystemExit(f'patched copies differ: {rel}')
    print('instrumented package copies are byte-identical; originals were not opened for writing')
    for rel in rels:
        print(f'{rel} source_sha256={a_before[rel]} instrumented_sha256={digest(a / rel)}')


if __name__ == '__main__':
    main()
