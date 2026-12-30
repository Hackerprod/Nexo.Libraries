"""Comprueba el primer fallo de lectura, escritura y cierre sobre copias privadas del consumidor."""
import argparse
from pathlib import Path
import re
import struct
import subprocess

from common import (DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, parse, read,
                    require, same_record, save, scrub, setup, utc)
import faults
from repair_equiv import origin
from repair_sources import HIST, Recorder
from verify import hash_record, stamp

TOOLS=["repair_equiv.py","faults.py","pipe.n.in","repair_errors.py"]
ROOT=WORK/"errors"
CONTROL=b"Salida previa con datos"
FLAGS=["strace","-f","-qq","-yy","-s","0","-e","trace=openat,read,write,close"]
LABELS=["A","L","B","R","T","F","final-A","final-F"]
HANDLES={"EIO":(-9299,"falló la operación de archivo"),"ENOSPC":(-9207,"no queda espacio en el disco")}


def definitions(writes):
    for threads in (1,4):
        yield "read-"+str(threads),"C2",threads,"input",["read:error=EIO:when=2"],"EIO"
    yield "short","C3",1,"input",[],None
    if writes:
        yield "finish","C3",1,"output",["close:error=EIO:when=1"],"EIO"
        for first,second in (("ENOSPC","EIO"),("EIO","ENOSPC")):
            for n in (1,2):
                yield "combined-"+str(n)+"-"+first,"C3",1,"output",[
                    f"write:error={first}:when={n}",f"close:error={second}:when=1"],first


def fixture():
    data=faults.HEADER+b"".join(f"{i},1,0,0,1,6,1,pos,x,y\n".encode() for i in range(1,8196))
    return data,struct.pack("<8195q",*range(1,8196))


def expected(label):
    return read(HIST/"implementation"/("functional-A.json" if label in ("A","L","final-A") else "functional-B.json"))["errors"]


def decode(log):
    events=[]
    for line in log.splitlines():
        match=re.search(r"\b(openat|read|write|close)\(",line)
        require(match and " = " in line,("Línea de traza sin interpretar",line[:256]))
        answer=line.rsplit(" = ",1)[1]
        n=int(answer.split()[0].split("<")[0])
        failed=answer.split()[1] if n<0 else None
        row=dict(operation=match[1],result=n if match[1]!="openat" else int(n>=0),
                 failure=failed,injected="INJECTED" in answer)
        if match[1] in ("read","write"):
            row["requested"]=int(re.search(r", (\d+)\) = ",line)[1])
        events.append(row)
    return events


def capture(home,name,proc):
    """Conserva los canales crudos privados. Publica solo la huella y la forma de la salida."""
    for suffix,raw in (("stdout",proc.stdout),("stderr",proc.stderr)):
        path=home/(name+"."+suffix)
        with path.open("xb") as out:
            out.write(raw)
    if not proc.stdout:
        return None
    reply=parse(proc.stdout)
    require(proc.stdout.endswith(b"\n") and proc.stdout.count(b"\n")==1,"Salida de más de una línea")
    require(set(reply)=={"ns","capacity","workers","batch_rows"} and
            all(type(value) is int for value in reply.values()),"Campos del consumidor")
    return dict(sha=digest(proc.stdout),fields=sorted(reply),ns_type="int",capacity=reply["capacity"],
                workers=reply["workers"],batch_rows=reply["batch_rows"])


