"""Sella identidad de ejecuciones sin publicar rutas absolutas."""
import argparse,hashlib,json,os,platform,sys
from pathlib import Path

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def main(source_manifest,schedule,binaries,data_manifest,routes_manifest,tools,output):
    if os.environ.get("NEXO_CACHE")!="no": raise ValueError("NEXO_CACHE must be no")
    overrides={k:os.environ.get(k) for k in ("NEXO_PROPIO","NEXO_UNIT","NEXO_CC")}
    if any(v is not None for v in overrides.values()): raise ValueError("generator overrides must be unset")
    source=json.loads(Path(source_manifest).read_text(encoding="utf-8"))
    plan=json.loads(Path(schedule).read_text(encoding="utf-8"))
    data=json.loads(Path(data_manifest).read_text(encoding="utf-8"))
    routes=json.loads(Path(routes_manifest).read_text(encoding="utf-8"))
    if source.get("product_tree")!=plan.get("product_tree"): raise ValueError("source tree mismatch")
    if sha(data_manifest)!=plan.get("data_manifest_sha256"): raise ValueError("input manifest mismatch")
    values={name:sha(path) for name,path in binaries.items()}
    identity={'schema':1,'product_tree':plan['product_tree'],'compilers':{'base':plan['base_compiler'],'candidate':plan['candidate_compiler']},
      'source_manifest_sha256':sha(source_manifest),'source_files':len(source['files']),
      'schedule_sha256':sha(schedule),'data_manifest_sha256':sha(data_manifest),'route_manifest_sha256':sha(routes_manifest),'generator_routes':routes,'binaries':values,
      'tools':{name:sha(path) for name,path in tools.items()},'python':platform.python_version(),
      'platform':platform.system(),'machine':platform.machine(),'kernel':platform.release(),
      'mem_total_kib':next(int(x.split()[1]) for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemTotal:')),
      'cpu_affinity':sorted(os.sched_getaffinity(0)),'worker_cpu':plan.get('worker_cpu',2),
      'cache':'NEXO_CACHE=no','generator':plan['default_generators'],
      'generator_overrides':overrides,
      'schedule_items':len(plan['items']),'rss_items':len(plan['rss_items'])}
    Path(output).write_text(json.dumps(identity,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--source-manifest',required=True); ap.add_argument('--schedule',required=True)
    ap.add_argument('--data-manifest',required=True); ap.add_argument('--routes-manifest',required=True); ap.add_argument('--output',required=True)
    ap.add_argument('--binary',action='append',default=[]); ap.add_argument('--tool',action='append',default=[])
    a=ap.parse_args()
    def parse(rows):
        out={}
        for item in rows:
            k,v=item.split("=",1)
            if k in out: raise SystemExit("duplicate identity key")
            out[k]=v
        return out
    main(a.source_manifest,a.schedule,parse(a.binary),a.data_manifest,a.routes_manifest,parse(a.tool),a.output)
