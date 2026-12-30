"""Auditoría independiente del piloto y sus 344 series, sin importar la reducción del banco.

Ejecutar desde Nexo.Regex con las aserciones de Python activas.
"""
from collections import Counter, defaultdict
import csv
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
import json
from math import comb, isclose, sqrt
from pathlib import Path
from statistics import median
import subprocess

ROOT = Path("docs/evidencia-migracion")
C = ROOT / "compiladores"
SCHEDULE = ROOT / "controlador-confirmacion"
REFERENCE = "142e0be56c4ead06e9ec0c28fc455f3c37dfa58b"
CALENDAR = "81a2983a28e287b1ebea4a3d2c70a183940c36eaf3deecc476dd90c6239313cd"
PILOT = "c994fb5097ae3325a56a32879d06af1ed4b0caf070059e72cb5af52b82f930f3"
COUNTS = [33089, 26000, 11885, 204, 12876, 13000, 17334, 39000, 17334, 17334, 6933, 3962, 4335]
BOUND = F(21, 20)
MODEL = {"regression": BOUND, "exclusion": 1/BOUND, "gain": F(19, 20), "null": 1}
TOOLS = Path("bench/migration")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def history(folder):
    index = folder / "sha256.json"
    actual = {str(p.relative_to(folder)): digest(p) for p in folder.rglob("*")
              if p.is_file() and p != index}
    assert actual == load(index)
    return len(actual)


def records(section):
    data = []
    for i, line in enumerate((C / section / "raw.jsonl").read_bytes().splitlines()):
        wrapper = json.loads(line)
        row = wrapper["series"]
        assert sha256(json.dumps(row, separators=(",", ":")).encode()).hexdigest() == wrapper["sha256"]
        assert row["index"] == i and row["status"] == "ok"
        assert row["start_ns"] < row["end_ns"] and row["spec"]["n"] == 10
        if i:
            assert data[-1]["end_ns"] <= row["start_ns"]
        data.append(row)
    return data


def check_arena(case, observed):
    log = case == "arena.log"
    assert observed["case"] == case[6:] and observed["mode"] == "run"
    assert observed["values"] == (COUNTS*12 if log else [4199375]*60)
    assert observed["selected"] == (203286 if log else 150001)
    assert observed["warmup"] == (2 if log else 10)
    assert observed["runs"] == (10 if log else 50)
    assert observed["checksum"] == (2439432 if log else 3554506535)
    assert observed["input_bytes"] == (7152839 if log else 6011872)
    if not log:
        assert observed["djb2"] == 3302544035
    for name, h in observed["sha256"].items():
        assert h == load(C / "inputs.json")["data/original." + name][1]


def batch(job, row, expected, rss=False):
    assert len(row) == 5 + rss and all(type(v) is int for v in row)
    n, ns, *parts = row
    assert n == expected and ns > 0
    x, y, z = (int(job["expected_" + suffix]) for suffix in "abc")
    assert parts[:3] == [n*x, y, z] if job["op"] == "compile" else parts[:3] == [n*x, n*y, n*z]
    if rss:
        assert parts[-1] > 0
    return ns


