"""Réplica aislada del par con subida de mediana en la primera serie."""

import argparse
import os
from pathlib import Path
import random

from run import COLUMNS, ROUNDS, SEED, check_state, read, require, seal, state_id, trial

KEYS = ('ram.d.gzip.Z8.member.zlib.-', 'ram.d.gzip.Z128.member.zlib.-')


def order():
    for r in range(ROUNDS):
        jobs = list(KEYS)
        random.Random(SEED + 1000 + r).shuffle(jobs)
        for i, key in enumerate(jobs):
            yield 'replica', str(r), str(i), key


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    work = parser.parse_args().work.resolve()
    cpu = read(work/'system.json')['affinity']
    os.sched_setaffinity(0, {cpu})
    rows = read(work/'cases.json')
    check_state(work, rows, cpu)
    identity = state_id(work)
    dest = work/'samples/replica.tsv'
    require(not dest.exists(), 'Ya se midió la réplica')
    tmp = dest.with_suffix('.part')
    with tmp.open('w') as f:
        f.write('\t'.join(COLUMNS) + '\n')
        for prefix in order():
            stats = trial(work, rows[prefix[3]], prefix[1], {})
            fields = (*prefix, *stats)
            f.write('\t'.join(map(str, (*fields, seal(identity, fields)))) + '\n')
    tmp.replace(dest)
    print('Réplica aislada de zlib sobre Z completada')


if __name__ == '__main__':
    main()
