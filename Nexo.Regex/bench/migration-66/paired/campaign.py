"""Lanzador pareado. Solo avanza o recupera en frontera de serie cerrada."""
import argparse,importlib.util,json,sys
from pathlib import Path
import collect,journal,recover,seal

def bench_run_module(package):
    bench=Path(package)/"bench"
    if str(bench) not in sys.path: sys.path.insert(0,str(bench))
    path=bench/"run.py"
    spec=importlib.util.spec_from_file_location("nexo_regex66_bench_run",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def build_jobs(package,binaries,measure,allowed_labels=None):
    sys.path.insert(0,str(package/"bench"))
    import cases,primitives
    allowed=set(allowed_labels) if allowed_labels is not None else None
    ops={x.label:x for x in cases.matrix() if "nexo" in x.engines and (allowed is None or x.label in allowed)}
    prim={x.label:x for x in primitives.matrix() if allowed is None or x.label in allowed}
    def cmd(binary,case): return [str(measure),str(binary),*map(str,case.args())]
    jobs={}
    for label,case in {**ops,**prim}.items():
        jobs[label]={"commands":{"A":cmd(binaries["A"]["primitives"] if label in prim else binaries["A"]["operations"],case),
                                  "B":cmd(binaries["B"]["primitives"] if label in prim else binaries["B"]["operations"],case)},
                     "cwd":str(package),"check":lambda row,count,c=case:c.check(row[1:],count)}
    return jobs

def count_for(log,case):
    for line in reversed(Path(log).read_text().splitlines()):
        row=json.loads(line)
        if row.get("action")=="series-close" and row.get("case")==case and row.get("kind")=="time":
            attempts=row.get("attempts",[])
            if attempts and attempts[-1].get("valid"): return attempts[-1]["count"]
    raise ValueError("missing valid time count for RSS case "+case)

def run(folder,package,schedule_path,identity_path,binaries,measure,source_manifest=None,routes_manifest=None,compiler_base=None,compiler_candidate=None):
    if not __debug__: raise RuntimeError("campaign refuses Python -O/-OO because the LangArena oracle uses assertions")
    root=Path(folder)
    schedule=json.loads(Path(schedule_path).read_text()); identity=json.loads(Path(identity_path).read_text())
    plan=json.loads(Path(__file__).with_name("plan.json").read_text())
    if identity.get("schedule_sha256")!=__import__("hashlib").sha256(Path(schedule_path).read_bytes()).hexdigest(): raise ValueError("identity/schedule mismatch")
    if schedule.get("product_tree")!=plan["product_tree"] or schedule.get("base_compiler")!=plan["base_compiler"] or schedule.get("candidate_compiler")!=plan["candidate_compiler"]: raise ValueError("schedule pin mismatch")
    if schedule.get("operation_timing_cases")!=plan["approved_operation_labels"] or len(schedule.get("items",[]))!=96 or len(schedule.get("rss_items",[]))!=96: raise ValueError("schedule is not the full approved calendar")
    if identity.get("generator")!=plan["default_generators"] or identity.get("generator_overrides")!={"NEXO_PROPIO":None,"NEXO_UNIT":None,"NEXO_CC":None}: raise ValueError("effective generator identity mismatch")
    if source_manifest is None or routes_manifest is None: raise ValueError("source and generator route manifests are required")
    import hashlib,base64
    def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if sha(source_manifest)!=identity.get("source_manifest_sha256") or sha(routes_manifest)!=identity.get("route_manifest_sha256"): raise ValueError("source/routes manifest SHA mismatch")
    sources=json.loads(Path(source_manifest).read_text())["files"]
    def verify_sources():
        for row in sources:
            src=Path(package)/row["path"]
            if src.stat().st_size!=row["bytes"] or sha(src)!=row["sha256"]: raise ValueError("source changed: "+row["path"])
    def verify_tools():
        home=Path(__file__).parent
        files={"worker":"worker.py","collect":"collect.py","schedule":"schedule.py","journal":"journal.py","recover":"recover.py","verify":"verify_records.py","campaign":"campaign.py","confirm":"confirm.py","stats":"stats.py","identity":"identity.py","seal":"seal.py","pilot":"pilot.py","launch_pilot":"launch-pilot.sh"}
        for name,file in files.items():
            if sha(home/file)!=identity.get("tools",{}).get(name): raise ValueError("controller tool SHA mismatch: "+name)
    verify_sources(); verify_tools()
    if sorted(__import__("os").sched_getaffinity(0))!=identity.get("cpu_affinity"): raise ValueError("affinity differs from sealed identity")
    expected={"A":{"operations":"base_ops","primitives":"base_primitives","langarena":"base_langarena"},"B":{"operations":"candidate_ops","primitives":"candidate_primitives","langarena":"candidate_langarena"}}
    for side,types in expected.items():
        for kind,key in types.items():
            if sha(binaries[side][kind])!=identity.get("binaries",{}).get(key): raise ValueError("binary SHA mismatch: "+key)
    if sha(measure)!=identity.get("tools",{}).get("measure"): raise ValueError("wait4 helper SHA mismatch")
    if compiler_base is None or compiler_candidate is None or sha(compiler_base)!=identity.get("binaries",{}).get("compiler_base") or sha(compiler_candidate)!=identity.get("binaries",{}).get("compiler_candidate"): raise ValueError("compiler executable SHA mismatch")
    root.mkdir(parents=True,exist_ok=True)
    for name,source in (("schedule.json",Path(schedule_path)),("identity.json",Path(identity_path)),("source-manifest.json",Path(source_manifest)),("generator-routes.json",Path(routes_manifest))):
        target=root/name
        if target.exists() and target.read_bytes()!=source.read_bytes(): raise ValueError("immutable run identity changed: "+name)
        if not target.exists(): target.write_bytes(source.read_bytes())
    manifest=Path(schedule_path).with_name(schedule["data_manifest"]); target=root/schedule["data_manifest"]
    if target.exists() and target.read_bytes()!=manifest.read_bytes(): raise ValueError("input manifest changed")
    if not target.exists(): target.write_bytes(manifest.read_bytes())
    log=root/"attempts.jsonl"
    if not log.exists(): journal.initialize(log)
    if (root/"sha256.json").exists(): seal.check(root)
    cursor=recover.inspect(root)
    if cursor["status"]=="PARTIAL_BLOCKED": raise RuntimeError("partial series is preserved; manual new attempt required")
    jobs=build_jobs(Path(package),binaries,Path(measure),[x["case_id"] for x in schedule["items"] if x["group"]!="langarena"])
    manifest_doc=json.loads((root/schedule["data_manifest"]).read_text())
    datadir=Path(package)/"bench"/".work"/"data"
    for row in manifest_doc["files"]:
        path=datadir/row["path"]
        if path.stat().st_size!=row["bytes"] or sha(path)!=row["sha256"]: raise ValueError("prepared input identity mismatch: "+row["path"])
    for item in schedule["items"]+schedule["rss_items"]:
        if item["index"]<cursor["cursor"]: continue
        case=item["case_id"]; ix=item["index"]; kind=item["kind"]
        if item["group"]=="langarena":
            rowdir=root/"records"; rowdir.mkdir(exist_ok=True)
            checks={}; commands={}
            for side in ("A","B"):
                binary=binaries[side]["langarena"]
                which=case.split(".",1)[1]
                commands[side]=lambda pair_id,b=binary,w=which,s=side:[str(measure),str(b),"run",w,str(rowdir/(f"{ix}-{pair_id}-{s}-out"))]
                def check_factory(pair_id,s=side,w=which):
                    base=rowdir/(f"{ix}-{pair_id}-{s}-out")
                    def check(raw):
                        bench_run=bench_run_module(package)
                        return bench_run.check(raw.decode(errors="strict").strip(),"run",w,base,Path(package)/"bench"/".work"/"data")
                    return check
                checks[side]=check_factory
            collect.complete_series(commands,str(package),checks,log,case,ix,kind=kind,capture_rss=(kind=="rss"))
            continue
        job=jobs[case]
        if kind=="time": collect.time_series(job["commands"],job["cwd"],job["check"],20270102,log,case,ix)
        else:
            count=count_for(log,case)
            collect.rss_series(job["commands"],job["cwd"],job["check"],20270102,log,case,ix,count)
    # Recheck sealed inputs and executables after the final closed series; this also runs on resume.
    if sorted(__import__("os").sched_getaffinity(0))!=identity.get("cpu_affinity"): raise ValueError("affinity changed during campaign")
    for side,types in expected.items():
        for kind,key in types.items():
            if sha(binaries[side][kind])!=identity.get("binaries",{}).get(key): raise ValueError("binary changed during campaign: "+key)
    if sha(source_manifest)!=identity.get("source_manifest_sha256") or sha(routes_manifest)!=identity.get("route_manifest_sha256") or sha(measure)!=identity.get("tools",{}).get("measure") or sha(compiler_base)!=identity.get("binaries",{}).get("compiler_base") or sha(compiler_candidate)!=identity.get("binaries",{}).get("compiler_candidate"): raise ValueError("source/tool identity changed during campaign")
    verify_sources(); verify_tools()
    for row in manifest_doc["files"]:
        path=datadir/row["path"]
        if path.stat().st_size!=row["bytes"] or sha(path)!=row["sha256"]: raise ValueError("input changed during campaign: "+row["path"])
    from verify_records import main as verify_records_main
    verify_records_main(root)
    seal.seal(root)
    seal.check(root)
    return recover.inspect(root)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--folder",required=True); p.add_argument("--package",required=True); p.add_argument("--schedule",required=True); p.add_argument("--identity",required=True); p.add_argument("--source-manifest",required=True); p.add_argument("--routes-manifest",required=True); p.add_argument("--compiler-base",required=True); p.add_argument("--compiler-candidate",required=True); p.add_argument("--measure",required=True); p.add_argument("--binary",action="append",required=True,help="SIDE:TYPE:PATH"); a=p.parse_args()
    bins={"A":{},"B":{}}
    for spec in a.binary:
        side,kind,path=spec.split(":",2)
        if side not in bins or kind not in ("operations","primitives","langarena"): raise SystemExit("invalid binary spec")
        bins[side][kind]=path
    if any(set(v)!={"operations","primitives","langarena"} for v in bins.values()): raise SystemExit("each side needs all three binaries")
    print(json.dumps(run(a.folder,a.package,a.schedule,a.identity,bins,a.measure,a.source_manifest,a.routes_manifest,a.compiler_base,a.compiler_candidate),ensure_ascii=False))
