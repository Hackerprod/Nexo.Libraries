"""Sitios de llamada y comienzos de funciones ordinarias para contrastar con los contadores por caso."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from common import HERE, RESULTS, digest, files, read, require, same_record, save, utc
import repair_elf as elf
import repair_map as mapping
from repair_slice_code import LABELS, sources
from verify import hash_record, stamp

TOOLS=["repair_reach.py","repair_map.py","repair_elf.py","repair_slice_code.py","repair_slices.py"]
WATCH={
    "C": set(elf.WATCH["C"]) | {"Combine","Write","Map_I64_Totals_Add","Reducer_Position",
                              "Reducer_Create","List_U8_TryReserve","Worker_New"},
    "M": set(elf.WATCH["M"]) | {"AccountRows","DayRows","Get","Worker","Emit","QueryJob_Run"}
}
DIRECT=re.compile(r"^([0-9a-f]+) <([^>]+)>$")
RIP=re.compile(r"\[rip(?:[+-]0x[0-9a-f]+)?\]")
SUFFIX=re.compile(r"\+(?:0x)?[0-9a-f]+$")
CALL=re.compile(r"\b(f[0-9]+_\w+)\(")


def instruction(item):
    """Conserva saltos, destinos y la referencia a C. No exporta rutas absolutas embebidas."""
    row={k:item[k] for k in ("address","op","operands","destination","target","source","c_line")
         if k in item}
    val=dict(item.get("value",{}))
    if val:
        if "bytes" in val:
            val["window"]=digest(bytes.fromhex(val.pop("bytes")))
        row["reference"]=val
    return row


def emitted(p,watched):
    result=defaultdict(list)
    for line,text in enumerate(p.c,1):
        owner=p.function[line]
        if not owner or text.startswith("static "):
            continue
        for function in CALL.findall(text):
            key=elf.symbol(function)
            if key in watched:
                result[key].append(dict(callee=function,caller=owner,line=line))
    return dict(result)


def direct_calls(p,watched):
    result=defaultdict(list)
    for caller,body in p.groups.items():
        for addr,op,operand in body:
            if op not in ("call","jmp"):
                continue
            match=DIRECT.fullmatch(operand)
            if not match or caller==SUFFIX.sub("",match[2]):
                continue
            key=elf.symbol(match[2])
            if key in watched:
                row=instruction(p.rows(caller,addr,addr+1)[0])
                require(p.symbols.get(row["target"])==row["destination"],"Destino directo sin resolver")
                result[key].append(dict(caller=caller,**row))
    return dict(result)


def beginning(p,raw):
    """Hasta la primera transferencia de control inclusive, sin decidir qué rama toma la carga."""
    head=[]
    for item in p.rows(raw):
        head.append(instruction(item))
        if item["op"].startswith(("j","call","ret","loop","ud2","hlt")):
            break
    return head


def following(p,raw,head):
    """Comienzo del siguiente bloque contiguo. La evidencia de ruta decide cuándo se alcanza."""
    rows=[]
    for item in p.rows(raw,head[-1]["address"]+1) if len(head)<len(p.groups[raw]) else []:
        rows.append(instruction(item))
        if item["op"].startswith(("j","call","ret","loop","ud2","hlt")):
            break
    return rows


def collect(label,kind):
    p=mapping.Program(label,kind)
    focus=WATCH[kind]
    record=read(RESULTS/"native"/f"{label}-{kind}.json")
    sources=defaultdict(Counter)
    heads={}
    windows={}
    for key,body in p.groups.items():
        if elf.symbol(key) in focus or key in record["symbols"]:
            heads[key]=beginning(p,key)
            if elf.symbol(key) in ("Main","Worker_Read","Worker_Add","Cursor_Scan","Decode","DataCsv","KeepBlock"):
                windows[key]=following(p,key,heads[key])
        for addr,_,_ in body:
            _,line=p.map.get(addr,(None,None))
            if line and elf.symbol(p.function[line]) in focus:
                sources[elf.symbol(p.function[line])][key]+=1
    return dict(variant=label,case=kind,binary=record["binary"],emitted=emitted(p,focus),
                direct=direct_calls(p,focus),heads=heads,following=windows,
                references={k:dict(sorted(v.items())) for k,v in sources.items()})


def shape(rows):
    """Vista para localizar diferencias. Requiere revisión de las ramas, constantes y llamadores."""
    normalized=[]
    for r in rows:
        operand=RIP.sub("[rip]",r["operands"].partition("#")[0].strip())
        if "destination" in r:
            operand=elf.symbol(SUFFIX.sub("",r["destination"]))
        if r["op"] not in ("nop","endbr64"):
            normalized.append((r["op"],operand))
    return normalized


def audit(row,folder,label,kind):
    before=read(folder/"native"/f"{label}-{kind}.json")
    require(row["variant"]==label and row["case"]==kind,"Variante y aplicación")
    same_record(row["binary"],before["binary"],"Origen de los sitios")
    require(set(before["symbols"])<=set(row["heads"]),"Falta un símbolo conocido")
    for key,values in row["direct"].items():
        require(key in WATCH[kind] and values,"Destino vigilado")
        for call in values:
            target=DIRECT.fullmatch(call["operands"])
            require(target and call["op"] in ("call","jmp") and call["destination"]==target[2] and
                    call["target"]==int(target[1],16) and elf.symbol(target[2])==key,"Llamada directa")
            head=row["heads"][call["destination"]]
            require(head[0]["address"]==call["target"],"La arista no llega al inicio declarado")
    for key,values in row["heads"].items():
        require(values and all(a["address"]<b["address"] for a,b in zip(values,values[1:])),
                "Secuencia de direcciones del bloque")
        require(not any(v["op"].startswith(("j","call","ret","loop","ud2","hlt")) for v in values[:-1]),
                "Salto dentro del bloque inicial")
        if key in before["symbols"]:
            require(values[0]["address"]==before["symbols"][key]["address"],"Entrada de función")
        for item in values:
            window=item.get("reference",{}).get("window")
            if window:
                hash_record(window)
    for key,window in row["following"].items():
        head=row["heads"][key]
        require(all(a["address"]<b["address"] for a,b in zip([head[-1],*window],window)),
                "Orden del segundo bloque")
        require(not any(v["op"].startswith(("j","call","ret","loop","ud2","hlt")) for v in window[:-1]),
                "Salto interno en el segundo bloque")
    require(row["references"].get("Decode") and row["references"].get("Append"),
            "No se identificaron las referencias de la lectura de CSV")


def verify(folder,label,kind,archive=True,local=False):
    name=f"{label}-{kind}.json"
    path=folder/"reach"/name
    addresses=read(folder/"addresses"/name)
    mapping.check(addresses,label,kind,folder,local)
    expected=dict(addresses=digest((folder/"addresses"/name).read_bytes()),
                  native=digest((folder/"native"/name).read_bytes()),tools=files(HERE,TOOLS))
    if not archive and not path.exists():
        start=utc()
        data=collect(label,kind)
        audit(data,folder,label,kind)
        save(path,dict(start=start,end=utc(),data=data,**expected))
    record=read(path)
    require(stamp(addresses["end"])<stamp(record["start"])<stamp(record["end"]),"Orden de la inspección")
    same_record({k:record[k] for k in expected},expected,"Ficheros de procedencia")
    audit(record["data"],folder,label,kind)
    if local:
        same_record(collect(label,kind),record["data"],"Sitios del binario local")
    return record["data"]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("labels",nargs="+",choices=LABELS)
    parser.add_argument("--kind",choices=("C","M","both"),default="both")
    parser.add_argument("--check",type=Path)
    parser.add_argument("--local",action="store_true")
    opts=parser.parse_args()
    with sources():
        for lab in opts.labels:
            for k in ("CM" if opts.kind=="both" else opts.kind):
                row=verify(opts.check or RESULTS,lab,k,bool(opts.check),opts.local)
                print(lab,k,{f:len(s) for f,s in row["direct"].items()},flush=True)
