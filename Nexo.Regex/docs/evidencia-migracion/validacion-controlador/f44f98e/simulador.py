"""Pruebas de D con relojes y respuestas sintéticas. No ejecuta el banco de tiempos."""
import argparse
from collections import Counter
import contextlib
from copy import deepcopy
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0,str(Path("bench/migration").resolve()))
import block_log
import block_review
import block_run
import block_trace
import blockctl
import inventory
from piloto import C, SCHEDULE, COUNTS, load


class Time:
    def __init__(self):
        self.now = time.time_ns()

    def tick(self):
        self.now += 12000
        return self.now


def write(path,data):
    path.write_text(json.dumps(data)+"\n")


def init(path, schedule):
    path.mkdir()
    write(path/"schedule.json",schedule)
    write(path/"identity.json",dict(schedule=sha256((path/"schedule.json").read_bytes()).hexdigest()))
    block_log.initialize(path)


def output(case):
    kind, n, mode = case
    return {"release":0,"retain":10,"ordinary":10,"output":n,"compile":1}[mode]


def series(items):
    return dict(items=items, slots=[dict(slot=0, start=0, stop=len(items))])


class Oracle:
    def __init__(self,root,jobs,clock,pause=None,short=None,problem=None,slow=None):
        self.cpu = 3
        self.cancel = None
        self.clock = clock
        self.jobs = jobs
        self.root = root
        self.pid = 70000
        self.active = {}
        self.park = pause
        self.short = short
        self.problem = problem
        self.slow = slow
        self.data = {r["case"]:r for r in load(C/"old/arena.json") if r["mode"] == "run"}

    def call(self,e,spec,count):
        op,side,stage = e["op"],e["side"],e["stage"]
        case = spec["case"]
        if self.park == case and e["block"] == 1:
            (self.root/"STOP").touch()
        if op in ("program","open"):
            self.pid += 1
            assert side not in self.active
            self.active[side] = self.pid
        e["pid"] = self.active[side]
        if op in ("program","close"):
            self.active.pop(side)
        if op == "program":
            self.clock.now += 12000000
            if stage == "storage":
                return [8400,output(case),0]
            v = self.data[case[6:]].copy()
            ns = 300000000001 if self.slow == stage else 403000000
            v.update(ns=ns,status=0,rss_kib=4500)
            v["mib_s"] = v["input_bytes"]*v["runs"]/(ns*1e-9*2**20)
            if v["case"] == "log":
                v["mib_s_13"] = 13*v["mib_s"]
                assert v["values"] == COUNTS*12
            self.clock.now += ns
            return v
        if op == "open":
            return "READY"
        if op == "close":
            return [700 if stage=="memory" else 5000,0]
        assert op == "response"
        a,b,c = self.jobs[case].expected
        if self.jobs[case].op != "compile":
            b *= count
            c *= count
        ns = 100000000
        if stage == "memory":
            ns = 700
        elif stage == "calibration":
            ns = 2000000 if count==1 and side in ("new","index") else 70000000
        elif self.short == "all" or (self.short == (e["epoch"],e["block"],e["round"]) and side in ("new","index")):
            ns -= 1
        if self.slow == stage:
            ns = 90000000001
        self.clock.now += ns
        if self.problem and stage == "sample" and e["block"] == 1 and side == "new":
            if self.problem == "cancel":
                self.cancel = "SIGTERM"
            elif self.problem == "missing":
                raise TimeoutError("No llegó la respuesta")
            elif self.problem == "control":
                c += 1
        return [count,ns,a*count,b,c]


def execute(path,model,oracle):
    with contextlib.redirect_stdout(io.StringIO()),patch.object(time,"time_ns",oracle.clock.tick),patch.object(
            time,"monotonic_ns",oracle.clock.tick):
        block_run.segment(path,model,oracle)
    assert not oracle.active


def replay(path,model,jobs):
    traces = []
    state = block_log.read(path,model,3,jobs,traces.append)
    return state,traces


def must_fail(fn):
    try:
        fn()
    except (ValueError,AssertionError,KeyError,IndexError,FileNotFoundError,StopIteration):
        return 1
    raise AssertionError("Se aceptó una traza inválida")


