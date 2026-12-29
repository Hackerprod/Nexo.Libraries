"""Manifiesto determinista, lotes y verificación estricta de cada hijo."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
from statistics import median, quantiles

from reference import cycle
from spec import DIGEST, NAMES, ROUNDS, calibrate, for_job, jobs, lot, routes, schedule, tests


@dataclass(frozen=True)
class Step:
    profile: str
    route: object
    phase: str
    series: int
    round: int
    seed: int
    order: int

    @property
    def identity(self):
        return {"profile": self.profile, "job": str(self.route.job), "route": self.route.label,
                "kind": "C" if self.phase == "vacio" else self.route.kind,
                "phase": self.phase, "series": self.series, "round": self.round,
                "seed": self.seed, "order": self.order, "timeout_s": 10}

    @property
    def exclude(self):
        if self.phase == "piloto":
            return "calibración"
        if self.round < 2:
            return "descarte"
        return ""

    def count(self, counts):
        if self.phase in ("piloto", "paginas", "vacio"):
            return 0
        return counts[(*self.route.key, self.phase)]

    def values(self, counts, batches):
        assert len(batches) >= 1
        if self.phase == "piloto":
            calibrate([(r[0], r[1]) for r in batches])
        else:
            assert len(batches) == 1 and batches[0][0] == self.count(counts)
        job = self.route.job
        src_bytes, dst_bytes = (0, 0) if self.phase == "vacio" else (
            job.shape(False)[-1], job.shape(True)[-1])
        unit = cycle(job) if self.phase not in ("vacio", "paginas") else 0
        for batch in batches:
            assert len(batch) == 7 and all(type(x) is int and x >= 0 for x in batch)
            n, elapsed, observed, sn, sc, dn, dc = batch
            assert observed == unit * n
            assert sn == src_bytes <= sc and dn == dst_bytes <= dc
        n = sum(row[0] for row in batches)
        ops = job.per_cycle * n
        return {**self.identity, "cycles": n, "operations": ops, "active_bytes": ops * job.active,
                "src_bytes": sn, "src_cap": sc, "dst_bytes": dn, "dst_cap": dc,
                "sum_expected": unit * n, "sum_actual": sum(row[2] for row in batches),
                "elapsed_ns": sum(row[1] for row in batches), "exclude": self.exclude}


def pilot_steps(profile):
    return [Step(profile, r, "piloto", -1, -1, -1, i) for i, r in enumerate(routes(profile))]


def steps(profile, series):
    selected = routes(profile)
    for index in range(ROUNDS):
        seed, ordered = schedule(selected, series, index)
        for i, (route, phase) in enumerate(ordered):
            yield Step(profile, route, phase, series, index, seed, i)


def manifest(profile):
    tests()
    selected = routes(profile)
    records = []
    for route in selected:
        job = route.job
        records.append({"id": str(job), "operation": NAMES[job.j], "route": route.label,
                        "kind": route.kind, "shape": job.wh, "src": job.shape(False),
                        "dst": job.shape(True), "ops_cycle": job.per_cycle,
                        "active_op": job.active, "sum_cycle": cycle(job),
                        "comparison": any(r.kind == "L" for r in for_job(job) if r.engine != "nexo")})
    rounds = []
    for series in range(2):
        ordered = list(steps(profile, series))
        for index in range(ROUNDS):
            seq = [s for s in ordered if s.round == index]
            text = "".join(f"{s.route.job},{s.route.label},{s.phase}\n" for s in seq)
            rounds.append({"series": series, "round": index, "seed": seq[0].seed,
                           "excluded": index < 2, "processes": len(seq),
                           "sha256": sha256(text.encode("ascii")).hexdigest()})
    total = ROUNDS * (3 * len(selected) + 3)
    result = {"profile": profile, "jobs": len(jobs(profile)), "jobs_sha256": DIGEST[profile][1],
              "routes": records, "pilot_processes": len(selected), "series_processes": total,
              "max_processes": len(selected) + 2 * total, "rounds": rounds,
              "phases": ["tiempo", "comun", "paginas"], "empty_controls": ["nexo", "rust", "go"]}
    return json.loads(json.dumps(result))


def allocations(profile, pilots):
    selected = routes(profile)
    assert len(pilots) == len(selected)
    tau = {}
    for route, row in zip(selected, pilots, strict=True):
        assert (row["job"], row["route"]) == route.key
        tau[route] = calibrate([(b[0], b[1]) for b in row["batches"]])
    counts = {}
    for job in jobs(profile):
        group = for_job(job)
        common = lot(max(tau[r] for r in group), True)
        for route in group:
            counts[(*route.key, "tiempo")] = lot(tau[route])
            counts[(*route.key, "comun")] = common
    return counts


def descriptive(values):
    """Presentación de las estadísticas en las unidades y precisión del CSV original."""
    assert len(values) == 11
    center = median(values)
    low, _, high = quantiles(values, n=4, method="inclusive")
    mad = median(abs(v - center) for v in values)
    return center, low, high, 100 * mad / center if center else None


def stats(values):
    """MAD exacta para la decisión. El protocolo siempre entrega enteros sin normalizar."""
    # Admite consultar también una serie ya dividida. Recuperar una fracción desde
    # un float es aproximado y solo se usa en esa consulta externa. El denominador
    # máximo es 16.384 ciclos de 1.024 operaciones.
    samples = [Fraction(v).limit_denominator(16384 * 1024) if type(v) is float else v
               for v in values]
    assert len(samples) == 11
    center = median(samples)
    low, _, high = quantiles(samples, n=4, method="inclusive")
    mad = median(abs(v - center) for v in samples)
    return center, low, high, Fraction(100 * mad, center) if center else None


def noisy(summary):
    return summary[3] is None or summary[3] > 5


def grouped(records):
    groups = defaultdict(list)
    for row in records:
        if row["exclude"] == "":
            groups[row["job"], row["route"], row["phase"]].append(row)
    return groups


def repeat(records):
    flags = []
    for key, rows in grouped(records).items():
        if key[-1] == "tiempo":
            # El denominador positivo es constante. Se cancela en MAD/mediana.
            assert len({r["operations"] for r in rows}) == 1 and rows[0]["operations"] > 0
            fields = {"ns_op": [r["elapsed_ns"] for r in rows]}
        else:
            fields = {field: [r[field] for r in rows] for field in ("cpu_us", "rss_KiB")}
        for name, values in fields.items():
            if noisy(stats(values)):
                flags.append([*key, name])
    return flags


def utc(text):
    assert type(text) is str
    stamp = datetime.fromisoformat(text)
    assert stamp.utcoffset() is not None and stamp.utcoffset().total_seconds() == 0
    return stamp


def validate(step, counts, record):
    values = step.values(counts, record["batches"])
    assert all(type(record[k]) is type(v) and record[k] == v for k, v in values.items()), (step, record)
    assert record["status"] == 0 and record["timeout"] == 0
    assert record["cpu_us"] == record["user_us"] + record["system_us"]
    for key in ("user_us", "system_us", "cpu_us", "rss_KiB", "wall_ns", "status", "timeout"):
        assert type(record[key]) is int and record[key] >= 0
    # El intervalo exterior incluye el lanzamiento, todos los lotes internos y la espera.
    assert record["wall_ns"] > 0 and record["wall_ns"] >= record["elapsed_ns"]
    utc(record["utc"])


def validate_all(records, profile):
    pilot = pilot_steps(profile)
    for i, step in enumerate(pilot):
        validate(step, {}, records[i])
    counts = allocations(profile, records[:len(pilot)])
    start = len(pilot)
    series = []
    for s in range(2):
        plan = list(steps(profile, s))
        rows = records[start:start + len(plan)]
        for step, record in zip(plan, rows, strict=True):
            validate(step, counts, record)
        series.append(rows)
        start += len(plan)
        if not repeat(rows):
            break
    assert len(records) == start
    return counts, series
