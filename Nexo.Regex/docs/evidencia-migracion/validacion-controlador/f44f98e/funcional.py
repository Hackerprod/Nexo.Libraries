"""Comprobaciones independientes sobre las cuatro extracciones de D."""
import argparse
from collections import Counter
from pathlib import Path
import json
import re
import subprocess
import sys
from piloto import C, COUNTS, REFERENCE, digest, load, rows

EXPECTED = {
    "old": ("b87b8031c08f1e1afec119aa438cf64d5ae7d989","87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68"),
    "new": ("07ac8865adada732f82f264d90a5fce9d33709a0","186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d"),
}
HISTORICAL = Path("docs/evidencia")
VARIANTS = ("nexo","general")


def identical_files(root, index):
    for file, sha in index.items():
        assert digest(root/file) == sha, file


def contract(folder, name):
    api = load(folder/"api.json")
    assert digest(folder/"api.json") == "312c1986c132eb33d9a90d911784d13979f04ba62823017617c8cc580fe95bcf"
    assert api["name"] == "regex" and api["version"] == "0.1.0" and len(api["modules"]) == 1
    items = api["modules"][0]["items"]
    assert Counter(i["kind"] for i in items) == {"struct":5,"enum":2,"fn":4}
    members = {i["name"]:len(i["members"]) for i in items if i["kind"]!="fn"}
    assert members == dict(Span=2, Code=24, Source=5, Error=5, Options=15, Captures=1, Regex=11)
    [fn] = [f for i in items for f in i.get("members",[]) if f["name"]=="ReplaceWith"]
    assert "{create(unrestricted), copy(unrestricted), call(no_io, no_block, no_suspend), drop(unrestricted)}" in fn["signature"]
    assert digest(folder/"costs.json") == "1380788d26fe94649bab76c2e38a14dfd1d159adacdd318dc3d3a83c781e6f71"
    costs = {f["name"]:f for f in load(folder/"costs.json")["functions"]}
    assert len(costs) == 98
    for k in ("Tally","engine.vm.Next","engine.vm.Search","engine.vm.Direct"):
        f = costs[k]
        assert (f["allocates"],f["certainty"],f["max_allocations"]) == ("never","verified",0)
        assert set(f["promises"]) == {"no_alloc","no_io","no_block","no_suspend"}
    fn = costs["Regex.ReplaceWith"]
    assert (fn["allocates"],fn["certainty"]) == ("maybe","unknown")
    trust = load(folder/"trust.json")
    assert len(trust["modules"]) == 1 and trust["modules"][0]["name"] == "std.prelude"
    assert sorted(f["symbol"] for f in trust["functions"]) == load(HISTORICAL/"verified.json")["trust"]
    assert all(f["kind"]=="runtime" and f["class"]=="memory" for f in trust["functions"])
    commands = load(folder/"contracts.json")
    template = load(C/name/"contracts.json")
    for actual, original in zip(commands,template,strict=True):
        assert all(actual[k]==original[k] for k in ("cmd","cwd","code","stderr"))
        if actual["cmd"][:2] != ["nexo","test"]:
            assert actual == original
        elif isinstance(actual["stdout"],dict):
            value = actual["stdout"]
            assert value["file"] == original["stdout"]["file"] and digest(folder/value["file"]) == value["sha256"]
        else:
            assert "5 pruebas: 5 bien" in actual["stdout"]
    negatives = [e["stderr"]+e["stdout"] for e in commands if e["code"]==1]
    assert all(code in text for text,code in zip(negatives,
        ("NX-E1308","NX-E0415","NX-E1308","NX-E1308","NX-E1311","ha cambiado"),strict=True))
    assert sum(r["stdout"] == "hola $1\n" for r in commands) == 2
    return dict(types=members,functions=len(costs),trust=len(trust["functions"]),negative_cases=len(negatives))


