"""Verifica o restaura el bundle deduplicado de evidencia del piloto."""
import argparse, hashlib, json, os, shutil
from pathlib import Path

EXPECTED_SOURCE_SEAL = "825012da63ead3a35d0b511f7a9bfb47500af61f42c053aae78a3f0e150af2df"

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def safe_relative(value):
    p=Path(value)
    if p.is_absolute() or not p.parts or any(x in ("..","") for x in p.parts):
        raise ValueError("unsafe relative path in portable map")
    return p

def verify(bundle):
    bundle=Path(bundle)
    manifest=json.loads((bundle/"portable-sha256.json").read_text(encoding="utf-8"))
    if manifest.get("schema")!=1: raise ValueError("portable manifest schema")
    for row in manifest.get("files",[]):
        path=bundle/safe_relative(row["path"])
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=row["bytes"] or sha(path)!=row["sha256"]:
            raise ValueError("portable file mismatch: "+row["path"])
    summary=json.loads((bundle/"pilot-portable.json").read_text(encoding="utf-8"))
    if sha(bundle/"sha256.json")!=summary.get("source_sha256_manifest") or summary.get("source_sha256_manifest")!=EXPECTED_SOURCE_SEAL:
        raise ValueError("historical pilot seal identity mismatch")
    original=json.loads((bundle/"sha256.json").read_text(encoding="utf-8"))
    expected={r["path"]:r for r in original["files"] if r["path"].startswith("outputs/")}
    sidecars=[r for r in original["files"] if not r["path"].startswith("outputs/")]
    if len(sidecars)!=7: raise ValueError("historical non-output inventory count mismatch")
    for row in sidecars:
        path=bundle/safe_relative(row["path"])
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=row["bytes"] or sha(path)!=row["sha256"]:
            raise ValueError("historical evidence sidecar mismatch: "+row["path"])
    mapping=json.loads((bundle/"outputs-map.json").read_text(encoding="utf-8"))
    rows=mapping.get("outputs",[])
    if len(rows)!=120 or len(rows)!=len(expected): raise ValueError("output map coverage mismatch")
    anchors=set()
    for row in rows:
        name=safe_relative(row["original_path"]).as_posix()
        anchor=safe_relative(row["anchor_path"])
        prior=expected.get(name)
        if prior is None or (row["bytes"],row["sha256"])!=(prior["bytes"],prior["sha256"]):
            raise ValueError("output map differs from historical sealed inventory: "+name)
        source=bundle/anchor
        if source.stat().st_size!=row["bytes"] or sha(source)!=row["sha256"]:
            raise ValueError("output anchor mismatch: "+name)
        anchors.add(row["anchor_path"])
    if len(anchors)!=3 or len(list((bundle/"anchors").iterdir()))!=3:
        raise ValueError("unexpected unique anchor count")
    return {"portable_files":len(manifest["files"]),"mapped_outputs":len(rows),"unique_anchors":len(anchors),"status":"PASS"}

def restore(bundle,destination):
    info=verify(bundle)
    bundle=Path(bundle); destination=Path(destination)
    if destination.exists(): raise ValueError("restore destination already exists")
    mapping=json.loads((bundle/"outputs-map.json").read_text(encoding="utf-8"))["outputs"]
    destination.mkdir(parents=True)
    anchor_dir=destination/"anchors"
    anchor_dir.mkdir()
    anchor_sources={row["anchor_path"] for row in mapping}
    for relative in sorted(anchor_sources):
        source=bundle/safe_relative(relative)
        target=anchor_dir/safe_relative(relative).name
        shutil.copy2(source,target)
        if target.stat().st_size!=source.stat().st_size or sha(target)!=sha(source):
            raise ValueError("private restored anchor copy mismatch: "+relative)
    for row in mapping:
        src=anchor_dir/safe_relative(row["anchor_path"]).name
        out=destination/safe_relative(row["original_path"])
        out.parent.mkdir(parents=True,exist_ok=True)
        try: os.link(src,out)
        except OSError: shutil.copyfile(src,out)
    # Verify every reconstructed path, size and digest after writing it.
    for row in mapping:
        out=destination/safe_relative(row["original_path"])
        if out.stat().st_size!=row["bytes"] or sha(out)!=row["sha256"]:
            raise ValueError("restored output mismatch: "+row["original_path"])
    return {**info,"restored_outputs":len(mapping),"destination":destination.name}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("bundle")
    parser.add_argument("--restore-to")
    args=parser.parse_args()
    result=restore(args.bundle,args.restore_to) if args.restore_to else verify(args.bundle)
    print(json.dumps(result,ensure_ascii=False))
