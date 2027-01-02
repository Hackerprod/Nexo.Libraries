"""Pruebas sintéticas adversariales del controlador. No se importa Regex ni se mide producto."""
import base64, json, os, signal, subprocess, sys, tempfile
from pathlib import Path
import collect, confirm, journal, recover, seal, stats, worker, verify_records


def need(value,message):
    if not value: raise RuntimeError(message)

def argv(code): return [sys.executable,"-u","-c",code]
def normal(extra=""):
    return "import sys\nprint('READY',flush=True)\nfor x in sys.stdin:\n n=int(x)\n if not n:\n  "+extra+"\n  print('RSS_KiB 1024',file=sys.stderr,flush=True);break\n print('120000000 1 2 3',flush=True)\n"

def worker_checks():
    w=worker.Worker(argv(normal()),".",timeout_s=1); w.ready()
    need(w.request(1)==(120000000,1,2,3),"valid worker response")
    close=w.close(); need(close["rss_kib"]==1024,"wait4 channel")
    need(bool(close.get("stdout_raw_b64")) and bool(close.get("stderr_raw_b64")),"raw streams on success")
    noisy=normal()
    noisy="import sys\nsys.stderr.write('x'*1500000+'\\n');sys.stderr.flush()\n"+noisy
    w=worker.Worker(argv(noisy),".",timeout_s=2); w.ready(); w.request(1); close=w.close()
    need(len(close["stderr"])>=1_500_000,"stderr pipe drained")
    failures=[
      ("ready-eof","import sys;sys.stdout.write('REA');sys.stdout.flush();sys.exit(3)","ready"),
      ("line-eof","import sys;print('READY',flush=True);sys.stdin.readline();sys.stdout.write('123');sys.stdout.flush();sys.exit(4)","request"),
      ("line-timeout","import sys,time;print('READY',flush=True);sys.stdin.readline();sys.stdout.write('12');sys.stdout.flush();time.sleep(2)","timeout"),
      ("late-line","import sys,time;print('READY',flush=True);sys.stdin.readline();time.sleep(2);print('120000000 1 2 3',flush=True)","timeout"),
      ("many-lines","import sys;print('READY',flush=True);sys.stdin.readline();sys.stdout.write('120000000 1 2 3\n120000000 1 2 3\n');sys.stdout.flush()","request"),
      ("signal","import sys,os,signal;print('READY',flush=True);sys.stdin.readline();os.kill(os.getpid(),signal.SIGTERM)","request"),
      ("extra-close","import sys;print('READY',flush=True)\nfor x in sys.stdin:\n if int(x)==0: print('EXTRA',flush=True);print('RSS_KiB 1024',file=sys.stderr,flush=True);break\n print('120000000 1 2 3',flush=True)","close")]
    outcomes=[]
    for name,code,stage in failures:
        w=worker.Worker(argv(code),".",timeout_s=0.1 if "timeout" in stage else 1)
        try:
            if stage=="ready": w.ready()
            else:
                w.ready()
                try: w.request(1)
                except BaseException: pass
                if stage=="close": w.close()
                else: raise RuntimeError("synthetic stage completed unexpectedly")
        except BaseException:
            result=w.abort(); need(result["exit"] is not None,name+" exit capture")
            outcomes.append(name)
        else: raise RuntimeError(name+" was accepted")
    need(len(outcomes)==len(failures),"worker failure branches")
    return outcomes