def suite(work, name):
    folder = work/"evidence"
    root = work/"Nexo.Regex"
    pkg = load(folder/"sources.json")
    binary, tree = map(Path,(work/"local.txt").read_text().splitlines())
    revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=tree,text=True).strip()
    assert (revision,digest(binary)) == EXPECTED[name] == (pkg["compiler"],pkg["sha256"])
    assert pkg["revision"] == REFERENCE
    assert pkg["files"] == load(C/"old/sources.json")["files"]
    assert pkg["general"] == load(C/"new/sources.json")["general"]
    assert {k for k in pkg["files"] if pkg["files"][k] != pkg["general"][k]} == {"engine.n"}
    identical_files(root,pkg["files"])
    identical_files(work/"general/Nexo.Regex",pkg["general"])
    identical_files(work,pkg["checks"])
    results = root/"tests/.work"
    lines = (HISTORICAL/"lotes.sha256").read_text().splitlines()
    assert len(lines)==6
    for line in lines:
        expected,title = line.split()
        assert digest(results/title) == expected
    spans = [json.loads(line) for line in (results/"prefixes.jsonl").read_text().splitlines()]
    assert len(spans)==51 and sum(s["texts"] for s in spans)==42432
    assert digest(results/"prefixes.jsonl") == digest(HISTORICAL/"prefixes.jsonl")
    assert (results/"prefix-divergences.jsonl").stat().st_size == 0
    details = load(results/"summary.json")
    assert details == load(HISTORICAL/"summary.json")
    assert details["valid"] == details["substitutions"] == 10440 and details["invalid"] == 2085
    assert details["unexplained"]==0 and details["reference_limits"]==4 and details["dialect_checks"]==10
    assert len((results/"regressions.jsonl").read_text().splitlines())==114
    return dict(revision=revision,sha256=digest(binary),files=len(pkg["files"]),batches=len(lines),prefixes=len(spans),
                pairs=details["cases"],regressions=114,external_limits=4)


def metrics(work, variant):
    folder = work/"evidence"
    test = load(folder/f"{variant}-tests.json")
    assert test["passed"]==len(test["tests"])==21 and not test["failed"]
    assert all(r["passed"] and not r["failure"] for r in test["tests"])
    assert digest(folder/f"{variant}-verified.json")==digest(HISTORICAL/"verified.json")
    verified = load(folder/f"{variant}-verified.json")
    assert verified["metrics"].count("cuadrático 1024 6 24982 75018 681 0") == 2
    previous = {}
    linear = 0
    for entry in verified["metrics"]:
        what, *values = entry.split()
        if what=="lineal":
            p = values.pop(0)
            size, program, edges, visits, work_units = map(int,values)
            assert visits <= program*(size+1) and work_units==edges+visits
            if size>65537:
                assert visits*10 <= previous[p]*21
            previous[p] = visits
            linear += 1
        elif what in ("memoria","máximo"):
            if what=="memoria":
                size,m,actual,n = map(int,values)
                assert size in (65536,8388608) and actual == 264
                groups = 0
            else:
                m,groups,actual = map(int,values)
                assert (m,groups,actual) == (16384,32,17695840)
            assert 8*(12+7*m+(2*m+2)*2*groups)==actual
    assert linear==44
    for s in verified["audit"]:
        tag,fun,calls,alloc = s.split()
        assert int(calls)>0 and int(alloc)==0 and fun in ("Search","Next","Tally")
    return dict(tests=21,linear=linear,quadratic=2,checked_inner=verified["audit"])


def controls(work, name):
    folder = work/"evidence"
    binaries = load(folder/"binaries.json")
    identical_files(work,binaries)
    observed = rows(folder/"controls.csv")
    expected = {r["case"]:r for r in rows(Path("bench/results/operations/cases.csv")) if "nexo" in r["engines"].split()}
    assert len(expected)==197 and len(observed)==394
    for v in VARIANTS:
        assert {r["case"] for r in observed if r["engine"]==v} == expected.keys()
        info = load(folder/f"instrument-{v}.json")
        assert info["mutations"]==9 and info["ticks"]==(2 if name=="old" else 3)
        if v=="nexo":
            assert info["native"]["jit"]==1
    for r in observed:
        assert r["code"]=="0" and all(r[f]==expected[r["case"]]["expected_"+f] for f in "abc")
    assert digest(folder/"visits.csv") == digest(Path("bench/results/visits.csv"))
    counters = rows(folder/"visits.csv")
    assert len(counters)==394
    for item in counters:
        assert int(item["alloc_search"])==0
        assert int(item["max_visits"]) <= int(item["instructions"])*(int(item["bytes"])+1)
        if item["status"]=="WorkLimit":
            assert int(item["search_work"])==100000
    assert sum(int(item["searches"]) for item in counters)==53495486
    assert sum(item["status"]=="WorkLimit" for item in counters)==22
    assert [p["injected"] for p in load(folder/"poison.json")] == [1,513,25]*2
    arena = load(folder/"arena.json")
    assert len(arena)==8
    for row in arena:
        big = row["mode"]=="run"
        log = row["case"]=="log"
        values = COUNTS if big else [6,5,1,0,2,3,4,8,4,4,1,1,0]
        assert row["code"]==0 and "ns" not in row
        if log:
            assert row["values"]==values*(12 if big else 3)
        else:
            assert row["values"]==([4199375]*60 if big else [1198]*3)
            assert row["djb2"]==(3302544035 if big else 1554166311)
        for suffix,h in row["sha256"].items():
            assert digest(work.parent/"data"/("data" if big else "test")/("original."+suffix))==h
    return dict(operations=394,arena=len(arena),work_limits=22,inner_allocations=0,
                calls=53495486,poisoned=[1,513,25]*2,variant_mutations=9)


