"""Coteja mapas residentes de ejecutables ya construidos, sin reconstruir ni generar fixtures."""
import argparse
import json
from pathlib import Path

import run_66


def main():
    p = argparse.ArgumentParser()
    p.add_argument('work', nargs='+', type=Path)
    p.add_argument('--cpu', type=int, default=0)
    p.add_argument('--repetitions', type=int, default=3)
    args = p.parse_args()
    results = []
    for folder in args.work:
        folder = folder.resolve()
        meta = json.loads((folder/'build.json').read_text())
        if any(run_66.digest(folder/name) != value for name, value in meta.items()):
            raise ValueError(f'Hash de build cambiado: {folder}')
        for repeat in range(args.repetitions):
            record = run_66.one(folder, args.cpu, 'space', 'pair', 'bmp', 4097, 512)
            record['build'] = folder.name
            record['repeat'] = repeat + 1
            results.append(record)
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
