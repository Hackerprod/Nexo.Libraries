#!/usr/bin/env python3
"""Verifica identidad, cobertura y crudos del contraste funcional sellado."""
import hashlib, json, sys, tarfile
from pathlib import Path

PRODUCT="062e14463a1a2f614f000d8031d3a6fb7f1a790c"
BASE="b87b8031c08f1e1afec119aa438cf64d5ae7d989"
PIN="66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024"
CHECKSUMS=[117,1554169905,2439432,3554506535]

def require(condition, message):
    if not condition: raise SystemExit("FAIL: "+message)

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def main(folder):
    folder=Path(folder)
    m=json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
    require(m.get("schema")==1,"schema")
    require(m.get("product_tree")==PRODUCT,"product tree")
    require(m.get("base_compiler")==BASE and m.get("candidate_compiler")==PIN,"compiler SHAs")
    require(m.get("side") in ("b87b8031","66b077bf"),"side")
    generator="base-default" if m["side"]=="b87b8031" else "own-default"
    require(m.get("generator")==generator,"generator identity")
    require(m.get("binary_sha256") and len(m["binary_sha256"])==64,"binary SHA")
    require(m.get("cpu")==2 and m.get("cache")=="NEXO_CACHE=no","runtime config")
    tools=m.get("instrument_sha256",{})
    for name in ("matrix.json","operations-functional.py","verify_manifest.py"):
        require(tools.get(name)==sha(folder.parent.parent/name),"instrument SHA "+name)
    files=m.get("files")
    require(isinstance(files,list) and {x.get("path") for x in files}=={"cli.json","checks.json","functional-records.tar.gz","source-sha256.json","routes.json","deadline-checks.json"},"file coverage")
    for row in files:
        p=folder/row["path"]
        require(p.is_file() and not p.is_symlink(),"missing/unsafe file "+row["path"])
        require(p.stat().st_size==row.get("bytes") and sha(p)==row.get("sha256"),"integrity mismatch "+row["path"])
    routes=json.loads((folder/"routes.json").read_text(encoding="utf-8"))
    require(len(routes)==5 and all(x.get("exit")==0 and len(x.get("binary_sha256",""))==64 for x in routes),"executable/source route coverage")
    for row in routes:
        expected="C-default" if m["side"]=="b87b8031" else "own-default"
        ctools=["gcc"] if expected=="C-default" else []
        require(row.get("generator")==expected and row.get("c_tools")==ctools,"effective generator for "+row.get("source","?"))
    deadlines=json.loads((folder/"deadline-checks.json").read_text(encoding="utf-8"))
    require(deadlines.get("source_commit")=="274c88772504254e6b558d81cfe14ddf46baac7e","deadline tool source")
    require(deadlines.get("fast",{}).get("limits",{}).get("at_limit")==5 and deadlines.get("fast",{}).get("limits",{}).get("rejected_live")==5 and deadlines.get("fast",{}).get("limits",{}).get("rejected_replay")==5,"deadline stage limits")
    require(deadlines.get("ready",{}).get("ready",{}).get("exception")=="TimeoutError" and deadlines["ready"]["ready"].get("elapsed_s",0)>=90,"READY deadline")
    checks=json.loads((folder/"checks.json").read_text(encoding="utf-8"))
    diff=checks["differential"]
    require(diff.get("cases")==12525 and diff.get("valid")==10440 and diff.get("invalid")==2085 and diff.get("unexplained")==0,"differential summary")
    require(checks.get("prefix_pairs")==42432 and checks.get("prefix_patterns")==51 and checks.get("prefix_divergences")==0,"prefix summary")
    require(checks.get("langarena_checksums")==CHECKSUMS,"LangArena checksums")
    gp=checks.get("generator_probe",{})
    if m["side"]=="66b077bf": require(gp=={"default_build_exit":0,"default_gcc_invocations":0,"cc_gcc_build_exit":0,"cc_gcc_invocations":1,"override_variables_unset":True,"cc_argument":"--cc gcc"},"generator effective-route probe")
    v=checks["verified"]
    require(len(v.get("stress",[]))==9 and len(v.get("metrics",[]))==49,"stress/metrics coverage")
    audit=v.get("audit",[])
    require(len(audit)==3 and all(x.rsplit(" ",1)[-1]=="0" for x in audit),"audit allocation counts")
    cli=json.loads((folder/"cli.json").read_text(encoding="utf-8"))
    require(len(cli)==7 and all(x.get("code")==0 for x in cli),"CLI command coverage/status")
    sources=json.loads((folder/"source-sha256.json").read_text(encoding="utf-8"))
    require(sources.get("product_tree")==PRODUCT and len(sources.get("files",[]))==81,"source coverage")
    require(len({x.get("path") for x in sources["files"]})==81 and all(len(x.get("sha256",""))==64 for x in sources["files"]),"source manifest")
    with tarfile.open(folder/"functional-records.tar.gz","r:gz") as tar:
        members={x.name:x for x in tar.getmembers() if x.isfile()}
        required={"bench/.work/operations-functional.json","tests/.work/inputs.jsonl","tests/.work/answers.jsonl","tests/.work/summary.json","tests/.work/prefixes.jsonl","tests/.work/prefix-divergences.jsonl","tests/.work/verify/verified.json","langarena-functional.json"}
        require(set(members)==required,"archive member coverage")
        inputs=tar.extractfile(members["tests/.work/inputs.jsonl"]).read().splitlines()
        answers=tar.extractfile(members["tests/.work/answers.jsonl"]).read().splitlines()
        prefixes=tar.extractfile(members["tests/.work/prefixes.jsonl"]).read().splitlines()
        divergences=tar.extractfile(members["tests/.work/prefix-divergences.jsonl"]).read()
        require(len(inputs)==12525 and len(answers)==12525,"corpus/answer coverage")
        answer_rows=[json.loads(x) for x in answers]
        require([x.get("id") for x in answer_rows]==list(range(12525)),"answer identifiers")
        summary=json.load(tar.extractfile(members["tests/.work/summary.json"]))
        require(summary==diff,"captured differential summary")
        captured=json.load(tar.extractfile(members["tests/.work/verify/verified.json"]))
        require(captured==v,"captured resource evidence")
        require(len(prefixes)==51 and divergences==b"","prefix records")
        ops=json.load(tar.extractfile(members["bench/.work/operations-functional.json"]))
        require(ops.get("total")==215 and ops.get("executed")==197 and ops.get("skipped_pcre_only")==18,"operations coverage")
        require(len(ops.get("rows",[]))==197 and all(x.get("status")=="ok" for x in ops["rows"]),"operations results")
        arena=json.load(tar.extractfile(members["langarena-functional.json"]))
        observed=[r["checksum"] for mode in ("test","run") for r in arena[mode]]
        require(observed==CHECKSUMS,"LangArena captured checksums")
    print("PASS",m["side"],"files",m["product_tree"],m["base_compiler"],m["candidate_compiler"],generator)

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: verify_manifest.py EVIDENCE_DIR")
    main(sys.argv[1])
