#!/usr/bin/env python3
"""Contrasta tres cambios locales en copias del C de QR sin variar las operaciones numéricas."""
import argparse
import csv
import datetime
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from repro import FLAGS, LINK, check, digest, modify, stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/"pruebas"))
from distribucion import external, preflight, unchanged

SIZES = {16:3500, 48:440, 96:84}


def variants(text):
    body = {"normal":text, **modify(text,"Zero","Dot")}
    # Difference usa otro arreglo local inicializado por valor. Mantener el marcador del llamador.
    pattern = (r"(static nx_t_Binary f\d+_Difference\(nx_t_Slice_U64 [^}]*?"
               r"nx_caller=UINT64_C\(\d+\);)l4=f\d+_FillArray_U64_210\(UINT64_C\(0\)\);")
    direct, n = re.subn(pattern, r"\1memset(&l4,0,sizeof(l4));", body["zero"])
    check(n==1, "cambio en el C de Difference")
    return {**body, "direct":direct}


def sha(path):
    return digest(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def compare(out, reference, cpu, scale):
    external(out)
    external(reference)
    before = preflight()
    check(cpu in os.sched_getaffinity(0) and scale > 0, "afinidad o escala")
    out.mkdir(exist_ok=True,parents=True)
    check(not any(out.iterdir()),"elige un destino vacío")
    inputs = read(reference/"entradas.json")
    valid = read(reference/"validación.json")
    meta = read(reference/"entorno.json")
    expected = read(ROOT/"pruebas/resultados/reproducción.json")
    check(sha(reference/"nexo.c")==meta["C_sha256"]["nexo.c"]==expected["compilaciones_qr"]["nexo.c"],
          "el C debe coincidir con la distribución")
    check(meta["nexomath_lock"]==expected["paquete"], "otro paquete")
    for name, value in {**expected["datos_qr"], **expected["bloques"]}.items():
        check(sha(reference/name)==value, "datos de referencia "+name)
    check(sha(reference/"regresiones.bin")==read(reference/"regresiones.json")["entrada"],"corpus")
    subprocess.run(["nexo","build","--no-hot","--emit-c","-o",out/"corpus.c"],
                   cwd=ROOT/"pruebas/corpus",check=True)
    report = dict(paquete=expected["paquete"], CPU=cpu, escala=scale, script=sha(Path(__file__)),
                  auxiliar=sha(HERE/"repro.py"), opciones=FLAGS+LINK, programas={}, casos={})

    def call(*args):
        return subprocess.check_output(args,cwd=out)

    def code(path,name):
        call("objcopy","--dump-section",".text="+name+".text",path,name+".copy")
        return sha(out/(name+".text"))

    for label, path, binary in (("qr",reference/"nexo.c","Nexo"),("corpus",out/"corpus.c","oráculo-Nexo")):
        report["programas"][label] = compiled = {}
        check(sha(reference/binary)==meta["ejecutables"][binary], "otro ejecutable")
        for key, text in variants(path.read_text()).items():
            name = label+"-"+key
            source = out/(name+".c")
            source.write_text(text)
            call("gcc", *FLAGS, source.name, *LINK, "-o",name)
            item = dict(C=sha(source), binario=sha(out/name), texto=code(out/name,name))
            if key=="normal":
                check(item["texto"]==code(reference/binary,label+"-previo"), "distinta sección .text")
            if label=="corpus":
                for data in ("regresiones","bloques"):
                    raw = call("taskset","-c",str(cpu),"./"+name,reference/(data+".bin"))
                    ref = read(reference/(data+".json"))["salidas"]["Nexo"]["sha256"]
                    check(digest(raw)==ref,"cambió la salida de "+data)
                    item[data] = digest(raw)
            else:
                asm = call("objdump","-d","-Mintel","--no-show-raw-insn",name).decode()
                item["código"] = {}
                for symbol in ("Apply","Difference","Zero"):
                    target = "nx_t_Binary" if symbol=="Difference" else "nx_t_Dot" if symbol=="Zero" else "nx_unit"
                    fn = re.search(target+r" (f\d+_"+symbol+r")\(",text)[1]
                    found = re.findall(r"^\w+ <"+fn+r"[^>]*>:\n(.*?)(?=\n\n)",asm,re.S|re.M)
                    if found:
                        fn=max(found,key=len)
                        stack=re.search(r"sub +rsp,0x([0-9a-f]+)",fn)
                        item["código"][symbol]=dict(rep_movs=fn.count("rep movs"),rep_stos=fn.count("rep stos"),
                                                     sub_rsp=int(stack[1],16) if stack else None)
            compiled[key]=item
    names = list(report["programas"]["qr"])
    now = lambda:datetime.datetime.now(datetime.UTC).isoformat()
    report["inicio"]=now()
    with (out/"muestras.csv").open("w",newline="") as file:
        writer = csv.writer(file,lineterminator="\n")
        writer.writerow(["orden","ronda","programa","repeticiones","ns","control"])
        for n, base in SIZES.items():
            key = "QR-"+str(n)
            data = reference/inputs[key]["archivo"]
            check(sha(data)==inputs[key]["sha256"], "cambió la entrada")
            expected = valid[key]["Nexo"]
            for name in names:
                raw = call("taskset","-c",str(cpu),"./qr-"+name,data,str(n),"0")
                check(digest(raw)==expected["sha256"], "cambió la solución")
            count = base*scale
            total = 0.
            for i in range(count):
                total += expected["sumas"][i%2]
            bits = struct.unpack("<Q",struct.pack("<d",total))[0]
            results = {k:[] for k in names}
            for i in range(-2,16):
                for name in names[i%4:]+names[:i%4]:
                    raw = call("taskset","-c",str(cpu),"./qr-"+name,data,str(n),str(count))
                    elapsed, control = map(int, raw.split())
                    writer.writerow([n,i+1,name,count,elapsed,control])
                    file.flush()
                    check(control==bits,"suma de control distinta")
                    if i>=0:
                        results[name].append(elapsed)
            report["casos"][key] = dict(salida=expected["sha256"],control=bits,repeticiones=count,
                                        datos={k:stats(times) for k,times in results.items()})
            print(key,report["casos"][key]["datos"],flush=True)
    report["fin"]=now()
    unchanged(before)
    (out/"resumen.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    p.add_argument("--referencia",type=Path,required=True,help="carpeta qr de reproducir.py con --binarios --qr")
    p.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    p.add_argument("--escala", type=int, default=1)
    a=p.parse_args()
    compare(a.destino.resolve(),a.referencia.resolve(),a.cpu,a.escala)