def validate_case(entry,spec,data,result):
    name,case,n,path,injected,error=spec
    same_record(entry["injection"],injected,name)
    require(entry["case"]==case and entry["workers"]==n and entry["path"]==path,"Mandato de fallo")
    rows=entry["events"]
    statuses=[s.split("error=")[1].split(":")[0] for s in injected]
    same_record([r["failure"] for r in rows if r["injected"]],statuses,"Errores provocados")
    require(all((r["failure"] is not None)==r["injected"] for r in rows),"Error espontáneo")
    require(rows[0]==dict(operation="openat",result=1,failure=None,injected=False),"Apertura")
    require(rows[-1]["operation"]=="close","Falta el cierre")
    inside=rows[1:-1]
    require(inside and all(e["operation"]==("read" if path=="input" else "write") for e in inside),
            "Operación adicional")
    if path=="input":
        require(all(e["requested"]==65536 for e in inside),"Tamaño de la lectura")
        if error:
            require(len(inside)==2 and inside[0]["result"]==65536 and inside[1]["failure"]==error,
                    "Fallo de segunda lectura")
            output=CONTROL
        else:
            require(0<inside[-2]["result"]<65536 and inside[-1]["result"]==0 and
                    sum(r["result"] for r in inside)==len(data),"Lectura corta o EOF")
            output=result
    else:
        if name=="finish":
            require(rows[-1]["failure"]==error,"Fallo de Finish no observado")
            output=result
        else:
            require(inside[-1]["failure"]==error and rows[-1]["failure"] not in (None,error),
                    "La limpieza debe fallar de otra manera")
            output=result[:0 if name.startswith("combined-1-") else 65536]
        same_record([e["requested"] for e in inside],[65536] if name.startswith("combined-1-") else [65536,24],
                    "Bloques de salida")
        require(sum(max(0,r["result"]) for r in inside)==len(output),"Tamaño del prefijo")
    if error:
        code,message=HANDLES[error]
        file="shard000.csv" if path=="input" else "out"
        expected=f"error: {message}: $DIR/{file} ({code})\n"
        require(entry["status"]==1 and entry["stderr"]==expected and not entry["response"],
                "Se perdió la ruta o el primer código")
    else:
        reply=entry["response"]
        require(entry["status"]==0 and not entry["stderr"] and reply,"Fallo de lectura normal")
        require(set(reply)=={"sha","fields","ns_type","capacity","workers","batch_rows"} and
                reply["fields"]==["batch_rows","capacity","ns","workers"] and reply["ns_type"]=="int" and
                reply["workers"]==n and reply["batch_rows"]==8192 and reply["capacity"]>=65536,
                "Contrato del mensaje de fin")
        hash_record(reply["sha"])
    same_record(entry["output"],digest(output),"Prefijo escrito o destino cambiado")


def trace_cmd(home,directory,exe,spec):
    name,case,threads,path,injected,_=spec
    watched=directory/("out" if path=="output" else "shard000.csv")
    return [*FLAGS,*[x for event in injected for x in ("-e","inject="+event)],"-P",watched,
            "-o",home/(name+".log"),exe,case,directory,directory/"out",str(threads)]


def command(label,spec):
    home=ROOT/label
    if label.startswith("final-"):
        root=WORK/"implementation"/("A" if label=="final-A" else "B")
    else:
        root=WORK/"choices"/label
    return [scrub(str(x)) for x in trace_cmd(home,home/"con tilde á y ñ",root/"out/data-bench",spec)]


def trace_cases(home,directory,exe,label,env,record):
    data,result=fixture()
    files_in=[directory/f"shard{i:03d}.csv" for i in range(64)]
    for p in files_in:
        p.write_bytes(faults.HEADER)
    files_in[0].write_bytes(data)
    target=directory/"out"
    for spec in definitions(label not in ("A","L","final-A")):
        name,case,threads,path,injected,error=spec
        target.write_bytes(CONTROL)
        if path=="input" and error:
            files_in[1].unlink(missing_ok=True)
        else:
            files_in[1].write_bytes(faults.HEADER)
        log=home/(name+".log")
        args=trace_cmd(home,directory,exe,spec)
        proc=subprocess.run(args,capture_output=True,env=env,timeout=30)
        response=capture(home,name,proc)
        row=dict(cmd=[scrub(str(x)) for x in args],case=case,workers=threads,path=path,injection=injected,events=decode(log.read_text()),
                 status=proc.returncode,response=response,output=fingerprint([target]),
                 stderr=proc.stderr.decode().replace(str(directory),"$DIR"))
        record["cases"][name]=row
        validate_case(row,spec,data,result)


