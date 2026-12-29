"""Conjuntos, rutas, intervalos y lotes definidos en la propuesta 0.1.0 §6."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import ceil, floor
from random import Random

SIZES = [(32, 32), (257, 129), (1920, 1080), (3840, 2160), (1, 4096), (4096, 1)]
NAMES = ["Sub", "Row", "Get", "Set", "Fill", "FillRect", "CopyWithin", "EditRows",
         "ToBuffer", "ExpandInto", "ToRgba8", "CopyFrom", "New", "FirstUse", "Adopt"]
DIGEST = {
    "correccion": (1296, "ea9c741f58c81e054c16fc097285c4e488e6c206d3698fde3d51289f3355a867"),
    "completo": (80, "1a019637f2c18d9371bddaad3ec7a9a022aa1079d081bfe7732af5c7c74e05c7"),
    "breve": (15, "4bd91ebc39060caa55bce0f601f2402ef48ef351929ad88fe0c4049af2667270"),
}
BRIEF = [0, 3, 2, 1, 3, 1, 3, 0, 1, 2, 1, 3, 0, 1, 2]
ENGINES = ("nexo", "rust", "go")
PHASES = ("tiempo", "comun", "paginas")
PILOT = [4**i for i in range(8)]
ROUNDS = 13


@dataclass(frozen=True, order=True)
class Job:
    j: int
    f: int
    t: int
    d: int
    a: int

    def __str__(self):
        return ",".join(map(str, (self.j, self.f, self.t, self.d, self.a)))

    @property
    def wh(self):
        return SIZES[self.t]

    @property
    def per_cycle(self):
        return 1024 if self.j in (0, 1, 2, 3, 14) else 2

    @property
    def area(self):
        w, h = self.wh
        if self.j == 5:
            return max(w // 2, 1) * max(h // 2, 1)
        if self.j == 6:
            return max(1, w - 1) * max(1, h - 1)
        return w * h if self.j in (4, 7, 8, 9, 10, 11, 13) else 0

    @property
    def active(self):
        return self.area * (4 if self.j in (9, 10) else self.f + 1)

    def shape(self, destination):
        if (destination and not 8 <= self.j <= 13) or (not destination and self.j in (12, 13)):
            return (0, 0, 0, 0)
        w, h = self.wh
        b = 4 if destination and self.j in (9, 10) else self.f + 1
        stride = w * b
        start = suffix = 0
        if self.d and (not destination or self.j in (9, 11)):
            start, suffix = (7, 13) if destination else (5, 11)
            stride += 3 - stride % 2 + (4 if destination else 0)
        return b, start, stride, start + (h - 1) * stride + w * b + suffix


@dataclass(frozen=True)
class Route:
    job: Job
    engine: str
    extra: bool = False

    @property
    def kind(self):
        if self.extra:
            return "C"
        j, f = self.job.j, self.job.f
        if self.engine == "nexo":
            return "L"
        if self.engine == "rust":
            return "C" if j in (1, 4, 5, 7) else "L"
        return "L" if f in (0, 3) and j in (0, 2, 3, 6, 8, 11, 12, 13) else "C"

    @property
    def label(self):
        return self.engine + ("_bytes" if self.extra else "")

    @property
    def key(self):
        return (str(self.job), self.label)

    def command(self, folder, phase, cycles, expected):
        return [str(folder / self.engine), phase, *str(self.job).split(","),
                str(int(self.extra)), str(cycles), str(expected)]


def jobs(profile):
    result = []
    for j, f, t, d, a in product(range(15), range(4), range(6), range(2), range(2)):
        if j >= 12 and d:
            continue
        if profile != "correccion":
            if j < 11 and t != (j + 2 * f) % 6:
                continue
            if j >= 12 and t != f:
                continue
            if d != (f + t) % 2 or a != (f // 2 + t // 2) % 2:
                continue
        if profile == "breve" and (f != BRIEF[j] or (j == 11 and t != 2)):
            continue
        result.append(Job(j, f, t, d, a))
    encoded = "".join(f"{job}\n" for job in result).encode("ascii")
    assert (len(result), sha256(encoded).hexdigest()) == DIGEST[profile]
    assert result == sorted(set(result))
    return result


def for_job(job):
    routes = [Route(job, engine) for engine in ENGINES]
    if job.j == 11 and job.f == 3:
        routes.extend(Route(job, engine, True) for engine in ENGINES)
    return routes


def routes(profile):
    out = [r for job in jobs(profile) for r in for_job(job)]
    assert len(set(out)) == len(out)
    if profile != "correccion":
        table = Counter((r.label, r.kind) for r in out)
        counts = [table[k, "L"] for k in ENGINES]
        targets = [80, 64, 26] if profile == "completo" else [15, 11, 4]
        assert counts == targets
        assert len(out) == (258 if profile == "completo" else 48)
    return out


def schedule(selected, series, round_index):
    ordered = [(r, phase) for r in selected for phase in PHASES]
    ordered += [(Route(Job(-1, 0, 0, 0, 0), engine), "vacio") for engine in ENGINES]
    seed = 7300 + 100 * series + round_index
    Random(seed).shuffle(ordered)
    return seed, ordered


def lot(tau, common=False):
    if tau <= 0:
        raise ValueError("Ningún intervalo positivo")
    n = floor(10_000_000 / tau) if common else ceil(20_000_000 / tau)
    return max(1, min(16384, n))


def calibrate(records):
    assert 1 <= len(records) <= len(PILOT)
    assert [cycles for cycles, _ in records] == PILOT[:len(records)]
    total = 0
    tau = Fraction(0)
    for cycles, elapsed in records:
        assert 0 <= elapsed and total < 100_000_000
        if elapsed:
            tau = Fraction(elapsed, cycles)
        total += elapsed
        if elapsed >= 3_000_000 or total >= 100_000_000:
            assert (cycles, elapsed) == records[-1]
    assert cycles == 16384 or elapsed >= 3_000_000 or total >= 100_000_000
    assert tau > 0
    return tau


def tests():
    assert set(jobs("breve")) < set(jobs("completo")) < set(jobs("correccion"))
    assert [lot(Fraction(1000 * n)) for n in [4, 40, 640]] == [5000, 500, 32]
    assert lot(Fraction(640000), True) == 15
    assert lot(Fraction(9000000), True) == 1
    assert lot(Fraction(1)) == 16384
    assert lot(Fraction(20000001)) == 1
    assert calibrate([(1, 0), (4, 3_000_000)]) == 750000
    for profile, count in (("completo", 10101), ("breve", 1911)):
        selected = routes(profile)
        for s, r in product(range(2), range(ROUNDS)):
            _, steps = schedule(selected, s, r)
            assert len(steps) == len(set(steps))
            assert ROUNDS * len(steps) == count
