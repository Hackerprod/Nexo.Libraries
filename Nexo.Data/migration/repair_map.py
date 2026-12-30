"""Sitúa referencias de GCC a C en el ELF ordinario y comprueba el contenido de las secciones."""
import argparse
from collections import Counter
from pathlib import Path
import re
import struct

from common import (DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, read, require,
                    same_record, save, setup, utc)
from repair_elf import ELF, TARGETS, listing, origin, regions, sections, validate
from repair_sources import Recorder
from verify import hash_record, stamp

TOOLS=["repair_map.py","repair_elf.py"]
ARTIFACTS=["address.s","address","labels.txt"]
SECTIONS=[".text",".plt",".rodata",".data.rel.ro",".rela.dyn",".rela.plt",".got",".got.plt"]
C_LINE=re.compile(r"^# (?:\S*/)?programa[.]c:(\d+):")
INSTRUCTION=re.compile(r"^\s+[a-z][a-z0-9_.]*(?:\s|$)")
MARKER=re.compile(r"^([0-9a-f]+) [tT] __rp_([0-9]+)$")
TARGET=re.compile(r"^([0-9a-f]+)\s+<([^>]+)>$")
RIP=re.compile(r"#\s*([0-9a-f]+)\b")
LABELS=[*"ALBRTF","final-A","final-F"]


def location(label,kind):
    return WORK/"addresses"/label/kind


def annotate(source):
    """Sin datos ni instrucciones nuevos. Los símbolos locales de gas identifican líneas de .s."""
    result=[]
    lines={}
    current=None
    for i,row in enumerate(source.splitlines(keepends=True),1):
        match=C_LINE.match(row)
        if match:
            current=int(match[1])
        if ".cfi_endproc" in row:
            current=None
        if INSTRUCTION.match(row):
            lines[i]=current
            result.append(f"__rp_{i}:\n")
        result.append(row)
    require(len(lines)>1000 and any(lines.values()),"Sin referencias de -fverbose-asm")
    return "".join(result),lines


def address_map(names,lines):
    result={}
    for row in names.splitlines():
        item=MARKER.match(row)
        if item:
            addr,i=int(item[1],16),int(item[2])
            require(addr not in result and i in lines,"Marcador ambiguo")
            result[addr]=(i,lines[i])
    require(len(result)>1000 and any(v[1] for v in result.values()),"Correspondencia insuficiente")
    return result


def symbols_of(c):
    enclosing={}
    function=""
    for i,row in enumerate(c.splitlines(),1):
        declared=re.match(r"^static [^()]+?\s(f[0-9]+_[a-zA-Z0-9_]+)\([^;]*\)\{",row)
        if declared:
            function=declared[1]
        enclosing[i]=function
        if row=="}":
            function=""
    return enclosing


def relative(values):
    """Destinos de las reubicaciones R_X86_64_RELATIVE de este PIE, sin su base de carga."""
    addr,data=values[".rela.dyn"]
    entries={}
    for offset,info,value in struct.iter_unpack("<QQq",data):
        if info==8:
            entries[offset]=value
    return entries


class Program:
    def __init__(self,label,kind):
        self.label,self.kind=label,kind
        folder=ELF/label/kind
        normal=origin(label)[0]/"out"/TARGETS[kind]
        self.regions=regions(normal)
        self.pointers=relative(self.regions)
        self.addresses=location(label,kind)
        self.groups=listing((folder/"calls.txt").read_text())
        self.symbols={i:name for name,body in self.groups.items() for i,_,_ in body}
        self.source=(folder/"programa.c").read_text()
        self.function=symbols_of(self.source)
        self.c=self.source.splitlines()
        original=(folder/"programa.s").read_text()
        self.asm=original.splitlines()
        marked,labels=annotate(original)
        same_record(digest(marked.encode()),fingerprint([self.addresses/"address.s"]),"Marcadores ajenos")
        self.map=address_map((self.addresses/"labels.txt").read_text(),labels)
        for addr,(index,line) in self.map.items():
            require(addr in self.symbols and (line is None or 1<=line<=len(self.c)),
                    ("Marcador fuera del código desensamblado",addr,index,line))

    def explain(self,name):
        counts=Counter()
        mapped=0
        for addr,_,_ in self.groups[name]:
            if addr in self.map:
                _,line=self.map[addr]
                if line:
                    counts[self.function[line] or "runtime"]+=1
                    mapped+=1
        return dict(mapped=mapped,lines=dict(sorted(counts.items())))

    def constant(self,target,size=48):
        for key,(base,data) in self.regions.items():
            n=target-base
            if 0<=n<len(data):
                out=dict(section=key,address=target,offset=n)
                if target in self.pointers:
                    out["relative"]=self.pointers[target]
                if key==".rodata":
                    out["bytes"]=data[n:n+size].hex()
                return out
        # Destinos de datos sin inicializar, sin inferir el valor que tendrán en ejecución.
        return dict(section=None,address=target)

    def rows(self,name,lo=None,hi=None):
        """Cada fila identifica una instrucción de objdump y, si existe, su referencia de origen."""
        rows=[]
        for addr,op,operands in self.groups[name]:
            if (lo is not None and addr<lo) or (hi is not None and addr>=hi):
                continue
            item=dict(address=addr,op=op,operands=operands)
            branch=TARGET.fullmatch(operands)
            if branch:
                item.update(target=int(branch[1],16),destination=branch[2])
            rip=RIP.search(operands)
            if rip:
                item["value"]=self.constant(int(rip[1],16))
            ref=self.map.get(addr)
            if ref:
                line,number=ref
                item.update(assembly_line=line,assembly=self.asm[line-1].strip())
                if number:
                    item.update(c_line=number,c=self.c[number-1].strip(),source=self.function[number])
            rows.append(item)
        require(rows,"Intervalo vacío")
        return rows

    def select(self,matcher):
        return [name for name in self.groups if re.search(matcher,name)]


