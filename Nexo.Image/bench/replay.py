"""Imprime órdenes para examinar un trabajo con los lotes comunes de las series publicadas."""

import argparse
import csv
from pathlib import Path
import shlex

import build
from reference import cycle
from report import read_json
from spec import Job, Route, for_job, jobs


def commands(folder, key, root, cpu):
    profile = read_json(folder, "manifest")["profile"]
    selected = {str(job): job for job in jobs(profile)}
    if key not in selected:
        raise ValueError(f"Identificador ausente en {profile} — {key}")
    job = selected[key]
    rows = read_json(folder, "lots")
    counts = {r["route"]: r["cycles"] for r in rows if r["phase"] == "comun" and r["job"] == key}
    routes = for_job(job)
    assert set(counts) == {r.label for r in routes} and len(set(counts.values())) == 1
    prefix = [str(root / "launch"), str(cpu), "10", "0"]
    for route in routes:
        yield prefix + route.command(root, "comun", counts[route.label], cycle(job))
        yield prefix + route.command(root, "paginas", 0, 0)
        if not route.extra:
            empty = Route(Job(-1, 0, 0, 0, 0), route.engine)
            yield prefix + empty.command(root, "vacio", 0, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path)
    parser.add_argument("job", nargs="?", help="j,f,t,d,a. Si se omite, emite todos los trabajos que exceden umbrales.")
    parser.add_argument("--perfil", default="completo", choices=["breve", "completo"])
    parser.add_argument("--cpu", type=int)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    folder = build.HERE / "results" / args.perfil
    env = read_json(folder, "environment")
    cpu = env["cpu"] if args.cpu is None else args.cpu
    local = build.check(args.bin.resolve())
    for field in ("versions", "options", "sources"):
        assert local[field] == env["build"][field]
    with (folder / "comparisons.csv").open(newline="") as stream:
        selected = [r for r in csv.DictReader(stream)
                    if (r["job"] == args.job if args.job else r["over_threshold"] == "1")]
    if args.job and not selected:
        parser.error("El trabajo no pertenece al perfil indicado.")
    print("set -e")
    print("export GOMAXPROCS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1")
    for key in dict.fromkeys(r["job"] for r in selected):
        for row in selected:
            if row["job"] == key:
                print(f"# {key}, serie {row['series']}, {row['metric']}, {row['notes'] or 'sin avisos'}")
        for cmd in commands(folder, key, args.bin.resolve(), cpu):
            print(shlex.join(cmd))


if __name__ == "__main__":
    main()
