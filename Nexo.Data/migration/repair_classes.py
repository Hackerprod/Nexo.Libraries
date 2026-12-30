"""Clases por condición, con testigos de instrucciones ordinarias en caminos de éxito."""
import argparse
from itertools import combinations
from pathlib import Path

from common import HERE, RESULTS, digest, files, read, require, same_record, save, utc
import matrix
import repair_coverage as coverage
import repair_equiv as equivalent
import repair_reach as reach
from repair_elf import symbol
from repair_schedule import ALL, LABELS, MIXED, orders
import repair_slice_review as review
import repair_transport as transport
from verify import stamp

TOOLS=["repair_classes.py","repair_coverage.py","repair_reach.py","repair_equiv.py","repair_transport.py",
       "repair_schedule.py","repair_slice_review.py"]
# Se seleccionan las instrucciones comunes incluso a los perfiles que omiten el comercio.
REQUIRED={"C":{"Main":"nx_thread","Worker_Add":"Worker_Read","Cursor_Scan":"Worker_Read","Decode":"Worker_Read"},
          "M":{"Cursor_Scan":"DataCsv","Decode":"DataCsv"}}


def entry(record,fn,caller):
    incoming=record["direct"][fn]
    members=[k for k in record["heads"] if symbol(k)==fn]
    require(len(members)==1,"Clones ambiguos en "+fn)
    name=members[0]
    require(all(i["destination"]==name for i in incoming),"Destino distinto en "+fn)
    occurrences=[i["address"] for i in incoming if symbol(i["caller"])==caller]
    require(occurrences,"Ruta sin llamada de "+caller+" a "+fn)
    # Una integración en otro sitio podría evitar la entrada ordinaria. No basta encontrar su símbolo.
    mapped=record["references"][fn]
    require(all(k==name or k==name+".cold" for k in mapped),"Otra integración de "+fn)
    head=record["heads"][name]
    after=record["following"][name]
    require(head[-1]["op"]=="jb" and head[-2]["op"]=="cmp" and head[-2]["operands"].startswith("rbp,")
            and any("fs:" in x["operands"] for x in head) and after,"Comprobación de pila")
    require(head[-1]["target"]!=after[0]["address"],"Rama de pila")
    if fn=="Decode":
        require(after[-1]["op"]=="call" and symbol(after[-1]["destination"])=="Slice_U8_ToText",
                "La comprobación de pila válida debe llevar a la conversión del registro")
    ops=lambda rows:[x["op"] for x in rows if x["op"] not in ("nop","endbr64")]
    return dict(function=name,via=caller,sites=occurrences,start=head[0]["address"],
                guard=head[-1]["address"],continued=after[0]["address"],last=after[-1]["address"],
                head=ops(head),following=ops(after))


def witnesses(folder,label,kind):
    row=read(folder/"reach"/f"{label}-{kind}.json")["data"]
    return {fn:entry(row,fn,parent) for fn,parent in REQUIRED[kind].items()}


def compare(first,second):
    # Se descartan por completo los operandos, incluidos registros, direcciones y tamaños de pila.
    diff=[]
    for name,left in first.items():
        right=second[name]
        for part in ("head","following"):
            if left[part]!=right[part]:
                diff.append([name,part])
    return diff


def routes(folder):
    result={}
    for label in "BT":
        for kind in "CM":
            path=folder/"routes"/f"{label}-{kind}.json"
            row=read(path)["decisions"]
            result[label+"-"+kind]=dict(record=digest(path.read_bytes()),sites=row["span"],loop=row["loop"])
    return result


def classify(cell,summary,blocks,route):
    kind="C" if cell[3]=="data" else "M"
    samples=summary["samples"]
    require(summary["cell"]==list(cell) and set(samples)==set(coverage.labels(cell)), "Cobertura de la condición")
    for label,row in samples.items():
        counts=row["counts"]
        require(counts.get("ReadCsv",0)>0 and counts.get("Decode",0)>0 and counts.get("Scanned",0)>0,
                "No se leyó y convirtió una entrada válida")
        if kind=="M":
            require(counts.get("ReadPart")==128 and counts.get("Query")==1200,"Proceso mixto incompleto")
    # Los alias de M deben concordar tanto en estas rutas como en la prueba completa de sus ELF.
    if kind=="M":
        for group in MIXED:
            same_record(blocks[group[0]],blocks[group[1]],"Comienzos y sitios en programas del mismo grupo")
    comparisons={}
    for a,b in combinations(coverage.labels(cell),2):
        evidence=compare(blocks[a],blocks[b])
        ca,cb=samples[a]["counts"],samples[b]["counts"]
        if a=="B" and b=="T" and (kind=="M" or cell[1]=="C1"):
            require(ca["Escape"]==cb["Escape"]>0 and ca["Slices"]==ca["Replaces"]==ca["Escape"] and
                    cb.get("Slices",0)==cb.get("Replaces",0)==cb.get("Span",0)==0 and
                    cb["Search"]==2*ca["Escape"],"Cambio observable en el texto")
            require(len(route["B-"+kind]["sites"])==2 and not route["T-"+kind]["sites"] and
                    route["T-"+kind]["loop"], "Faltan los sitios ordinarios de desescape")
            evidence.append(["Append","Span.Text → IndexOfByte"])
        require(evidence,("Sin diferencia efectiva demostrada",cell,a,b))
        comparisons[a+b]=evidence
    return dict(coverage=matrix.key(cell),profile=kind,comparisons=comparisons,
                classes=([x for x in LABELS] if kind=="C" else list(MIXED)))


def decision(folder,local):
    base=coverage.verify(folder,local)
    review.verify(folder,False)
    for label in ("A","O","B","T"):
        for w in (1,4):
            transport.verify(folder,label,6400,w)
    proof=routes(folder)
    blocks={kind:{label:witnesses(folder,label,kind) for label in LABELS} for kind in "CM"}
    by_cell={matrix.key(c):classify(c,base["data"]["conditions"][matrix.key(c)],blocks[
             "C" if c[3]=="data" else "M"],proof) for c in ALL}
    classes={k:r["classes"] for k,r in by_cell.items()}
    repeats=["transport/"+f"{lab}-6400-{w}-{chan}.json" for lab in ("A","O","B","T")
             for w in (1,4) for chan in transport.CHANNELS]
    return dict(tools=files(HERE,TOOLS),coverage=digest((folder/"coverage.json").read_bytes()),
                transport=files(folder,repeats),blocks=blocks,routes=proof,conditions=by_cell,
                classes=classes,orders={side:orders(classes,side=="D") for side in "CD"})


def verify(folder=RESULTS,local=False):
    row=read(folder/"classification.json")
    require(stamp(read(folder/"coverage.json")["end"])<stamp(row["start"])<stamp(row["end"]),
            "Orden de la clasificación")
    same_record(row["data"],decision(folder,local),"Clasificación de las identidades")
    return row


if __name__=="__main__":
    arg=argparse.ArgumentParser()
    group=arg.add_mutually_exclusive_group(required=True)
    group.add_argument("--write",action="store_true")
    group.add_argument("--check",type=Path)
    arg.add_argument("--local",action="store_true")
    opts=arg.parse_args()
    if opts.write:
        path=RESULTS/"classification.json"
        require(not path.exists(),"Conservar la primera clasificación")
        start=utc()
        data=decision(RESULTS,True)
        save(path,dict(start=start,end=utc(),data=data))
    else:
        data=verify(opts.check,opts.local)["data"]
    for key,groups in data["classes"].items():
        print(key,groups)
