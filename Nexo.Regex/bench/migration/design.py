"""Dimensionado antes de la revisión independiente. El reloj no interviene en la selección."""
from collections import defaultdict
import json

import power


def reasons(r):
    items = r["reasons"].split()
    if r["median"] <= .95 and r["hi"] < 1:
        items.append("gain")
    return items


def scenario(row, label):
    flags = power.shifts(json.loads(row["ratios"]), label)
    directions = power.curves(flags)
    correct = {n: min(c[n][0] for c in directions) for n in (10, *power.GRID)}
    return dict(label=label, flags=flags, curves=directions, correct=correct,
                first80=next((n for n in power.GRID if correct[n] >= .80), None),
                first82=next((n for n in power.GRID if correct[n] >= power.GOAL), None))


def describe(r, arm, requested, n):
    label = arm["label"]
    flags = arm["flags"]
    v = {k: r[k] for k in ("group", "case", "metric", "A", "B")}
    assert len(flags) == 10
    ab_start = int(r["first"] == "BA")
    signs = "".join({-1: "-", 1: "+", 0: "0"}[s] for s in flags)
    v.update(scenario=label, requested=requested, reasons=" ".join(reasons(r)), signs=signs,
             first=r["first"], ab_positive=flags[ab_start::2].count(1), ba_positive=flags[1-ab_start::2].count(1),
             shifted_ties=flags.count(0), first80=arm.get("first80"), first82=arm.get("first82"),
             upper_bound=power.upper_bound_size(flags) if label != "null" else None,
             planned=n, simulation_n=n)
    for width in (1, 2, 4):
        for size, key in [(10, "10"), (200, "200"), (500, "500"), (n, "chosen")]:
            if width == 4:
                exact = power.four_rounds(flags, size) if key in ("10", "chosen") else (None,)*4
            else:
                exact = arm["curves"][width-1].get(size, (None,)*4)
            for kind, value in zip(("p", "both", "sign", "sign_both"), exact, strict=True):
                v[f"b{width}_{kind}{key}"] = value
        results = power.monte_carlo(flags, n, width)
        for kind, hits in zip(("directed", "both", "sign", "sign_both"), results, strict=True):
            title = f"mc{width}_{kind}"
            v[title + "_successes"] = hits
            for k, x in zip(["p", "se", "lo", "hi"], power.confidence(hits), strict=True):
                v[title + "_" + k] = x
    return v


def prepare(row):
    assert row["plan"] and row["n"] == 10
    arms = [scenario(row, key) for key in ("regression", "exclusion", "gain")]
    required = 3 if "gain" in reasons(row) else 2
    for n in (10, 200, 500):
        row["p" + str(n)] = min(a["correct"][n] for a in arms[:required])
    flags = power.shifts(json.loads(row["ratios"]), "null")
    row["null2_initial"] = power.curves(flags, 10)[1][10][1]
    row["null4_initial"] = power.four_rounds(flags, 10)[1]
    row["p4_initial"] = min(power.four_rounds(a["flags"], 10)[0] for a in arms[:required])
    issues = row["reasons"].split()
    for name, test in (("power", row["p10"] < .80), ("power4", row["p4_initial"] < .80),
                       ("null2", row["null2_initial"] > .05), ("null4", row["null4_initial"] > .05)):
        if test:
            issues.append(name)
    row["reasons"] = " ".join(issues)
    return row, arms, required


def choose(members):
    active = [(r, arms, k) for r, arms, k in members if reasons(r)]
    feasible = [a for r, arms, k in active for a in arms[:k] if a["first82"] is not None]
    if not feasible:
        return 20 if active else 10
    n = next((m for m in power.GRID if all(a["correct"][m] >= power.GOAL for a in feasible)), None)
    if n is None:
        raise ValueError("Revisar la malla común para LangArena")
    return n


def allocate(tables):
    # Una pareja de LangArena produce a la vez tiempo y memoria.
    groups = defaultdict(list)
    sensitivities = []
    for row in tables:
        row.update(p10=None, p200=None, p500=None, target=None, planned=None, fresh=False, unresolved="",
                   null2_initial=None, null4_initial=None, p4_initial=None, null_iid=None, null_blocks=None,
                   null_four=None, power_four=None, dependence="")
        if not row["plan"]:
            continue
        link = "arena" if row["case"].startswith("arena.") else row["metric"]
        groups[row["group"], row["case"], link, row["A"], row["B"]].append(prepare(row))
    for members in groups.values():
        n = choose(members)
        for r, arms, k in members:
            r["planned"] = n
            flags = power.shifts(json.loads(r["ratios"]), "null")
            limit = n if 0 in flags else power.CEILING
            null = dict(label="null", flags=flags, curves=power.curves(flags, limit))
            r["null_iid"], r["null_blocks"] = (c[n][1] for c in null["curves"])
            r["null_four"] = power.four_rounds(flags, n)[1]
            r["power_four"] = min(power.four_rounds(a["flags"], n)[0] for a in arms[:k])
            limitations = []
            for i, arm in enumerate(arms + [null]):
                requested = bool(reasons(r)) and i < k
                report = describe(r, arm, requested, n)
                sensitivities.append(report)
                if requested and arm["first82"] is None:
                    if arm["first80"] is not None or power.upper_bound_size(arm["flags"]) is not None:
                        raise ValueError(("Revisar el tamaño finito más allá de la malla", report))
                    limitations.append(arm["label"] + "-unidentified")
                elif requested and min(report["mc1_directed_lo"], report["mc2_directed_lo"]) < .80:
                    limitations.append(arm["label"] + "-simulation")
            r["target"] = n if reasons(r) and not limitations else None
            r["unresolved"] = " ".join(limitations)
            warnings = [w for w in ("null2", "null4", "power4") if w in reasons(r)]
            if r["null_blocks"] > .05:
                warnings.append("planned-null2")
            if r["null_four"] > .05:
                warnings.append("planned-null4")
            if r["power_four"] < .80:
                warnings.append("planned-power4")
            r["dependence"] = " ".join(warnings)
            if r["metric"] == "time" and not r["case"].startswith("arena."):
                r["fresh"] = bool(warnings)
    return sensitivities
