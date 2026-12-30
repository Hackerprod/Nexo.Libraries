"""Contrasta la conversión propia de KeepBlock con el C y el camino del ELF normal."""
import argparse
from pathlib import Path
import re

from common import (HERE, RESULTS, SEED, digest, files, read, require, same_record, save, setup, utc)
import repair_counts as counts
import repair_elf as elf
import repair_map as mapping
from repair_sources import APPROVAL, REJECTED, load
import repair_text
from verify import stamp

TOOLS=["repair_problem.py","repair_counts.py","repair_map.py","repair_elf.py"]
CHUNKS=[int.from_bytes(piece,"little") for piece in ("Texto inválido.".encode()[:8],
                                                     "Texto inválido.".encode()[8:])]
# Condiciones de la ruta comprobada. Pila disponible, fila y columna válidas de tipo Text,
# bit presente y vista en el intervalo de la columna. En B, KeepBlock ya hizo Check.
BRANCHES={"B":[("jae",False)]*3+[("jg",False)]*2,
          "T":[("jb",False),("jge",False),("jl",True),("jae",False),("jne",False),("jae",False),
               ("jae",False),("jne",True),("jae",False),("jae",False),("jg",False),("jg",False),("jb",False)]}


def one(items):
    require(len(items)==1,("Punto de control ambiguo",len(items)))
    return items[0]


def path(label,rows,success):
    test=list(BRANCHES[label])+[("je",success) if label=="B" else ("jne",not success)]
    if not success:
        test.append(("jne",False))
    result=[]
    index={row["address"]:i for i,row in enumerate(rows)}
    i=0
    while True:
        require(i<len(rows) and len(result)<len(rows),"Camino truncado o con ciclo")
        row=rows[i]
        op=row["op"]
        result.append(row)
        if op=="ret":
            break
        if op.startswith("j"):
            take=True
            if op!="jmp":
                require(test and op==test[0][0],("Bifurcación inesperada",op,test))
                take=test.pop(0)[1]
            if take:
                require(row["target"] in index,"Salida del intervalo")
                i=index[row["target"]]
                continue
        i+=1
    require(not test,"Falta una comprobación del camino")
    calls=[x for x in result if x["op"]=="call"]
    call=one(calls)
    require(elf.symbol(call["destination"])=="Slice_U8_ToText","Conversión efectiva")
    marker=result.index(call)
    compare=next(i for i in range(marker,len(result)) if result[i]["op"]=="test")
    require(result[compare]["operands"]==("al,al" if label=="B" else "dl,dl") and
            result[compare+1]["op"]==("je" if label=="B" else "jne"),"Prueba de la etiqueta")
    require(result[marker+1]["op"]=="movzx" and result[marker+1]["operands"]==
            ("eax,BYTE PTR [rsp+0xb0]" if label=="B" else "edx,BYTE PTR [rbp-0xe0]"),
            "Origen de la etiqueta de Result")
    pre=result[marker+1:compare]
    if label=="B":
        same_record([x["op"] for x in pre],["movzx","movdqa","movaps","movdqa","movaps"],
                    "Copia anterior a la decisión de B")
        require(all("nx_t_Result_318" in x["assembly"] and "nx_t_Error" not in x["assembly"] for x in pre),
                "Se debe distinguir el resultado de ToText del error")
        same_record([x["operands"] for x in pre[1:]],["xmm0,XMMWORD PTR [rsp+0xb0]",
                    "XMMWORD PTR [rsp+0x200],xmm0","xmm0,XMMWORD PTR [rsp+0xc0]",
                    "XMMWORD PTR [rsp+0x210],xmm0"],"Transferencia del resultado de 32 bytes")
    else:
        same_record([x["op"] for x in pre],["movzx","mov"],"Decisión de T")
    message=[x for x in result if x["op"]=="movabs" and
             any(x["operands"].endswith(","+hex(value)) for value in CHUNKS)]
    code=[x for x in result if x["op"]=="mov" and x["operands"].endswith(",0xc")]
    require(len(message)==(0 if success else 2) and len(code)==int(not success),"Materialización del error")
    if success:
        if label=="B":
            body=result[compare+2:]
            same_record([x["op"] for x in body],
                        ["mov"]*8+["jmp","add","mov","pop","pop","pop","pop","ret"],"Salida de éxito de B")
            same_record([x["operands"] for x in body[:8]],
                        ["rax,QWORD PTR [rsp+0x208]","BYTE PTR [rbx],0x0","BYTE PTR [rbx+0x8],0x1",
                         "QWORD PTR [rbx+0x10],rax","rax,QWORD PTR [rsp+0x210]","QWORD PTR [rbx+0x18],rax",
                         "rax,QWORD PTR [rsp+0xc8]","QWORD PTR [rbx+0x20],rax"],"Resultado Ok(Some(String))")
        else:
            require(sum(x["op"]=="movups" and x["operands"].startswith("XMMWORD PTR [rax")
                        for x in result)==9,"Copia de la unión de salida en T")
    return dict(addresses=[format(r["address"],"x") for r in result],conversion=call["address"],
                decision=result[compare+1]["address"],after=result[compare+2]["address"],
                literal=[x["address"] for x in message],code=[x["address"] for x in code])


def snippet(lines,fn):
    start=one([i for i,s in enumerate(lines) if re.match(r"^static .* f[0-9]+_"+fn+r"\(.*\)\{$",s)])
    end=lines.index("}",start)
    return dict(line=start+1,body=lines[start:end+1])


