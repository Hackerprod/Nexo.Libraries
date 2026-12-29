"""Calendario fijo, valores del oráculo y validación de cada muestra del complemento."""

import csv
from dataclasses import dataclass
from hashlib import sha256
from itertools import permutations, product
import json
from math import isfinite
from pathlib import Path
from random import Random
import sys

import instrument
from instrument import CORRECTION, baseline, require
from reference import cycle
from spec import ENGINES, Job, Route, jobs

JOBS = {
    Job(0, 0, 0, 0, 0): 1024,
    Job(6, 1, 2, 1, 1): 16,
    Job(9, 2, 1, 1, 1): 128,
    Job(11, 3, 2, 1, 0): 16,
    Job(13, 3, 3, 0, 0): 1,
    Job(14, 2, 2, 0, 0): 1024,
}
PLAN = "82d7c1d64bec05fda4383edba9656ebc3f1622286867b1d7a37735d5c12ba087"
MARKS = "ABPWESF"
WAIT_NS = 20_000_000
LIMIT_NS = 10_000_000_000
BUDGET_NS = 180_000_000_000
EXPECTED = ("cycles", "sum", "src_size", "src_cap", "dst_size", "dst_cap")
OUTPUT = ("cycles", "internal_ns", *EXPECTED[1:])
RAM = ("Rss", "Anonymous", "Swap")


@dataclass(frozen=True)
class Step:
    round: int
    route: Route
    factor: int

    @property
    def cycles(self):
        return JOBS[self.route.job] * self.factor

    def identity(self, index, cpu, matrix):
        job = self.route.job
        phase = "correccion" if self.round == 0 else "comun"
        argv = self.route.command(Path(".."), phase, self.cycles, cycle(job))
        row = matrix[self.route.key]
        expected = {"cycles": self.cycles, "sum": self.cycles * cycle(job)}
        expected.update({k: int(row[k]) for k in EXPECTED[2:]})
        if self.round == 0:
            expected["dumps"] = [row["src_sha256"], row["dst_sha256"]]
        return {
            "index": index, "round": self.round, "discard": self.round < 2, "phase": phase,
            "job": str(job), "engine": self.route.engine, "kind": self.route.kind,
            "block_seed": 8500 + self.round,
            "order_seed": 8400 + job.j if self.round >= 2 else None,
            "factor": self.factor, "operations": job.per_cycle * self.cycles,
            "active_bytes_per_op": job.active, "expected": expected,
            "argv": ["taskset", "-c", str(cpu), *argv],
        }


def schedule():
    orders = {}
    for job in JOBS:
        choices = list(product((1, 2), permutations(ENGINES)))
        Random(8400 + job.j).shuffle(choices)
        orders[job] = [(1, ENGINES), (2, ENGINES[::-1]), *choices]
    for r in range(14):
        ordered = list(JOBS)
        Random(8500 + r).shuffle(ordered)
        for job in ordered:
            factor, engines = orders[job][r]
            for engine in engines:
                yield Step(r, Route(job, engine), factor)


def manifest():
    baseline()
    require(set(JOBS) <= set(jobs("completo")), "Trabajo ajeno al perfil completo")
    rows = [f"{s.round},{s.route.job},{s.route.engine},{s.cycles}\n" for s in schedule()]
    encoded = "".join(rows).encode("ascii")
    require(len(rows) == 252 and sha256(encoded).hexdigest() == PLAN, "Plan distinto")
    return encoded


def correction():
    with CORRECTION.open() as file:
        matrix = {(r["job"], r["route"]): r for r in csv.DictReader(file)}
    for job, engine in product(JOBS, ENGINES):
        route = Route(job, engine)
        row = matrix[route.key]
        require(row["kind"] == route.kind, "Categoría distinta")
        require(int(row["cycles"]) == 2 and int(row["expected"]) == int(row["observed"])
                == 2 * cycle(job), "Suma distinta de la matriz")
        for name, dest in [("src", False), ("dst", True)]:
            require(int(row[name + "_size"]) == int(row[name + "_cap"]) == job.shape(dest)[3],
                    f"Extensión inesperada de {name}")
    return matrix


def integer(value, minimum=0):
    require(type(value) is int and value >= minimum, f"Entero inválido: {value!r}")
    return value


