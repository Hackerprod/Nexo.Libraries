"""Contrastar publicación, extracción y descarte en tres paquetes y la base que copia."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil

from text_loads import reference
from text_measure import ALLOCATOR, check, verify
from text_process import execute
from text_summary import save
from text_work import prepare, phases

INHERITED = {("build", name) for name in ("split-1024-23", "split-1024-24", "split-256k")}
INHERITED.update(("run", name) for name in ("folded", "block-1024-23", "entities-256k"))


def publication(mode, job):
    return job.operation in ("split", "late") or (mode, job.name) in INHERITED


def line(job, mode, repeats):
    return replace(job, material=reference(job, mode) == "material").row(repeats)


def command(mode, path, version, verification):
    args = ["nexo", "run", "--no-hot", "main.n", "--"] if mode == "run" else [
        "./normal" if mode == "build" else "./observed"]
    return [*args, str(path), version, "verify" if verification else "go"]


def parse(row, job, repeats, answers, dedicated=True):
    mark, name, n, count, size, content, *times = row.split()
    check(mark == "R" and name == job.name and int(n) == repeats, f"Carga incorrecta {row}")
    check(answers[name] == [int(count), int(size), content], f"Resultado incorrecto {row}")
    keys = ("prep", "read", "extract", "validate", "release") if dedicated else ("prep", "read", "release")
    data = dict(zip(keys, map(int, times), strict=True))
    check(data["read"] > 0 and min(data.values()) >= 0, f"Tiempo inválido {row}")
    return dict(name=name, repeats=repeats, fields=int(count), size=int(size), content=content, **data)


def validate(version, job, trace):
    _, publish, extract, owners, _ = trace
    check(not publish["cloned_lists"] and not extract["written"], f"Copia al extraer {job.name}")
    check(extract["singles"] + extract["pushes"] == job.fields, f"Extracción incorrecta {job.name}")
    if job.operation in ("split", "late"):
        single = job.name == "split-256k"
        multiple = job.name == "split-1024-24"
        rejected = job.operation == "late"
        copy = version != "base" and (single or multiple)
        literal = single and version == "candidate"
        fields = 1 if single else 1024
        check(publish["singles"] == int(literal) and publish["pushes"] == fields - int(literal),
              f"Transferencia inesperada {job.name}")
        check(publish["grows"] == (int(not literal) if single else 9), f"Crecimiento de lista {job.name}")
        check(publish["written"] == ((262144 if single else 24576) if copy else 0), f"Escritura {job.name}")
        check(publish["born"] == (fields if copy else 0), f"Reservas {job.name}")
        check(publish["slice_hold"] == (1024 if multiple or rejected else 0), f"Cortes {job.name}")
        replaced = fields - int(version == "candidate") if copy and multiple else int(copy and version == "material")
        check(publish["replaced"] == replaced, f"Sustituciones {job.name} {version}")
        check(not rejected or not publish["concatenations"] and not owners["live"], "Copia en lista rechazada")
    if version == "candidate":
        if job.name == "split-1024-23":
            check(publish["long_calls"] == 1, "Se recorrió de nuevo la lista corta")
        if job.operation == "entities":
            check(publish["amp_search"] == 1 and publish["amp_bytes"] == 262144, "Búsqueda de entidad")
        if job.operation in ("block", "folded"):
            check(publish["identifiers"] == 0 and publish["escape_search"] == 1024, "Identificadores repetidos")


def study(bench, root, jobs):
    answers = json.loads((bench / "answers.json").read_text())
    table = []
    with (root / "samples.jsonl").open("x") as log:
        for mode in ("observed", "build", "run"):
            batch = root / ("direct.txt" if mode == "run" else "compiled.txt")
            for version in ("base", "material", "second", "candidate"):
                directory = root / ("base" if version == "material" else version)
                path = root / f"{mode}-{version}.err"
                with path.open("wb") as err:
                    out, proc = execute(bench, directory, command(mode, batch, version, mode != "observed"), err)
                lines = iter(path.read_text().splitlines())
                rows = []
                for raw, job in zip(out, jobs, strict=True):
                    row = parse(raw, job, 1, answers)
                    if mode == "observed":
                        trace, extra = phases(lines, 5)
                        check(not extra, "Descriptor inesperado")
                        validate(version, job, trace)
                        row["phases"] = trace
                        for p in trace:
                            table.append(dict(version=version, name=job.name, **p))
                    rows.append(row)
                check(next(lines, None) is None, f"Registros sobrantes en {path}")
                log.write(json.dumps(dict(mode=mode, version=version, rows=rows, **proc)) + "\n")
                log.flush()
                print(mode, version, len(rows), "resultados", flush=True)
    save(root, "work", table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("benchmark", "focus", "dest"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()
    os.environ.update(ALLOCATOR, LC_ALL="C")
    os.sched_setaffinity(0, {args.cpu})
    bench, focus, root = args.benchmark.resolve(), args.focus.resolve(), args.dest.resolve()
    jobs = [j for j in verify(bench) if j.run and publication("run", j)]
    check(len(jobs) == 7, "Revisar selección de publicación")
    (root / "inputs").mkdir(parents=True)
    for job in jobs:
        shutil.copyfile(bench / "inputs" / job.file, root / "inputs" / job.file)
    for mode, file in (("run", "direct.txt"), ("build", "compiled.txt")):
        (root / file).write_text("".join(line(job, mode, 1) for job in jobs))
    prepare(bench, focus, root, "textpublication")
    study(bench, root, jobs)