def check_pilot(series, storage):
    jobs = {}
    for section, count in (("operations", 215), ("primitives", 28)):
        source = rows(Path("bench/results") / section / "cases.csv")
        assert len(source) == count
        jobs.update({r["case"]: r for r in source})
    assert len(jobs) == 243
    totals, paired = Counter(), {}
    for entry in series+storage:
        i = entry["index"]
        spec = entry["spec"]
        case = spec["case"]
        times, memory = [], []
        if isinstance(case, list):
            group = "storage"
            sides = ["old", "new"]
            memory = entry["memory"]
            kind, n, mode = case
            case = ".".join(map(str, case))
            expected = {"ordinary": 10, "retain": 10, "release": 0, "output": n, "compile": 1}[mode]
            for r in memory:
                assert all(rss > 0 and value == expected and status == 0 for rss, value, status in r.values())
        else:
            group, sides = spec["group"], spec["sides"]
            totals["series"] += 1
            if case.startswith("arena."):
                for r in entry["arena"]:
                    assert list(r) == (sides if (i+len(times))%2 == 0 else sides[::-1])
                    for obs in r.values():
                        check_arena(case, obs)
                        assert obs["ns"] > 0 and obs["rss_kib"] > 0
                        totals["langarena_processes"] += 1
                    times.append({s:F(v["ns"], v["runs"]) for s,v in r.items()})
                    memory.append({s:[v["rss_kib"]] for s,v in r.items()})
            else:
                job = jobs[case]
                pending, reps = set(sides), dict.fromkeys(sides, 1)
                for j, r in enumerate(entry["calibration"]):
                    assert list(r) == [s for s in (sides if (i+j)%2 == 0 else sides[::-1]) if s in pending]
                    for s, response in r.items():
                        ns = batch(job, response, reps[s])
                        totals["calibration"] += 1
                        if ns >= 10**7:
                            pending.remove(s)
                            reps[s] = (140000000 * reps[s] + ns - 1)//ns
                        else:
                            reps[s] = min(reps[s]*100, (15000000 * reps[s] + ns - 1)//ns)
                assert not pending and 1 <= len(entry["attempts"]) <= 9
                for attempt, rounds in enumerate(entry["attempts"]):
                    ok = attempt+1 == len(entry["attempts"])
                    assert 1 <= len(rounds) <= 12 and (not ok or len(rounds) == 12)
                    totals["invalid_attempts"] += int(not ok)
                    for j, r in enumerate(rounds):
                        assert list(r) == (sides if (i+attempt+j)%2 == 0 else sides[::-1])
                        short = 0
                        for s, response in r.items():
                            ns = batch(job, response, reps[s])
                            totals[("valid_" if ok else "discarded_") + ("warmup" if j < 2 else "samples")] += 1
                            if ns < 10**8:
                                short += 1
                                reps[s] = (140000000*reps[s] + ns - 1)//ns
                        assert (short > 0) == (not ok and j+1 == len(rounds))
                        if ok and j >= 2:
                            times.append({s:F(v[1], v[0]) for s,v in r.items()})
                assert set(entry["worker_rss"]) == set(sides) and min(entry["worker_rss"].values()) > 0
                memory = entry["memory"]
                assert len(memory) == 10 * int(spec["rss"])
                for r in memory:
                    for response in r.values():
                        batch(job, response, 1, True)
                        totals["rss_processes"] += 1
        if memory:
            assert len(memory) == 10
            for j, r in enumerate(memory):
                assert list(r) == (sides[:2] if (i+j)%2 == 0 else sides[:2][::-1])
            memory = [{s:v[0 if group=="storage" else -1] for s,v in r.items()} for r in memory]
        if len(sides) < 2:
            assert sides == ["pcre2"] and group == "subject" and not memory
            continue
        for metric, rounds in (("time", times), ("rss", memory)):
            if not rounds:
                continue
            comparisons = [sides[:2]]
            if group == "primitive" and metric == "time":
                assert sides == ["loop", "index", "memchr"]
                comparisons.extend([["memchr", s] for s in sides[:2]])
            for a, b in comparisons:
                key = (group, case, metric, a, b)
                assert key not in paired and len(rounds) == 10
                vals = [F(r[b], r[a]) for r in rounds]
                starts = [list(r).index(a) < list(r).index(b) for r in rounds]
                assert all(x != y for x, y in zip(starts, starts[1:]))
                paired[key] = (vals, starts[0])
    assert dict(totals) == load(C/"derived/counts.json")["series"]
    return totals, paired


def key(r):
    return tuple(r[k] for k in ("group", "case", "metric", "A", "B"))


def mad(xs):
    m = median(xs)
    return median(abs(x-m) for x in xs)


@cache
def rank(n):
    total = 0
    for i in range(n+1):
        total += comb(n, i)
        if total*40 > 1 << n:
            return i
    raise AssertionError


def ratios(paired):
    checks = rows(C/"derived/ratios.csv") + rows(C/"derived/storage.csv")
    assert len(paired) == len(checks) == 360 and len(set(map(key, checks))) == 360
    for row in checks:
        vals, first = paired[key(row)]
        assert row["first"] == ("AB" if first else "BA")
        assert json.loads(row["ratios"]) == list(map(float, vals))
        ab = vals[0 if first else 1::2]
        ba = vals[1 if first else 0::2]
        assert {k:F(v) for k,v in json.loads(row["exact"]).items()} == dict(
            median=median(vals), mad=mad(vals), ab=median(ab), ba=median(ba), ab_mad=mad(ab), ba_mad=mad(ba),
            lo=sorted(vals)[1], hi=sorted(vals)[-2], order_factor=max(median(ab),median(ba))/min(median(ab),median(ba)))
        below, above = sum(v < 1 for v in vals), sum(v > 1 for v in vals)
        n = below + above
        assert int(row["n_sign"]) == n and int(row["ties"]) == 10-n
        assert float(row["sign_p"]) == min(1., sum(comb(n, i) for i in range(min(below, above)+1))*2/(1 << n))
    return {key(r):r for r in checks if r["plan"] == "True"}


def signs(vals, name):
    """Derivar los signos sin logaritmos. La tolerancia solo es del modelo centrado."""
    a, b = sorted(vals)[4:6]
    out = []
    for ratio in vals:
        x = (ratio*MODEL[name])**2/(a*b)
        if abs(x-1) <= F(2, 10**14):
            out.append("0")
        else:
            out.append("+" if (x > 1) == (MODEL[name] >= 1) else "-")
    return "".join(out)


def confidence(hits):
    n = 16384
    z = 1.959963984540054
    p = hits/n
    d = z*sqrt(hits*(n-hits)/n + z*z/4)
    return p, sqrt(p*(1-p)/n), max(0., (hits+z*z/2-d)/(n+z*z)), min(1., (hits+z*z/2+d)/(n+z*z))


def sensitive(paired, ratios):
    arms = rows(C/"derived/sensitivity.csv")
    info = defaultdict(dict)
    assert len(arms) == len(ratios)*4 == 1392
    for a in arms:
        case = key(a)
        name = a["scenario"]
        assert a["signs"] == signs(paired[case][0], name)
        assert a["planned"] == a["simulation_n"] == ratios[case]["planned"]
        assert a["first"] == ratios[case]["first"]
        assert a["requested"] == str(bool(a["reasons"]) and name != "null" and
                                     (name != "gain" or "gain" in a["reasons"].split()))
        assert int(a["shifted_ties"]) == a["signs"].count("0")
        for w in (1,2,4):
            for tail in ("directed", "both", "sign", "sign_both"):
                tag = f"mc{w}_{tail}_"
                actual = confidence(int(a[tag+"successes"]))
                assert all(isclose(x, float(a[tag+k]), abs_tol=1e-14) for x,k in zip(actual, ("p","se","lo","hi")))
        info[case][name] = a
    assert all(set(arms) == MODEL.keys() for arms in info.values())
    return info


@cache
def curve(coeff):
    """Pesar todos los números de signos estrictos. Los empates no entran en la cola."""
    width = len(coeff)-1
    poly, mass, out = [1], 1, {}
    for n in range(width, 501, width):
        nxt = [0]*(n+1)
        for shift, multiplicity in enumerate(coeff):
            if multiplicity:
                for i, p in enumerate(poly):
                    nxt[i+shift] += p*multiplicity
        poly = nxt
        mass *= sum(coeff)
        if n%2 == 0:
            assert sum(poly) == mass
            out[n] = sum(poly[n+1-rank(n):])/mass
    return out


def strict_curve(flags, target, width):
    parts = [flags[i:i+width].count(target) for i in range(0,10,width)]
    return curve(tuple(parts.count(i) for i in range(width+1)))


def calculate_sizes(arms, ratios):
    groups = defaultdict(list)
    for case, data in arms.items():
        pair = (case[0],case[1],"arena" if case[1].startswith("arena.") else case[2])
        active = bool(ratios[case]["reasons"])
        feasible = []
        for name, r in data.items():
            flags = r["signs"]
            tails = []
            for width in (1,2):
                p = strict_curve(flags, "+", width)
                q = strict_curve(flags, "-", width)
                tails.append(p)
                for n, suffix in ((10, "10"), (200, "200"), (500, "500"), (int(r["planned"]), "chosen")):
                    wanted = r[f"b{width}_p{suffix}"]
                    if wanted:
                        assert float(wanted) == p[n]
                        assert isclose(float(r[f"b{width}_both{suffix}"]), p[n]+q[n], abs_tol=1e-15)
            if name == "null":
                continue
            for threshold, field in ((.80, "first80"),(.82, "first82")):
                goal = next((n for n in range(20,501,2) if all(t[n]>=threshold for t in tails)), 0)
                assert goal == int(r[field] or 0)
            if r["requested"] == "True" and goal:
                feasible.extend(tails)
        groups[pair].append((int(ratios[case]["planned"]), active, feasible))
    for pair, controls in groups.items():
        power = [t for _, _, curves in controls for t in curves]
        if power:
            expected = next(n for n in range(20,501,2) if min(t[n] for t in power) >= .82)
        else:
            expected = 20 if any(c[1] for c in controls) else 10
        assert all(n == expected for n,_,_ in controls)
    assert len(groups) == 344


def lengths(n, b):
    if b == 1:
        return [1]*n
    large, rest = divmod(n-2,b)
    first = large//2
    return [b]*first + [1] + [b]*(large-first) + ([rest] if rest else []) + [1]


def exact_tail(flags, lengths, start, sign):
    """Multiplicar las distribuciones por bloque en una base sin acarreo."""
    total = 5**len(lengths)
    digits = total.bit_length()
    radix = 1 << digits
    mass = 1
    for width in lengths:
        counts = [(flags+flags)[k:k+width].count(sign) for k in range(start,10,2)]
        mass *= sum(1 << (digits*v) for v in counts)
        start = (start+width)%2
    n = sum(lengths)
    successes = 0
    for i in range(n+1):
        mass, coefficient = divmod(mass,radix)
        if i > n-rank(n):
            successes += coefficient
    assert not mass
    return F(successes,total)


def extreme(lengths):
    """Todos los puestos de un proceso comparten signo. El resto es independiente."""
    units = len(lengths)
    bits = units+1
    poly = 1
    for width in lengths:
        poly += poly << (bits*width)
    tail = 0
    for _ in range(rank(sum(lengths))):
        poly, r = divmod(poly,1<<bits)
        tail += r
    return F(tail*2,1<<units)


def schedule(arms, ratios):
    plan = load(SCHEDULE/"manifest.json")
    checks = rows(SCHEDULE/"phases.csv")
    phases = {(int(r["index"]),int(r["capacity"]),r["scenario"],int(r["phase"])):r for r in checks}
    assert len(phases) == len(checks) == 622
    blocks, candidates, window_list = Counter(), 0, []
    calendar = []
    nulls, powers, lower = [], [], []
    extreme_errors = defaultdict(list)
    cursor = 0
    for kind, size, target in (("time",140,21032), ("memory",136,4298), ("storage",68,1034)):
        file = C / "derived" / (kind+"-plan.json")
        assert digest(file) == plan["plans"][kind]
        tasks = load(file)
        assert len(tasks) == size and sum(spec["n"] for spec in tasks) == target
        for i, spec in enumerate(tasks):
            item = plan["items"][cursor]
            assert item["kind"] == kind and item["index"] == i and item["spec"] == spec
            n = spec["n"]
            b = 1
            if kind == "storage":
                case = ("storage",".".join(map(str,spec["case"])),"rss","old","new")
            else:
                case = (spec["group"],spec["case"],"time" if kind == "time" else "rss",*spec["sides"])
            row = ratios[case]
            assert n == int(row["planned"])
            if kind == "time" and not spec["case"].startswith("arena."):
                targets = [r for r in arms[case].values() if r["requested"] == "True" or r["scenario"] == "null"]
                valid = not row["unresolved"] and set(row["dependence"].split()) <= {"power4"}
                for target_row in targets:
                    for width in (1,2,4):
                        if target_row["scenario"] == "null":
                            valid &= float(target_row[f"b{width}_bothchosen"]) <= .05
                        else:
                            valid &= float(target_row[f"b{width}_pchosen"]) >= .82
                            valid &= float(target_row[f"mc{width}_directed_lo"]) >= .80
                if valid:
                    candidates += 1
                    for cap in (4,2):
                        partition = lengths(n,cap)
                        if len(partition) < 10:
                            continue
                        passed = True
                        examined = []
                        for t in targets:
                            name = t["scenario"]
                            for phase in (0,1):
                                observed = phases.pop((i,cap,name,phase))
                                flags = t["signs"]
                                p = exact_tail(flags, partition, phase, "+")
                                q = p + exact_tail(flags, partition, phase, "-")
                                assert float(p) == float(observed["directed"]) and float(q) == float(observed["bilateral"])
                                accepted = q <= F(1,20) if name == "null" else p >= F(41,50)
                                assert str(accepted) == observed["exact_ok"]
                                passed &= accepted
                                examined.append(observed)
                        assert all(str(passed) == x["tested"] for x in examined)
                        if not passed:
                            continue
                        b = cap
                        for x in examined:
                            ci = confidence(int(x["hits"]))
                            assert all(isclose(actual,float(x[field]),abs_tol=1e-14) for actual,field in zip(ci,("simulated","se","lo","hi")))
                            if x["scenario"] == "null":
                                nulls.append(float(x["bilateral"]))
                            else:
                                powers.append(float(x["directed"]))
                                lower.append(ci[2])
                                if ci[2] < .80:
                                    b = 1
                        break
                blocks[b] += 1
                p = extreme(lengths(n,b))
                assert (p > F(1,20)) == (b>1)
                extreme_errors[b].append(float(p))
                calendar.append(f"{i}\t{case[0]}\t{case[1]}\t{n}\t{b}\t"+",".join(map(str,lengths(n,b)))+"\n")
            assert item["capacity"] == b and item["sizes"] == lengths(n,b)
            seconds = item["with_discards"]
            if not window_list or window_list[-1]["kind"] != kind or window_list[-1]["seconds"]+seconds > 1200:
                window_list.append(dict(slot=len(window_list),kind=kind,start=cursor,stop=cursor,seconds=0.))
            window_list[-1]["stop"] += 1
            window_list[-1]["seconds"] += seconds
            cursor += 1
    assert cursor == len(plan["items"]) == 344
    assert window_list == plan["slots"] and len(window_list) == 26
    assert not phases and candidates == 84 and blocks == {1:59,2:9,4:68}
    assert len(powers) == 344 and len(nulls) == 154
    computed = "".join(calendar).encode()
    assert computed == (SCHEDULE/"calendar.tsv").read_bytes() and sha256(computed).hexdigest() == CALENDAR
    processes = sum(len(item["sizes"]) for item in plan["items"] if item["kind"] == "time" and item["reason"] != "arena")
    assert processes == 11365
    return dict(items=cursor, slots=len(window_list), by_capacity=blocks, calendar=CALENDAR,
                planning_candidates=candidates, evaluated_phases=len(checks), goals=len(powers), nulls=len(nulls),
                min_power=min(powers), max_null=max(nulls), min_wilson=min(lower),
                extreme={k:[min(v),max(v)] for k,v in extreme_errors.items()},
                worker_pairs=processes, warmup_pairs=processes*2)


def main():
    if not __debug__:
        raise RuntimeError("Se necesitan aserciones")
    assert digest(C/"sha256.json") == PILOT
    pilot_files = history(C)
    plan_files = history(SCHEDULE)
    source = load(C/"old/sources.json")
    second = load(C/"new/sources.json")
    for keyname in ("files","general"):
        assert len(source[keyname]) == 81 and source[keyname] == second[keyname]
    assert [f for f,v in source["files"].items() if v != source["general"][f]] == ["engine.n"]
    for name, expected in source["files"].items():
        assert digest(Path(name)) == expected
    original = subprocess.check_output(["git","rev-parse",REFERENCE+":Nexo.Regex"],text=True).strip()
    assert original == source["tree"] == "062e14463a1a2f614f000d8031d3a6fb7f1a790c"
    assert source["revision"] == second["revision"] == REFERENCE
    series, memory = records("paired"), records("storage")
    assert len(series) == 150 and len(memory) == 68
    assert [r["spec"] for r in series] == load(C/"paired/environment.json")["tasks"]
    assert [r["spec"] for r in memory] == load(C/"storage/environment.json")["tasks"]
    totals, paired = check_pilot(series,memory)
    data = ratios(paired)
    arms = sensitive(paired,data)
    calculate_sizes(arms,data)
    calendar = schedule(arms,data)
    print(json.dumps(dict(sources=len(source["files"]),pilot_files=pilot_files,plan_files=plan_files,
                          storage_series=len(memory), pilot=totals, ratios=len(paired), sensitivity=4*len(data),
                          schedule=calendar),indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