def traces_and_negatives(base, manifest, jobs):
    chosen = [next(t for t in manifest["items"] if t["reason"]=="grouped" and t["capacity"]==b) for b in (4,2)]
    chosen.extend(next(t for t in manifest["items"] if t["kind"]==k) for k in ("time","memory","storage"))
    model = series(chosen)
    results = []
    for i,name in enumerate(("all","pause")):
        path = base/name
        init(path,model)
        oracle = Oracle(path,jobs,Time(),pause=chosen[0]["spec"]["case"] if i else None)
        execute(path,model,oracle)
        if i:
            state,traces = replay(path,model,jobs)
            assert state["cursor"] == 1 and state["windows"][-1]["reason"] == "stop"
            (path/"STOP").unlink()
            oracle.park = None
            execute(path,model,oracle)
        state,traces = replay(path,model,jobs)
        assert state["cursor"]==5 and len(state["windows"])==1+i
        normalized = [[{k:v for k,v in e.items() if k not in {"id","pid","start_ns","end_ns","mono_start_ns","mono_end_ns"}}
                       for e in trace.row["events"]] for trace in traces]
        results.append(normalized)
    assert results[0] == results[1]
    negatives = 0
    first = traces[0].row
    sample = next(i for i,e in enumerate(first["events"]) if e["stage"]=="sample")
    for pos,field,value in ((sample,"stage","memory"),(sample,"block",77),(sample,"round",88),
                            (sample,"pid",-1),(sample,"side","bad"),(sample,"id","bad"),
                            (sample,"start_ns",1),(sample,"mono_end_ns",1),
                            (sample,"cpu",4),(sample,"value",[2,100000000,1,3,0])):
        bad = deepcopy(first)
        bad["events"][pos][field] = value
        negatives += must_fail(lambda: block_trace.Replay(bad,jobs).verify())
    bad = deepcopy(first)
    bad["events"].pop(sample-1)
    negatives += must_fail(lambda: block_trace.Replay(bad,jobs).verify())
    for t,field in ((2,"warmup"),(2,"runs"),(2,"checksum"),(2,"selected"),(2,"rss_kib")):
        bad = deepcopy(traces[t].row)
        bad["events"][0]["value"][field] = 0
        negatives += must_fail(lambda: block_trace.Replay(bad,jobs).verify())
    bad = deepcopy(traces[2].row)
    bad["events"][0]["value"]["values"].pop()
    negatives += must_fail(lambda: block_trace.Replay(bad,jobs).verify())
    bad = deepcopy(traces[3].row)
    bad["events"][0]["stage"] = "timing"
    negatives += must_fail(lambda: block_trace.Replay(bad,jobs).verify())
    bad = deepcopy(traces[4].row)
    bad["events"][0]["value"][1] += 1
    negatives += must_fail(lambda: block_trace.Replay(bad,jobs).verify())
    for file in ("records/0000.json.gz","prefixes/0001.json","identity.json","head.json","attempts.jsonl"):
        p = path/file
        content = p.read_bytes()
        p.unlink()
        negatives += must_fail(lambda: replay(path,model,jobs))
        p.write_bytes(content)
    copy = path/"records/9999.json.gz"
    shutil.copyfile(path/"records/0000.json.gz",copy)
    negatives += must_fail(lambda: replay(path,model,jobs))
    copy.unlink()
    for attr in ("index","capacity","sizes"):
        altered = deepcopy(model)
        altered["items"][0][attr] = -1
        negatives += must_fail(lambda: replay(path,altered,jobs))
    for attr in ("sides","n","case"):
        altered = deepcopy(model)
        altered["items"][0]["spec"][attr] = -1
        negatives += must_fail(lambda: replay(path,altered,jobs))
    state,traces = replay(path,model,jobs)
    assert len(traces) == 5
    return dict(identical_pause=True,negative_controls=negatives)


def fault_tests(base,manifest,jobs):
    stats = Counter()
    for index in (0,1):
        control = next(deepcopy(t) for t in manifest["items"] if t["kind"]=="time" and
                       t["spec"]["group"]=="nexo" and not t["spec"]["case"].startswith("arena."))
        control["index"] = index
        control["spec"]["n"] = 40
        for cap,sizes in ((1,[1]*40),(2,[2]*9+[1]+[2]*10+[1]),(4,[4]*4+[1]+[4]*5+[2,1])):
            control.update(capacity=cap,sizes=sizes)
            model = series([control])
            for b,j in ((0,0),(0,1),(len(sizes)-1,sizes[-1]+1)):
                path = base/f"short-{index}-{cap}-{b}-{j}"
                init(path,model)
                o = Oracle(path,jobs,Time(),short=(0,b,j))
                execute(path,model,o)
                state,(t,) = replay(path,model,jobs)
                assert state["cursor"] == 1 and t.summary["discarded_attempts"] == 1
                assert [s["status"] for s in t.row["attempts"]] == ["calibrated","short","ok"]
                assert t.counts == {"old":2,"new":23}
                assert len(t.samples)==40 and len(t.warm)==2*len(sizes)
                assert t.summary["discarded_pairs"] == (40 if b else 0)
                assert list(t.samples[0]) == (["new","old"] if index==0 else ["old","new"])
                assert all(v[1] == 100000000 for r in t.samples for v in r.values())
                stats["restarts"] += 1
        for problem in ("all","missing","cancel","control"):
            path = base/f"fault-{index}-{problem}"
            init(path,model)
            oracle = Oracle(path,jobs,Time(),short=problem,problem=problem)
            expected = {"all":RuntimeError, "missing":TimeoutError, "control":ValueError, "cancel":KeyboardInterrupt}
            try:
                execute(path,model,oracle)
            except expected[problem]:
                pass
            else:
                raise AssertionError("Falta el fallo de serie")
            state, (trace,) = replay(path,model,jobs)
            assert state["cursor"] == 0 and state["failures"] == 1
            if problem=="all":
                assert trace.summary["discarded_attempts"] == 9
            files = (path/"failures.jsonl",next(path.glob("error-*.json")))
            for missing in (files[:1],files[1:],files):
                stash = {f:f.read_bytes() for f in missing}
                for f in missing:
                    f.unlink()
                stats["lost_failures_rejected"] += must_fail(lambda: replay(path,model,jobs))
                for f, content in stash.items():
                    f.write_bytes(content)
            execute(path,model,Oracle(path,jobs,oracle.clock))
            state,traces = replay(path,model,jobs)
            assert state["cursor"]==1 and state["failures"]==1 and len(traces)==2
            stats["failures"] += 1
    return stats


