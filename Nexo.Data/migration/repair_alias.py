"""Reconoce el mismo ELF funcional a pesar del directorio de compilación y sus referencias."""
import argparse
from pathlib import Path
import re
import struct
import subprocess

from common import (HERE, RESULTS, WORK, digest, files, fingerprint, read, require, same_record, save,
                    setup, utc)
from repair_elf import listing, regions, sections
from repair_sources import BUILD, TARGETS, historical
from verify import stamp

TOOLS=["repair_alias.py","repair_elf.py"]
CHANGING={".note.gnu.build-id",".rela.dyn",".text",".rodata",".eh_frame_hdr",".eh_frame",
          ".note.ABI-tag",".data.rel.ro"}
OFFSET=re.compile(r"\[rip([+-]0x[0-9a-f]+)\]")


def trace(path,base):
    image=regions(path)
    asm=listing(subprocess.check_output(["objdump","-dw","-M","intel","--no-show-raw-insn",path],text=True))
    data=image[".rodata"][1]
    home=str(base).encode()
    paths=re.findall(re.escape(home)+rb"/[^\0]+",data)
    require(paths and len(paths)==data.count(home),"Rutas de las ubicaciones de origen")
    normal=data
    for name in paths:
        order=name.removeprefix(home)
        normal=re.sub(re.escape(name)+b"\0+",b"$SRC"+order+b"\0",normal)
    return dict(binary=fingerprint([path]),sections=sections(path),objects=image,assembly=asm,scope=home,
                paths=[k.removeprefix(home).decode() for k in paths],rodata=digest(normal))


def addresses(info):
    data=info["objects"]
    where=data[".rodata"][0]
    linked=data[".data.rel.ro"][0]
    answer={}
    for addr,tag,addend in struct.iter_unpack("<QQq",data[".rela.dyn"][1]):
        if tag!=8:
            continue
        if linked<=addr<linked+len(data[".data.rel.ro"][1]):
            pointer=struct.unpack_from("<Q",data[".data.rel.ro"][1],addr-linked)[0]
            require(pointer==addend,"Tabla distinta de su reubicación")
            if where<=pointer<where+len(data[".rodata"][1]):
                name=data[".rodata"][1][pointer-where:].split(b"\0",1)[0]
                if name.startswith(info["scope"]+b"/"):
                    answer[addr]=name.removeprefix(info["scope"]).decode()
    return answer


