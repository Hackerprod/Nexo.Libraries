#!/usr/bin/env python3
"""Preflight sintético del verificador C04fix con nombres exactos del runner real."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def ident(data: bytes) -> dict[str, object]:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def expected_ready(rows: int) -> bytes:
    return f'{{"ready":true,"records":{rows},"json":{rows//2},"csv":{rows//2}}}\n'.encode()


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    path.write_bytes(data)


def make_fixture(root: Path, role: str, binary_reference: dict) -> tuple[Path, Path, Path]:
    root.mkdir(parents=True,exist_ok=False)
    inputs, evidence = root / "inputs", root / "evidence"
    inputs.mkdir(); evidence.mkdir()
    for size in (6400, 640000, 6400000):
        folder = inputs / f"csv-{size}"; folder.mkdir()
        for name in ("C1", "C2", "C2top", "C3", "C4"):
            (folder / name).write_bytes((name + str(size) + "\n").encode())
    for size in (6400, 6400000):
        folder = inputs / f"mixed-{size}"; folder.mkdir()
        (folder / "M").write_bytes(expected_ready(size) + b"x\n" * 1200)
        (folder / "queries.jsonl").write_bytes(b'{"qid":1}\n' * 1200)
    programs = (("C1", (6400,640000,6400000), (1,)), ("C2", (6400,640000,6400000), (1,4)),
                ("C2one", (6400,6400000), (1,)), ("C3", (6400,640000,6400000), (1,)),
                ("C4", (6400,640000,6400000), (1,)))
    cells=[]
    for program,scales,workers in programs:
        for size in scales:
            for count in workers:cells.append({"program":program,"rows":size,"workers":count,"channel":"file"})
    for program in ("original","integrated"):
        for size in (6400,6400000):
            for count in (1,4):
                for channel in ("pipe","pty"):cells.append({"program":program,"rows":size,"workers":count,"channel":channel})
    ref=binary_reference["binaries"]
    bins={**{f"A-{name}":ref["base_bench"] for name in ("C1","C2","C2one","C3","C4")},
          **{f"B-{name}":ref["pin_bench"] for name in ("C1","C2","C2one","C3","C4")},
          "A-original":ref["base_m_original"],"A-integrated":ref["base_m_integrated"],
          "B-original":ref["pin_m_original"],"B-integrated":ref["pin_m_integrated"]}
    launcher={"bytes":10,"sha256":"1"*64};meter={"bytes":20,"sha256":"2"*64}
    witnesses=evidence/"witnesses";witnesses.mkdir()
    records=[]
    for cell in cells:
        program,size,n,channel=(cell[k] for k in ("program","rows","workers","channel"))
        key="-".join(map(str,(program,size,n,channel)));folder=evidence/key;folder.mkdir()
        cprogram=program.startswith("C")
        if cprogram:
            oracle_path=inputs/f"csv-{size}"/("C2" if program=="C2one" else program)
            oracle=ident(oracle_path.read_bytes());witnesses_for={}
            for side in ("A","B"):
                witness=f"witnesses/{program}-{size}-{side}.output.gz";p=evidence/witness
                if not p.exists():
                    with p.open("wb") as raw:
                        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as zipped:zipped.write(oracle_path.read_bytes())
                witnesses_for[side]=(witness,ident(p.read_bytes()))
        elif channel=="pty":
            oracle_path=inputs/f"mixed-{size}"/"M";oracle=ident(oracle_path.read_bytes())
        else:
            oracle_path=inputs/f"mixed-{size}"/"M";answer=oracle_path.read_bytes().split(b"\n",1)[1]
            oracle={"bytes":len(answer),"sha256":hashlib.sha256(answer).hexdigest()}
        control_before=[];control_after=[]
        for when,output_list in (("before",control_before),("after",control_after)):
            for side in ("A","B"):
                cdir=folder/f"control-{when}-{side}";cdir.mkdir()
                if not cprogram and channel=="pipe":
                    result={"estado":0,"salida":hashlib.sha256(b"").hexdigest()[:16],"filas":0,"total":0.001,"cpu":0.01,"GiB":0.001}
                    control_out=json.dumps(result,sort_keys=True).encode()+b"\n"
                    raw={"status":0,"meter":result,"stdout":ident(control_out),"stderr":ident(b"")}
                    write(cdir/"meter.stdout",control_out);write(cdir/"meter.stderr",b"")
                else:
                    result={"status":0,"rss_kib":500,"elapsed_ns":1,"cpu_s":0.01}
                    control_out=json.dumps(result,sort_keys=True).encode()+b"\n"
                    raw={"status":0,"launcher":result,"launcher_stdout":ident(control_out),"launcher_stderr":ident(b"")}
                    write(cdir/"launcher.stdout",control_out);write(cdir/"launcher.stderr",b"")
                entry={"side":side,"rss_kib":1048.576 if not cprogram and channel=="pipe" else 500,"status":0,"raw":raw}
                write(cdir/"control.json",json.dumps(entry,sort_keys=True,indent=2).encode()+b"\n");output_list.append(entry)
        first_pair=["B","A"] if role=="D" else ["A","B"]
        other_pair=["A","B"] if role=="D" else ["B","A"]
        pairs=[first_pair if i%2==0 else other_pair for i in range(6)]
        warmups=[];samples=[]
        for warmup_index,side in enumerate(first_pair,1):
            warmup_dir=folder/f"warmup-{side}";warmup_dir.mkdir()
            bkey=program
            binary=bins[f"{side}-{bkey}"]
            if cprogram:
                warmup_output=oracle;ww,wi=witnesses_for[side]
                app=b'{"ns":100}\n';err=b""
                write(warmup_dir/"application.stdout",app);write(warmup_dir/"application.stdout.err",err)
                raw={"status":0,"launcher":{"status":0,"rss_kib":5000,"elapsed_ns":100,"cpu_s":0.01},
                     "launcher_stdout":ident(b'{"ok":true}\n'),"launcher_stderr":ident(b"")}
                write(warmup_dir/"launcher.stdout",b'{"ok":true}\n');write(warmup_dir/"launcher.stderr",b"")
                out_path,err_path="application.stdout","application.stdout.err"
                stdout_id,stderr_id=ident(app),ident(err)
                metrics={"operation_ns":100,"wall_ns":100,"cpu_s":0.01,"rss_kib":5000}
            elif channel=="pipe":
                warmup_output=None;ww=wi=None
                info={"estado":0,"salida":oracle["sha256"][:16],"filas":1200,"total":1.0,
                      "listo":0.1,"consultas":0.8,"cpu":0.01,"GiB":0.004}
                meter_bytes=json.dumps(info,sort_keys=True).encode()+b"\n"
                raw={"status":0,"meter":info,"stdout":ident(meter_bytes),"stderr":ident(b"")}
                write(warmup_dir/"meter.stdout",meter_bytes);write(warmup_dir/"meter.stderr",b"")
                out_path,err_path="meter.stdout","meter.stderr"
                stdout_id,stderr_id=raw["stdout"],raw["stderr"]
                metrics={"operation_ns":None,"wall_ns":1000000000,"ready_ns":100000000,"answers_ns":800000000,"cpu_s":0.01,"rss_kib":4194.304}
            else:
                warmup_output=oracle;ww=wi=None;app=oracle_path.read_bytes();err=b""
                write(warmup_dir/"application.stdout",app);write(warmup_dir/"application.stdout.err",err)
                raw={"status":0,"launcher":{"status":0,"rss_kib":5000,"elapsed_ns":100,"ready_ns":10,"answers_ns":80,"cpu_s":0.01},
                     "launcher_stdout":ident(b'{"ok":true}\n'),"launcher_stderr":ident(b"")}
                write(warmup_dir/"launcher.stdout",b'{"ok":true}\n');write(warmup_dir/"launcher.stderr",b"")
                out_path,err_path="application.stdout","application.stdout.err"
                stdout_id,stderr_id=ident(app),ident(err)
                metrics={"operation_ns":None,"wall_ns":100,"ready_ns":10,"answers_ns":80,"cpu_s":0.01,"rss_kib":5000}
            warmup={"side":side,"cell":cell,"command":["$BIN"],"binary_before":binary,"binary_after":binary,
                    "status":0,"matched_oracle":None if channel=="pipe" and not cprogram else True,
                    "matched_summary":True if channel=="pipe" and not cprogram else None,
                    "output_match_basis":"meter-16-hex-prefix-and-1200-row-count; C02 separately verifies complete bytes"
                    if channel=="pipe" and not cprogram else "byte-exact-output-against-oracle",
                    "stdout":stdout_id,"stderr":stderr_id,"output":warmup_output,
                    "oracle":oracle,"witness":ww,"witness_identity":wi,"stdout_path":out_path,"stderr_path":err_path,
                    "metrics":metrics,"launcher":raw,"exact":True,"warmup_index":warmup_index,"launch_dominated":False}
            write(warmup_dir/"sample.json",json.dumps(warmup,sort_keys=True,indent=2).encode()+b"\n")
            warmups.append(warmup)
        for pair_index,pair in enumerate(pairs,1):
            for side in pair:
                sample_dir=folder/f"pair-{pair_index}-{side}";sample_dir.mkdir()
                bkey=program
                binary=bins[f"{side}-{bkey}"]
                app=b'{"ns":100}\n';err=b""
                if cprogram:
                    output=oracle;witness,widentity=witnesses_for[side]
                    write(sample_dir/"application.stdout",app);write(sample_dir/"application.stdout.err",err)
                    raw={"status":0,"launcher":{"status":0,"rss_kib":5000,"elapsed_ns":100,"cpu_s":0.01},"launcher_stdout":ident(b'{"ok":true}\n'),"launcher_stderr":ident(b"")}
                    write(sample_dir/"launcher.stdout",b'{"ok":true}\n');write(sample_dir/"launcher.stderr",b"")
                    out_path,err_path="application.stdout","application.stdout.err"
                    metric={"operation_ns":100,"wall_ns":100,"cpu_s":0.01,"rss_kib":5000}
                    stdout_id,stderr_id=ident(app),ident(err)
                elif channel=="pty":
                    output=oracle;witness=None;widentity=None
                    write(sample_dir/"application.stdout",oracle_path.read_bytes());write(sample_dir/"application.stdout.err",err)
                    raw={"status":0,"launcher":{"status":0,"rss_kib":5000,"elapsed_ns":100,"ready_ns":10,"answers_ns":80,"cpu_s":0.01},"launcher_stdout":ident(b'{"ok":true}\n'),"launcher_stderr":ident(b"")}
                    write(sample_dir/"launcher.stdout",b'{"ok":true}\n');write(sample_dir/"launcher.stderr",b"")
                    out_path,err_path="application.stdout","application.stdout.err"
                    metric={"operation_ns":None,"wall_ns":100,"ready_ns":10,"answers_ns":80,"cpu_s":0.01,"rss_kib":5000}
                    stdout_id,stderr_id=ident(oracle_path.read_bytes()),ident(err)
                else:
                    output=None;witness=None;widentity=None
                    info={"estado":0,"salida":oracle["sha256"][:16],"filas":1200,"total":1.0,
                          "listo":0.1,"consultas":0.8,"cpu":0.01,"GiB":0.004}
                    meter_bytes=json.dumps(info,sort_keys=True).encode()+b"\n"
                    raw={"status":0,"meter":info,"stdout":ident(meter_bytes),"stderr":ident(b"")}
                    write(sample_dir/"meter.stdout",meter_bytes);write(sample_dir/"meter.stderr",b"")
                    out_path,err_path="meter.stdout","meter.stderr"
                    metric={"operation_ns":None,"wall_ns":1000000000,"ready_ns":100000000,"answers_ns":800000000,"cpu_s":0.01,"rss_kib":4194.304}
                    stdout_id,stderr_id=raw["stdout"],raw["stderr"]
                s={"side":side,"cell":cell,"command":["$BIN"],"binary_before":binary,"binary_after":binary,
                   "status":0,"matched_oracle":None if channel=="pipe" and not cprogram else True,
                   "matched_summary":True if channel=="pipe" and not cprogram else None,
                   "output_match_basis":"meter-16-hex-prefix-and-1200-row-count; C02 separately verifies complete bytes"
                   if channel=="pipe" and not cprogram else "byte-exact-output-against-oracle",
                   "stdout":stdout_id,"stderr":stderr_id,"output":output,"oracle":oracle,
                   "witness":witness,"witness_identity":widentity,"stdout_path":out_path,"stderr_path":err_path,
                   "metrics":metric,"launcher":raw,"exact":True,"pair_index":pair_index,"launch_dominated":False}
                write(sample_dir/"sample.json",json.dumps(s,sort_keys=True,indent=2).encode()+b"\n");samples.append(s)
        summary={}
        metric_names=set(k for r in samples for k,v in r["metrics"].items() if isinstance(v,(int,float)) and not isinstance(v,bool))
        for m in metric_names:
            vals=[]
            for i in range(6):
                l,r=samples[i*2:i*2+2];a,b=(l["metrics"][m],r["metrics"][m]);vals.append((a,b))
            ratios=[1.0]*6;diff=[0]*6
            summary[m]={"ratios_pin_over_base":ratios,"excluded_rss_pair_indices":[],"unresolved_pair_indices":[],"ratio_median":1.0,"ratio_mad":0.0,
                        "ratio_min":1.0,"ratio_max":1.0,"differences_pin_minus_base":diff,"difference_median":0,
                        "difference_mad":0,"difference_min":0,"difference_max":0}
        records.append({"cell":cell,"key":key,"role":role,"warmup_order":first_pair,"pair_order":pairs,
                        "controls_before":control_before,"warmups":warmups,"samples":samples,"controls_after":control_after,
                        "control_high_kib":{side:max(x["rss_kib"] for x in (*control_before,*control_after) if x["side"]==side) for side in ("A","B")},
                        "control_low_kib":{side:min(x["rss_kib"] for x in (*control_before,*control_after) if x["side"]==side) for side in ("A","B")},
                        "summary":summary,"launcher_sha256":launcher,"meter_sha256":meter})
    input_identity={"product_tree":"a"*40,"sources":{"synthetic":{"bytes":1,"sha256":"3"*64}},"datasets":{"synthetic":{"bytes":1,"sha256":"4"*64}}}
    reference={"schema":"synthetic-reference","product_tree":input_identity["product_tree"],"sources":input_identity["sources"],"datasets":input_identity["datasets"]}
    write(root/"reference.json",json.dumps(reference,sort_keys=True,indent=2).encode()+b"\n")
    manifest={"schema":"nexo-data-timed-series-v1","authorization":"synthetic-preflight-c04fixed","role":role,"timeout_seconds":300,
              "meter_precision":{"seconds_fields_decimals":3,"cpu_seconds_decimals":2,"GiB_fields_decimals":3,"time_quantum_ns":1000000,
                                 "zero_policy":"preserve raw zero; exclude from ratios and record pair index"},
              "functional_references":{"M_pipe_complete_bytes":"../evidence-transport-c02/README.md"},
              "input_identity":input_identity,"initial_binaries":bins,"launcher":launcher,"meter":meter,"cells":records}
    write(evidence/"manifest.json",json.dumps(manifest,sort_keys=True,indent=2).encode()+b"\n")
    return inputs,evidence,root/"reference.json"


def verify_command(verifier: Path, inputs: Path, evidence: Path, reference: Path,
                   binary_reference: Path, plan_source: Path, mode: str) -> dict[str, object]:
    command=[sys.executable,mode,str(verifier),"--inputs",str(inputs),"--evidence",str(evidence),
             "--input-reference",str(reference),"--binary-reference",str(binary_reference),
             "--plan-source",str(plan_source),"--synthetic"]
    proc=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60,check=False)
    return {"mode":mode,"command":["python3",mode,"verify_measurement_series_c04fixed.py","--inputs","$INPUTS",
            "--evidence","$EVIDENCE","--input-reference","$SYNTHETIC_REFERENCE",
            "--binary-reference","$C01_BINARY_REFERENCE","--plan-source","$PLAN_SOURCE","--synthetic"],
            "status":proc.returncode,"stdout":proc.stdout.decode('utf-8','replace'),"stderr":proc.stderr.decode('utf-8','replace')}


def find_cell(manifest: dict, predicate) -> dict:
    matches = [record for record in manifest["cells"] if predicate(record["cell"])]
    require(len(matches) == 1, "synthetic mutation target is not unique")
    return matches[0]


def save_sample(evidence: Path, record: dict, sample: dict) -> None:
    sample_dir = evidence / record["key"] / f"pair-{sample['pair_index']}-{sample['side']}"
    write(sample_dir / "sample.json", json.dumps(sample, sort_keys=True, indent=2).encode() + b"\n")


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verifier",type=Path,required=True)
    parser.add_argument("--binary-reference",type=Path,required=True)
    parser.add_argument("--plan-source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();verifier=args.verifier.resolve(strict=True);binary_reference_path=args.binary_reference.resolve(strict=True)
    plan_source=args.plan_source.resolve(strict=True);output=args.output.resolve()
    binary_reference=json.loads(binary_reference_path.read_text(encoding="utf-8"))
    require(verifier.is_file() and not verifier.is_symlink(),"verifier must be regular")
    require(not output.exists(),"preflight output must be new")
    output.mkdir(parents=True)
    cases={
      "wrong_timeout":lambda m,inp:m.update(timeout_seconds=299),
      "wrong_order":lambda m,inp:m["cells"][0].update(pair_order=[["B","A"],["B","A"]]*3),
      "manifest_cell_order":lambda m,inp:m["cells"].__setitem__(slice(0,2),list(reversed(m["cells"][:2]))),
      "manifest_duplicate_cell":lambda m,inp:m["cells"].__setitem__(1,dict(m["cells"][0])),
      "plan_cell_order":lambda m,inp:None,
      "missing_cell":lambda m,inp:m["cells"].pop(),
      "binary_identity":lambda m,inp:m["cells"][0]["samples"][0].update(binary_after={"bytes":1,"sha256":"f"*64}),
      "capture_missing":lambda m,inp:None,
      "rss_over_limit":lambda m,inp:m["cells"][0]["controls_before"][0].update(rss_kib=25000),
      "sample_rss_over_limit":lambda m,inp:m["cells"][0]["samples"][0]["metrics"].update(rss_kib=300000),
      "timeout_status":lambda m,inp:m["cells"][0]["samples"][0].update(status="timeout",exact=False),
      "instrument_identity":lambda m,inp:m["cells"][0].update(meter_sha256={"bytes":1,"sha256":"f"*64}),
      "content_mismatch":lambda m,inp:m["cells"][0]["samples"][0].update(output={"bytes":9,"sha256":"f"*64}),
      "oracle_mismatch":lambda m,inp:(inp/"csv-6400"/"C1").write_bytes(b"altered\n"),
      "control_capture_mismatch":lambda m,inp:None,
      "meter_short_hash_claimed_exact":lambda m,inp:None,
      "wrong_m_ready_scale":lambda m,inp:None,
      "wrong_m_query_count":lambda m,inp:None,
      "zero_time_unresolved":lambda m,inp:None,
    }
    results_by_role={}
    valid_by_role={}
    for role in ("C","D"):
        baseline=output/f"valid-{role}"
        inputs,evidence,reference=make_fixture(baseline,role,binary_reference)
        modes=("-B","-O","-OO")
        valid_by_role[role]=[verify_command(verifier,inputs,evidence,reference,binary_reference_path,plan_source,mode)
                            for mode in modes]
        role_results=[]
        for name,mutate in cases.items():
            target=output/f"{role}-{name}"
            shutil.copytree(baseline,target,copy_function=os.link)
            inp,ev,ref=target/"inputs",target/"evidence",target/"reference.json"
            plan_for_case=plan_source
            m=json.loads((ev/"manifest.json").read_text())
            changed_sample=None
            changed_record=None
            if name=="capture_missing":
                (ev/"C1-6400-1-file"/"pair-1-A"/"application.stdout").unlink()
            elif name=="rss_over_limit":
                mutate(m,inp)
                entry=m["cells"][0]["controls_before"][0]
                f=ev/"C1-6400-1-file"/"control-before-A"/"control.json";write(f,json.dumps(entry,sort_keys=True,indent=2).encode()+b"\n")
            elif name=="control_capture_mismatch":
                f=ev/"C1-6400-1-file"/"control-before-A"/"launcher.stdout";f.unlink();f.write_bytes(b"altered\n")
            elif name=="oracle_mismatch":
                f=inp/"csv-6400"/"C1";f.unlink();f.write_bytes(b"altered\n")
            elif name=="meter_short_hash_claimed_exact":
                changed_record=find_cell(m,lambda c:c["program"]=="original" and c["rows"]==6400 and c["workers"]==1 and c["channel"]=="pipe")
                changed_sample=changed_record["samples"][0]
                changed_sample.update(matched_oracle=True,matched_summary=None,output=changed_sample["oracle"],
                                      output_match_basis="byte-exact-output-against-oracle")
            elif name=="wrong_m_ready_scale":
                path=inp/"mixed-6400"/"M";data=path.read_bytes().split(b"\n",1)
                path.unlink();path.write_bytes(b'{"ready":true,"records":0,"json":0,"csv":0}\n'+data[1])
            elif name=="wrong_m_query_count":
                path=inp/"mixed-6400"/"queries.jsonl";path.unlink();path.write_bytes(b'{"qid":1}\n'*1199)
            elif name=="zero_time_unresolved":
                changed_record=find_cell(m,lambda c:c["program"]=="original" and c["rows"]==6400 and c["workers"]==1 and c["channel"]=="pipe")
                changed_sample=changed_record["samples"][0]
                changed_sample["metrics"]["ready_ns"]=0
                meter=changed_sample["launcher"]["meter"]
                meter["listo"]=0.0
                changed_dir=ev/changed_record["key"]/f"pair-{changed_sample['pair_index']}-{changed_sample['side']}"
                meter_bytes=json.dumps(meter,sort_keys=True).encode()+b"\n"
                write(changed_dir/"meter.stdout",meter_bytes)
                meter_identity=ident(meter_bytes)
                changed_sample["stdout"]=meter_identity
                changed_sample["launcher"]["stdout"]=meter_identity
            elif name=="plan_cell_order":
                source=plan_source.read_text(encoding="utf-8")
                require("    return result\n" in source,"cannot create plan-order mutation")
                altered=source.replace("    return result\n","    return result[1:] + result[:1]\n",1)
                plan_for_case=target/"measurement_plan_reordered.py"
                plan_for_case.write_text(altered,encoding="utf-8")
            else:
                mutate(m,inp)
            if changed_sample is not None:
                save_sample(ev,changed_record,changed_sample)
            write(ev/"manifest.json",json.dumps(m,sort_keys=True,indent=2).encode()+b"\n")
            if name in {"binary_identity","content_mismatch","sample_rss_over_limit","timeout_status"}:
                changed_record=m["cells"][0]
                changed_sample=changed_record["samples"][0]
                save_sample(ev,changed_record,changed_sample)
            run_results=[verify_command(verifier,inp,ev,ref,binary_reference_path,plan_for_case,mode) for mode in modes]
            role_results.append({"case":name,"runs":run_results,"rejected_all_modes":all(r["status"]!=0 for r in run_results)})
        results_by_role[role]=role_results
    all_negatives=[case for values in results_by_role.values() for case in values]
    result={"schema":"nexo-data-measurement-preflight-c04fixed-v1","valid_fixtures":{
             role:{"cells":33,"normal_o_and_oo":runs} for role,runs in valid_by_role.items()},
            "negative_cases_by_role":results_by_role,"all_negatives_rejected":all(r["rejected_all_modes"] for r in all_negatives)}
    write(output/"results.json",json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2).encode()+b"\n")
    require(all(r["status"]==0 for runs in valid_by_role.values() for r in runs),"synthetic valid series did not pass")
    require(result["all_negatives_rejected"],"one or more adversarial series mutations passed")
    print(f"PASS: C/D valid 33-cell fixtures; {len(all_negatives)} mutations rejected under normal, -O and -OO")


if __name__=="__main__":
    main()
