#!/usr/bin/env python3
"""Una respuesta funcional por fila Nexo; no calibra lotes ni publica tiempos."""
import json, subprocess, sys
from pathlib import Path


def main(package, binary):
    package=Path(package).resolve()
    sys.path.insert(0,str(package/"bench"))
    import cases
    jobs=cases.matrix()
    selected=[c for c in jobs if "nexo" in c.engines]
    skipped=[c.label for c in jobs if "nexo" not in c.engines]
    rows=[]
    for case in selected:
        command=[str(binary),*map(str,case.args())]
        p=subprocess.Popen(command,cwd=package,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            ready=p.stdout.readline().strip()
            if ready!="READY": raise RuntimeError("missing READY")
            p.stdin.write("1\n"); p.stdin.flush()
            fields=p.stdout.readline().split()
            if len(fields)!=4: raise RuntimeError("bad result line")
            values=tuple(map(int,fields))
            case.check(values[1:],1)
            p.stdin.write("0\n"); p.stdin.flush(); p.stdin.close()
            tail=p.stdout.read(); stderr=p.stderr.read(); code=p.wait(timeout=10)
            if code or tail or stderr: raise RuntimeError("bad close")
            rows.append(dict(case=case.label,op=case.op,status="ok",result=list(values[1:])))
        except BaseException as exc:
            p.kill(); p.wait()
            rows.append(dict(case=case.label,op=case.op,status="failed",error=type(exc).__name__))
            raise
    result=dict(total=len(jobs),executed=len(selected),skipped_pcre_only=len(skipped),skipped=skipped,rows=rows)
    out=package/"bench/.work/operations-functional.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print("rows",len(jobs),"nexo",len(selected),"pcre-only",len(skipped),"failed",sum(r["status"]!="ok" for r in rows))

if __name__=="__main__":
    if len(sys.argv)!=3: raise SystemExit("usage: operations-functional.py PACKAGE NEXO_BINARY")
    main(sys.argv[1],sys.argv[2])
