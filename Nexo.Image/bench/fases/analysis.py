"""Estadísticos y decisiones descriptivas. Las comparaciones usan fracciones exactas."""

from collections import defaultdict
from fractions import Fraction as F
from statistics import median, quantiles

from design import JOBS, MARKS, RAM, require, span
from spec import ENGINES, Route

COPY_BYTES = 16_599_626
METRICS = ("cpu_ns_op", "WP_KiB", "FS_KiB")


def stats(values):
    values = list(map(F, values))
    require(len(values) == 6, "Se esperan seis observaciones")
    q1, center, q3 = quantiles(values, n=4, method="inclusive")
    return {"q1": q1, "median": center, "q3": q3,
            "mad": median(abs(x - center) for x in values)}


def relative(s):
    return 100 * s["mad"] / s["median"] if s["median"] else None


def ratio(high, low):
    return F(high, low) if low else None


def cpu_flags(values, wait, scaling):
    flags = []
    if 4 * wait["cpu_ES_ns"] >= wait["wall_ES_ns"]:
        flags.append("reloj")
    if any(v["cpu_SF_ns"] == 0 for v in values):
        flags.append("cero")
    for key, label in [("cpu_ES_ns", "vacio"), ("resolution_ns", "resolucion")]:
        if any(20 * v[key] >= v["cpu_SF_ns"] for v in values):
            flags.append(label)
    s = stats(v["cpu_SF_ns"] for v in values)
    if 20 * s["mad"] > s["median"]:
        flags.append("dispersion")
    if scaling is None or not F(5, 4) <= scaling <= 3:
        flags.append("escala")
    return "|".join(flags)


def ram_flags(swapped, copy_kib):
    flags = []
    if swapped:
        flags.append("swap")
    if 10 * abs(copy_kib * 1024 - COPY_BYTES) > COPY_BYTES:
        flags.append("preparacion")
    return "|".join(flags)


def memory_margin(values):
    return max(64, *(abs(v["SE_KiB"]) for v in values))


def change(value, margin):
    if abs(value) <= margin:
        return "base"
    return "aumento" if value > 0 else "descenso"


def readings(row):
    values = {"resolution_ns": row["resolution_ns"],
              "internal_ns": row["observed"]["internal_ns"]}
    # En X→Y la llegada de Y se refiere a la salida de X, incluso en E→S.
    for a, b in zip(MARKS[1:], MARKS[2:]):
        for clock in ("cpu", "wall"):
            values[f"{clock}_{a}{b}_ns"] = span(row, a, b, clock)
    values["cpu_ns_op"] = F(values["cpu_SF_ns"], row["operations"])
    for mark in MARKS[1:]:
        for key in RAM:
            values[f"{key}_{mark}_KiB"] = row["signals"][mark]["KiB"][key]
    for a, b in ("PB", "WP", "SE", "FS"):
        values[f"{a}{b}_KiB"] = values[f"Anonymous_{a}_KiB"] - values[f"Anonymous_{b}_KiB"]
    return values


def pair_counts(diffs, margin, valid):
    below = sum(x < -margin for x in diffs)
    above = sum(x > margin for x in diffs)
    decision = "inconcluyente"
    if valid and max(below, above) >= 5:
        decision = "negativo" if below >= 5 else "positivo"
    return {
        "negative": sum(x < 0 for x in diffs), "zero": diffs.count(0),
        "positive": sum(x > 0 for x in diffs), "margin": margin,
        "below": below, "inside": 6 - below - above, "above": above,
        "valid": int(valid), "sign": decision,
    }


def reproduced(results):
    require(len(results) == 4, "Faltan escalas o series")
    if all(r["valid"] and r["below"] >= 5 for r in results):
        return "negativo"
    if all(r["valid"] and r["above"] >= 5 for r in results):
        return "positivo"
    return "inconcluyente"


