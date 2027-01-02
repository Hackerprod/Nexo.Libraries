"""Piloto aislado de plazos; nunca produce una conclusión de rendimiento."""
import argparse,hashlib,json,sys
from pathlib import Path
import campaign,collect,journal,recover,seal

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(folder,package,schedule_path,identity_path,source_manifest,routes_manifest,binaries,measure,compiler_base,compiler_candidate):
    if not __debug__: raise RuntimeError("pilot refuses Python -O/-OO before output creation")
    root=Path(folder); schedule=json.loads(Path(schedule_path).read_text()); identity=json.loads(Path(identity_path).read_text())
    plan=json.loads(Path(__file__).with_name("pilot-plan.json").read_text())
    if schedule.get("product_tree")!=plan["source_tree"] or identity.get("schedule_sha256")!=sha(schedule_path): raise ValueError("pilot identity mismatch")
    if sorted(__import__("os").sched_getaffinity(0))!=[plan["cpu"]]: raise ValueError("pilot must be isolated on the planned CPU")
    defaults=json.loads(Path(__file__).with_name("plan.json").read_text())["default_generators"]
    if identity.get("generator")!=defaults or identity.get("generator_overrides")!={"NEXO_PROPIO":None,"NEXO_UNIT":None,"NEXO_CC":None}: raise ValueError("pilot generator identity mismatch")
    tools={"worker":"worker.py","collect":"collect.py","schedule":"schedule.py","journal":"journal.py","recover":"recover.py","verify":"verify_records.py","campaign":"campaign.py","confirm":"confirm.py","stats":"stats.py","identity":"identity.py","seal":"seal.py","pilot":"pilot.py","launch_pilot":"launch-pilot.sh"}
    for name,file in tools.items():
        if sha(Path(__file__).with_name(file))!=identity.get("tools",{}).get(name): raise ValueError("pilot controller SHA mismatch: "+name)
    source_rows=json.loads(Path(source_manifest).read_text())["files"]
    package=Path(package)
    for row in source_rows:
        src=package/row["path"]
        if src.stat().st_size!=row["bytes"] or sha(src)!=row["sha256"]: raise ValueError("pilot source changed: "+row["path"])
    for p in (source_manifest,routes_manifest,compiler_base,compiler_candidate,measure):
        if not Path(p).is_file(): raise ValueError("missing sealed pilot input")
    if sha(source_manifest)!=identity.get("source_manifest_sha256") or sha(routes_manifest)!=identity.get("route_manifest_sha256"): raise ValueError("pilot manifests changed")
    if sha(compiler_base)!=identity.get("binaries",{}).get("compiler_base") or sha(compiler_candidate)!=identity.get("binaries",{}).get("compiler_candidate") or sha(measure)!=identity.get("tools",{}).get("measure"): raise ValueError("pilot toolchain SHA mismatch")
    binary_keys={"A":{"operations":"base_ops","primitives":"base_primitives","langarena":"base_langarena"},"B":{"operations":"candidate_ops","primitives":"candidate_primitives","langarena":"candidate_langarena"}}
    for side,items in binary_keys.items():
        for kind,key in items.items():
            if sha(binaries[side][kind])!=identity.get("binaries",{}).get(key): raise ValueError("pilot worker SHA mismatch: "+key)
    if sorted(__import__("os").sched_getaffinity(0))!=identity.get("cpu_affinity"): raise ValueError("pilot affinity mismatch")
    cases=[x["case_id"] for x in plan["cases"]]; all_items=schedule["items"]+schedule["rss_items"]
    chosen=[x for x in all_items if x["case_id"] in cases]
    expected_order=[(x,"time") for x in cases]+[(x,"rss") for x in cases]
    if [(x["case_id"],x["kind"]) for x in chosen]!=expected_order: raise ValueError("pilot case/order coverage mismatch")
    pilot_schedule=dict(schedule); pilot_schedule["items"]=[]; pilot_schedule["rss_items"]=[]
    for item in chosen:
        row=dict(item,index=len(pilot_schedule["items"])+len(pilot_schedule["rss_items"]))
        (pilot_schedule["items"] if row["kind"]=="time" else pilot_schedule["rss_items"]).append(row)
    # The pilot calendar stores time items first, then RSS, with contiguous cursor indices.
    for i,item in enumerate(pilot_schedule["items"]): item["index"]=i
    for i,item in enumerate(pilot_schedule["rss_items"],start=len(pilot_schedule["items"])): item["index"]=i
    schedule_bytes=(json.dumps(pilot_schedule,ensure_ascii=False,indent=2)+"\n").encode()
    ident=dict(identity); ident["schedule_sha256"]=hashlib.sha256(schedule_bytes).hexdigest(); ident["schedule_items"]=4; ident["rss_items"]=4; ident["pilot_plan_sha256"]=sha(Path(__file__).with_name("pilot-plan.json")); ident["purpose"]="deadline-pilot-no-performance-claim"
    if not root.exists(): root.mkdir(parents=True)
    for name,data in (("schedule.json",schedule_bytes),("identity.json",(json.dumps(ident,ensure_ascii=False,indent=2)+"\n").encode()),("source-manifest.json",Path(source_manifest).read_bytes()),("generator-routes.json",Path(routes_manifest).read_bytes())):
        target=root/name
        if target.exists() and target.read_bytes()!=data: raise ValueError("pilot evidence identity changed: "+name)
        if not target.exists(): target.write_bytes(data)
    manifest=Path(schedule_path).with_name(schedule["data_manifest"])
    if sha(manifest)!=schedule.get("data_manifest_sha256"): raise ValueError("pilot data-manifest SHA mismatch")
    manifest_target=root/manifest.name
    if manifest_target.exists() and manifest_target.read_bytes()!=manifest.read_bytes(): raise ValueError("pilot data manifest changed")
    if not manifest_target.exists(): manifest_target.write_bytes(manifest.read_bytes())
    log=root/"attempts.jsonl"
    if not log.exists(): journal.initialize(log)
    if (root/"sha256.json").exists(): seal.check(root)
    state=recover.inspect(root)
    if state["status"]=="PARTIAL_BLOCKED": raise RuntimeError("partial pilot series preserved; start a new attempt directory")
    jobs=campaign.build_jobs(Path(package),binaries,Path(measure),cases)
    input_doc=json.loads(manifest_target.read_text()); datadir=Path(package)/"bench"/".work"/"data"
    for row in input_doc["files"]:
        path=datadir/row["path"]
        if path.stat().st_size!=row["bytes"] or sha(path)!=row["sha256"]: raise ValueError("pilot input changed: "+row["path"])
    for item in pilot_schedule["items"]+pilot_schedule["rss_items"]:
        if item["index"]<state["cursor"]: continue
        case=item["case_id"]; ix=item["index"]; kind=item["kind"]
        if item["group"]!="langarena":
            job=jobs[case]
            if kind=="time": collect.time_series(job["commands"],job["cwd"],job["check"],20270102,log,case,ix)
            else:
                count=campaign.count_for(log,case); collect.rss_series(job["commands"],job["cwd"],job["check"],20270102,log,case,ix,count)
            continue
        rowdir=root/"outputs"; rowdir.mkdir(exist_ok=True); commands={}; checks={}; which=case.split(".",1)[1]
        for side in ("A","B"):
            binary=binaries[side]["langarena"]
            def command(pair,b=binary,w=which,s=side):return [str(measure),str(b),"run",w,str(rowdir/f"{ix}-{pair}-{s}-out")]
            def check_factory(pair,w=which,s=side):
                base=rowdir/f"{ix}-{pair}-{s}-out"
                def check(raw):
                    bench_run=campaign.bench_run_module(package)
                    return bench_run.check(raw.decode(errors="strict").strip(),"run",w,base,Path(package)/"bench"/".work"/"data")
                return check
            commands[side]=command; checks[side]=check_factory
        collect.complete_series(commands,str(package),checks,log,case,ix,kind=kind,capture_rss=(kind=="rss"))
    state=recover.inspect(root)
    if sorted(__import__("os").sched_getaffinity(0))!=[plan["cpu"]] or sha(source_manifest)!=identity.get("source_manifest_sha256") or sha(routes_manifest)!=identity.get("route_manifest_sha256") or sha(compiler_base)!=identity.get("binaries",{}).get("compiler_base") or sha(compiler_candidate)!=identity.get("binaries",{}).get("compiler_candidate") or sha(measure)!=identity.get("tools",{}).get("measure"): raise ValueError("pilot identity changed during run")
    for side,items in binary_keys.items():
        for kind,key in items.items():
            if sha(binaries[side][kind])!=identity.get("binaries",{}).get(key): raise ValueError("pilot worker changed during run: "+key)
    for name,file in tools.items():
        if sha(Path(__file__).with_name(file))!=identity.get("tools",{}).get(name): raise ValueError("pilot controller changed during run: "+name)
    for row in input_doc["files"]:
        path=datadir/row["path"]
        if path.stat().st_size!=row["bytes"] or sha(path)!=row["sha256"]: raise ValueError("pilot input changed during run")
    if state["status"]!="COMPLETE": return state
    # Pilot records are sealed but deliberately not passed to the full-campaign verifier.
    seal.seal(root); seal.check(root)
    return {"status":"PILOT_COMPLETE_NO_PERFORMANCE_CLAIM","series":8,"cursor":state["cursor"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--folder",required=True); p.add_argument("--package",required=True); p.add_argument("--schedule",required=True); p.add_argument("--identity",required=True); p.add_argument("--source-manifest",required=True); p.add_argument("--routes-manifest",required=True); p.add_argument("--measure",required=True); p.add_argument("--compiler-base",required=True); p.add_argument("--compiler-candidate",required=True); p.add_argument("--binary",action="append",required=True); a=p.parse_args()
    bins={"A":{},"B":{}}
    for x in a.binary:
        side,kind,path=x.split(":",2); bins[side][kind]=path
    print(json.dumps(run(a.folder,a.package,a.schedule,a.identity,a.source_manifest,a.routes_manifest,bins,a.measure,a.compiler_base,a.compiler_candidate),ensure_ascii=False))
