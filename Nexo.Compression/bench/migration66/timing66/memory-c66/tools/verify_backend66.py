#!/usr/bin/env python3
"""Verify the generator/backend attribution for the two public capture workers."""
import copy
import hashlib
import json
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit('No se admite Python -O/-OO.')

ROOT = Path(__file__).resolve().parent.parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def validate(selection, manifest):
    require(selection.get('schema') == 'nexo-backend-identification-c66-v1', 'wrong backend schema')
    workers = selection.get('public_capture_workers')
    require(isinstance(workers, dict) and set(workers) == {'A', 'B'}, 'worker pair incomplete')
    expected = {'A': 'c-gcc-default', 'B': 'own-default'}
    for label, backend in expected.items():
        row = workers[label]
        require(row.get('backend') == backend, f'{label}: wrong generator attribution')
        require(row.get('cc_override') is None and row.get('NEXO_CC') == 'unset',
                f'{label}: worker was explicitly routed to another generator')
        require(row.get('sha256') == manifest['workers'][label]['sha256'],
                f'{label}: worker SHA does not match memory manifest')
        for rel in row.get('evidence', []):
            require((ROOT/'backend'/rel).is_file(), f'{label}: missing backend evidence {rel}')
        driver = row.get('driver_source', {})
        expected_path = 'compilador/src/toolchain.rs' if label == 'A' else 'compilador/nexo/toolchain.n'
        require(driver.get('original_path') == expected_path
                and driver.get('sha256') == ('1a1df9dd0aa6b8f9929e6640951f4f7b194ca77eedf687d48fd36e6f851690ea'
                                             if label == 'A' else
                                             '5d852386fc14dd42345dc78240c8bdc4f9e6ac85d40487241fa4295cc9cd077d')
                and digest(ROOT/'backend'/driver.get('excerpt_path', '')) == driver.get('excerpt_sha256'),
                f'{label}: compiler driver source attribution/hash mismatch')
        for rel, value in row.get('evidence_sha256', {}).items():
            require(digest(ROOT/'backend'/rel) == value, f'{label}: backend evidence hash mismatch: {rel}')
        version_file = row.get('version_verbose', {}).get('path', '')
        require(digest(ROOT/'backend'/version_file) == row.get('version_verbose', {}).get('sha256'),
                f'{label}: compiler version evidence hash mismatch')
    a = workers['A']['elf']
    require(a.get('program_headers') == 14 and a.get('section_headers') == 32
            and a.get('comment') == 'GCC: (Debian 14.2.0-19) 14.2.0',
            'A ELF does not identify the observed GCC output')
    b = workers['B']['elf']
    require(b.get('program_headers') == 9 and b.get('section_headers') == 0
            and b.get('comment') is None,
            'B ELF does not match the observed own-generator output')
    read_a = (ROOT/'backend/readelf-A.txt').read_text(errors='replace')
    read_b = (ROOT/'backend/readelf-B.txt').read_text(errors='replace')
    require('GCC: (Debian 14.2.0-19) 14.2.0' in read_a
            and 'Number of program headers:         14' in read_a
            and 'Number of section headers:         32' in read_a,
            'A raw readelf record does not support GCC attribution')
    require('Number of program headers:         9' in read_b
            and 'There are no sections in this file.' in read_b,
            'B raw readelf record does not support own-generator attribution')
    driver_a = (ROOT/'backend/source/A/toolchain-selection.txt').read_text(errors='replace')
    driver_b = (ROOT/'backend/source/B/toolchain-selection.txt').read_text(errors='replace')
    require('["clang", "gcc", "cc"]' in driver_a and 'fn find(chosen:' in driver_a,
            'A source does not support the default external C compiler selection')
    require('own/`' in driver_b and 'fn Alone(' in driver_b and 'OwnBuild' in driver_b
            and 'NEXO_UNIT' in driver_b,
            'B source does not support the own-generator selection')
    return True


def main():
    selection = json.loads((ROOT/'backend/selection.json').read_text())
    manifest = json.loads((ROOT/'memory66.json').read_text())
    validate(selection, manifest)
    wrong = copy.deepcopy(selection)
    wrong['public_capture_workers']['A']['backend'], wrong['public_capture_workers']['B']['backend'] = (
        wrong['public_capture_workers']['B']['backend'], wrong['public_capture_workers']['A']['backend'])
    try:
        validate(wrong, manifest)
    except SystemExit:
        pass
    else:
        raise SystemExit('cross-generator label swap was not rejected')
    print('backend identity: A gcc-default, B own-default; cross-label swap rejected')


if __name__ == '__main__':
    main()