def edges(rows):
    """Solo dentro de una función. Toda llamada tiene como sucesor su continuación posible."""
    addresses={r["address"] for r in rows}
    outgoing={}
    for i,row in enumerate(rows):
        here,op=row["address"],row["op"]
        targets=[]
        if op.startswith(("j","loop")):
            require("target" in row,"Salto indirecto sin resolver")
            if row["target"] in addresses:
                targets.append(row["target"])
            else:
                require(op=="jmp","Rama condicional externa")
        if not op.startswith(("ret","jmp","ud2","hlt")) and i+1<len(rows):
            targets.append(rows[i+1]["address"])
        outgoing[here]=targets
    return outgoing


def reachable(graph,start,goal,excluded=()):
    known=set(excluded)
    pending=[start]
    while pending:
        n=pending.pop()
        if n in known:
            continue
        if n==goal:
            return True
        known.add(n)
        pending.extend(graph[n])
    return False


def prove(rows,origin_addr,target,must=(),absent=()):
    """Exige que todo camino desde origen a destino atraviese cada sitio obligatorio."""
    graph=edges(rows)
    require(origin_addr in graph and target in graph and reachable(graph,origin_addr,target),"Camino ausente")
    for site in must:
        require(site in graph and not reachable(graph,origin_addr,target,[site]),"Sitio evitable")
    for site in absent:
        require(site in graph and not (reachable(graph,origin_addr,site) and reachable(graph,site,target)),
                "No se puede excluir el sitio")
    return dict(begin=origin_addr,end=target,required=list(must),absent=list(absent))


def check(row,label,kind,folder,local=False):
    base=read(folder/"native"/f"{label}-{kind}.json")
    validate(base,label,kind,False,folder)
    same_record(row["tools"],files(HERE,TOOLS),"Instrumentos del mapa")
    same_record(row["binary"],base["binary"],"Programa normal")
    same_record(row["compiler"],base["compiler"],"Compilador")
    require(row["variant"]==label and row["case"]==kind and
            stamp(base["end"])<stamp(row["start"])<stamp(row["end"]),"Cronología del mapa")
    require(set(row["artifacts"])==set(ARTIFACTS) and all(c["status"]==0 for c in row["commands"]),
            "Artefactos del mapa")
    for value in row["artifacts"].values():
        hash_record(value)
    expected={k:v for k,v in base["sections"].items() if k in SECTIONS}
    require({".text",".rodata",".rela.dyn",".rela.plt"}<=expected.keys(),"ELF incompleto")
    same_record(row["sections"],expected,"Secciones vinculadas distintas del ELF normal")
    require(set(row["symbols"])==set(base["symbols"]),"Símbolos del mapa")
    if local:
        path=location(label,kind)
        same_record(files(path,ARTIFACTS),row["artifacts"],"Artefactos cambiados")
        p=Program(label,kind)
        same_record({k:p.explain(k) for k in base["symbols"]},row["symbols"],"Líneas del mapa")


def collect(label,kind):
    setup()
    env,compiler_info=compiler(DEST)
    env["LC_ALL"]="C"
    folder=location(label,kind)
    folder.mkdir(parents=True)
    base=read(RESULTS/"native"/f"{label}-{kind}.json")
    validate(base,label,kind,True)
    row=dict(start=utc(),variant=label,case=kind,compiler=compiler_info,tools=files(HERE,TOOLS),
             commands=[],binary=base["binary"])
    job=Recorder(folder,env,row["commands"])
    marked,_=annotate((ELF/label/kind/"programa.s").read_text())
    (folder/"address.s").write_text(marked)
    try:
        job.run("gcc","address.s","-o","address","-pthread","-lm","-ldl")
        (folder/"labels.txt").write_bytes(job.run("nm","-an","--defined-only","address",keep=False))
        row["artifacts"]=files(folder,ARTIFACTS)
        row["sections"]={k:v for k,v in sections(folder/"address").items() if k in SECTIONS}
        p=Program(label,kind)
        row["symbols"]={name:p.explain(name) for name in base["symbols"]}
        row["end"]=utc()
        check(row,label,kind,RESULTS,True)
    except BaseException:
        save(folder/"incomplete.json",row)
        raise
    return row


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("labels",nargs="+",choices=LABELS)
    parser.add_argument("--kind",choices=("C","M","both"),default="both")
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    for label in args.labels:
        for kind in ("CM" if args.kind=="both" else args.kind):
            root=args.check or RESULTS
            file=root/"addresses"/f"{label}-{kind}.json"
            if not args.check and not file.exists():
                save(file,collect(label,kind))
            check(read(file),label,kind,root,not args.check)
            print("Referencias de C y direcciones vinculadas comprobadas",label,kind)