def extra(work):
    folder = work/"evidence"
    probes = load(folder/"supplement.json")
    assert digest(work/"extra/oracle")==probes["oracle"]
    for variant in VARIANTS:
        identical_files(work/"extra"/variant,probes[variant])
        lines = (folder/f"{variant}-thresholds.txt").read_text().splitlines()
        assert Counter(s.split()[0] for s in lines)=={"umbral":50,"límites":22,"extremo":66}
        assert {(int(s.split()[1]),int(s.split()[2])) for s in lines[:50]} == {
                (i,n) for i in range(1,11) for n in (4,64,1024,65536,1048576)}
        assert (folder/f"{variant}-unicode.txt").read_text().startswith("escalares 1112064 letras 160254 ASCII 52\n")
    assert probes["langarena"]["run"]["counts"]==COUNTS+[150001]
    families = [load(f) for f in sorted(folder.glob("extra-*.json"))]
    totals = {k:sum(r[k] for r in families) for k in ("rows","boundaries","inner")}
    assert len(families)==9 and totals==dict(rows=272140,boundaries=1306501,inner=653205)
    for r in families:
        assert sum(r["status"].values())==r["rows"]
        assert r==load(C/"old"/("extra-"+r["family"]+".json"))
    return dict(**totals,families=len(families),scalars=1112064,thresholds=50,byte_edges=88)


def storage(work):
    folder = work/"evidence"
    identical_files(work/"storage",load(folder/"storage.json"))
    records = rows(folder/"requests.csv")
    assert len(records)==68
    for row in records:
        kind,mode = row["kind"],row["mode"]
        r = {k:int(v) for k,v in row.items() if k not in ("kind","mode")}
        n = r["n"]
        assert r["filter_bytes"]==96 and r["program_bytes"]==280
        assert r["peak"]>=r["api_peak"]>=r["first_live"]
        assert r["peak"]>=r["live"]>=r["capacity"]
        if mode=="compile":
            assert r["allocations"]=={"single":10,"ambiguous":15,"run":7}[kind]
        elif mode=="output":
            assert r["values"]==1 and r["visible"]==n
            if n==67108864:
                assert r["api_peak"]=={"expand":147851880,"fill":150799872,"repeated":150799888}[kind]
        else:
            values = 0 if mode=="release" else 10
            assert r["visible"]==n*values and r["calls"]==10
            buffers = 0 if n==23 else values
            if kind=="name":
                held = 2*n+8 if mode=="ordinary" else 2097152+2*n+14
            else:
                held = n if mode=="ordinary" else 2097152
            assert r["buffers"]==buffers and r["capacity"]==buffers*held
    assert digest(folder/"requests.csv") == digest(C/"old/requests.csv")
    return dict(profiles=len(records),sha256=digest(folder/"requests.csv"))


def report(work,name):
    base = work/name
    folder = base/"evidence"
    source = C/name
    own = {f.name:digest(f) for f in sorted(folder.iterdir())}
    assert own.keys()=={f.name for f in source.iterdir()}
    changed = [file for file,h in own.items() if h!=digest(source/file)]
    differences = []
    for index in ("binaries.json","storage.json"):
        old, new = (load(p/index) for p in (source,folder))
        for fn in sorted(new):
            if new[fn]!=old[fn]:
                differences.append([index,fn,old[fn],new[fn]])
    assert set(changed) <= {"nexo-tests.json","general-tests.json","contracts.json","sources.json",
                             "binaries.json","storage.json","supplement.json","instrument-nexo.json",
                             "instrument-general.json"}
    return dict(sources=suite(base,name),contract=contract(folder,name),
                metrics={v:metrics(base,v) for v in VARIANTS}, controls=controls(base,name),
                extra=extra(base),storage=storage(base),changed=changed,
                binary_differences=differences,sha256=own)


def main():
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    p = argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    root = p.parse_args().work
    inputs = load(root/"data/inputs.json")
    assert inputs == load(C/"inputs.json") and len(inputs)==107
    assert sum(v[0] for v in inputs.values())==162706154
    for f,(size,h) in inputs.items():
        assert (root/"data"/f).stat().st_size == size and digest(root/"data"/f)==h
    data = {n:report(root,n) for n in EXPECTED}
    before,after = (load(root/n/"evidence/trust.json")["functions"] for n in EXPECTED)
    different = {}
    for x,y in zip(before,after,strict=True):
        assert x["symbol"]==y["symbol"]
        fields = [k for k in x if x[k]!=y[k] and k not in ("line","column","start","end")]
        if fields:
            different[x["symbol"]] = fields
    assert different=={"text_slice":["why"],"text_find_byte":["signature"],"text_append":["why"]}
    data.update(inputs=digest(root/"data/inputs.json"),trust_changes=different)
    print(json.dumps(data,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
