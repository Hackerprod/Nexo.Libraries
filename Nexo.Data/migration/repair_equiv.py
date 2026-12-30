"""Vincula las copias equivalentes y separa cambios de directorio de cambios efectivos."""
import argparse
from pathlib import Path

from common import HERE, RESULTS, WORK, files, fingerprint, read, require, same_record, save, utc
from repair_alias import CHANGING, compare, trace
from repair_elf import sections
from repair_slices import BUILD, TARGETS, historical, load
from verify import hash_record, stamp

TOOLS = ["repair_equiv.py", "repair_alias.py", "repair_slices.py", "repair_elf.py"]
MANDATORY = [("M",a,b) for a,b in ("AL","BR","TF")]
PRIOR = [(k,"prior-"+x,x) for x in "AB" for k in "CM"]
FINAL = [(k,x,"final-"+x) for x in "AF" for k in "CMO"]


def origin(label):
    """La copia seleccionada de F se cotejará después con la compilación de su SHA."""
    if label in ("final-A","final-F"):
        side = "A" if label=="final-A" else "B"
        row = read(RESULTS/"implementation"/(side+".json"))
        return WORK/"implementation"/side, row["executables"]
    return BUILD/label, load(label,local=True)["binaries"]


def identify(folder, label, kind):
    name=TARGETS[kind]
    if label in ("prior-A","prior-B"):
        return historical(label[-1])["executables"][name]
    if label in ("final-A","final-F"):
        side="A" if label=="final-A" else "B"
        return read(folder/"implementation"/(side+".json"))["executables"][name]
    return load(label,folder/"choices")["binaries"][name]


def control(folder,label,kind,prior):
    if label.startswith("prior-"):
        require(prior,"Se necesita la extracción privada del primer candidato")
        base=prior/label[-1]
    else:
        base=origin(label)[0]
    path=base/"out"/TARGETS[kind]
    same_record(fingerprint([path]),identify(folder,label,kind),"Ejecutable de la equivalencia")
    return base,path


def inspect(folder, labels, kind, prior):
    a,b=[control(folder,label,kind,prior) for label in labels]
    versions=[fingerprint([x[1]]) for x in (a,b)]
    if versions[0]==versions[1]:
        return dict(identical=True,binary=versions,sections=[sections(x[1]) for x in (a,b)])
    proof=compare(trace(a[1],a[0]),trace(b[1],b[0]))
    same_record(versions,proof["binary"],"Ejecutables cotejados")
    return dict(identical=False,**proof)


def check(proof,folder,labels,kind):
    require(type(proof["identical"]) is bool and len(proof["sections"])==2, "Tipo del cotejo")
    same_record(proof["binary"],[identify(folder,label,kind) for label in labels],"Binarios del cotejo")
    for label,parts,binary in zip(labels,proof["sections"],proof["binary"],strict=True):
        if not label.startswith("prior-") and kind!="O":
            current=read(folder/"native"/(label+"-"+kind+".json"))
            same_record(current["sections"],parts,"Secciones del ELF declarado")
            same_record(current["binary"],binary,"Huella del ELF declarado")
        require({".text",".rodata",".data.rel.ro",".rela.dyn"}<=set(parts),"Secciones incompletas")
        for v in parts.values():
            hash_record({k:v[k] for k in ("sha256","bytes")})
    left,right=proof["sections"]
    if proof["identical"]:
        require(set(proof)=={"identical","binary","sections"},"Datos en un cotejo de identidad exacta")
        same_record(proof["binary"][0],proof["binary"][1],"Identidad exacta")
        same_record(left,right,"ELF exacto")
        return
    require(proof["binary"][0]!=proof["binary"][1] and left.keys()==right.keys(),"Equivalencia sin normalizar")
    require({k for k in left if left[k]!=right[k]}<=CHANGING,"Sección ajena a ubicaciones o direcciones")
    require(proof["symbols"]>0 and proof["paths"] and all(x.startswith("/") for x in proof["paths"]),
            "Rutas de los archivos")
    hash_record(proof["normalized_rodata"])
    same_record(proof["normalized_text"],{k:left[".text"][k] for k in ("sha256","bytes")},"Código restaurado")
    for name in (".text",".data.rel.ro",".rela.dyn"):
        require(all(left[name][key]==right[name][key] for key in ("address","bytes")),"Posición y tamaño")
    def contains(section,loc,width):
        return section["address"]<=loc and loc+width<=section["address"]+section["bytes"]
    sites=set()
    for ref in proof["sites"]:
        loc=ref["instruction"]
        width=ref["width"]
        require(width in (1,2,4,8,16) and loc not in sites and ref["function"] and
                contains(left[".text"],loc,1) and ref["before"]!=ref["after"] and
                contains(left[".rodata"],ref["before"],width) and contains(right[".rodata"],ref["after"],width),
                "Referencia RIP sin resolver")
        sites.add(loc)
    slots=set()
    for change in proof["relocations"]:
        loc=change["at"]
        require(loc not in slots and change["file"] in proof["paths"] and change["delta"]!=0 and
                contains(left[".data.rel.ro"],loc,8), "Reubicación de una ruta")
        slots.add(loc)
    require(bool(sites)==(left[".text"]!=right[".text"]) and
            bool(slots)==(left[".data.rel.ro"]!=right[".data.rel.ro"]),"Diferencias sin registrar")


def verify(kind,first,second,folder=RESULTS,prior=None,archive=True,local=False):
    label=[first,second]
    path=folder/"equivalence"/f"{kind}-{first}-{second}.json"
    if not archive and not path.exists():
        start=utc()
        proof=inspect(folder,label,kind,prior)
        check(proof,folder,label,kind)
        save(path,dict(kind=kind,labels=label,start=start,end=utc(),proof=proof,tools=files(HERE,TOOLS)))
    row=read(path)
    require(row["labels"]==label and row["kind"]==kind and stamp(row["start"])<stamp(row["end"]),
            "Identidad y secuencia del cotejo")
    same_record(row["tools"],files(HERE,TOOLS),"Inspector de equivalencia")
    check(row["proof"],folder,label,kind)
    if local:
        same_record(row["proof"],inspect(folder,label,kind,prior),"Cotejo reproducido localmente")
    return row


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("group",choices=["copies","prior","final"])
    parser.add_argument("--prior",type=Path,help="Raíz de las dos compilaciones A y B de la campaña rechazada")
    parser.add_argument("--check",type=Path)
    parser.add_argument("--local",action="store_true")
    args=parser.parse_args()
    for kind,a,b in {"copies":MANDATORY,"prior":PRIOR,"final":FINAL}[args.group]:
        result=verify(kind,a,b,args.check or RESULTS,args.prior,bool(args.check),args.local)
        proof=result["proof"]
        print(kind,a,b,"idénticos" if proof["identical"] else "equivalentes",
              len(proof.get("sites",[])),len(proof.get("relocations",[])),flush=True)