def gather(label):
    p=mapping.Program(label,"M")
    key=one([k for k in p.groups if elf.symbol(k)=="Batch_Text"])
    body=p.rows(key)
    caller=one([k for k in p.groups if elf.symbol(k)=="KeepBlock"])
    calls=p.rows(caller)
    sites=[i for i,r in enumerate(calls) if r.get("destination")==key]
    require(len(sites)==3,"Accesos propios por fila")
    surrounding=[]
    for index,col in zip(sites,(7,8,9),strict=True):
        pattern=("r8d," if label=="B" else "ecx,")+hex(col)
        start=one([i for i in range(index-10,index) if calls[i]["op"]=="mov" and calls[i]["operands"]==pattern])
        surrounding.append(calls[start:index+2])
    source=snippet(p.c,"KeepBlock")
    references={str(i):s for i,s in enumerate(source["body"],source["line"]) if "_Batch_Text(" in s}
    require(len(references)==3,"Tres llamadas en KeepBlock")
    functions=["Batch_Text","Problem",("Result_String_I64_OrErr_Error" if label=="B" else "OwnedText")]
    raw=read(RESULTS/"native"/(label+"-M.json"))
    return dict(binary=raw["binary"],c=raw["artifacts"]["programa.c"],caller=caller,
                references=references,calls=surrounding,api={x:snippet(p.c,x) for x in functions},
                name=key,body=body,valid=path(label,body,True),invalid=path(label,body,False))


def replay(label,rec,folder):
    choice=load(label,folder/"choices")
    native=read(folder/"native"/(label+"-M.json"))
    data=read(folder/"addresses"/(label+"-M.json"))
    mapping.check(data,label,"M",folder)
    same_record(native["binary"],choice["binaries"]["mixed-build/integrated"],"Binario integrado")
    same_record(rec["binary"],native["binary"],"Programa ordinario")
    same_record(rec["c"],native["artifacts"]["programa.c"],"C de origen")
    key=rec["name"]
    body=rec["body"]
    values=[(x["address"],x["op"],x["operands"]) for x in body]
    known=native["symbols"][key]
    require(len(values)==known["instructions"] and values[0][0]==known["address"] and
            all(a[0]<b[0] for a,b in zip(values,values[1:])),"Tramo de instrucciones")
    same_record(elf.normalize(values,key),{k:known[k] for k in ("calls","instructions","shape")},
                "El camino no corresponde a la función original")
    for col,site in enumerate(rec["calls"],7):
        require(site[0]["operands"]==("r8d," if label=="B" else "ecx,")+hex(col) and
                site[-2]["destination"]==key and site[-2]["target"]==known["address"],"Columna de KeepBlock")
    require(len(rec["calls"])==len(rec["references"])==3 and
            native["symbols"][rec["caller"]]["calls"]["Batch_Text"]==3,"Invocaciones")
    same_record(rec["valid"],path(label,body,True),"Ruta válida observada")
    same_record(rec["invalid"],path(label,body,False),"Control de conversión inválida")
    source="\n".join(rec["api"]["Batch_Text"]["body"])
    require(("_Problem(" in source)==(label=="B") and ("_OwnedText(" in source)==(label=="T"),
            "Posición del error en el programa emitido")
    for kind in ("own","M"):
        build=read(folder/"counts"/f"{label}-{kind}-build.json")
        counts.check_build(build,label,kind,folder)
        for n in ([0] if kind=="own" else [6400,SEED]):
            row=read(folder/"counts"/f"{label}-{kind}-{n}-1.json")
            counts.validate(row,build,kind,n,1,label)
    repair_text.check(label,read(folder/"text"/(label+".json")),folder)


def controls(folder):
    out={}
    for n in (6400,SEED):
        b,t=[read(folder/"counts"/f"{label}-M-{n}-1.json") for label in "BT"]
        for key in ("inputs","output","parts","order","primary","capacity"):
            same_record(b[key],t[key],"Contenido o capacidad distintos en "+key)
        for key in b["counters"].keys()|t["counters"].keys():
            def retained(row):
                return {k:v for k,v in row["counters"][key].items() if k not in ("Problem","Speculative")}
            same_record(retained(b),retained(t),"Se alteró otro recuento de la parte "+key)
        out[str(n)]={label:{k:v for k,v in counts.totals(row).items() if v or k=="Problem"}
                     for label,row in zip("BT",(b,t),strict=True)}
    return out


def review(folder,local=False):
    record=read(folder/"problem.json")
    same_record(record["tools"],files(HERE,TOOLS),"Herramientas del diagnóstico")
    require(record["base"]==REJECTED and record["approval"]==APPROVAL and
            stamp(record["start"])<stamp(record["end"]) and record["eliminated"] is False,
            "Revisión o desenlace")
    for label in "BT":
        replay(label,record[label],folder)
        if local:
            same_record(record[label],gather(label),"Desensamblado ordinario y referencias del compilador")
    same_record(record["checks"],controls(folder),"Resumen de la comparación")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",type=Path)
    parser.add_argument("--local",action="store_true")
    args=parser.parse_args()
    if not args.check:
        setup()
        path_out=RESULTS/"problem.json"
        require(not path_out.exists(),"El diagnóstico ya está cerrado")
        result=dict(start=utc(),base=REJECTED,approval=APPROVAL,tools=files(HERE,TOOLS))
        for label in "BT":
            result[label]=gather(label)
            replay(label,result[label],RESULTS)
        result.update(end=utc(),eliminated=False,checks=controls(RESULTS))
        save(path_out,result)
    review(args.check or RESULTS,args.local)
    print("B ya evita la construcción del error en el camino válido. Hipótesis descartada.")
