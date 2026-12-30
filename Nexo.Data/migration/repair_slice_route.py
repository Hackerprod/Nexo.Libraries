"""Inspección del desescape en los ejecutables ordinarios B y T₂, sin lanzar las cargas."""
import argparse
from collections import Counter
from pathlib import Path
import re

from common import HERE, RESULTS, digest, files, read, require, same_record, save, utc
from repair_elf import symbol
import repair_map as mapping
from repair_slice_code import sources
from repair_slices import DISCARD, load
from verify import stamp

TOOLS = ["repair_slice_route.py", "repair_slice_code.py", "repair_slices.py", "repair_elf.py", "repair_map.py"]
COLUMNS = ["address","op","operands","source","c_line"]


def unique(items):
    require(len(items)==1, ("Sitio único", len(items)))
    return items[0]


def function(p, name):
    return unique([x for x in p.groups if symbol(x)==name])


def source(p, name):
    start=unique([i for i,s in enumerate(p.c) if re.match(r"^static .* f[0-9]+_"+name+r"\(.*\)\{$",s)])
    return dict(start=start+1, lines=p.c[start:p.c.index("}",start)+1])


def gather(label, kind):
    p=mapping.Program(label,kind)
    snippets={name:source(p,name) for name in ("Append","Span_Text","String_SliceBytes","String_Replace")}
    if label=="T":
        snippets["String_IndexOfByte"]=source(p,"String_IndexOfByte")
    functions={}
    for name in ("Decode","Span_Text"):
        rows=p.rows(function(p,name))
        body=[[r.get(c) for c in COLUMNS] for r in rows]
        # Las líneas de C anotadas pertenecen al asm auxiliar ya cotejado con el original.
        functions[name]=dict(body=body, references={str(i):p.c[i-1] for i in sorted({r[-1] for r in body if r[-1]})})
    return dict(variant=label, kind=kind, snippets=snippets, functions=functions)


def target(r):
    return symbol(r["operands"].split("<")[-1].split(">")[0])


def rows(record, name):
    table=record["functions"][name]
    decoded=[dict(zip(COLUMNS,line,strict=True)) for line in table["body"]]
    require(len(decoded)>300 and all(a["address"]<b["address"] for a,b in zip(decoded,decoded[1:])),
            "Orden de las instrucciones")
    same_record(sorted(table["references"]),sorted({str(r["c_line"]) for r in decoded if r["c_line"]}),"Referencias de C")
    for r in decoded:
        r["source"]=symbol(r["source"] or "")
        r["c"]=table["references"].get(str(r["c_line"]),"")
        info=record["snippets"].get(r["source"])
        if info:
            require(0 <= r["c_line"]-info["start"] < len(info["lines"]), "Referencia fuera de la función")
            same_record(r["c"].strip(),info["lines"][r["c_line"]-info["start"]].strip(),"Línea de la función")
    return decoded


