#!/usr/bin/env python3
"""Run the full C/GCC-versus-own manifest and reject crossed row labels."""
import copy
import json
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit('No se admite Python -O/-OO.')

from memory66 import validate

ROOT = Path(__file__).resolve().parent.parent


def reject(label, data):
    path = ROOT/'.memory66-cross-label.json'
    path.write_text(json.dumps(data))
    try:
        validate(path)
    except SystemExit:
        path.unlink(missing_ok=True)
        print(label + ': rejected')
        return
    path.unlink(missing_ok=True)
    raise SystemExit(label + ': unexpectedly passed')


def main():
    original = json.loads((ROOT/'memory66.json').read_text())
    result = validate(ROOT/'memory66.json')
    if result['runs'] != 88:
        raise SystemExit('full manifest was not checked')
    crossed = copy.deepcopy(original)
    row = next(x for x in crossed['runs'] if x['compiler'] == 'A')
    row['generator'] = 'own'; row['backend'] = 'own-default'
    reject('A relabeled own', crossed)
    crossed = copy.deepcopy(original)
    row = next(x for x in crossed['runs'] if x['compiler'] == 'B')
    row['generator'] = 'c-gcc'; row['backend'] = 'c-gcc-default'
    reject('B relabeled C/GCC', crossed)
    print('memory manifest: 44 C/GCC and 44 own rows passed')


if __name__ == '__main__':
    main()
