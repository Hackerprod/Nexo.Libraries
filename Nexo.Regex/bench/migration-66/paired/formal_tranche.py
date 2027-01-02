"""Ejecuta un presupuesto de series completas, sella y deja cursor recuperable."""
import argparse, hashlib, json, os
from pathlib import Path

import campaign, collect, formal_verify, journal, recover, seal

HOME = Path(__file__).resolve().parent

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def controller_manifest():
    return {"schema": 1, "tools": {name: sha(HOME/name) for name in ("formal_tranche.py", "formal_verify.py", "campaign.py", "collect.py", "journal.py", "recover.py", "seal.py", "verify_records.py")},
            "plan_sha256": sha(HOME/"plan.json")}

def verify_post_run(root, package, identity_path, schedule_path, source_manifest, routes_manifest,
                    binaries, measure, compiler_base, compiler_candidate):
    identity = json.loads(Path(identity_path).read_text(encoding="utf-8"))
    schedule = json.loads(Path(schedule_path).read_text(encoding="utf-8"))
    if sorted(os.sched_getaffinity(0)) != identity.get("cpu_affinity"):
        raise ValueError("affinity changed during tranche")
    if os.environ.get("NEXO_CACHE") != "no" or any(os.environ.get(k) is not None for k in ("NEXO_PROPIO", "NEXO_UNIT", "NEXO_CC")):
        raise ValueError("cache/generator environment changed during tranche")
    for row in json.loads(Path(source_manifest).read_text(encoding="utf-8"))["files"]:
        p = Path(package)/row["path"]
        if p.stat().st_size != row["bytes"] or sha(p) != row["sha256"]:
            raise ValueError("source changed during tranche: "+row["path"])
    tools = {"worker":"worker.py", "collect":"collect.py", "schedule":"schedule.py", "journal":"journal.py", "recover":"recover.py",
             "verify":"verify_records.py", "campaign":"campaign.py", "confirm":"confirm.py", "stats":"stats.py", "identity":"identity.py",
             "seal":"seal.py", "pilot":"pilot.py", "launch_pilot":"launch-pilot.sh"}
    for name, file in tools.items():
        if sha(HOME/file) != identity.get("tools",{}).get(name):
            raise ValueError("controller tool changed during tranche: "+name)
    expected = {"A":{"operations":"base_ops", "primitives":"base_primitives", "langarena":"base_langarena"},
                "B":{"operations":"candidate_ops", "primitives":"candidate_primitives", "langarena":"candidate_langarena"}}
    for side, kinds in expected.items():
        for kind, key in kinds.items():
            if sha(binaries[side][kind]) != identity.get("binaries",{}).get(key):
                raise ValueError("worker binary changed during tranche: "+key)
    for path, key in ((measure,"measure"),(compiler_base,"compiler_base"),(compiler_candidate,"compiler_candidate")):
        field = "tools" if key == "measure" else "binaries"
        if sha(path) != identity.get(field,{}).get(key):
            raise ValueError("tool/compiler changed during tranche: "+key)
    for path, expected_sha, label in ((source_manifest,identity.get("source_manifest_sha256"),"source manifest"),
                                      (routes_manifest,identity.get("route_manifest_sha256"),"route manifest"),
                                      (schedule_path,identity.get("schedule_sha256"),"schedule")):
        if sha(path) != expected_sha:
            raise ValueError(label+" changed during tranche")
    manifest = json.loads((Path(root)/schedule["data_manifest"]).read_text(encoding="utf-8"))
    data = Path(package)/"bench"/".work"/"data"
    for row in manifest["files"]:
        p = data/row["path"]
        if p.stat().st_size != row["bytes"] or sha(p) != row["sha256"]:
            raise ValueError("input changed during tranche: "+row["path"])

class StopAfterClosedSeries(Exception):
    pass