def check_paths(record):
    current=record["variant"]=="T"
    code=rows(record,"Decode")
    helper=rows(record,"Span_Text")
    index={r["address"]:i for i,r in enumerate(code)}
    emitted="\n".join(record["snippets"]["Append"]["lines"])
    require(emitted.count("_Span_Text(")==int(not current) and
            emitted.count("_String_IndexOfByte(")==int(current) and
            emitted.count("_List_U8_AppendText(")==(3 if current else 2), "Llamadas de Append")
    calls=[r for r in code if r["op"]=="call"]
    spans=[r for r in calls if target(r)=="Span_Text"]
    remaining=[r for r in spans if r["source"]!="Append"]
    same_record(dict(Counter(r["source"] for r in remaining)),
                {"Decode":1,"Convert":2,"Matches":1},"Cabecera, validación y filtros")
    direct=[r for r in spans if r["source"]=="Append"]
    gates=[i for i,r in enumerate(code) if r["source"]=="Append" and r["op"]=="cmp" and
           r["operands"].endswith("+0x19],0x0")]
    require(len(gates)==(1 if current else 2), "Bit de escape en los bloques de Append")
    require(len(direct)==(0 if current else 2), "Acceso a Span.Text en Append")
    copies=[r for r in calls if target(r) in {"memcpy@plt","nx_bytes_append"}]
    require(len(copies)==(3 if current else 4), "Copias de texto en Decode")
    reaches=[]
    for number,i in enumerate(gates):
        next_i=i+1
        while code[next_i]["op"]=="mov":
            next_i+=1
        jump=code[next_i]
        require(jump["op"]==("je" if not number else "jne"), "Rama de escape")
        taken=index[int(jump["operands"].split()[0],16)]
        yes,no=(next_i+1,taken) if jump["op"]=="je" else (taken,next_i+1)
        if not current:
            end=index[direct[number]["address"]]
            require(0<end-yes<8 and all(r["op"] in ("lea","mov") for r in code[yes:end]),
                    "La rama con escapes debe llegar directamente a Span.Text")
        reaches.append(dict(test=code[i]["address"],branch=jump["address"],escaped=code[yes]["address"],
                            plain=code[no]["address"]))
    material=[r for r in helper if r["op"]=="call" and r["source"]=="String_Replace" and
              target(r) in ("nx_text_slice","nx_text_append")]
    same_record(dict(Counter(target(r) for r in material)),{"nx_text_slice":2,"nx_text_append":3},
                "Materialización en la función conservada")
    require(any(r["source"]=="String_SliceBytes" and "nx_text_slice(" in r["c"] for r in helper),
            "Extracción inicial")
    lookup=[r for r in calls if target(r)=="memchr@plt"]
    require(len(lookup)==int(current), "Búsqueda acotada")
    loop=None
    if current:
        scan=index[lookup[0]["address"]]
        quote=unique([r for r in code[scan-12:scan] if r["op"]=="mov" and r["operands"]=="esi,0x22"])
        require("memchr(" in lookup[0]["c"] and any(r["source"]=="String_IndexOfByte"
                for r in code[scan-25:scan]), "Búsqueda de la comilla por byte")
        back=unique([r for r in code if r["source"]=="Append" and r["op"]=="jno" and
                     "INT64_C(2)" in r["c"]])
        start=int(back["operands"].split()[0],16)
        require(reaches[0]["escaped"]<=start<quote["address"]<lookup[0]["address"]<
                copies[0]["address"]<copies[1]["address"]<back["address"]<reaches[0]["plain"]<
                copies[2]["address"], "Cobertura de dos tramos y la rama sin escapes")
        require(any(r["op"]=="add" and r["operands"].endswith(",0x2")
                    for r in code[index[back["address"]]-4:index[back["address"]]]),"Siguiente inicio")
        loop=dict(start=start,byte=quote["address"],memchr=lookup[0]["address"],back=back["address"])
    return dict(gates=reaches, span=[x["address"] for x in direct], remaining=[x["address"] for x in remaining],
                material=[x["address"] for x in material], copies=[x["address"] for x in copies], loop=loop)


def run(label,kind,folder,archive,local):
    key=f"{label}-{kind}.json"
    load(label,folder/"choices",local=local)
    linked=read(folder/"addresses"/key)
    mapping.check(linked,label,kind,folder,local)
    path=folder/"routes"/key
    if not archive and not path.exists():
        start=utc()
        data=gather(label,kind)
        decisions=check_paths(data)
        save(path,dict(start=start, end=utc(), data=data, decisions=decisions, tools=files(HERE,TOOLS),
                       previous=DISCARD, map=digest((folder/"addresses"/key).read_bytes())))
    result=read(path)
    require(result["previous"]==DISCARD and stamp(linked["end"])<stamp(result["start"])<stamp(result["end"]),
            "Orden de publicación y diagnóstico")
    same_record(result["map"],digest((folder/"addresses"/key).read_bytes()),"Mapa de direcciones")
    same_record(result["tools"],files(HERE,TOOLS),"Inspector de rutas")
    data=result["data"]
    require(data["variant"]==label and data["kind"]==kind, "Identidad de la ruta")
    same_record(result["decisions"],check_paths(data),"Rutas del ejecutable normal")
    if local:
        same_record(data,gather(label,kind),"Instrucciones de la compilación local")
    return result["decisions"]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",type=Path)
    parser.add_argument("--local",action="store_true")
    args=parser.parse_args()
    with sources():
        for label in "BT":
            for kind in "MC":
                result=run(label,kind,args.check or RESULTS,bool(args.check),args.local)
                print(label,kind,result,flush=True)
