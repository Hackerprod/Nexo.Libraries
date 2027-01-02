"""Bitácora append-only encadenada por SHA-256 para series nuevas."""
import hashlib, json, os, time
from pathlib import Path

ZERO="0"*64
def digest(value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()
def write_atomic(path,value):
    path=Path(path); temp=path.with_name(path.name+".tmp")
    with temp.open("wb") as f:
        f.write((json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()); f.flush(); os.fsync(f.fileno())
    temp.replace(path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def initialize(path):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    path.open("xb").close()
    write_atomic(path.with_name("head.json"),dict(count=0,previous=ZERO,monotonic_ns=0))
def tail(path):
    with Path(path).open("rb") as f:
        f.seek(0,os.SEEK_END); pos=f.tell(); end=pos
        if not pos:return b""
        while pos:
            pos-=1; f.seek(pos); byte=f.read(1)
            if byte==b"\n" and pos<end-1:
                f.seek(pos+1); return f.readline().rstrip(b"\n")
        f.seek(0); return f.readline().rstrip(b"\n")
def append(path,event):
    path=Path(path); head_path=path.with_name("head.json")
    head=json.loads(head_path.read_text(encoding="utf-8"))
    last=tail(path) if head["count"] else None
    if head["count"] and json.loads(last)["sha256"]!=head["previous"]: raise ValueError("stale journal head")
    now=time.monotonic_ns()
    if now<head["monotonic_ns"]: raise ValueError("monotonic clock moved backwards")
    body=dict(seq=head["count"],monotonic_ns=now,previous=head["previous"],**event)
    body["sha256"]=digest(body)
    with path.open("ab") as stream:
        stream.write(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()+b"\n")
        stream.flush(); os.fsync(stream.fileno())
    write_atomic(head_path,dict(count=body["seq"]+1,previous=body["sha256"],monotonic_ns=now))
    return body
def verify(path):
    data=Path(path).read_bytes()
    if data and not data.endswith(b"\n"): raise ValueError("truncated journal tail")
    prior=ZERO; last=0; count=0
    for seq,line in enumerate(data.splitlines()):
        row=json.loads(line); claimed=row.pop("sha256")
        if row.get("seq")!=seq or row.get("previous")!=prior or row.get("monotonic_ns",0)<last or digest(row)!=claimed:
            raise ValueError("chain/prefix mismatch")
        prior=claimed; last=row["monotonic_ns"]; count=seq+1
    head=json.loads(Path(path).with_name("head.json").read_text(encoding="utf-8"))
    if head!={"count":count,"previous":prior,"monotonic_ns":last}: raise ValueError("head does not match complete log")
    return count