def collector_checks(root):
    old=collect.worker_sample; path=Path(root)/"pairs.jsonl"; journal.initialize(path)
    calls=[]
    def short(argv,cwd,count,warmups,check,capture_rss=False):
        calls.append((argv,count,warmups))
        if not warmups and count==1: return dict(ok=True,ns=140_000_000,result=[1,2,3])
        if warmups and count==1 and sum(1 for x in calls if x[2])==1:
            return dict(ok=True,ns=140_000_000,result=[1,2,3],warmups=[90_000_000,140_000_000],rss_kib=None)
        return dict(ok=True,ns=140_000_000,result=[1,2,3],warmups=[140_000_000]*warmups,rss_kib=1024 if capture_rss else None)
    collect.worker_sample=short
    try: series=collect.time_series({"A":["a"],"B":["b"]},".",lambda r,c:None,19,path,"short",0)
    finally: collect.worker_sample=old
    rows=[json.loads(x) for x in path.read_text().splitlines()]
    need(series["attempts"][0]["valid"] is False and series["attempts"][-1]["valid"],"short sample recalibration")
    need(sum(x.get("action")=="series-close" for x in rows)==1,"time series close")
    path2=Path(root)/"failure.jsonl"; journal.initialize(path2); calls.clear()
    def failed(argv,cwd,count,warmups,check,capture_rss=False):
        calls.append(1)
        if len(calls)<=2:return dict(ok=True,ns=140_000_000,result=[1,2,3],warmups=[])
        return dict(ok=False,fault="ValueError",partial="bad",warmups=[],exit=2,stderr="bad")
    collect.worker_sample=failed
    try:
        try: collect.time_series({"A":["a"],"B":["b"]},".",lambda r,c:None,3,path2,"failed",0)
        except RuntimeError: pass
        else: raise RuntimeError("content failure was retried")
    finally: collect.worker_sample=old
    events=[json.loads(x) for x in path2.read_text().splitlines()]
    need(sum(x.get("kind")=="calibration" for x in events)==2 and not any(x.get("kind")=="calibration" and x.get("side")=="A" and x.get("attempt",0)>0 for x in events),"failure must not recalibrate")
    need(any(x.get("pair",{}).get("sides",{}).get("A",{}).get("fault")=="ValueError" for x in events),"failed pair preserved")
    need(any(x.get("pair",{}).get("sides",{}).get("A",{}).get("stderr")=="bad" for x in events),"failed stderr preserved")
    rsslog=Path(root)/"rss-failure.jsonl"; journal.initialize(rsslog)
    old_sample=collect.worker_sample
    collect.worker_sample=lambda *a,**k: dict(ok=False,fault="RSS-fixture",partial="frag",trailing="",exit=-9,stderr="rss bad",stdout_raw_b64="YQ==",stderr_raw_b64="Yg==")
    try:
        try: collect.rss_series({"A":["a"],"B":["b"]},".",lambda r,c:None,1,rsslog,"rss-fail",0,1)
        except RuntimeError: pass
        else: raise RuntimeError("RSS failure accepted")
    finally: collect.worker_sample=old_sample
    rssrows=[json.loads(x) for x in rsslog.read_text().splitlines()]
    need(any(x.get("pair",{}).get("sides",{}).get("A",{}).get("stdout_raw_b64")=="YQ==" for x in rssrows),"RSS failed raw streams missing")
    arena=Path(root)/"arena-failure.jsonl"; journal.initialize(arena)
    old_complete=collect.complete_sample
    collect.complete_sample=lambda *a,**k: dict(ok=False,fault="arena-fixture",stdout="raw",stderr="err",stdout_raw_b64="Yw==",stderr_raw_b64="ZA==")
    try:
        try: collect.complete_series({"A":["a"],"B":["b"]},".",{"A":lambda x:None,"B":lambda x:None},arena,"arena-fail",0,timeout_s=1,kind="time")
        except RuntimeError: pass
        else: raise RuntimeError("LangArena failure accepted")
    finally: collect.complete_sample=old_complete
    arenarows=[json.loads(x) for x in arena.read_text().splitlines()]
    need(any(x.get("pair",{}).get("sides",{}).get("A",{}).get("stderr_raw_b64")=="ZA==" for x in arenarows),"LangArena failed raw streams missing")
    return dict(short_attempts=len(series["attempts"]),failure_events=len(events),rss_and_arena_failures_preserved=True)

