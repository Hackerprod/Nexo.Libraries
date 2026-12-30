"""Sensibilidad posterior de D. Este módulo solo se importa fuera de las ventanas de medida."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
import math
from statistics import median

import numpy as np

import power
import verify_confirmation as v2

LIMIT = Fraction(21, 20)
LOWER = Fraction(19, 20)
CHUNK = 512
SIM = power.SIMULATIONS
SEED = power.SEED
MODEL = dict(seed=SEED, simulations=SIM, chunk=CHUNK, numpy="2.3.5", generator="PCG64",
             positions=[410, 15975], order="length,phase,position", phase=["AB", "BA"])


def runtime():
    assert np.__version__ == MODEL["numpy"] and SIM == 16384 and SEED == 20261231
    assert SIM % CHUNK == 0 and MODEL["positions"] == [math.ceil(SIM*p/40) for p in (1, 39)]


def exact(row):
    return {k: Fraction(v) for k, v in json.loads(row["exact"]).items()}


def limits(interval):
    lo, hi = interval
    assert lo <= hi
    return tuple("below" if hi < x else "above" if lo > x else "contains" for x in (1, LIMIT))


def interval_disagrees(baseline, test):
    return limits(baseline) != limits(test)


def strong_gain(row):
    r = exact(row)
    return r["median"] <= LOWER and max(r["hi"], r["ab"], r["ba"]) < 1


def disagree(first, second):
    a, b = exact(first), exact(second)
    changed = []
    for k in ("median", "ab", "ba"):
        if limits((a[k], a[k])) != limits((b[k], b[k])):
            changed.append(k)
    if interval_disagrees((a["lo"], a["hi"]), (b["lo"], b["hi"])):
        changed.append("interval")
    if strong_gain(first) != strong_gain(second):
        changed.append("gain")
    return changed


def alarm(label, requested, lo, hi):
    return lo > .05 if label == "null" else requested and hi < .80


def estimate(label, requested, hits):
    p, se, lo, hi = power.confidence(int(hits))
    return dict(hits=int(hits), estimate=p, se=se, lo=lo, hi=hi,
                alert=alarm(label, requested, lo, hi))


def v2_sensitivity(result, gain):
    """Conservar los 4 escenarios y contrastar los dos anchos contra el verificador V2."""
    expected = v2.dependence(result, gain)
    ratios = json.loads(result["ratios"])
    rows = {}
    for label in power.DELTAS:
        requested = label != "gain" or gain
        flags = power.shifts(ratios, label)
        entry = dict(requested=requested, ties=flags.count(0))
        for width in (2, 4):
            hits = power.monte_carlo(flags, len(flags), width)[int(label == "null")]
            info = estimate(label, requested, hits)
            if requested:
                key = f"post_{label}_{width}"
                assert expected[key] == info["estimate"]
                assert (key in expected["post_doubt"].split()) == info["alert"]
            entry[str(width)] = info
        rows[label] = entry
    return expected, rows


def strata(sizes, turns):
    result = defaultdict(list)
    offset = 0
    for size in sizes:
        assert size in (1, 2, 4)
        result[size, turns[offset]].append(offset)
        offset += size
    assert offset == len(turns)
    assert all(a != b for a, b in zip(turns, turns[1:])) and set(turns) == {"AB", "BA"}
    return {key: np.array(result[key], dtype=np.int32) for key in sorted(result)}


def positions(rows, sizes, capacity, sides):
    """Medianas por posición dentro de cada orden, solo en bloques de capacidad completa."""
    if capacity == 1:
        return dict(applicable=False, alert=False)
    a, b = sides
    data = defaultdict(list)
    start = 0
    for size in sizes:
        if size == capacity:
            for j in range(size):
                r = rows[start+j]
                data["AB" if list(r) == sides else "BA", j].append(r)
        start += size
    details, factors = [], {}
    for phase in ("AB", "BA"):
        values = []
        for j in range(capacity):
            chosen = data[phase, j]
            if not chosen:
                return dict(applicable=True, insufficient=True, alert=True, cells=details)
            ratio = median(Fraction(r[b], r[a]) for r in chosen)
            times = {s: str(median(r[s] for r in chosen)) for s in sides}
            details.append(dict(order=phase, position=j, n=len(chosen), ratio=str(ratio), times=times))
            values.append(ratio)
        factors[phase] = max(values)/min(values)
    return dict(applicable=True, insufficient=False, cells=details,
                factors={k: str(v) for k, v in factors.items()}, alert=max(factors.values()) >= LIMIT)


def resample(rng, groups, n, replace):
    """Procesos enteros con reemplazo, o permutación independiente en cada posición útil."""
    ix = np.empty((CHUNK, n), dtype=np.int32)
    for (length, _), offsets in groups.items():
        shape = (CHUNK, len(offsets))
        if replace:
            choices = rng.integers(len(offsets), size=shape, dtype=np.int32)
            for j in range(length):
                ix[:, offsets+j] = offsets[choices]+j
        else:
            for j in range(length):
                values = np.broadcast_to(offsets+j, shape)
                ix[:, offsets+j] = rng.permuted(values, axis=1)
    return ix


def empirical(ranks, values):
    """Cuantiles por puesto, con medianas centrales racionales incluso si hay empates."""
    masses = Counter()
    for (left, right), count in ranks.items():
        masses[(values[left]+values[right])/2] += count
    assert sum(masses.values()) == SIM
    positions = MODEL["positions"]
    result, used = [], 0
    for value, count in sorted(masses.items()):
        used += count
        while len(result) < len(positions) and used >= positions[len(result)]:
            result.append(value)
    assert len(result) == 2
    return tuple(result)


def bootstrap(groups, ratios, reference, gain):
    rng = np.random.Generator(np.random.PCG64(SEED))
    n = len(ratios)
    assert n % 2 == 0
    threshold = n - power.rank(n)[0]
    flags = {name: np.array(power.shifts(ratios, name), dtype=np.int8) for name in power.DELTAS}
    ordered = sorted(set(ratios))
    ranks = {x: i for i, x in enumerate(ordered)}
    ordered_ids = np.array([ranks[r] for r in ratios], dtype=np.int32)
    events, medians = Counter(), Counter()
    mid = n//2
    for _ in range(SIM//CHUNK):
        ix = resample(rng, groups, n, True)
        for name, signs in flags.items():
            v = signs[ix]
            hit = np.count_nonzero(v > 0, axis=1) > threshold
            if name == "null":
                hit |= np.count_nonzero(v < 0, axis=1) > threshold
            events[name] += int(hit.sum())
        central = np.partition(ordered_ids[ix], (mid-1, mid), axis=1)[:, mid-1:mid+1]
        medians.update(map(tuple, central.tolist()))
    observed = {}
    for name in power.DELTAS:
        requested = name != "gain" or gain
        observed[name] = dict(requested=requested, ties=int(np.sum(flags[name] == 0)),
                              **estimate(name, requested, events[name]))
    lo, hi = empirical(medians, ordered)
    expected = reference["lo"], reference["hi"]
    return dict(models=observed, lo=str(lo), hi=str(hi), signs=list(limits(expected)),
                processes=list(limits((lo, hi))), disagree=interval_disagrees(expected, (lo, hi)))


def autocorrelation(rows, delays):
    """Fórmula del NIST. Una serie constante aporta NaN, nunca una correlación cero."""
    rows = np.ascontiguousarray(rows, dtype=np.float64)
    diff = rows - rows.mean(axis=1, keepdims=True)
    den = (diff*diff).sum(axis=1)
    ok = (np.ptp(rows, axis=1) > 0) & (den > 0)
    result = np.full((len(rows), len(delays)), np.nan)
    for i, k in enumerate(delays):
        assert 0 < k < rows.shape[1]
        numerator = (diff[:, :-k]*diff[:, k:]).sum(axis=1)
        np.divide(numerator, den, out=result[:, i], where=ok)
    return result


def lag_terms(residuals, sizes):
    blocks = np.empty((len(residuals), len(sizes)), dtype=np.float64)
    widths = np.array(sizes)
    starts = np.cumsum(widths)-widths
    for length in sorted(set(sizes)):
        keep = widths == length
        ix = starts[keep, None]+np.arange(length)
        blocks[:, keep] = np.median(residuals[:, ix], axis=2)
    return np.column_stack((autocorrelation(residuals, (1, 2, 3, 4)), autocorrelation(blocks, (1,))))


def permutation_alert(hits):
    return 20*(hits+1) <= SIM+1


def dependence(groups, sizes, ratios, turns):
    rng = np.random.Generator(np.random.PCG64(SEED))
    values = [math.log(x) for x in ratios]
    centers = {p: median(v for v, t in zip(values, turns, strict=True) if t == p) for p in ("AB", "BA")}
    residuals = np.array([v-centers[t] for v, t in zip(values, turns, strict=True)])
    terms = lag_terms(residuals[None, :], sizes)[0]
    complete = bool(np.all(np.isfinite(terms)))
    largest = float(np.abs(terms).max()) if complete else None
    hits = invalid = 0
    for _ in range(SIM//CHUNK):
        ix = resample(rng, groups, len(ratios), False)
        maxima = np.abs(lag_terms(residuals[ix], sizes)).max(axis=1)
        invalid += int(np.count_nonzero(~np.isfinite(maxima)))
        if complete:
            hits += int(np.sum(maxima >= largest))
    insufficient = not complete or invalid > 0
    return dict(medians=centers, terms=[float(t) if np.isfinite(t) else None for t in terms],
                maximum=largest, hits=None if insufficient else hits,
                p=None if insufficient else (hits+1)/(SIM+1), invalid=invalid, insufficient=insufficient,
                alert=insufficient or permutation_alert(hits))


def diagnostics(rows, item, expected, gain):
    runtime()
    sides = item["spec"]["sides"]
    a, b = sides
    ratios = [Fraction(r[b], r[a]) for r in rows]
    turns = ["AB" if list(r) == sides else "BA" for r in rows]
    sizes = item["sizes"]
    groups = strata(sizes, turns)
    summary = [dict(length=s, first=phase, blocks=len(offsets), singleton=len(offsets) == 1)
               for (s, phase), offsets in groups.items()]
    assert [float(r) for r in ratios] == json.loads(expected["ratios"])
    boot = bootstrap(groups, ratios, exact(expected), gain)
    pos = positions(rows, sizes, item["capacity"], sides)
    lags = dependence(groups, sizes, ratios, turns)
    return dict(strata=summary, bootstrap=boot, position=pos, lags=lags)


def signals(post, extra):
    flags = post["post_doubt"].split()
    if extra:
        boot = extra["bootstrap"]
        flags.extend("process_"+k for k, v in boot["models"].items() if v["alert"])
        if boot["disagree"]:
            flags.append("process_interval")
        if extra["position"]["alert"]:
            flags.append("position")
        if extra["lags"]["alert"]:
            flags.append("incomplete" if extra["lags"]["insufficient"] else "lags")
    return flags


def power_only(flags):
    names = ("regression", "exclusion", "gain")
    possible = {"process_"+name for name in names}
    possible.update(f"post_{name}_{width}" for name in names for width in (2, 4))
    return bool(flags) and set(flags) <= possible
