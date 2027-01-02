"""Genera un calendario nuevo desde los builders de casos del árbol fijado."""
import hashlib, importlib, json, re, sys
from pathlib import Path

PLAN=Path(__file__).with_name("plan.json")

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main(package,destination):
    package=Path(package).resolve()
    plan=json.loads(PLAN.read_text(encoding="utf-8"))
    sys.path.insert(0,str(package/"bench"))
    cases=importlib.import_module("cases")
    primitive=importlib.import_module("primitives")
    all_ops=cases.matrix()
    for mode, hashes in plan["langarena"]["source_hashes"].items():
        if cases.CONFIG[mode]["files"]!=hashes: raise ValueError("LangArena historical hashes changed: "+mode)
    applicable=[c for c in all_ops if "nexo" in c.engines]
    p_only=[c.label for c in all_ops if "nexo" not in c.engines]
    if len(all_ops)!=215 or len(applicable)!=197 or len(p_only)!=18:
        raise ValueError("functional operation coverage changed")
    selected=[]; hits=[]
    for rule in plan["operations"]["timing_selectors"]:
        matches=[c for c in applicable if re.search(rule["label_regex"],c.label)]
        if not matches: raise ValueError("selector has no cases: "+rule["label_regex"])
        if "source" in rule:
            src=cases.DATA/rule["source"]["path"]
            if src.stat().st_size!=rule["source"]["size_bytes"] or sha(src)!=rule["source"]["sha256"]:
                raise ValueError("selector source identity mismatch: "+rule["source"]["path"])
            matches=[c for c in matches if c.source==rule["source"]["path"]]
        if rule.get("size_bytes") is not None:
            allowed=set(rule["size_bytes"])
            matches=[c for c in matches if any(c.label.endswith("."+str(n)) for n in allowed)]
        if not matches: raise ValueError("selector has no matching sizes: "+rule["label_regex"])
        hits.append(dict(rule=rule,labels=[c.label for c in matches]))
        selected.extend(matches)
    unique={c.label:c for c in selected}
    if len(unique)!=len(selected): raise ValueError("overlapping timing selectors")
    labels=[c.label for c in selected]
    if labels!=plan["approved_operation_labels"]: raise ValueError("operation selector coverage/order changed")
    prim=primitive.matrix()
    if len(prim)!=plan["primitives"]["logical_cases"]: raise ValueError("primitive case count changed")
    items=[dict(case_id=c.label,kind='time',group='operations') for c in selected]
    items += [dict(case_id=c.label,kind='time',group='primitives') for c in prim]
    items += [dict(case_id=x,kind='time',group='langarena') for x in plan['langarena']['large_cases']]
    rss=[dict(case_id=x['case_id'],kind='rss',group=x['group']) for x in items]
    for i,item in enumerate(items): item['index']=i
    for i,item in enumerate(rss,start=len(items)): item['index']=i
    input_rows=[dict(path=str(f.relative_to(cases.DATA)),bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(cases.DATA.rglob("*")) if f.is_file()]
    input_manifest=Path(destination).with_name(Path(destination).stem+"-inputs.json")
    input_manifest.write_text(json.dumps({"schema":1,"files":input_rows},ensure_ascii=False,indent=2)+"\n")
    out={'schema':1,'worker_cpu':plan['cpu_per_worker'],'product_tree':plan['product_tree'],'base_compiler':plan['base_compiler'],
         'candidate_compiler':plan['candidate_compiler'],'default_generators':plan['default_generators'],'functional_operations':dict(total=215,nexo=197,pcre_only=18),
         'operation_timing':hits,'operation_timing_cases':[c.label for c in selected],
         'items':items,'rss_items':rss,'data_manifest':input_manifest.name,'data_manifest_sha256':sha(input_manifest),
         'primitive_cases':[c.label for c in prim],'primitive_engine_series':2*len(prim),
         'langarena':plan['langarena'],'protocol':plan['protocol']}
    Path(destination).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')

if __name__=="__main__":
    if len(sys.argv)!=3: raise SystemExit("usage: schedule.py PACKAGE_COPY OUTPUT.json")
    main(sys.argv[1],sys.argv[2])