def exercise(label):
    setup()
    home=ROOT/label
    directory=home/"con tilde á y ñ"
    directory.mkdir(parents=True)
    root,bins=origin(label)
    exe=root/"out/data-bench"
    same_record(fingerprint([exe]),bins["data-bench"],"Binario de C3")
    env,compiler_info=compiler(DEST)
    record=dict(label=label,start=utc(),tracer=subprocess.check_output(
                    ["strace","--version"],env=env,text=True).splitlines()[0],compiler=compiler_info,tools=files(HERE,TOOLS),flags=FLAGS,
                executable=bins["data-bench"],commands=[],cases={})
    job=Recorder(root/"Nexo.Data",env,record["commands"])
    job.dir,job.env=home,env
    try:
        if label in ("R","F"):
            record["races"]=faults.races(exe,directory)
        if not label.startswith("final-"):
            job.nexo("build","--no-hot","examples/consumer","-o",home/"consumer")
            record["consumer"]=fingerprint([home/"consumer"])
            record["pipe"]=faults.closed_pipe([home/"consumer"])
            record["boundaries"]=faults.boundaries(job)
        trace_cases(home,directory,exe,label,env,record)
        record["end"]=utc()
        same_record(fingerprint([exe]),bins["data-bench"],"Cambio de programa")
        check(record,label,RESULTS)
    except BaseException:
        save(home/"incomplete.json",record)
        raise
    return record


def check(record,label,folder):
    final=label.startswith("final-")
    if final:
        source=read(folder/"implementation"/("A.json" if label=="final-A" else "B.json"))
    else:
        source=read(folder/"choices"/(label+".json"))
    same_record(record["executable"],source["executables" if final else "binaries"]["data-bench"],"C3")
    same_record(record["compiler"],source["compiler"],"Compilador de la traza")
    same_record(record["tools"],files(HERE,TOOLS),"Prueba de E/S")
    same_record(record["flags"],FLAGS,"Llamadas observadas")
    require(stamp(record["start"])<stamp(record["end"]) and record["label"]==label,"Identidad")
    require(record["tracer"]=="strace -- version 6.13","Versión de strace")
    previous=expected(label)
    if label in ("R","F"):
        same_record(record["races"],previous["races"],"Primer error por ordinal")
    if not final:
        require(len(record["commands"])==2 and all(c["status"]==0 for c in record["commands"]),"Compilación")
        c1,c2=record["commands"]
        target=scrub(str(ROOT/label/"consumer"))
        same_record(c1["cmd"],["nexo","build","--no-hot","examples/consumer","-o",target],"Ejemplo")
        same_record(c2["cmd"],["nexo","build","--no-hot","main.n","-o","lengths"],"Límites")
        hash_record(record["consumer"])
        same_record(record["pipe"],previous["closed_pipe"],"Salida en tubería")
        same_record(record["boundaries"]["modes"],previous["boundaries"]["modes"],"96 cierres")
        same_record(record["boundaries"]["files"]["main.n"],previous["boundaries"]["files"]["main.n"],
                    "Prueba de vaciado")
        hash_record(record["boundaries"]["files"]["lengths"])
    data,result=fixture()
    specs=list(definitions(label not in ("A","L","final-A")))
    require(set(record["cases"])=={s[0] for s in specs},"Matriz de E/S")
    for spec in specs:
        same_record(record["cases"][spec[0]]["cmd"],command(label,spec),"Orden del fallo")
        validate_case(record["cases"][spec[0]],spec,data,result)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("labels",nargs="+",choices=LABELS)
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    for label in args.labels:
        folder=args.check or RESULTS
        path=folder/"errors"/(label+".json")
        if not args.check and not path.exists():
            save(path,exercise(label))
        check(read(path),label,folder)
        print("Controles de primer fallo",label)
