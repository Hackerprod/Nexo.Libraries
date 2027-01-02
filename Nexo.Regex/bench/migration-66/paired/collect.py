"""Pares de operaciones con procesos nuevos, sin reusar workers entre muestras."""
import base64, math, random, time
from pathlib import Path
from worker import Worker
from journal import append

TARGET_NS=140_000_000
FLOOR_NS=100_000_000
MAX_ATTEMPTS=9

def order(seed, n):
    values=["AB","BA"]*(n//2)
    if n%2: values.append("AB")
    random.Random(seed).shuffle(values)
    return values

def worker_sample(argv,cwd,count,warmups,check,capture_rss=False):
    root=str(Path(cwd).resolve())
    w=None
    warm=[]
    try:
        w=Worker(argv,cwd)
        w.ready()
        ready_ns=time.monotonic_ns()
        for _ in range(warmups):
            row=w.request(count); check(row,count)
            warm.append(row[0])
        row=w.request(count); check(row,count)
        closed=w.close()
        return dict(ok=True,ready_ns=ready_ns,transcript=[x.decode(errors="replace") for x in w.transcript],warmups=warm,ns=row[0],result=list(row[1:]),
                    rss_kib=closed["rss_kib"] if capture_rss else None,stdout_raw_b64=closed["stdout_raw_b64"],stderr_raw_b64=closed["stderr_raw_b64"],stderr=closed["stderr"].decode(errors="replace").replace(root,"$WORK"))
    except BaseException as exc:
        try: ended=w.abort() if w else {"exit":None,"stderr":"","partial":"","trailing":"","stdout_raw_b64":"","stderr_raw_b64":""}
        except BaseException as aborted: ended={"exit":getattr(getattr(w,"proc",None),"returncode",None),"stderr":"abort "+type(aborted).__name__,"partial":"","trailing":"","stdout_raw_b64":"","stderr_raw_b64":""}
        return dict(ok=False,fault=type(exc).__name__,stdout_raw_b64=ended.get("stdout_raw_b64"),stderr_raw_b64=ended.get("stderr_raw_b64"),partial=ended["partial"].replace(root,"$WORK"),trailing=ended["trailing"].replace(root,"$WORK"),transcript=[x.decode(errors="replace").replace(root,"$WORK") for x in w.transcript] if w else [],warmups=warm,exit=ended["exit"],stderr=ended["stderr"].replace(root,"$WORK"))

def calibrate(commands,cwd,check,seed,log,case_id,series_index):
    counts={}
    for side in ("A","B"):
        count=1
        for attempt in range(MAX_ATTEMPTS):
            result=worker_sample(commands[side],cwd,count,0,check)
            sample=result["ns"] if result["ok"] else 0
            if sample<=0:
                append(log,dict(case=case_id,kind="calibration-failure",side=side,attempt=attempt,count=count,result=result,series_index=series_index))
                raise RuntimeError("calibration worker failed")
            append(log,dict(case=case_id,kind="calibration",side=side,attempt=attempt,count=count,ns=sample,observation=result,series_index=series_index))
            if sample>=FLOOR_NS:
                count=max(1,math.ceil(count*TARGET_NS/sample))
                counts[side]=count
                break
            count=max(count+1,math.ceil(count*TARGET_NS/sample))
        else: raise RuntimeError("calibration did not converge")
    return max(counts.values())

def time_series(commands,cwd,check,seed,log,case_id,series_index,pairs=10):
    append(log,dict(action="series-open",series_index=series_index,case=case_id,kind="time"))
    count=calibrate(commands,cwd,check,seed,log,case_id,series_index)
    attempts=[]
    for epoch in range(MAX_ATTEMPTS):
        rows=[]; bad=False
        for index,first in enumerate(order(seed+epoch,pairs)):
            sides=(first[0],first[1])
            pair={"index":index,"order":first,"sides":{}}
            for side in sides:
                row=worker_sample(commands[side],cwd,count,2,check)
                pair["sides"][side]=row
                if row["ok"] and (row.get("ns",0)<FLOOR_NS or any(x<FLOOR_NS for x in row.get("warmups",[]))):
                    bad=True
            rows.append(pair)
            append(log,dict(case=case_id,kind="time",epoch=epoch,count=count,pair=pair,series_index=series_index))
            if any(not x["ok"] for x in pair["sides"].values()):
                raise RuntimeError("content/process/protocol failure; preserved in journal")
        attempts.append(dict(epoch=epoch,count=count,valid=not bad,pairs=len(rows)))
        if not bad:
            append(log,dict(action="series-close",series_index=series_index,case=case_id,kind="time",attempts=attempts))
            return dict(case=case_id,kind="time",count=count,attempts=attempts)
        observed=[v.get("ns",0) for pair in rows for v in pair["sides"].values() if v.get("ok")]
        observed.extend(x for pair in rows for v in pair["sides"].values() if v.get("ok") for x in v.get("warmups",[]))
        shortest=min(observed,default=FLOOR_NS)
        count=max(count+1,math.ceil(count*TARGET_NS/max(1,shortest)))
    raise RuntimeError("too many invalid time attempts")

def rss_series(commands,cwd,check,seed,log,case_id,series_index,count,pairs=10):
    append(log,dict(action="series-open",series_index=series_index,case=case_id,kind="rss"))
    results=[]
    for index,first in enumerate(order(seed,pairs)):
        pair={"index":index,"order":first,"sides":{}}
        for side in first:
            row=worker_sample(commands[side],cwd,count,2,check,capture_rss=True)
            pair["sides"][side]=row
        results.append(pair)
        append(log,dict(case=case_id,kind="rss",count=count,pair=pair,series_index=series_index))
        if not all(x["ok"] for x in pair["sides"].values()): raise RuntimeError("RSS process failure; preserved in journal")
    append(log,dict(action="series-close",series_index=series_index,case=case_id,kind="rss",pairs=len(results)))
    return dict(case=case_id,kind="rss",count=count,pairs=len(results))

def complete_sample(argv,cwd,timeout_s,check,capture_rss=False):
    """Ejecuta un programa completo bajo wait4; el checker valida contenido fuera de su reloj."""
    import subprocess
    root=str(Path(cwd).resolve())
    proc=subprocess.Popen(list(map(str,argv)),cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        out,err=proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        import os,signal
        try: os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        out,err=proc.communicate()
        return dict(ok=False,fault="TimeoutError",stdout_raw_b64=base64.b64encode(out).decode(),stderr_raw_b64=base64.b64encode(err).decode(),stdout=out.decode(errors="replace").replace(root,"$WORK"),stderr=err.decode(errors="replace").replace(root,"$WORK"))
    lines=err.splitlines(); rss=[x for x in lines if x.startswith(b"RSS_KiB ")]
    if proc.returncode or len(rss)!=1:
        return dict(ok=False,fault="ProcessError",exit=proc.returncode,stdout_raw_b64=base64.b64encode(out).decode(),stderr_raw_b64=base64.b64encode(err).decode(),stdout=out.decode(errors="replace").replace(root,"$WORK"),stderr=err.decode(errors="replace").replace(root,"$WORK"))
    try:
        result=check(out)
    except BaseException as exc:
        return dict(ok=False,fault=type(exc).__name__,exit=proc.returncode,stdout_raw_b64=base64.b64encode(out).decode(),stderr_raw_b64=base64.b64encode(err).decode(),stdout=out.decode(errors="replace").replace(root,"$WORK"),stderr=err.decode(errors="replace").replace(root,"$WORK"))
    return dict(ok=True,result=result,stdout_raw_b64=base64.b64encode(out).decode(),stderr_raw_b64=base64.b64encode(err).decode(),stdout=out.decode(errors="replace").replace(root,"$WORK"),stderr=b"\n".join(x for x in lines if x not in rss).decode(errors="replace").replace(root,"$WORK"),ns=result.get("ns",0) if isinstance(result,dict) else 0,rss_kib=int(rss[0].split()[1]) if capture_rss else None)

def complete_series(commands,cwd,check,log,case_id,series_index,timeout_s=300,pairs=10,kind="time",capture_rss=False):
    append(log,dict(action="series-open",series_index=series_index,case=case_id,kind=kind))
    results=[]
    for index,first in enumerate(order(20270102,pairs)):
        pair={"index":index,"order":first,"sides":{}}
        for side in first:
            argv=commands[side](index) if callable(commands[side]) else commands[side]
            checker=check[side](index) if callable(check[side]) else check[side]
            row=complete_sample(argv,cwd,timeout_s,checker,capture_rss=capture_rss)
            pair["sides"][side]=row
        results.append(pair)
        append(log,dict(case=case_id,kind=kind,epoch=0,count=1,pair=pair,series_index=series_index))
        if not all(x["ok"] for x in pair["sides"].values()): raise RuntimeError("LangArena pair failed; preserved in journal")
    append(log,dict(action="series-close",series_index=series_index,case=case_id,kind=kind,pairs=len(results)))
    return dict(case=case_id,kind=kind,attempts=[dict(epoch=0,pairs=len(results),valid=True)])