def equal(actual, expected, label):
    # JSON distingue bool, float e int incluso cuando Python los compara iguales.
    require(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True), label)


def check_result(row, *, before_dumps=False):
    equal(row["exit"], 0, "Estado de salida")
    require(row["stderr"] == "", "Salida de error inesperada")
    got = row["observed"]
    for key in OUTPUT:
        integer(got[key])
    expected = row["expected"].copy()
    if before_dumps:
        expected.pop("dumps", None)
    equal({k: v for k, v in got.items() if k != "internal_ns"}, expected,
          f"Suma, ciclos, extensión o volcados distintos: {row['index']}")
    expected_line = " ".join(str(got[k]) for k in OUTPUT) + "\n"
    equal(row["stdout"], expected_line, "Salida inesperada")


def span(row, start, end, clock="cpu"):
    signals = row["signals"]
    return signals[end][clock + "_in_ns"] - signals[start][clock + "_out_ns"]


def validate(row, identity, previous):
    equal({k: row[k] for k in identity}, identity, "Paso o argumentos distintos")
    check_result(row)
    require(len(row["load"]) == 3 and all(type(v) in (int, float) and isfinite(v) and v >= 0
                                         for v in row["load"]), "Carga inválida")
    for key in ("pid", "threads", "resolution_ns", "utc_ns"):
        integer(row[key], 1)
    equal(row["affinity"], [int(identity["argv"][2])], "Afinidad del hijo")
    start = integer(row["start_ns"], previous)
    end = integer(row["end_ns"], start + 1)
    require(end - start <= LIMIT_NS, "Plazo del hijo")
    require(list(row["signals"]) == list(MARKS), "Orden de señales")
    wall, cpu = start, 0
    for mark, signal in row["signals"].items():
        keys = {"wall_in_ns", "wall_out_ns", "ack_ns"}
        if mark != "A":
            keys.update(("cpu_in_ns", "cpu_out_ns", "KiB"))
        require(set(signal) == keys, f"Lecturas incorrectas en {mark}")
        wall = integer(signal["wall_in_ns"], wall)
        if mark != "A":
            cpu = integer(signal["cpu_in_ns"], cpu)
            cpu = integer(signal["cpu_out_ns"], cpu)
            memory = signal["KiB"]
            require(set(memory) == set(RAM), "Faltan contadores")
            rss, anon, _ = (integer(memory[k]) for k in RAM)
            require(0 < rss and anon <= rss, "RSS o memoria anónima inválidos")
        wall = integer(signal["wall_out_ns"], wall)
        delay = WAIT_NS if mark == "E" and row["round"] == 0 else 0
        wall = integer(signal["ack_ns"], wall + delay)
    require(wall <= end, "Último acuse fuera del hijo")
    require(span(row, "S", "F", "wall") >= row["observed"]["internal_ns"],
            "Intervalo interno fuera del tramo medido")
    return end


THREADS = {"GOMAXPROCS": "1", "OMP_NUM_THREADS": "1", "RAYON_NUM_THREADS": "1"}


def fingerprints():
    files = [*instrument.FIXED, *(instrument.HERE / name for name in
                                 ("instrument.py", "design.py", "run.py"))]
    return {str(p.relative_to(instrument.ROOT)): instrument.build.digest(p) for p in files}


def check_machine(data):
    instrument.validate(data["build"], baseline())
    equal(data["runner"], fingerprints(), "Cambió el instrumental")
    equal({k: data["env"][k] for k in THREADS}, THREADS, "Variables de concurrencia")
    require(data["env"]["GOGC"] is None and data["env"]["GOMEMLIMIT"] is None,
            "Usa la configuración normal de Go")
    require(data["platform"].startswith("Linux-") and "x86_64" in data["platform"],
            "El banco requiere Linux x86-64")
    integer(data["page_bytes"], 1)
    require(data["model"] and data["numpy"], "Metadatos incompletos")
    online = [integer(cpu) for cpu in data["available"]]
    require(online == sorted(set(online)), "Lista de CPU")
    cpu, coordinator = integer(data["cpu"]), integer(data["coordinator"])
    require(cpu in online and coordinator in online and cpu != coordinator, "Afinidad inválida")


if __name__ == "__main__":
    correction()
    sys.stdout.buffer.write(manifest())
