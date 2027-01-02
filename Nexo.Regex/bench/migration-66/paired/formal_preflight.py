"""Preflight de calendario, crudos, sellado y tramos sintéticos sin binarios producto."""
import argparse, base64, datetime, json, shutil, subprocess, sys, tempfile
from pathlib import Path

import campaign, collect, formal_tranche, formal_verify, journal, recover, seal

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def rechain(log):
    rows = [json.loads(x) for x in Path(log).read_text(encoding="utf-8").splitlines()]
    prior = journal.ZERO
    rebuilt = []
    for ix, row in enumerate(rows):
        row.pop("sha256", None)
        row["seq"] = ix
        row["previous"] = prior
        row["sha256"] = journal.digest(row)
        prior = row["sha256"]
        rebuilt.append(row)
    Path(log).write_text("".join(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n" for x in rebuilt),encoding="utf-8")
    last = rebuilt[-1] if rebuilt else {"monotonic_ns":0}
    journal.write_atomic(Path(log).with_name("head.json"),{"count":len(rebuilt),"previous":prior,"monotonic_ns":last["monotonic_ns"]})

def raw_tamper_check(source_run, temp):
    folder=Path(temp)/"raw-fixture"; folder.mkdir()
    for name in ("attempts.jsonl","head.json"):
        shutil.copy2(Path(source_run)/name,folder/name)
    (folder/"identity.json").write_text('{"schema":1}\n')
    (folder/"schedule.json").write_text('{"schema":1}\n')
    formal_verify.refresh_raw_seal(folder)
    formal_verify.verify_raw_seal(folder)
    rows=[json.loads(x) for x in (folder/"attempts.jsonl").read_text().splitlines()]
    def alter(value):
        if isinstance(value,dict):
            for key,child in value.items():
                if key=="stdout_raw_b64" and isinstance(child,str) and child:
                    raw=bytearray(base64.b64decode(child)); raw[-2] ^= 1
                    value[key]=base64.b64encode(raw).decode(); return True
                if alter(child): return True
        elif isinstance(value,list):
            for child in value:
                if alter(child): return True
        return False
    need(any(alter(row) for row in rows),"raw fixture has no captured stdout")
    # The attacker re-chains the complete journal, then seals the outer inventory too.
    (folder/"attempts.jsonl").write_text("".join(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n" for x in rows))
    rechain(folder/"attempts.jsonl")
    seal.seal(folder)
    try:
        formal_verify.verify_raw_seal(folder)
    except (ValueError, SystemExit):
        return {"rawseal_positive":True,"rechained_raw_edit_rejected":True,"outer_inventory_resealed":True}
    raise RuntimeError("re-chained raw alteration passed independent raw seal")

def make_fake_series(kind):
    def fake(commands,cwd,check,seed,log,case,index,*args,**kwargs):
        journal.append(log,dict(action="series-open",series_index=index,case=case,kind=kind))
        if kind=="time" and not case.startswith("run."):
            for side in ("A","B"):
                lines=["READY","140000000 1 2 3"]
                observation={"ok":True,"ns":140000000,"result":[1,2,3],"warmups":[],"transcript":lines,
                             "stdout_raw_b64":base64.b64encode(("\n".join(lines)+"\n").encode()).decode(),"stderr_raw_b64":""}
                journal.append(log,dict(case=case,kind="calibration",side=side,attempt=0,count=1,ns=140000000,observation=observation,series_index=index))
        for pair_index, order in enumerate(collect.order(seed,10)):
            sides={}
            for side in order:
                if case.startswith("run."):
                    stdout=base64.b64encode(b"140000000 100 1 1 4\n").decode()
                    stderr=base64.b64encode(b"RSS_KiB 100\n").decode()
                    row={"ok":True,"ns":140000000,"result":{"sha256":"known-oracle","count":100,"length":4},"rss_kib":100 if kind=="rss" else None,
                         "stdout_raw_b64":stdout,"stderr_raw_b64":stderr}
                else:
                    lines=["READY","140000000 1 2 3","140000000 1 2 3","140000000 1 2 3"]
                    row={"ok":True,"ns":140000000,"result":[1,2,3],"warmups":[140000000,140000000],"transcript":lines,
                         "rss_kib":100 if kind=="rss" else None,"stdout_raw_b64":base64.b64encode(("\n".join(lines)+"\n").encode()).decode(),
                         "stderr_raw_b64":base64.b64encode(b"RSS_KiB 100\n").decode() if kind=="rss" else ""}
                sides[side]=row
            journal.append(log,dict(case=case,kind=kind,series_index=index,epoch=0,count=1,pair={"index":pair_index,"order":order,"sides":sides}))
        close={"pairs":10} if kind=="rss" or case.startswith("run.") else {"attempts":[{"epoch":0,"valid":True,"count":1,"pairs":10}]}
        journal.append(log,dict(action="series-close",series_index=index,case=case,kind=kind,**close))
        return {"case":case,"kind":kind}
    return fake

def staged_flow(temp, evidence, package, measure, source, routes, compiler_base, compiler_candidate):
    temp=Path(temp); output=temp/"formal-e2e"; identity_src=Path(evidence)/"identity.json"
    bins={"A":{"operations":str(Path(measure).with_name("base-operations")),"primitives":str(Path(measure).with_name("base-primitives")),"langarena":str(Path(measure).with_name("base-langarena"))},
          "B":{"operations":str(Path(measure).with_name("candidate-operations")),"primitives":str(Path(measure).with_name("candidate-primitives")),"langarena":str(Path(measure).with_name("candidate-langarena"))}}
    real_build=campaign.build_jobs
    old=(collect.time_series,collect.rss_series,collect.complete_series)
    schedule=json.loads((Path(evidence)/"schedule.json").read_text())
    campaign.build_jobs=lambda *a,**k:{x["case_id"]:{"commands":{"A":["SHIM"],"B":["SHIM"]},"cwd":str(package),"check":lambda *args:None} for x in schedule["items"] if x["group"]!="langarena"}
    collect.time_series=make_fake_series("time")
    collect.rss_series=make_fake_series("rss")
    def complete(commands,cwd,check,log,case,index,kind="time",**kwargs):
        return make_fake_series(kind)(commands,cwd,check,20270102,log,case,index)
    collect.complete_series=complete
    try:
        cursors=[]
        for budget in (24,24,24,24,24,24,24,24):
            receipt=formal_tranche.run(output,package,Path(evidence)/"schedule.json",identity_src,bins,measure,source,routes,compiler_base,compiler_candidate,budget)
            cursors.append(receipt["final_cursor"])
        state=formal_verify.verify_prefix(output)
        need(state=={"status":"COMPLETE","cursor":192,"total":192,"series_closed":192},"staged flow did not close exact 192-series plan")
        need(cursors==list(range(24,193,24)),"tranche cursors are not exact 24-series boundaries")
        return {"tranches":len(cursors),"cursors":cursors,"final":state,"sealed":seal.check(output)}
    finally:
        campaign.build_jobs=real_build
        collect.time_series,collect.rss_series,collect.complete_series=old

def negative_calendar(temp,evidence):
    source=json.loads((Path(evidence)/"schedule.json").read_text())
    source["rss_items"]=source["rss_items"][:-1]
    try: formal_verify.validate_schedule(source)
    except ValueError: return {"truncated_191_rejected":True}
    raise RuntimeError("calendar truncated to 191 accepted")

def retry_attempt_check(source_run):
    rows=[json.loads(x) for x in (Path(source_run)/"attempts.jsonl").read_text().splitlines()]
    pairs=[r for r in rows if r.get("case")=="plain.bytes.1048576" and r.get("kind")=="time" and "pair" in r]
    close=next(r for r in rows if r.get("action")=="series-close" and r.get("series_index")==1)
    formal_verify.validate_time_attempts(pairs,close,1)
    need([x["epoch"] for x in close["attempts"]]==[0,1] and [x["valid"] for x in close["attempts"]]==[False,True],"pilot retry pattern not retained")
    bad_pairs=json.loads(json.dumps(pairs))
    for r in bad_pairs:
        if r.get("epoch")==0:
            for side in ("A","B"):
                r["pair"]["sides"][side]["ns"]=140000000
                r["pair"]["sides"][side]["warmups"]=[140000000,140000000]
    try: formal_verify.validate_time_attempts(bad_pairs,close,1)
    except ValueError: return {"pilot_invalid_then_valid_epoch_accepted":True,"unproven_short_attempt_rejected":True}
    raise RuntimeError("invalid-but-not-short time attempt was accepted")

def negative_reorder(evidence):
    schedule=json.loads((Path(evidence)/"schedule.json").read_text())
    schedule["items"][0],schedule["items"][1]=schedule["items"][1],schedule["items"][0]
    try: formal_verify.validate_schedule(schedule)
    except ValueError: return {"reordered_calendar_rejected":True}
    raise RuntimeError("reordered calendar accepted")

def optimized_guard(temp):
    results={}
    for flag in ("-O","-OO"):
        target=Path(temp)/("optimized-output-"+flag[1:])
        code=f"import formal_tranche; formal_tranche.run({str(target)!r},'p','s','i',{{}},'m','sm','rm','cb','cc',1)"
        proc=subprocess.run([sys.executable,flag,"-c",code],cwd=Path(__file__).parent,capture_output=True,text=True)
        need(proc.returncode!=0 and not target.exists(),"optimized controller created output under "+flag)
        need("refuses Python -O/-OO" in proc.stderr,"optimized controller did not explain refusal under "+flag)
        results[flag+"_rejected_before_output"]=True
    return results

def partial_blocked_check(temp,evidence,package,measure,source,routes,compiler_base,compiler_candidate):
    root=Path(temp)/"partial-blocked"; root.mkdir()
    for name in ("schedule.json","identity.json"):
        shutil.copy2(Path(evidence)/name,root/name)
    schedule=json.loads((root/"schedule.json").read_text())
    journal.initialize(root/"attempts.jsonl")
    item=schedule["items"][0]
    journal.append(root/"attempts.jsonl",dict(action="series-open",series_index=0,case=item["case_id"],kind=item["kind"]))
    before=sorted(x.name for x in root.iterdir())
    bins={"A":{"operations":str(Path(measure).with_name("base-operations")),"primitives":str(Path(measure).with_name("base-primitives")),"langarena":str(Path(measure).with_name("base-langarena"))},
          "B":{"operations":str(Path(measure).with_name("candidate-operations")),"primitives":str(Path(measure).with_name("candidate-primitives")),"langarena":str(Path(measure).with_name("candidate-langarena"))}}
    try:
        formal_tranche.run(root,package,Path(evidence)/"schedule.json",Path(evidence)/"identity.json",bins,measure,source,routes,compiler_base,compiler_candidate,1)
    except RuntimeError as exc:
        need("no automatic resume" in str(exc),"partial series rejected for an unexpected reason")
    else:
        raise RuntimeError("open partial series resumed")
    need(sorted(x.name for x in root.iterdir())==before,"blocked partial created new controller/output files")
    return {"partial_series_blocked_before_new_worker":True,"journal_unchanged":True}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--temporary-root",required=True,help="root containing clean-build-062e and clean-source-062e")
    parser.add_argument("--repository-root",required=True,help="repository containing the two pinned compilers")
    parser.add_argument("--report",help="optional portable report path")
    args=parser.parse_args()
    root=Path(args.temporary_root)
    repo=Path(args.repository_root)
    evidence=root/"clean-build-062e"/"evidence"
    package=root/"clean-source-062e"/"Nexo.Regex"
    measure=root/"clean-build-062e"/"measure"
    source=evidence/"source-manifest.json"; routes=evidence/"generator-routes.json"
    compiler_base=repo/"target/release/nexo"
    compiler_candidate=repo/"Nexo-66b077bf/compilador/hecho/nexo"
    schedule=json.loads((evidence/"schedule.json").read_text())
    calendar=formal_verify.validate_schedule(schedule)
    with tempfile.TemporaryDirectory(prefix="regex-formal-preflight-") as temp:
        output={"calendar_exact_96_96":len(calendar)==192,
                "negative_calendar":negative_calendar(temp,evidence),
                "negative_reorder":negative_reorder(evidence),
                "raw_integrity":raw_tamper_check(root/"pilot-run-20270102-a",temp),
                "time_retry_validation":retry_attempt_check(root/"pilot-run-20270102-a"),
                "optimized_guard":optimized_guard(temp),
                "partial_blocked":partial_blocked_check(temp,evidence,package,measure,source,routes,compiler_base,compiler_candidate),
                "staged_flow":staged_flow(temp,evidence,package,measure,source,routes,compiler_base,compiler_candidate)}
    report={"schema":1,"version":"regex-66-formal-tranche-preflight-2027-01-02.1","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "pilot_sha256_manifest":"825012da63ead3a35d0b511f7a9bfb47500af61f42c053aae78a3f0e150af2df","result":output}
    text=json.dumps(report,ensure_ascii=False,indent=2)+"\n"
    if args.report: Path(args.report).write_text(text,encoding="utf-8")
    print(text,end="")

if __name__=="__main__": main()