def compare(a,b):
    left,right=a["objects"],b["objects"]
    equal={key for key in left if left[key]==right.get(key)}
    require(set(left)==set(right) and set(left)-equal<=CHANGING,"Sección ejecutable o de datos distinta")
    require(left[".text"][0]==right[".text"][0],"Ubicación de .text")
    same_record(a["paths"],b["paths"],"Fuentes efectivas")
    same_record(a["rodata"],b["rodata"],"Datos normalizados")
    linked=addresses(a)
    same_record(linked,addresses(b),"Destinos de .data.rel.ro")
    same_record(sorted(linked.values()),sorted(a["paths"]),"Entre las reubicaciones faltan archivos")
    old=left[".rela.dyn"][1]
    new=right[".rela.dyn"][1]
    deltas=[]
    rel=bytearray(right[".data.rel.ro"][1])
    for (addr,tag,offset),(other,kind,dest) in zip(struct.iter_unpack("<QQq",old),struct.iter_unpack("<QQq",new),
                                                 strict=True):
        require((addr,tag)==(other,kind),"Distinto lugar o tipo de reubicación")
        if offset!=dest:
            require(addr in linked,"Se reubicó un valor que no era una ruta")
            struct.pack_into("<Q",rel,addr-left[".data.rel.ro"][0],offset)
            deltas.append(dict(at=addr,delta=dest-offset,file=linked[addr]))
    require(bytes(rel)==left[".data.rel.ro"][1],"Tabla de direcciones distintas")
    code=bytearray(right[".text"][1])
    first=left[".text"][0]
    require(a["assembly"].keys()==b["assembly"].keys(),"Nombres de las funciones")
    sites=[]
    for name,old_body in a["assembly"].items():
        for index,((i,op,x),(j,act,y)) in enumerate(zip(old_body,b["assembly"][name],strict=True)):
            require(i==j and op==act,"Instrucción o posición distinta")
            if x==y:
                continue
            before,_,src=x.partition("#")
            after,_,dst=y.partition("#")
            require(OFFSET.search(before) and OFFSET.search(after) and
                    OFFSET.sub("[rip]",before)==OFFSET.sub("[rip]",after),"No se explica por una dirección")
            old_offset,new_offset=[int(OFFSET.search(s)[1],16) for s in (before,after)]
            old_addr,new_addr=[int(s.split()[0],16) for s in (src,dst)]
            end=old_body[index+1][0]
            require(old_addr==old_offset+end and new_addr==new_offset+end,"Dirección RIP")
            unit=re.search(r"([A-Z]+) PTR",before)[1]
            width={"XMMWORD":16,"QWORD":8,"DWORD":4,"WORD":2,"BYTE":1}[unit]
            def reference(values,address):
                start,data=values[".rodata"]
                require(start<=address<=start+len(data)-width,"Fuera de datos de solo lectura")
                return data[address-start:address-start+width]
            require(reference(left,old_addr)==reference(right,new_addr),"Valor distinto en la referencia")
            raw=code[i-first:end-first]
            encoded=struct.pack("<i",new_offset)
            require(raw.count(encoded)==1,"Desplazamiento ambiguo")
            code[i-first:end-first]=raw.replace(encoded,struct.pack("<i",old_offset))
            sites.append(dict(function=name,instruction=i,before=old_addr,after=new_addr,width=width))
    require(bytes(code)==left[".text"][1],"Diferencia de código sin explicar")
    return dict(binary=[a["binary"],b["binary"]],sections=[a["sections"],b["sections"]],
                paths=a["paths"],symbols=len(a["assembly"]),normalized_rodata=a["rodata"],
                normalized_text=digest(bytes(code)),sites=sites,relocations=deltas)


def prior(source):
    path=TARGETS["M"]
    require(fingerprint([source/path])==historical("B")["executables"][path],"B histórico")
    result=dict(start=utc(),tools=files(HERE,TOOLS))
    result["proof"]=compare(trace(source/path,source.parent),trace(BUILD/"B/out"/path,BUILD/"B"))
    result["end"]=utc()
    return result


def check(row,folder):
    proof=row["proof"]
    same_record(row["tools"],files(HERE,TOOLS),"Instrumentación de alias")
    require(stamp(row["start"])<stamp(row["end"]),"Fechas")
    base=read(folder/"native/B-M.json")
    same_record(proof["binary"],[historical("B")["executables"][TARGETS["M"]],base["binary"]],"Origen de B")
    a,b=proof["sections"]
    same_record(b,base["sections"],"Carga del programa de control")
    same_record(proof["normalized_text"],{k:a[".text"][k] for k in ("bytes","sha256")},"Código normalizado")
    require(a.keys()==b.keys() and {k for k in a if a[k]!=b[k]}<=CHANGING,"Secciones funcionales distintas")
    require(proof["symbols"]>0 and len(proof["paths"])==9 and
            all(x["file"] in proof["paths"] for x in proof["relocations"]),"Relación de rutas")
    require(len({s["instruction"] for s in proof["sites"]})==len(proof["sites"]),"Sitio duplicado")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--prior",type=Path,help="Directorio out de la compilación histórica B")
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    folder=args.check or RESULTS
    output=folder/"alias-B.json"
    if not args.check:
        setup()
        require(not output.exists() and args.prior,"Precisar procedencia y conservar la comprobación anterior")
        record=prior(args.prior)
        check(record,folder)
        save(output,record)
    check(read(output),folder)
    print("Control B verificado")
