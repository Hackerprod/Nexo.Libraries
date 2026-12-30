"""Relaciona condiciones, copias de alcance y ejecutables. No mide ni decide identidades por tamaño."""
import argparse
from pathlib import Path

from common import HERE, RESULTS, SEED, SETS, digest, files, read, require, same_record, save, utc
import matrix
import repair_equiv as equivalent
import repair_reach as reach
from repair_schedule import ALL, LABELS
from repair_slice_code import sources
import repair_slice_counts as counters
import repair_slice_files as csv
from repair_slice_review import match
from repair_slices import APPROVAL, DISCARD, load
from verify import stamp

DECISION="fe7869dbc509173a4130c3227f2876c5b8ffe2c0"
PROOF="a56072274c97d1e19038a7763233fb64b486f013"
TOOLS=["repair_coverage.py","repair_equiv.py","repair_reach.py","repair_schedule.py","repair_slice_counts.py",
       "repair_slice_files.py","repair_slice_review.py","repair_slice_route.py","repair_slices.py"]
# Una copia de alcance de la carga puede compartirse entre los dos canales. El control de transporte es aparte.
MIXED={"A":"A","L":"A","B":"B","R":"B","T":"T","F":"T"}
# Campos del CSV que se pueden contrastar entre consumidores sin igualar estructuras no ejecutadas.
READ=("Header","Scanned","Selected","Filtered","Cells","TextCells","Decode","ReadCsv","Retained",
      "EndText","Escape","Pairs","EscapedBytes","Copied","Omitted","Discarded")


def coordinate(cell):
    n,case,workers,kind=cell
    return n,case if kind=="data" else "M",workers


def labels(cell):
    return LABELS if cell[3]=="data" else "ABT"


def key(label,cell):
    n,case,w=coordinate(cell)
    return f"counts/{label}-{case}-{n}-{w}.json"


def needed():
    grouped={}
    for cell in ALL:
        n,case,w=coordinate(cell)
        for label in labels(cell):
            grouped.setdefault(key(label,cell),(label,n,case,w))
    return grouped


def pending(folder):
    """Lista los mandatos faltantes sin ejecutar el compilador ni los programas."""
    for name,(label,n,case,w) in needed().items():
        if not (folder/name).exists():
            print("python3 -B migration/repair_slice_counts.py",label,"--cases",case,"--rows",n,"--workers",w)


def verified_counts(folder):
    rows={}
    builds={}
    inputs={}
    for item in SETS:
        data=read(folder/"csv-inputs"/(item+".json"))
        csv.check(data,item)
        inputs[item]=data
    for path,(label,n,case,w) in needed().items():
        kind="M" if case=="M" else "C"
        if (label,kind) not in builds:
            build=read(folder/"counts"/f"{label}-{kind}-build.json")
            counters.check_build(build,label,kind,folder)
            builds[label,kind]=build
        row=read(folder/path)
        counters.validate(row,builds[label,kind],case,n,w,label)
        if case in ("C1","M"):
            csv.align(inputs[("mixed" if case=="M" else "csv")+"-"+str(n)],row)
        rows[path]=row
    return rows


def same_csv(rows):
    controls=("output","inputs")
    baseline=rows["A"]
    for label,row in rows.items():
        for name in controls:
            same_record(row[name],baseline[name],"Oráculo y datos en "+label)
        totals=counters.totals(row)
        base=counters.totals(baseline)
        same_record({k:totals[k] for k in READ},{k:base[k] for k in READ},"Recorrido de datos en "+label)
        if row["case"]=="C1":
            match(baseline,row,label in "TF")
    for a,b in ("AL","BR","TF"):
        first,second=(counters.totals(rows[x]) for x in (a,b))
        same_record(first,second,"Restituir solo la traducción de errores mantiene los contadores")


def same_mixed(rows):
    # Solo las columnas del lector pueden cambiar sus anexos y ampliaciones al desescapar.
    match(rows["A"],rows["B"],False)
    match(rows["B"],rows["T"],True)
    for row in rows.values():
        same_record(row["counters"]["129"],{"Query":1200},"Trabajo de Data durante las respuestas")


def summarize(cell,rows):
    result={}
    selected={x:rows[key(x,cell)] for x in labels(cell)}
    if cell[3]=="data":
        same_csv(selected)
    else:
        same_mixed(selected)
    for label,row in selected.items():
        result[label]=dict(path=key(label,cell),counts={k:v for k,v in counters.totals(row).items() if v},
                           binary=row["binary"],output=row["output"])
    return dict(cell=list(cell),samples=result,
                assigned=({x:x for x in LABELS} if cell[3]=="data" else MIXED))


def evidence(folder,local=False):
    # Las igualdades de M se comprueban en el ELF completo antes de asociar registros de otras etiquetas.
    for label in LABELS:
        load(label,folder/"choices",local=local)
    paths=[]
    for kind,first,second in equivalent.MANDATORY:
        equivalent.verify(kind,first,second,folder=folder,local=local)
        paths.append(f"equivalence/{kind}-{first}-{second}.json")
    with sources():
        for label in LABELS:
            for kind in "CM":
                reach.verify(folder,label,kind,local=local)
                paths.extend(f"{area}/{label}-{kind}.json" for area in ("addresses","native","reach"))
            paths.append(f"choices/{label}.json")
    rows=verified_counts(folder)
    paths.extend(rows)
    paths.extend(f"csv-inputs/{x}.json" for x in SETS)
    paths.extend(f"counts/{x}-C-build.json" for x in LABELS)
    paths.extend(f"counts/{x}-M-build.json" for x in "ABT")
    table={matrix.key(cell):summarize(cell,rows) for cell in ALL}
    require(set(table)=={matrix.key(cell) for cell in ALL},"Tabla incompleta")
    for n in (6400,SEED):
        for x in "ABT":
            # El reparto de archivos no debe alterar el orden de las filas e índices en el proceso mixto.
            a,b=[rows[f"counts/{x}-M-{n}-{w}.json"] for w in (1,4)]
            for field in ("parts","order","primary","capacity","output","inputs"):
                same_record(a[field],b[field],f"{field} y trabajadores de {x}")
    return dict(instrumentation=files(HERE,TOOLS),records=files(folder,sorted(set(paths))),
                approval=APPROVAL,discard=DISCARD,proof=PROOF,decision=DECISION,conditions=table)


def verify(folder=RESULTS,local=False):
    row=read(folder/"coverage.json")
    require(stamp(row["start"])<stamp(row["end"]),"Orden del cotejo de condiciones")
    same_record(row["data"],evidence(folder,local),"Vinculación de programa, condición y alcance")
    return row


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    actions=parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--pending",action="store_true")
    actions.add_argument("--write",action="store_true")
    actions.add_argument("--check",type=Path)
    parser.add_argument("--local",action="store_true")
    args=parser.parse_args()
    if args.pending:
        pending(RESULTS)
    elif args.write:
        path=RESULTS/"coverage.json"
        require(not path.exists(),"No sustituir el cotejo de alcance")
        start=utc()
        data=evidence(RESULTS,True)
        save(path,dict(start=start,end=utc(),data=data))
    else:
        verify(args.check,args.local)
