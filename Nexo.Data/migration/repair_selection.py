"""Cierra los controles de las copias elegidas. El producto, su compilación y los tiempos se sellan aparte."""
import argparse
from pathlib import Path

from common import HERE, RESULTS, ROOT, files, git, read, require, same_record, save, utc
import repair_alias as alias
import repair_classes as classes
import repair_equiv as equivalent
import repair_errors as errors
import repair_problem as problem
import repair_sites as sites
import repair_slice_review as review
from repair_coverage import DECISION
from repair_rejected import adverse
from repair_schedule import LABELS, check
from repair_slice_code import sources
from repair_slices import HIST, LOCKS, changes, load
from repair_text import check as text
from verify import stamp

TOOLS=["repair_selection.py","repair_alias.py","repair_problem.py","repair_classes.py","repair_equiv.py",
       "repair_errors.py","repair_sites.py","repair_slice_review.py","repair_schedule.py","repair_slice_code.py",
       "repair_slices.py","repair_text.py","repair_rejected.py","verify.py"]
PUBLISHED="11e47c16c56b6467bb22f2288d46634be5387eeb"
CHANGED={"bench/main.n","engine/csv.n",*LOCKS}
CONSUMER={"bench/main.n"}
TEXT={"engine/csv.n",*LOCKS}


def corrected(a,b,side):
    """La retirada de la traducción temprana restaura inferencias también con el desescape."""
    before={row[0]:row[1:] for row in a["costs"]["bench"]}
    after={row[0]:row[1:] for row in b["costs"]["bench"]}
    require(len(before)==len(a["costs"]["bench"]) and len(after)==len(b["costs"]["bench"]),"Función duplicada")
    change=changes(before,after)
    wanted={"Checked","Io","Report","NewWorker","Integer","Reduce","Worker.Add","Worker.Totals","Combine"}
    require(change==wanted and set(after)-set(before)=={"Report"} and not set(before)-set(after),side)
    for name in change:
        if name=="Report":
            same_record(after[name],["maybe",[],["no_block","no_suspend"]],"Report")
            continue
        alloc="always" if name=="NewWorker" else "maybe"
        same_record(before[name],[alloc,[],["no_block","no_suspend"]],name)
        want=["no_io","no_block","no_suspend"]
        if name in ("Checked","Io"):
            alloc="never"
            want.insert(0,"no_alloc")
        same_record(after[name],[alloc,[],want],name)
    return {name:dict(previous=before.get(name),restored=after[name]) for name in sorted(change)}


def differences(copies):
    expected={"AL":CONSUMER,"BR":CONSUMER,"TF":CONSUMER,"BT":TEXT,"RF":TEXT,"BF":CHANGED,
              "AF":CHANGED|{"engine/plan.n","engine/table.n","engine/writer.n","examples/consumer/main.n"}}
    result={}
    for key,want in expected.items():
        a,b=(copies[x] for x in key)
        paths=changes(a["product"],b["product"])
        generated=changes(a["generated"],b["generated"])
        require(paths==want and generated==({"adapter/nexo.lock"} if TEXT<=want else set()),key)
        result[key]=dict(product=sorted(paths),generated=sorted(generated))
        if key in ("BT","RF"):
            same_record(a["costs"],b["costs"],"Inferencias con el desescape")
    base=corrected(copies["L"],copies["A"],"L/A")
    for first,last in ("BR","TF"):
        same_record(corrected(copies[first],copies[last],first+last),base,"Mismas inferencias restauradas")
    return dict(changes=result,inferences=base,
                candidate={p:copies["F"]["product"][p] for p in sorted(CHANGED)})


def previous():
    # El historial de C conserva también las condiciones que no se vuelven a medir.
    aliases=HIST/"owned"
    alias.check(read(aliases/"alias-B.json"),aliases)
    problem.review(aliases)
    paths={"docs/diagnostico-desescape-migracion.md":DECISION,
           "migration/evidence/correction/classification.json":PUBLISHED,
           "migration/evidence/studies/series/cli-C2-4.1.json":PUBLISHED,
           "migration/evidence/studies/checks/cli.json":PUBLISHED,
           "migration/evidence/implementation/summary.json":PUBLISHED}
    for name,commit in paths.items():
        require((ROOT/name).read_bytes()==git("show",f"{commit}:Nexo.Data/{name}"),name)
    cli=read(HIST/"studies/series/cli-C2-4.1.json")
    require((cli["variant"],cli["state"],cli["case"],cli["workers"])==("cli","valid","C2",4),
            "L/A ya se comparó en C2 a cuatro")
    return dict(decision=DECISION,classification=PUBLISHED,prior=files(ROOT,paths),rejection=adverse())


def inspect(folder,local):
    history=previous()
    row=classes.verify(folder,local)
    paths=["classification.json","coverage.json"]
    for side,plan in row["data"]["orders"].items():
        check(plan,row["data"]["classes"],side=="D")
    copies={x:load(x,folder/"choices",local) for x in LABELS}
    paths.extend(f"choices/{x}.json" for x in LABELS)
    for kind,a,b in equivalent.PRIOR:
        equivalent.verify(kind,a,b,folder=folder)
        paths.append(f"equivalence/{kind}-{a}-{b}.json")
    for x in LABELS:
        msg=read(folder/"errors"/(x+".json"))
        errors.check(msg,x,folder)
        text(x,read(folder/"text"/(x+".json")),folder)
        with sources():
            review.trace(folder,x,"own",0)
        paths.extend([f"errors/{x}.json",f"text/{x}.json",f"counts/{x}-own-build.json",
                      f"counts/{x}-own-0-1.json"])
    for x in "AF":
        sites.verify(x,read(folder/"sites"/(x+".json")),folder)
        paths.append(f"sites/{x}.json")
    return dict(tools=files(HERE,TOOLS),historical=history,controls=files(folder,paths),
                classes=row["data"]["classes"],selected=differences(copies))


def verify(folder=RESULTS,local=False):
    row=read(folder/"selection.json")
    require(stamp(row["start"])<stamp(row["end"]),"Orden del registro de copias")
    same_record(row["data"],inspect(folder,local),"La selección previa al producto cambió")
    for name in row["data"]["controls"]:
        source=read(folder/name)
        if "end" in source:
            require(stamp(source["end"])<stamp(row["start"]),"Control posterior a la decisión")
    return row


if __name__=="__main__":
    arg=argparse.ArgumentParser()
    action=arg.add_mutually_exclusive_group(required=True)
    action.add_argument("--check",type=Path)
    action.add_argument("--write",action="store_true")
    arg.add_argument("--local",action="store_true")
    opts=arg.parse_args()
    if opts.write:
        path=RESULTS/"selection.json"
        require(not path.exists(),"No sustituir la selección")
        start=utc()
        data=inspect(RESULTS,True)
        save(path,dict(start=start,end=utc(),data=data))
    else:
        data=verify(opts.check,opts.local)["data"]
    print("Cambios de F frente a B",data["selected"]["candidate"],flush=True)
