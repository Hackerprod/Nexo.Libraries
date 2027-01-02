"""Sella/verifica prefijo y archivos de evidencia por SHA; no borra datos."""
import hashlib,json,os,sys
from pathlib import Path
from journal import verify

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def inventory(root):
    rows=[]
    for p in sorted(Path(root).rglob("*")):
        if p.is_symlink(): raise ValueError("symlink in evidence")
        if p.is_file() and p.name!="sha256.json":
            rows.append(dict(path=str(p.relative_to(root)),bytes=p.stat().st_size,sha256=sha(p)))
    return rows

def seal(root):
    root=Path(root); verify(root/"attempts.jsonl")
    result={'schema':1,'identity_sha256':sha(root/"identity.json"),'schedule_sha256':sha(root/"schedule.json"),
            'ledger_entries':verify(root/"attempts.jsonl"),'files':inventory(root)}
    (root/"sha256.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')

def check(root):
    root=Path(root); expected=json.loads((root/"sha256.json").read_text())
    if expected['identity_sha256']!=sha(root/"identity.json") or expected['schedule_sha256']!=sha(root/"schedule.json"):
        raise SystemExit("identity/schedule changed")
    if expected['ledger_entries']!=verify(root/"attempts.jsonl") or expected['files']!=inventory(root):
        raise SystemExit("evidence files/prefix changed")
    return True

if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1] not in ("seal","check"): raise SystemExit("usage: seal.py seal|check DIRECTORY")
    seal(sys.argv[2]) if sys.argv[1]=="seal" else check(sys.argv[2])
