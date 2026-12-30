"""Contrasta la entrega del proceso M en tubería, terminal crudo y FIFO sin tomar tiempos."""
import argparse
import errno
import os
from pathlib import Path
import select
import signal
import subprocess
from tempfile import TemporaryDirectory
import tty

from common import (HERE, HISTORY, INPUT, RESULTS, SEED, WORK, digest, files, fingerprint,
                    read, require, same_record, save, scrub, setup, utc)
from repair_equiv import identify, origin
from repair_slices import TARGETS
from verify import stamp
from run import configured

TOOLS=["repair_transport.py","repair_equiv.py","repair_slices.py","../bench/run.py"]
SIDES=("A","B","T","O","final-A","final-F","final-O")
CHANNELS=("pipe","tty","fifo")


def program(side):
    return (side[:-1]+"A","O") if side.endswith("O") else (side,"M")


def command(side,channel,n,workers):
    label,kind=program(side)
    root=WORK/"implementation"/("A" if label=="final-A" else "B") if label.startswith("final-") else WORK/"choices"/label
    dataset=INPUT/f"mixed-{n}"
    query="$FIFO" if channel=="fifo" else dataset/"queries.jsonl"
    return [str(x) for x in (root/"out"/TARGETS[kind],"batch","--data",dataset/"shards",
                             "--queries",query,"--threads",workers)]


def expired(number,frame):
    raise TimeoutError("Límite de 300 s del proceso M")


def drain(fd,terminal,fifo,expected,requests):
    """El escritor solo se abre tras recibir un primer registro completo y exacto."""
    writer=None
    sent=0
    received=bytearray()
    ready=expected[:expected.index(b"\n")+1]
    try:
        while True:
            readable,writable,_=select.select([fd],[] if writer is None else [writer],[])
            if readable:
                try:
                    chunk=os.read(fd,65536)
                except OSError as exc:
                    if not terminal or exc.errno!=errno.EIO:
                        raise
                    chunk=b""
                if not chunk:
                    break
                offset=len(received)
                require(expected[offset:offset+len(chunk)]==chunk, ("Divergencia de la respuesta",offset))
                received.extend(chunk)
                if fifo and offset<len(ready)<=len(received):
                    require(received==ready, "Salida previa a las consultas")
                    writer=os.open(fifo,os.O_WRONLY)
                    os.set_blocking(writer,False)
            if writable:
                wrote=os.write(writer,requests[sent:sent+4096])
                require(wrote>0, "El escritor no avanzó")
                sent+=wrote
                if sent==len(requests):
                    os.close(writer)
                    writer=None
        require(received==expected and received.count(b"\n")==1201,"Respuesta incompleta")
        require(sent==(len(requests) if fifo else 0),"Secuencia de consultas incompleta")
    finally:
        if writer is not None:
            os.close(writer)
    return dict(ready=digest(ready),answers=digest(received[len(ready):]),output=digest(received),sent=sent,
                requests=digest(requests),lines=1201,ready_before_requests=bool(fifo))


def exercise(side,channel,n,workers):
    setup()
    label,kind=program(side)
    base,programs=origin(label)
    exe=base/"out"/TARGETS[kind]
    binary=fingerprint([exe])
    same_record(programs[TARGETS[kind]],binary,"Origen de M")
    inputs=INPUT/f"mixed-{n}"
    expected=(inputs/"M").read_bytes()
    requests=(inputs/"queries.jsonl").read_bytes()
    require(requests.count(b"\n")==1200,"Número de consultas")
    cmd=command(side,channel,n,workers)
    require(cmd[0]==str(exe),"Ruta del programa de control")
    row=dict(side=side,channel=channel,n=n,workers=workers,cmd=[scrub(x) for x in cmd],
             binary=binary,start=utc(),tools=files(HERE,TOOLS))
    terminal=channel!="pipe"
    master=slave=None
    child=None
    with TemporaryDirectory(dir=WORK) as name:
        root=Path(name)
        fifo=root/"requests" if channel=="fifo" else None
        if fifo:
            os.mkfifo(fifo)
        argv=[str(fifo) if piece=="$FIFO" else piece for piece in cmd]
        previous=signal.signal(signal.SIGALRM,expired)
        try:
            if terminal:
                master,slave=os.openpty()
                tty.setraw(slave)
            signal.alarm(300)
            with (root/"diagnostic").open("wb") as errors:
                child=subprocess.Popen(argv,cwd=root,stdout=slave if terminal else subprocess.PIPE,
                                       stderr=errors,env=configured(workers))
                if terminal:
                    os.close(slave)
                    slave=None
                fd=master if terminal else child.stdout.fileno()
                row["stream"]=drain(fd,terminal,fifo,expected,requests)
                row["status"]=child.wait()
            signal.alarm(0)
            diagnostic=(root/"diagnostic").read_bytes()
            require(not diagnostic and row["status"]==0,("Estado inesperado",row["status"],diagnostic[:200]))
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM,previous)
            if child is not None:
                if child.poll() is None:
                    child.kill()
                    child.wait()
                if child.stdout is not None:
                    child.stdout.close()
            for fd in (master,slave):
                if fd is not None:
                    os.close(fd)
    same_record(fingerprint([exe]),binary,"Cambio del ejecutable")
    row["end"]=utc()
    return row


def check(row,folder,side,channel,n,workers):
    require((row["side"],row["channel"],row["n"],row["workers"],row["status"])==
            (side,channel,n,workers,0) and stamp(row["start"])<stamp(row["end"]),"Estado o condición")
    same_record(row["binary"],identify(folder,*program(side)),"Control del canal")
    same_record(row["cmd"],[scrub(x) for x in command(side,channel,n,workers)],"Orden de M")
    same_record(row["tools"],files(HERE,TOOLS),"Instrumentación del canal")
    history=read(HISTORY/f"mixed-{n}.json")
    stream=row["stream"]
    same_record(stream["requests"],history["manifest"]["inputs"]["queries"],"Consultas")
    same_record(stream["output"],history["oracle"]["outputs"]["M"],"Oráculo")
    first=('{"ready":true,"records":%d,"json":%d,"csv":%d}\n'%(n,n//2,n//2)).encode()
    same_record(stream["ready"],digest(first),"Primer LF")
    require(stream["lines"]==1201 and stream["sent"]==(stream["requests"]["bytes"] if channel=="fifo" else 0)
            and stream["ready_before_requests"] is (channel=="fifo"),"Entrada y salida del canal")
    require(stream["answers"]["bytes"]+len(first)==stream["output"]["bytes"],"Tamaño de respuestas")


def verify(folder,side,n,workers,archive=True):
    streams=[]
    for channel in CHANNELS:
        path=folder/"transport"/f"{side}-{n}-{workers}-{channel}.json"
        if not archive and not path.exists():
            row=exercise(side,channel,n,workers)
            check(row,folder,side,channel,n,workers)
            save(path,row)
        row=read(path)
        check(row,folder,side,channel,n,workers)
        streams.append(row["stream"])
    for k in ("output","answers","ready","requests"):
        for stream in streams[1:]:
            same_record(stream[k],streams[0][k],"Equivalencia de los canales")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("sides",nargs="+",choices=SIDES)
    parser.add_argument("--rows",type=int,choices=(6400,SEED),default=6400)
    parser.add_argument("--workers",type=int,choices=(1,4),required=True)
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    for side in args.sides:
        verify(args.check or RESULTS,side,args.rows,args.workers,bool(args.check))
        print("Respuestas idénticas en tubería, terminal y FIFO",side,args.rows,args.workers,flush=True)
