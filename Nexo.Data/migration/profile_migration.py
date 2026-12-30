"""Perfiles explicativos sin tomar tiempos de las ejecuciones instrumentadas."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from common import (DEST, HISTORY, INPUT, RESULTS, ROOT, SEED, WORK, digest, fingerprint,
                    read, require, same_record, save, scrub, setup, utc)
import run
from verify import stamp
sys.path.insert(0, str(ROOT/"tests"))
from profile_csv import sampled_functions

OPTIONS = ("base","direct","writer","sortby","merge","cli","implementation-A","implementation-B")
CASES = ("C1","C2","C3","C4","M")


def binary(folder, variant, case):
    if variant.startswith("implementation-"):
        side=variant[-1]
        path=Path("implementation")/side/"out"/("mixed-build/integrated" if case=="M" else "data-bench")
        origin=folder/"implementation"/(side+".json")
        record=read(origin)
        checksum=record["executables"][str(path.relative_to(Path("implementation")/side/"out"))]
    else:
        require(case!="M","M se perfila sobre las integraciones finales")
        path=Path("studies")/variant/"out/data-bench"
        origin=folder/"studies/checks"/(variant+".json")
        record=read(origin)
        checksum={k:record["executables"]["bench"][k] for k in ("bytes","sha256")}
    return path,checksum,dict(binary=checksum,build=fingerprint([origin]),compiler=record["compiler"],
                              variant=variant,case=case,package=record["package"])


def arguments(path, case, workers):
    cmd=["gp-collect-app","-p","1","-o","capture.er","$WORK/"+str(path)]
    if case=="M":
        prefix=f"$INPUT/mixed-{SEED}"
        return cmd+["batch","--data",prefix+"/shards","--queries",prefix+"/queries.jsonl","--threads",str(workers)]
    return cmd+[case,f"$INPUT/csv-{SEED}/shards","output",str(workers)]


def verify(folder, report):
    case,variant,n = (report[k] for k in ("case","variant","workers"))
    require(stamp(report["start"]) < stamp(report["end"]), "Cronología")
    require(case in CASES and variant in OPTIONS and type(n) is int and n in (1,4), "Perfil")
    require(n==1 or case in ("C2","M"),"Número de trabajadores")
    require(len(set(report["affinity"])) == n and all(type(c) is int and c >= 0 for c in report["affinity"]), "Afinidad")
    path,checksum,expected=binary(folder,variant,case)
    same_record(expected,{k:report[k] for k in expected},"Binarios y compilador")
    require(report["compiler"]["revision"]==DEST,"Revisión")
    same_record(report["command"],arguments(path,case,n),"Orden del perfil")
    group="mixed" if case=="M" else "csv"
    original=read(HISTORY/f"{group}-{SEED}.json")
    same_record(report["input"],original["manifest"]["inputs"],"Entradas")
    same_record(report["output"],original["oracle"]["outputs"][case],"Resultado")
    require(report["status"]==0 and len(report["functions"])>=2 and
            any(s.endswith("<Total>") for s in report["functions"]),"Perfil sin datos")


def profile(case,variant,n):
    start=utc()
    path,checksum,record=binary(RESULTS,variant,case)
    same_record(checksum,fingerprint([WORK/path]),"Ejecutable distinto del comprobado")
    group="mixed" if case=="M" else "csv"
    folder=INPUT/f"{group}-{SEED}"
    manifest=read(folder/"manifest.json")
    for rel,expected in manifest["files"].items():
        same_record(fingerprint([folder/"shards"/rel]),{k:expected[k]for k in ("bytes","sha256")},rel)
    if case=="M":
        same_record(fingerprint([folder/"queries.jsonl"]),manifest["inputs"]["queries"],"Consultas")
    command=arguments(path,case,n)
    expanded=[s.replace("$WORK/",str(WORK)+"/").replace("$INPUT/",str(INPUT)+"/")for s in command]
    with TemporaryDirectory(dir=WORK) as tmp:
        home=Path(tmp)
        env=dict(run.configured(n),LC_ALL="C")
        with run.pinned(n):
            proc=subprocess.run(expanded,capture_output=True,env=env,cwd=home,timeout=300)
        require(proc.returncode==0,(proc.stderr[:2000],case))
        if case=="M":
            end=(folder/"M").read_bytes()
            require(proc.stdout.endswith(end),"Respuesta mixta incompleta")
            output=digest(end)
        else:
            output=run.same(home/"output",folder/case)
        top=sampled_functions(home/"capture.er",env)
        top=[scrub(s.replace(tmp,"$PROFILE"))for s in top]
        record.update(status=proc.returncode,start=start,end=utc(),command=command,workers=n,
                      input=manifest["inputs"],output=output,affinity=run.CPUS[:n],functions=top)
    verify(RESULTS,record)
    return record


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--variant",choices=OPTIONS,required=True)
    parser.add_argument("--case",choices=CASES,required=True)
    parser.add_argument("--workers",choices=(1,4),type=int,default=1)
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    name=Path("profiles")/f"{args.variant}-{args.case}-{args.workers}.json"
    if args.check:
        data = read(args.check / name)
        same_record((data["variant"], data["case"], data["workers"]),
                    (args.variant, args.case, args.workers), "Perfil distinto")
        verify(args.check, data)
    else:
        setup()
        require(not (RESULTS/name).exists(),"No repetir perfiles completados")
        require(args.workers==1 or args.case in ("C2","M"),"Configuración no admitida")
        record=profile(args.case,args.variant,args.workers)
        save(RESULTS/name,record)


if __name__=="__main__":
    main()