def journal_and_replay_checks(root):
    folder=Path(root)/"complete"; folder.mkdir()
    (folder/"schedule.json").write_text(json.dumps({'schema':1,'product_tree':'x','base_compiler':'b','candidate_compiler':'n','items':[{'index':0,'case_id':'case','kind':'time'}],'rss_items':[]}))
    log=folder/"attempts.jsonl"; journal.initialize(log)
    journal.append(log,dict(action="series-open",series_index=0,case="case",kind="time"))
    for i in range(10): journal.append(log,dict(series_index=0,case="case",kind="time",epoch=0,pair={'index':i,'order':'AB' if i%2==0 else 'BA','sides':{}}))
    journal.append(log,dict(action="series-close",series_index=0,case="case",kind="time",attempts=[{'valid':True}]))
    need(recover.inspect(folder)["status"]=="COMPLETE","complete cursor")
    broken=Path(root)/"partial"; broken.mkdir(); (broken/"schedule.json").write_text((folder/"schedule.json").read_text())
    log2=broken/"attempts.jsonl"; journal.initialize(log2); journal.append(log2,dict(action="series-open",series_index=0,case="case",kind="time"))
    need(recover.inspect(broken)["status"]=="PARTIAL_BLOCKED","partial recovery refusal")
    journal_path=Path(root)/"corrupt.jsonl"; journal.initialize(journal_path); journal.append(journal_path,dict(kind="x"))
    data=journal_path.read_bytes(); journal_path.write_bytes(data[:-2])
    try: journal.verify(journal_path)
    except (ValueError,KeyError,json.JSONDecodeError): pass
    else: raise RuntimeError("torn journal accepted")
    for label,mutate in (
        ("stale-head",lambda p: (p.with_name("head.json").write_text(json.dumps(dict(count=9,previous="f"*64,monotonic_ns=9))))),
        ("altered-prefix",lambda p: (p.write_bytes(p.read_bytes().replace(b'"kind":"x"',b'"kind":"y"')))),
    ):
        trial=Path(root)/(label+".jsonl"); journal.initialize(trial); journal.append(trial,dict(kind="x")); mutate(trial)
        try: journal.verify(trial)
        except (ValueError,KeyError,json.JSONDecodeError): pass
        else: raise RuntimeError(label+" accepted")
    return dict(complete_cursor=1,partial_blocked=True,torn_rejected=True,stale_head_rejected=True,prefix_rejected=True)

def decision_checks():
    at95=stats.summarize([100]*10,[95]*10,"time")
    at105=stats.summarize([100]*10,[105]*10,"rss")
    inside=stats.summarize([100]*10,[96]*10,"time")
    gain=stats.summarize([100]*10,[94]*10,"rss")
    ranks20=stats.summarize([100]*20,[100]*20,"time")
    need(at95["decision"]==at105["decision"]=="inconclusive","strict boundaries")
    need(inside["decision"]=="equivalent" and gain["decision"]=="gain","exact classifications")
    ranks22=stats.summarize([100]*22,[100]*22,"time")
    need(ranks20["interval_positions"]==[6,15] and ranks20["decision"]=="equivalent","20-pair rank positions")
    need(ranks22["interval_positions"][0]+ranks22["interval_positions"][1]==23 and ranks22["decision"]=="equivalent","larger confirmation ranks")
    return dict(at95=at95["decision"],at105=at105["decision"],inside=inside["decision"],gain=gain["decision"],ranks20=ranks20["interval_positions"])

