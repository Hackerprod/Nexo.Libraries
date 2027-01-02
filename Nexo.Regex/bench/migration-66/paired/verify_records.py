"""Verifica cobertura de series cerradas desde el log encadenado."""
import base64, hashlib, json, sys
from pathlib import Path
from journal import verify
from recover import inspect

def need(ok,msg):
    if not ok: raise SystemExit("FAIL: "+msg)

def check_raw_response(value,case):
    need(value.get("ok") is True,case+" response is not successful")
    encoded=value.get("stdout_raw_b64")
    need(isinstance(encoded,str) and encoded,case+" raw stdout missing")
    try: raw=base64.b64decode(encoded,validate=True)
    except Exception as exc: raise SystemExit("FAIL: "+case+" raw stdout encoding") from exc
    lines=raw.splitlines()
    need(len(lines)>=2 and lines[0]==b"READY",case+" raw protocol header")
    expected=" ".join(map(str,[value.get("ns"),*value.get("result",[])] )).encode()
    need(lines[-1]==expected,case+" raw stdout/result mismatch")
    need(len(lines)==len(value.get("warmups",[]))+2,case+" raw warmup/request count")
    parsed=[]
    for rawline in lines[1:]:
        fields=rawline.split()
        need(len(fields)==4,case+" raw response shape")
        try: parsed.append(tuple(map(int,fields)))
        except ValueError: need(False,case+" noninteger raw response")
    need([x[0] for x in parsed[:-1]]==value.get("warmups",[]),case+" raw warmup timing mismatch")
    need(isinstance(value.get("stderr_raw_b64"),str),case+" raw stderr missing")

def check_complete_raw(value,case):
    check_raw_complete=lambda: base64.b64decode(value.get("stdout_raw_b64",""),validate=True)
    try: check_raw_complete(); err=base64.b64decode(value.get("stderr_raw_b64",""),validate=True)
    except Exception as exc: raise SystemExit("FAIL: "+case+" raw stream encoding") from exc
    rss=[x for x in err.splitlines() if x.startswith(b"RSS_KiB ")]
    need(len(rss)==1 and len(rss[0].split())==2 and int(rss[0].split()[1])>0,case+" raw wait4 record")

def semantic_result(value):
    result=value.get("result")
    if isinstance(result,dict): return {k:v for k,v in result.items() if k not in ("ns","mib_s","mib_s_13")}
    return result

def main(folder):
    root=Path(folder); schedule=json.loads((root/"schedule.json").read_text())
    plan=json.loads((Path(__file__).with_name("plan.json")).read_text())
    need(schedule.get("schema")==1,"schedule schema")
    need((schedule.get("product_tree"),schedule.get("base_compiler"),schedule.get("candidate_compiler")) == (plan["product_tree"],plan["base_compiler"],plan["candidate_compiler"]),"schedule pin identity")
    need(schedule.get("functional_operations")=={"total":215,"nexo":197,"pcre_only":18},"functional operation coverage")
    need(len(schedule.get("primitive_cases",[]))==28 and schedule.get("primitive_engine_series")==56,"primitive matrix coverage")
    need(len([x for x in schedule.get("items",[]) if x.get("group")=="langarena"])==2,"LangArena timing coverage")
    need(len(schedule.get("rss_items",[]))==len(schedule.get("items",[])),"RSS schedule coverage")
    identity=json.loads((root/"identity.json").read_text())
    schedule_sha=hashlib.sha256((root/"schedule.json").read_bytes()).hexdigest()
    need(identity.get("schedule_sha256")==schedule_sha,"schedule identity")
    need(identity.get("product_tree")==schedule.get("product_tree"),"product identity")
    need(identity.get("compilers")=={"base":schedule.get("base_compiler"),"candidate":schedule.get("candidate_compiler")},"compiler identity")
    need(identity.get("generator")==plan["default_generators"],"effective generator identity")
    need(identity.get("generator_overrides")=={"NEXO_PROPIO":None,"NEXO_UNIT":None,"NEXO_CC":None},"generator overrides")
    need(identity.get("schedule_items")==len(schedule["items"]) and identity.get("rss_items")==len(schedule["rss_items"]),"identity schedule counts")
    data_path=root/schedule["data_manifest"]
    need(hashlib.sha256(data_path.read_bytes()).hexdigest()==schedule.get("data_manifest_sha256"),"data manifest identity")
    log=root/"attempts.jsonl"; verify(log)
    state=inspect(root)
    need(state.get("status")=="COMPLETE" and state.get("cursor")==len(schedule["items"])+len(schedule["rss_items"]),"schedule not fully closed")
    rows=[json.loads(x) for x in log.read_text().splitlines()]
    needs=[(x["case_id"],x["kind"]) for x in schedule["items"]+schedule["rss_items"]]
    need(len(needs)==len(set(needs)),"duplicate schedule item")
    for case,kind in needs:
        selected=[r for r in rows if r.get("case")==case and r.get("kind")==kind]
        pairs=[r for r in selected if "pair" in r]
        if kind=="rss":
            need(len(pairs)==10 and sorted(r["pair"].get("index",-1) for r in pairs)==list(range(10)),case+" RSS pair coverage")
            need(sum(r["pair"].get("order")=="AB" for r in pairs)==5,case+" RSS order balance")
            for row in pairs:
                sides=row["pair"].get("sides",{})
                need(set(sides)=={"A","B"} and all(v.get("ok") and v.get("rss_kib",0)>0 for v in sides.values()),case+" RSS observations")
                need(semantic_result(sides["A"])==semantic_result(sides["B"]),case+" RSS output mismatch")
                if case in ("run.log","run.template"):
                    for side in ("A","B"): check_complete_raw(sides[side],case+" "+side)
                else:
                    for side in ("A","B"): check_raw_response(sides[side],case+" "+side)
            continue
        epochs={r.get("epoch") for r in pairs}
        good=[]
        for epoch in epochs:
            group=[r for r in pairs if r.get("epoch")==epoch]
            need(len(group)==10,case+" incomplete attempt "+str(epoch))
            need(sorted(r["pair"].get("index",-1) for r in group)==list(range(10)),case+" pair index coverage")
            need(sum(r["pair"].get("order")=="AB" for r in group)==5,case+" order balance")
            langarena=any(x["case_id"]==case and x["kind"]=="time" and x.get("group")=="langarena" for x in schedule["items"])
            if langarena:
                valid=all(set(r["pair"].get("sides",{}))=={"A","B"} and all(v.get("ok") and v.get("ns",0)>=100_000_000 for v in r["pair"]["sides"].values()) for r in group)
            else:
                valid=all(set(r["pair"].get("sides",{}))=={"A","B"} and all(v.get("ok") and v.get("ns",0)>=100_000_000 and len(v.get("warmups",[]))==2 and all(w>=100_000_000 for w in v["warmups"]) for v in r["pair"]["sides"].values()) for r in group)
            if valid:
                for row in group:
                    sides=row["pair"]["sides"]
                    need(semantic_result(sides["A"])==semantic_result(sides["B"]),case+" output mismatch")
                    if case in ("run.log","run.template"):
                        for side in ("A","B"): check_complete_raw(sides[side],case+" "+side)
                    else:
                        for side in ("A","B"): check_raw_response(sides[side],case+" "+side)
                good.append(epoch)
        need(len(good)==1,case+" needs exactly one complete valid time attempt")
    print("PASS",len(needs),"series; chain entries",len(rows))

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: verify_records.py RECORD_DIR")
    main(sys.argv[1])
