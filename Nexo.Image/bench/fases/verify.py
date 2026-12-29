"""Valida una serie, regenera sus tablas o contrasta dos ejecuciones independientes."""

import argparse
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

import analysis
import design
from design import equal, integer, require
import instrument

PUBLISHED = instrument.HERE / "results"
PUBLISHED_SHA = "79eb8de5ccaafa121aa8437583f31ec407d92d86eb1a17ae805b5129a74ed799"
ORIGINALS = ("manifest.csv", "environment.json", "status.json", "records.jsonl.gz")
TABLES = ("samples.csv", "statistics.csv", "routes.csv", "pairs.csv")


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "Clave repetida")
    return data


def validate_records(rows, status, cpu):
    equal(status["state"], "completo", "Serie incompleta")
    equal(status["completed"], 252, "Número de hijos")
    equal(status["child_limit_ns"], design.LIMIT_NS, "Plazo del hijo")
    equal(status["budget_ns"], design.BUDGET_NS, "Plazo de la serie")
    start = integer(status["start_ns"], 1)
    end = integer(status["end_ns"], start + 1)
    require(end - start <= design.BUDGET_NS, "Serie fuera del presupuesto")
    previous = start
    utc = integer(status["utc_ns"], 1)
    matrix = design.correction()
    for i, (step, row) in enumerate(zip(design.schedule(), rows, strict=True)):
        try:
            previous = design.validate(row, step.identity(i, cpu, matrix), previous)
            utc = integer(row["utc_ns"], utc)
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"Hijo {i}, {step}: {exc}") from exc
    require(previous <= end, "Hijo fuera del intervalo de la serie")


def read(folder, binaries=None):
    status = json.loads((folder / "status.json").read_text(), object_pairs_hook=unique)
    require(status["state"] == "completo", f"Serie incompleta: {status.get('reason')}")
    equal(status["manifest_sha256"], design.PLAN, "Huella del plan")
    require((folder / "manifest.csv").read_bytes() == design.manifest(), "Calendario alterado")
    env = (folder / "environment.json").read_bytes()
    equal(sha256(env).hexdigest(), status["environment_sha256"], "Huella del entorno")
    environment = json.loads(env, object_pairs_hook=unique)
    design.check_machine(environment)
    if binaries:
        equal(environment["build"], instrument.check(binaries), "Compilación distinta")
    raw = gzip.decompress((folder / "records.jsonl.gz").read_bytes())
    equal(sha256(raw).hexdigest(), status["records_sha256"], "Huella de los registros")
    require(raw.endswith(b"\n"), "Registro truncado")
    rows = [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]
    validate_records(rows, status, environment["cpu"])
    return rows, status


def display(value):
    if isinstance(value, Fraction):
        if value.denominator == 1:
            return str(value.numerator)
        number = Decimal(value.numerator) / Decimal(value.denominator)
        # Todo lo que procede de ns, operaciones, cuartiles y medianas es diádico.
        if value.denominator & (value.denominator - 1) == 0:
            return format(number, "f")
        return format(number, ".9f").rstrip("0").rstrip(".")
    return value


def csv_bytes(rows):
    stream = io.StringIO()
    fields = dict.fromkeys(k for row in rows for k in row)
    writer = csv.DictWriter(stream, fieldnames=list(fields), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: display(v) for k, v in row.items()})
    return stream.getvalue().encode()


def totals(rows, status, controls, pairs):
    measured = [r for r in rows if not r["discard"]]
    return {
        "duration_ns": status["end_ns"] - status["start_ns"],
        "max_child_ns": max(r["end_ns"] - r["start_ns"] for r in rows),
        "processes": len(rows), "discarded": len(rows) - len(measured),
        "measured": Counter(r["kind"] for r in measured),
        "operations": {e: sum(r["operations"] for r in measured if r["engine"] == e)
                       for e in design.ENGINES},
        "signals": sum(len(r["signals"]) for r in rows),
        "cpu_readings": sum(k in ("cpu_in_ns", "cpu_out_ns") for r in rows
                            for s in r["signals"].values() for k in s),
        "memory_readings": sum("KiB" in s for r in rows for s in r["signals"].values()),
        "dump_pairs": sum("dumps" in r["observed"] for r in rows),
        "dump_bytes": sum(r["observed"]["src_size"] + r["observed"]["dst_size"]
                          for r in rows if "dumps" in r["observed"]),
        "cpu_uncertain": sum(bool(c["cpu_flags"]) for c in controls),
        "ram_uncertain": sum(bool(c["ram_flags"]) for c in controls),
        "cpu_flags": Counter(f for c in controls for f in c["cpu_flags"].split("|") if f),
        "ram_flags": Counter(f for c in controls for f in c["ram_flags"].split("|") if f),
        "signs_per_scale": {m: Counter(r["sign"] for r in pairs if r["metric"] == m)
                            for m in analysis.METRICS},
    }


def tables(rows, status):
    data = analysis.analyze(rows)
    result = {name: csv_bytes(table) for name, table in zip(TABLES, data, strict=True)}
    report = totals(rows, status, *data[2:])
    result["totals.json"] = (json.dumps(report, indent=2) + "\n").encode()
    return result, data[3]


def verify(folder, generate=False, binaries=None):
    rows, status = read(folder, binaries)
    result, pairs = tables(rows, status)
    files = {name: (folder / name).read_bytes() for name in ORIGINALS}
    files.update(result)
    result["SHA256SUMS"] = "".join(
        f"{sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files)).encode()
    if folder.resolve() == PUBLISHED:
        equal(sha256(result["SHA256SUMS"]).hexdigest(), PUBLISHED_SHA, "Serie publicada distinta")
    for name, data in result.items():
        path = folder / name
        if generate and not path.exists():
            path.write_bytes(data)
        require(path.read_bytes() == data, f"No coincide {path}")
    return rows, pairs


def contrast(first, second):
    rows_a, pairs_a = first
    rows_b, pairs_b = second
    # Dos copias de un registro no constituyen una réplica.
    require(all(a["signals"] != b["signals"]
                for a, b in zip(rows_a, rows_b, strict=True)), "Las series comparten muestras")
    return list(analysis.comparison(pairs_a, pairs_b))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("serie", type=Path, nargs="?", default=PUBLISHED)
    parser.add_argument("--bin", type=Path, help="Contrasta los ejecutables de la primera serie")
    parser.add_argument("--generar", action="store_true", help="Escribe solo las tablas ausentes")
    parser.add_argument("--comparar", type=Path, help="Valida otra serie y emite los 27 contrastes")
    args = parser.parse_args()
    result = verify(args.serie, args.generar, args.bin)
    if args.comparar:
        sys.stdout.buffer.write(csv_bytes(contrast(result, verify(args.comparar))))
    else:
        print("252 hijos, 216 muestras medidas, 36 grupos y 54 filas de contrastes entre ambas escalas verificados.")