def seal_checks(root):
    folder=Path(root)/"sealed"; folder.mkdir()
    (folder/"identity.json").write_text('{"x":1}\n')
    (folder/"schedule.json").write_text('{"x":1}\n')
    ledger=folder/"attempts.jsonl"; journal.initialize(ledger); journal.append(ledger,dict(kind="fixture"))
    seal.seal(folder); need(seal.check(folder),"fresh seal rejected")
    (folder/"unexpected.txt").write_text("extra\n")
    try: seal.check(folder)
    except (SystemExit,ValueError): pass
    else: raise RuntimeError("extra evidence accepted")
    bad=Path(root)/"bad-schema"; bad.mkdir(); (bad/"schedule.json").write_text('{"schema":2}\n')
    for flags in ([],["-O"]):
        proc=subprocess.run([sys.executable,*flags,str(Path(verify_records.__file__).resolve()),str(bad)],capture_output=True,text=True)
        need(proc.returncode!=0,"invalid schema accepted under "+("optimized" if flags else "normal")+" Python")
    raw=base64.b64encode(b"READY\n120000000 1 2 3\n").decode()
    response={"ok":True,"stdout_raw_b64":raw,"stderr_raw_b64":"","ns":120000000,"result":[1,2,3]}
    verify_records.check_raw_response(response,"fixture")
    response["stdout_raw_b64"]=base64.b64encode(b"READY\n120000000 9 9 9\n").decode()
    try: verify_records.check_raw_response(response,"fixture")
    except SystemExit: pass
    else: raise RuntimeError("altered raw response accepted")
    pairs=[{"order":"AB" if i%2==0 else "BA","sides":{"A":{"ns":100,"rss_kib":100},"B":{"ns":110 if i%2==0 else 90,"rss_kib":100}}} for i in range(10)]
    strat=confirm.strata(pairs,"time")
    need(strat["order_disagreement"] and strat["ambiguous"],"AB/BA disagreement not marked")
    power=confirm.power_size([1]*10,seed=7,simulations=1000)
    need(power["n"] is not None and power["n"]>=20 and power["seed"]==7,"confirmation sizing")
    return dict(fresh_seal=True,extra_file_rejected=True,invalid_schema_rejected_normal_and_optimized=True,altered_raw_rejected=True,order_disagreement=True,confirmation_n=power["n"])