def pair_table(groups, controls):
    for job in JOBS:
        for external in ENGINES[1:]:
            if Route(job, external).kind != "L":
                continue
            for metric in METRICS:
                for factor in (1, 2):
                    left, right = [(str(job), e, factor) for e in ("nexo", external)]
                    a, b = controls[left], controls[right]
                    x, y = groups[left], groups[right]
                    require(list(x) == list(y), "El bloque no comparte rondas")
                    diffs = [x[r][metric] - y[r][metric] for r in x]
                    if metric == "cpu_ns_op":
                        margin = 0
                        valid = not (a["cpu_flags"] or b["cpu_flags"])
                    else:
                        margin = a["margin_KiB"] + b["margin_KiB"]
                        valid = not (a["ram_flags"] or b["ram_flags"])
                    yield {
                        "job": str(job), "external": external, "metric": metric, "factor": factor,
                        "rounds": " ".join(map(str, x)),
                        **{f"d{i}": diff for i, diff in enumerate(diffs, 1)},
                        **stats(diffs), **pair_counts(diffs, margin, valid),
                    }


def comparison(first, second):
    def index(rows):
        return {(r["job"], r["external"], r["metric"], r["factor"]): r for r in rows}

    a, b = index(first), index(second)
    require(len(first) == len(second) == len(a) == 54 and a.keys() == b.keys(),
            "Contrastes distintos")
    for job, external, metric, factor in a:
        if factor != 1:
            continue
        identity = (job, external, metric)
        results = [t[(*identity, k)] for t in (a, b) for k in (1, 2)]
        yield {"job": job, "external": external, "metric": metric,
               **dict(zip(("a_n", "a_2n", "b_n", "b_2n"), (r["sign"] for r in results))),
               "reproduced": reproduced(results)}


def analyze(records):
    groups = defaultdict(dict)
    waiting = {}
    swapped = set()
    samples = []
    for row in records:
        key = row["job"], row["engine"], row["factor"]
        values = readings(row)
        if row["round"] == 0:
            waiting[key[:2]] = values
        if any(values[f"Swap_{k}_KiB"] for k in MARKS[1:]):
            swapped.add(key[:2])
        if not row["discard"]:
            groups[key][row["round"]] = values
        identity = {k: row[k] for k in ("index", "round", "discard", "job", "engine",
                                        "kind", "factor", "operations")}
        samples.append({**identity, "cycles": row["observed"]["cycles"], **values})

    statistics = {}
    for key, group in groups.items():
        fields = next(iter(group.values())).keys()
        statistics[key] = {k: stats(v[k] for v in group.values()) for k in fields}

    controls, distributions = {}, []
    copy = next(str(job) for job in JOBS if job.j == 11)
    for job in JOBS:
        for engine in ENGINES:
            route = Route(job, engine)
            low, high = [statistics[(*route.key, f)]["cpu_SF_ns"]["median"] for f in (1, 2)]
            scaling = ratio(high, low)
            for factor in (1, 2):
                key = (*route.key, factor)
                group, s = groups[key], statistics[key]
                margin = memory_margin(group.values())
                prepared = statistics[copy, engine, factor]["PB_KiB"]["median"]
                flags = cpu_flags(group.values(), waiting[route.key], scaling)
                identity = {"job": str(job), "engine": engine, "kind": route.kind,
                            "factor": factor, "cycles": JOBS[job] * factor,
                            "operations": JOBS[job] * factor * job.per_cycle}
                controls[key] = {
                    **identity, "cpu_median_ns": s["cpu_SF_ns"]["median"],
                    "cpu_median_ns_op": s["cpu_ns_op"]["median"],
                    "cpu_mad_pct": relative(s["cpu_SF_ns"]), "cpu_scale_2n_n": scaling,
                    "cpu_flags": flags, "copy_PB_KiB": prepared, "margin_KiB": margin,
                    "ram_flags": ram_flags(route.key in swapped, prepared),
                }
                for field, values in s.items():
                    if field in ("PB_KiB", "WP_KiB", "FS_KiB"):
                        mid = values["median"]
                        controls[key][field] = mid
                        controls[key][field + "_change"] = change(mid, margin)
                    distributions.append({
                        **identity, "metric": field, "rounds": " ".join(map(str, group)),
                        **{f"x{i}": v[field] for i, v in enumerate(group.values(), 1)},
                        **values, "mad_pct": relative(values) if field.startswith("cpu_") else None,
                    })
    for row in samples:
        if not row["discard"]:
            control = controls[row["job"], row["engine"], row["factor"]]
            for field in ("PB_KiB", "WP_KiB", "FS_KiB"):
                row[field + "_change"] = change(row[field], control["margin_KiB"])
    return samples, distributions, list(controls.values()), list(pair_table(groups, controls))
