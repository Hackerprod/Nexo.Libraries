"""E2E sintético del lanzador: calendario real, sin ejecutar binarios de producto."""
import base64,json,sys,tempfile
from pathlib import Path
import campaign,collect,journal

def fake_series(kind):
    def f(commands,cwd,check,seed,log,case,index,*args,**kwargs):
        journal.append(log,dict(action="series-open",series_index=index,case=case,kind=kind))
        for j,order in enumerate(collect.order(seed,10)):
            raw=base64.b64encode(b"READY\n140000000 1 2 3\n140000000 1 2 3\n140000000 1 2 3\n").decode()
            if case.startswith("run."):
                raw=base64.b64encode(b"synthetic complete output\n").decode()
                row_a={"ok":True,"ns":140000000,"result":{"sha256":{"log":"same"},"ns":140000000,"mib_s":1},"rss_kib":100,"stdout_raw_b64":raw,"stderr_raw_b64":base64.b64encode(b"RSS_KiB 100\n").decode()}
                row_b={"ok":True,"ns":140000000,"result":{"sha256":{"log":"same"},"ns":140000000,"mib_s":2},"rss_kib":101,"stdout_raw_b64":raw,"stderr_raw_b64":base64.b64encode(b"RSS_KiB 101\n").decode()}
            else:
                row_a={"ok":True,"ns":140000000,"result":[1,2,3],"rss_kib":100,"warmups":[140000000,140000000],"stdout_raw_b64":raw,"stderr_raw_b64":""}
                row_b={"ok":True,"ns":140000000,"result":[1,2,3],"rss_kib":101,"warmups":[140000000,140000000],"stdout_raw_b64":raw,"stderr_raw_b64":""}
            if kind=="rss" and case.startswith("run."): row_a.pop("warmups",None); row_b.pop("warmups",None)
            pair={"index":j,"order":order,"sides":{"A":row_a,"B":row_b}}
            journal.append(log,dict(case=case,kind=kind,series_index=index,epoch=0,count=1,pair=pair))
        close={"pairs":10} if kind=="rss" else {"attempts":[{"valid":True,"count":1}]}
        journal.append(log,dict(action="series-close",series_index=index,case=case,kind=kind,**close))
        return {"case":case,"kind":kind}
    return f

def langarena_oracle_check(package,root):
    package=Path(package); bench=package/"bench"; bench_run=campaign.bench_run_module(package)
    shim=Path(root)/"langarena-shim.py"
    shim.write_text("""import json,sys,shutil
from pathlib import Path
sys.path.insert(0,sys.argv[1]); from corpora import CONFIG
mode,case,base="run",sys.argv[2],Path(sys.argv[3]); data=Path(sys.argv[4]); cfg=CONFIG[mode]
if case=="log":
 src=data/"original.log"; raw=src.read_bytes(); base.with_suffix(".log").write_bytes(raw); lines,warm,runs,checksum=cfg[case]; values=cfg["counts"]*(warm+runs); print("140000000 %d %d %s"%(checksum,len(raw),json.dumps(values)))
else:
 doc=(data/"original.tpl").read_bytes(); rendered=(data/"original.out").read_bytes(); base.with_suffix(".tpl").write_bytes(doc); base.with_suffix(".out").write_bytes(rendered); lines,warm,runs,checksum=cfg[case]; print("140000000 %d %d %d %d %s"%(checksum,len(doc),cfg["hash"],1+3*lines,json.dumps([cfg["length"]]*(warm+runs))))
print("RSS_KiB 100",file=sys.stderr)
""")
    results={}
    for which in ("log","template"):
        base=Path(root)/("oracle-"+which)
        def check(out,b=base,w=which): return bench_run.check(out.decode().strip(),"run",w,b,bench/".work"/"data")
        row=collect.complete_sample([sys.executable,str(shim),str(bench),which,str(base),str(bench/".work"/"data")],str(package),10,check,capture_rss=True)
        if not row["ok"] or row.get("rss_kib")!=100: raise RuntimeError("LangArena oracle shim failed: "+which)
        results[which]={"result_sha256":row["result"]["sha256"],"rss_kib":row["rss_kib"]}
    return results

def main(schedule,identity,package,measure,source,routes,base_compiler,candidate_compiler):
    with tempfile.TemporaryDirectory(prefix="regex-flow-") as d:
        oracle=langarena_oracle_check(package,d)
        old=(campaign.build_jobs,collect.time_series,collect.rss_series,collect.complete_series)
        campaign.build_jobs=lambda *a,**k:{x["case_id"]:{"commands":{"A":["fake"],"B":["fake"]},"cwd":".","check":lambda *a:None} for x in json.loads(Path(schedule).read_text())["items"] if x["group"]!="langarena"}
        collect.time_series=fake_series("time"); collect.rss_series=fake_series("rss")
        def complete(commands,cwd,check,log,case,index,kind="time",**kwargs): return fake_series(kind)(commands,cwd,check,0,log,case,index)
        collect.complete_series=complete
        try: state=campaign.run(d,package,schedule,identity,{"A":{"operations":str(Path(measure).with_name("base-operations")),"primitives":str(Path(measure).with_name("base-primitives")),"langarena":str(Path(measure).with_name("base-langarena"))},"B":{"operations":str(Path(measure).with_name("candidate-operations")),"primitives":str(Path(measure).with_name("candidate-primitives")),"langarena":str(Path(measure).with_name("candidate-langarena"))}},measure,source,routes,base_compiler,candidate_compiler)
        finally: campaign.build_jobs,collect.time_series,collect.rss_series,collect.complete_series=old
        if state["status"]!="COMPLETE" or state["cursor"]!=192: raise SystemExit("E2E flow did not close all series")
        print(json.dumps({"flow":state,"langarena_oracle":oracle},ensure_ascii=False))

if __name__=="__main__":
    if len(sys.argv)!=9: raise SystemExit("usage: flow_preflight.py SCHEDULE IDENTITY PACKAGE MEASURE SOURCE ROUTES BASE_COMPILER CANDIDATE_COMPILER")
    main(*sys.argv[1:])
