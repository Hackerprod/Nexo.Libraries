"""Desempate único por carga y modo, con dos ejecuciones de una referencia idéntica."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
from statistics import median, quantiles

from text_measure import ALLOCATOR, check, record, run, verify
from text_loads import reference
from text_summary import save

GROUPS = ("all", "first", "last")
RATIOS = ("C/R", "C/R2", "R2/R", "C/max")
PENDING = "pendiente"
SLOWER = "deterioro"
UNCONFIRMED = "sin señal sostenida"


def ratios(c, r, second):
    return dict(zip(RATIOS, [Fraction(c, r), Fraction(c, second), Fraction(second, r), Fraction(c, max(r, second))]))


def classify(groups, limited):
    """Tomar la decisión con cocientes exactos. Los empates cuentan en el total."""
    if limited:
        return PENDING

    def majority(group, key):
        values = [d[key] for d in groups[group]]
        return 2 * sum(x > 1 for x in values) > len(values)

    if all(majority(order, "C/max") for order in ("first", "last")):
        return SLOWER
    if majority("all", "C/max"):
        return PENDING
    if all(majority(order, key) or median(d[key] for d in groups[order]) > 1
           for order in ("first", "last") for key in ("C/R", "C/R2")):
        return PENDING
    return UNCONFIRMED


def controls():
    for size in (4, 12):
        row = [ratios(104, r, s) for r, s in zip([100, 100, 105, 100], [100, 105, 100, 100])] * (size//4)
        tie = [ratios(100, 100, 100)] * size
        loss = [ratios(101, 100, 100)] * size
        for first, last, limited, expected in [
            (row, row, 0, PENDING), (tie, tie, 0, UNCONFIRMED), (tie, tie, 1, PENDING),
            (loss, loss, 0, SLOWER), (loss, row, 0, PENDING), (loss, tie, 0, UNCONFIRMED),
        ]:
            result = classify(dict(all=first + last, first=first, last=last), limited)
            check(result == expected, f"Desempate incorrecto {result} != {expected}")
        check(median(x["C/max"] for x in row) == (Fraction(104, 105) + Fraction(104, 100)) / 2,
              "Mediana incorrecta en el control de referencias cruzadas")


def sequence(pair):
    return ("R2", "R", "C") if pair % 2 == 0 else ("C", "R", "R2")


def check_job(data, job, mode, pairs, count):
    choice = reference(job, mode)
    groups = {name: [] for name in GROUPS}
    triples = []
    limited = 0
    for pair in range(-2, pairs):
        reads = {}
        for label in sequence(pair):
            sample = next(data, None)
            check(sample is not None, f"Falta {job.name} {pair} {label}")
            [entry] = sample["rows"]
            expected = "candidate" if label == "C" else choice
            check((entry["name"], entry["repeats"], sample["pair"], sample["label"], sample["version"],
                   sample["mode"]) == (job.name, count, pair, label, expected, mode), f"Terna incorrecta {job.name}")
            reads[label] = entry["read"]
            limited += sample["throttled"]
        if pair < 0:
            continue
        order = "last" if pair % 2 == 0 else "first"
        values = ratios(reads["C"], reads["R"], reads["R2"])
        groups["all"].append(values)
        groups[order].append(values)
        triples.append(dict(name=job.name, version=choice, pair=pair, order=order, **{k: reads[k] for k in ("C", "R", "R2")},
                            **{k: float(x) for k, x in values.items()}))
    status = classify(groups, limited)
    table = []
    for order, group in groups.items():
        for k in RATIOS:
            values = [x[k] for x in group]
            q1, q2, q3 = quantiles(values, method="inclusive")
            table.append(dict(name=job.name, mode=mode, version=choice, status=status, limited=limited,
                              order=order, ratio=k, samples=len(values), q1=float(q1), median=float(q2), q3=float(q3),
                              above=sum(x > 1 for x in values), equal=sum(x == 1 for x in values),
                              below=sum(x < 1 for x in values)))
    return triples, table


def study(root, jobs, mode, cpu, summarize):
    entries = [(j, 2 * getattr(j, mode)) for j in jobs if getattr(j, mode)]
    check(len(entries) == 22, f"Revisar las cargas de {mode}")
    answers = json.loads((root / "answers.json").read_text())
    pairs = 24 if mode == "build" else 8
    path = root / f"tiebreak-{mode}.jsonl"
    if not summarize:
        # Crear una sola vez y cerrar cada terna antes de avanzar a la siguiente.
        with path.open("x") as out:
            for job, count in entries:
                completed = []
                for pair in range(-2, pairs):
                    for label in sequence(pair):
                        version = "candidate" if label == "C" else reference(job, mode)
                        sample = run(root, mode, version, [(job, count)])
                        result = dict(pair=pair, label=label, **sample)
                        record(out, result, answers)
                        completed.append(result)
                _, status = check_job(iter(completed), job, mode, pairs, count)
                losses = [r["above"] for r in status if r["ratio"] == "C/max"]
                print(mode, job.name, status[0]["status"], "total, primero y último", *losses, flush=True)
    samples = [json.loads(line) for line in path.read_text().splitlines()]
    check(all(s["affinity"] == [cpu] and not s["status"] for s in samples), "Afinidad o estado incorrecto")
    stream = iter(samples)
    triples, summary = [], []
    for job, count in entries:
        rows, table = check_job(stream, job, mode, pairs, count)
        triples.extend(rows)
        summary.extend(table)
        lost = [r["above"] for r in table if r["ratio"] == "C/max"]
        if summarize:
            print(mode, job.name, table[0]["status"], "pérdidas total, primero y último", *lost)
    check(next(stream, None) is None, "Sobran muestras de desempate")
    save(root, "triples-" + mode, triples)
    save(root, "tiebreak-" + mode, summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    os.environ.update(ALLOCATOR, LC_ALL="C")
    os.sched_setaffinity(0, {args.cpu})
    controls()
    root = args.dest.resolve()
    jobs = verify(root)
    spec = {mode: {j.name: [reference(j, mode), 2 * getattr(j, mode)] for j in jobs if getattr(j, mode)}
            for mode in ("build", "run")}
    path = root / "tiebreak.json"
    if args.summary:
        check(json.loads(path.read_text()) == spec, "Ha cambiado la selección")
    else:
        with path.open("x") as f:
            json.dump(spec, f, indent=1)
    for mode in spec:
        study(root, jobs, mode, args.cpu, args.summary)