def run(folder, package, schedule_path, identity_path, binaries, measure,
        source_manifest, routes_manifest, compiler_base, compiler_candidate, max_series):
    if not __debug__:
        raise RuntimeError("formal controller refuses Python -O/-OO")
    if max_series < 1:
        raise ValueError("--max-series must be positive")
    root = Path(folder)
    formal_tools = controller_manifest()
    payload = json.dumps(formal_tools, ensure_ascii=False, sort_keys=True, indent=2)+"\n"
    controller_path = root/"formal-controller.json"
    schedule = json.loads(Path(schedule_path).read_text(encoding="utf-8"))
    identity = json.loads(Path(identity_path).read_text(encoding="utf-8"))
    formal_verify.validate_schedule(schedule)
    if os.environ.get("NEXO_CACHE") != "no" or any(os.environ.get(k) is not None for k in ("NEXO_PROPIO", "NEXO_UNIT", "NEXO_CC")):
        raise ValueError("cache must be disabled and generator overrides unset")
    if sorted(os.sched_getaffinity(0)) != identity.get("cpu_affinity"):
        raise ValueError("affinity differs from sealed identity")
    if root.joinpath("sha256.json").exists():
        seal.check(root)
        formal_verify.verify_prefix(root)
        if not controller_path.exists() or controller_path.read_text(encoding="utf-8") != payload:
            raise ValueError("formal controller identity missing or changed in sealed prefix")
    elif (root/"attempts.jsonl").exists():
        state = recover.inspect(root)
        if state["status"] == "PARTIAL_BLOCKED":
            raise RuntimeError("partial series preserved; no automatic resume")
        if state["cursor"]:
            raise ValueError("unsealed nonempty prefix cannot be resumed")
    root.mkdir(parents=True, exist_ok=True)
    if not controller_path.exists():
        controller_path.write_text(payload, encoding="utf-8")
    start = recover.inspect(root)["cursor"] if (root/"attempts.jsonl").exists() else 0
    total = len(schedule["items"])+len(schedule["rss_items"])
    if start == total:
        from verify_records import main as verify_full
        verify_full(root)
        return {"schema":1,"initial_cursor":start,"final_cursor":start,"requested_max_series":max_series,
                "closed_this_call":0,"stopped_at_boundary":False,"status":"COMPLETE","already_complete":True}
    stop_after = min(max_series, total-start)
    closed_this_call = 0
    originals = {"time": collect.time_series, "rss": collect.rss_series, "complete": collect.complete_series}
    def wrap(fn):
        def wrapped(*args, **kwargs):
            nonlocal closed_this_call
            result = fn(*args, **kwargs)
            closed_this_call += 1
            if closed_this_call >= stop_after:
                raise StopAfterClosedSeries
            return result
        return wrapped
    collect.time_series = wrap(originals["time"])
    collect.rss_series = wrap(originals["rss"])
    collect.complete_series = wrap(originals["complete"])
    stopped = False
    try:
        campaign.run(root, package, schedule_path, identity_path, binaries, measure,
                     source_manifest, routes_manifest, compiler_base, compiler_candidate)
    except StopAfterClosedSeries:
        stopped = True
    finally:
        collect.time_series = originals["time"]
        collect.rss_series = originals["rss"]
        collect.complete_series = originals["complete"]
    verify_post_run(root, package, identity_path, schedule_path, source_manifest, routes_manifest,
                    binaries, measure, compiler_base, compiler_candidate)
    formal_verify.refresh_raw_seal(root)
    result = formal_verify.verify_prefix(root)
    if result["status"] == "COMPLETE":
        from verify_records import main as verify_full
        verify_full(root)
    receipt = {"schema":1, "initial_cursor":start, "final_cursor":result["cursor"], "requested_max_series":max_series,
               "closed_this_call":closed_this_call, "stopped_at_boundary":stopped,
               "controller_sha256":sha(controller_path), "raw_seal_sha256":sha(root/"raw-seal.json"), "status":result["status"]}
    receipt_dir = root/"tranches"
    receipt_dir.mkdir(exist_ok=True)
    receipt_path = receipt_dir/(f"{result['cursor']:03d}.json")
    receipt_text = json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2)+"\n"
    if receipt_path.exists() and receipt_path.read_text(encoding="utf-8") != receipt_text:
        raise ValueError("immutable tranche receipt already differs at cursor "+str(result["cursor"]))
    if not receipt_path.exists(): receipt_path.write_text(receipt_text, encoding="utf-8")
    seal.seal(root)
    seal.check(root)
    return receipt

def parse_binaries(rows):
    out = {"A":{},"B":{}}
    for row in rows:
        side, kind, path = row.split(":", 2)
        if side not in out or kind not in ("operations", "primitives", "langarena") or kind in out[side]:
            raise ValueError("invalid or duplicate --binary")
        out[side][kind] = path
    if any(set(x) != {"operations","primitives","langarena"} for x in out.values()):
        raise ValueError("each side requires operations, primitives and langarena binaries")
    return out

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("formal controller refuses Python -O/-OO before creating output")
    parser = argparse.ArgumentParser()
    for name in ("folder", "package", "schedule", "identity", "source-manifest", "routes-manifest", "compiler-base", "compiler-candidate", "measure"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--max-series", type=int, required=True)
    parser.add_argument("--binary", action="append", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.folder,args.package,args.schedule,args.identity,parse_binaries(args.binary),args.measure,
                         args.source_manifest,args.routes_manifest,args.compiler_base,args.compiler_candidate,args.max_series),ensure_ascii=False))