def check_ceiling(base,manifest,jobs):
    passed = []
    for stage in ("calibration","warmup","sample","arena","memory"):
        kind = "memory" if stage=="memory" else "time"
        control = next(deepcopy(t) for t in manifest["items"] if t["kind"] == kind and
                       t["spec"]["case"].startswith("arena.") == (stage=="arena"))
        control["sizes"] = [1]*10
        control["capacity"] = 1
        control["spec"]["n"] = 10
        path = base/("excess-"+stage)
        model = series([control])
        init(path,model)
        oracle = Oracle(path,jobs,Time(),slow=stage)
        try:
            execute(path,model,oracle)
        except (AssertionError,TimeoutError,ValueError):
            continue
        try:
            state,(trace,) = replay(path,model,jobs)
        except (AssertionError,TimeoutError,ValueError):
            continue
        if state["cursor"]==1 and trace.row["status"]=="ok":
            passed.append(stage)
    return passed


def complete(base,manifest,jobs):
    """Recorrer cada tramo de la lista publicada con un trabajador simulado."""
    path = base/"all-344"
    init(path,manifest)
    clock = Time()
    engine = Oracle(path,jobs,clock)
    for slot in manifest["slots"]:
        assert load(path/"head.json")["cursor"] == slot["start"]
        execute(path,manifest,engine)
        assert load(path/"head.json")["cursor"] == slot["stop"]
    totals = Counter()
    def inspect(record):
        spec = record.spec
        outcomes = [r for r in record.row["events"] if r["op"] in ("open","program")]
        assert len({e["id"] for e in outcomes}) == len(outcomes) == len({e["pid"] for e in outcomes})
        totals["processes"] += len(outcomes)
        assert len(record.samples or record.rss)==spec["n"]
        if record.warm:
            assert len(record.warm) == 2*len(record.item["sizes"])
            totals["warmup"] += len(record.warm)
            totals["calibration_processes"] += 2
        totals[record.item["kind"]] += spec["n"]
        for k,r in enumerate(record.samples or record.rss):
            expected = spec.get("sides",["old","new"])
            assert list(r) == (expected[::-1] if (record.index+k)%2 else expected)
        assert not (record.warm and record.rss)
    state = block_log.read(path,manifest,3,jobs,inspect)
    assert state["cursor"] == 344 and len(state["windows"])==26 and state["failures"]==0
    assert [totals[k] for k in ("time","memory","storage","warmup")] == [21032,4298,1034,22730]
    assert totals["processes"] == 2*(136+11365+316+4298+1034)
    write(path/"raw-seal.json",block_review.signature(path))
    dest = path/"derived"
    dest.mkdir()
    block_review.derive(C,path,jobs,dest,manifest,None,[])
    assert len(load(dest/"decisions.json"))==348
    extras = load(dest/"supplement.json")["items"]
    assert len(extras)==77
    totals.update(series=state["cursor"], windows=len(state["windows"]), supplements=len(extras))
    return totals


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("--all",action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    jobs = inventory.read(args.data)
    manifest = load(SCHEDULE/"manifest.json")
    with tempfile.TemporaryDirectory() as root:
        path = Path(root)
        result = traces_and_negatives(path,manifest,jobs)
        result.update(fault_tests(path,manifest,jobs))
        result["accepted_over_limit"] = check_ceiling(path,manifest,jobs)
        if args.all:
            result["complete"] = complete(path,manifest,jobs)
        print(json.dumps(result,indent=2,sort_keys=True))
        assert not result["accepted_over_limit"], "Se admitieron tiempos de lote por encima del tope"


if __name__ == "__main__":
    main()