def verifier_fixture(root,alter=False):
    folder=Path(root)/("verify-altered" if alter else "verify-valid"); folder.mkdir()
    plan=json.loads(Path(__file__).with_name("plan.json").read_text())
    cases=[dict(case_id=x,kind="time",group="operations",index=i) for i,x in enumerate(plan["approved_operation_labels"])]
    cases += [dict(case_id="primitive.%02d"%i,kind="time",group="primitives",index=i+66) for i in range(28)]
    cases += [dict(case_id=x,kind="time",group="langarena",index=i+94) for i,x in enumerate(("run.log","run.template"))]
    rss=[dict(case_id=x["case_id"],kind="rss",group=x["group"],index=i+96) for i,x in enumerate(cases)]
    schedule={"schema":1,"product_tree":"062e14463a1a2f614f000d8031d3a6fb7f1a790c","base_compiler":"b87b8031c08f1e1afec119aa438cf64d5ae7d989","candidate_compiler":"66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024","functional_operations":{"total":215,"nexo":197,"pcre_only":18},"primitive_cases":[x["case_id"] for x in cases[66:94]],"primitive_engine_series":56,"operation_timing_cases":plan["approved_operation_labels"],"items":cases,"rss_items":rss,"data_manifest":"inputs.json","data_manifest_sha256":""}
    (folder/"inputs.json").write_text('{"schema":1,"files":[]}\n'); schedule["data_manifest_sha256"]=__import__("hashlib").sha256((folder/"inputs.json").read_bytes()).hexdigest()
    schedbytes=(json.dumps(schedule,sort_keys=True,indent=2)+"\n").encode(); (folder/"schedule.json").write_bytes(schedbytes)
    identity={"schema":1,"product_tree":schedule["product_tree"],"compilers":{"base":schedule["base_compiler"],"candidate":schedule["candidate_compiler"]},"schedule_sha256":__import__("hashlib").sha256(schedbytes).hexdigest(),"data_manifest_sha256":schedule["data_manifest_sha256"],"generator":{"base":"base-default","candidate":"own-default"},"generator_overrides":{"NEXO_PROPIO":None,"NEXO_UNIT":None,"NEXO_CC":None},"schedule_items":96,"rss_items":96}
    (folder/"identity.json").write_text(json.dumps(identity))
    log=folder/"attempts.jsonl"; journal.initialize(log)
    for item in cases+rss:
        ix=item["index"]; case=item["case_id"]; kind=item["kind"]
        journal.append(log,dict(action="series-open",series_index=ix,case=case,kind=kind))
        for j in range(10):
            sides={}
            for side in ("A","B"):
                if kind=="time":
                    if item["group"]=="langarena": row={"ok":True,"ns":120000000,"result":{"hash":123},"warmups":[],"rss_kib":100,"stdout_raw_b64":base64.b64encode(b"synthetic complete\n").decode(),"stderr_raw_b64":base64.b64encode(b"RSS_KiB 100\n").decode()}
                    else:
                        raw=base64.b64encode(b"READY\n120000000 1 2 3\n120000000 1 2 3\n120000000 1 2 3\n").decode()
                        if alter and ix==0 and j==0 and side=="A": raw=base64.b64encode(b"READY\n120000000 1 2 3\n120000000 1 2 3\n120000000 9 9 9\n").decode()
                        row={"ok":True,"ns":120000000,"result":[1,2,3],"warmups":[120000000,120000000],"stdout_raw_b64":raw,"stderr_raw_b64":""}
                elif item["group"]=="langarena": row={"ok":True,"ns":120000000,"result":{"hash":123},"rss_kib":100,"stdout_raw_b64":base64.b64encode(b"synthetic complete\n").decode(),"stderr_raw_b64":base64.b64encode(b"RSS_KiB 100\n").decode()}
                else: row={"ok":True,"ns":120000000,"result":[1,2,3],"warmups":[120000000,120000000],"rss_kib":100,"stdout_raw_b64":base64.b64encode(b"READY\n120000000 1 2 3\n120000000 1 2 3\n120000000 1 2 3\n").decode(),"stderr_raw_b64":""}
                sides[side]=row
            journal.append(log,dict(case=case,kind=kind,series_index=ix,epoch=0,pair={"index":j,"order":"AB" if j%2==0 else "BA","sides":sides}))
        close={"pairs":10} if kind=="rss" else {"attempts":[{"valid":True}]}
        journal.append(log,dict(action="series-close",series_index=ix,case=case,kind=kind,**close))
    if not alter:
        verify_records.main(folder)
        original=schedule.copy(); original_identity=identity.copy()
        schedule["items"]=schedule["items"][:60]; schedule["rss_items"]=schedule["rss_items"][:60]
        shortbytes=(json.dumps(schedule,sort_keys=True,indent=2)+"\n").encode(); (folder/"schedule.json").write_bytes(shortbytes)
        identity["schedule_sha256"]=__import__("hashlib").sha256(shortbytes).hexdigest(); identity["schedule_items"]=60; identity["rss_items"]=60
        (folder/"identity.json").write_text(json.dumps(identity))
        try: verify_records.main(folder)
        except SystemExit: pass
        else: raise RuntimeError("coherently rehashed 60-series calendar accepted")
        return True
    try: verify_records.main(folder)
    except SystemExit: return True
    raise RuntimeError("fully re-journaled altered raw fixture accepted")

def main():
    with tempfile.TemporaryDirectory(prefix="paired-preflight-") as d:
        result={'workers':worker_checks(),'collect':collector_checks(d),'replay':journal_and_replay_checks(d),'decisions':decision_checks(),'seal':seal_checks(d),'verifier_fixture':verifier_fixture(d),'altered_fixture':verifier_fixture(d,True)}
        print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__": main()
