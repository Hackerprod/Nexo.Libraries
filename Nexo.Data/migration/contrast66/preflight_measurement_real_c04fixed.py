#!/usr/bin/env python3
"""Auditor adversarial real C: hardlink-copies evidence and tests four mutations."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

MODES=("-B","-O","-OO")


def require(ok: bool, detail: object) -> None:
    if not ok: raise SystemExit(f"error: {detail}")


def identity(path: Path) -> dict[str, object]:
    h,size=hashlib.sha256(),0
    with path.open("rb") as f:
        while chunk:=f.read(1024*1024): h.update(chunk); size+=len(chunk)
    return {"bytes":size,"sha256":h.hexdigest()}


def store(path: Path, value: object) -> None:
    path.unlink(missing_ok=True)
    path.write_text(json.dumps(value,sort_keys=True,indent=2)+"\n",encoding="utf-8")


def run(verifier: Path, inputs: Path, evidence: Path, reference: Path, binaries: Path,
        plan: Path, mode: str, synthetic: bool=False) -> dict[str,object]:
    cmd=[sys.executable,mode,str(verifier),"--inputs",str(inputs),"--evidence",str(evidence),
         "--input-reference",str(reference),"--binary-reference",str(binaries),"--plan-source",str(plan)]
    if synthetic: cmd.append("--synthetic")
    proc=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300,check=False)
    return {"mode":mode,"status":proc.returncode,"stdout":proc.stdout.decode("utf-8","replace"),
            "stderr":proc.stderr.decode("utf-8","replace")}


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("verifier","inputs","evidence","input-reference","binary-reference","plan-source","output"):
        p.add_argument("--"+name,type=Path,required=True)
    args=p.parse_args()
    verifier=args.verifier.resolve(strict=True); inputs=args.inputs.resolve(strict=True)
    evidence=args.evidence.resolve(strict=True); reference=args.input_reference.resolve(strict=True)
    binaries=args.binary_reference.resolve(strict=True); plan=args.plan_source.resolve(strict=True)
    output=args.output.resolve(); require(not output.exists(),"refusing to overwrite preflight evidence")
    output.mkdir(parents=True)
    cases=("wrong-order","manifest-cell-order","duplicate-cell","plan-cell-order",
           "missing-control-capture","changed-control-capture","wrong-m-program-name","oracle-mismatch")
    results=[]
    for name in cases:
        target=output/name
        shutil.copytree(evidence,target/"evidence",copy_function=os.link)
        inp=inputs; ref=reference
        plan_for_case=plan
        manifest_path=target/"evidence"/"manifest.json"
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
        if name=="wrong-order":
            record=manifest["cells"][0]; record["pair_order"]=[["B","A"],["A","B"]]*3
            series=target/"evidence"/record["key"]/"series.json"
            d=json.loads(series.read_text(encoding="utf-8"));d["pair_order"]=record["pair_order"];store(series,d)
            store(manifest_path,manifest)
        elif name=="manifest-cell-order":
            manifest["cells"][0],manifest["cells"][1]=manifest["cells"][1],manifest["cells"][0]
            store(manifest_path,manifest)
        elif name=="duplicate-cell":
            manifest["cells"][1]=dict(manifest["cells"][0])
            store(manifest_path,manifest)
        elif name=="plan-cell-order":
            source=plan.read_text(encoding="utf-8")
            require("    return result\n" in source,"cannot create plan-order mutation")
            plan_for_case=target/"measurement_plan_reordered.py"
            plan_for_case.write_text(source.replace("    return result\n","    return result[1:] + result[:1]\n",1),encoding="utf-8")
        elif name=="missing-control-capture":
            file=target/"evidence"/manifest["cells"][0]["key"]/"control-before-A"/"launcher.stdout"
            file.unlink()
        elif name=="changed-control-capture":
            file=target/"evidence"/manifest["cells"][0]["key"]/"control-before-A"/"launcher.stdout"
            file.unlink();file.write_bytes(b"tampered\n")
        elif name=="wrong-m-program-name":
            record=next(x for x in manifest["cells"] if x["cell"]["program"]=="original")
            record["cell"]["program"]="M-original"
            series=target/"evidence"/record["key"]/"series.json"
            d=json.loads(series.read_text(encoding="utf-8"));d["cell"]["program"]="M-original";store(series,d)
            store(manifest_path,manifest)
        else:
            inp=target/"inputs"
            shutil.copytree(inputs,inp,copy_function=os.link)
            oracle=inp/"csv-6400"/"C1"
            data=oracle.read_bytes();oracle.unlink();oracle.write_bytes(data+b"!\n")
            ref_data=json.loads(reference.read_text(encoding="utf-8"))
            ref_data["datasets"]["csv-6400"]["C1"]=identity(oracle)
            ref=target/"input-reference.json";store(ref,ref_data)
            manifest["input_identity"]["datasets"]=ref_data["datasets"]
            store(manifest_path,manifest)
        runs=[run(verifier,inp,target/"evidence",ref,binaries,plan_for_case,mode) for mode in MODES]
        accepted=all(item["status"]!=0 for item in runs)
        results.append({"case":name,"all_modes_rejected":accepted,"runs":runs})
    report={"schema":"nexo-data-real-c-verifier-preflight-v1","formal_timing":False,
            "source_manifest_sha256":identity(evidence/"manifest.json")["sha256"],
            "modes":list(MODES),"cases":results,"all_rejected":all(x["all_modes_rejected"] for x in results)}
    store(output/"results.json",report)
    require(report["all_rejected"],"one real-C evidence mutation passed")
    print(f"PASS: {len(cases)} real-C mutations rejected under normal, -O and -OO")


if __name__=="__main__": main()
