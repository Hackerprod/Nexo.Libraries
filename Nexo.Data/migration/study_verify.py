"""Verificación de los cambios por separado. Lee también series ya publicadas."""
import argparse
from copy import deepcopy
import re
from pathlib import Path

from common import (ADAPTER, BASE, COMPILERS, CONTROL, DEST, HERE, HISTORY, SEED, TREE, digest, files, git, parse, read, require,
                    same_record, save)
from corpus import expected as corpus_expected
from matrix import FIFO, THREADS
from study_build import CASES, CHECKS, OUT
from study_guard import orders as guard_orders
from study_measure import (BENCH, CALIBRATION_NS, CELLS, LIMIT_NS, MICRO, arguments, command, fixtures, key, tools)
from verify import TESTS, distribution, hash_record, paired, stamp, telemetry
from verify_results import compare_control, integer, launch_row, valid_hash


def patched(files, content):
    """Comprueba exactamente cada eliminación, inserción y desplazamiento de la diferencia sin contexto."""
    lines = iter(content.splitlines(keepends=True))
    here = next(lines, b"")
    hashes = {}
    for name, source in files.items():
        require(here == ("--- a/"+name+"\n").encode() and
                next(lines) == ("+++ b/"+name+"\n").encode(), name)
        old = source.splitlines(keepends=True)
        new = []
        cursor = 0
        here = next(lines)
        while here.startswith(b"@@ "):
            match = re.fullmatch(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\n", here)
            require(match is not None,here)
            first, drop, pos, add = map(int,match.groups(default=b"1"))
            start = first-int(drop>0)
            require(cursor <= start <= len(old), name)
            new.extend(old[cursor:start])
            require(pos == len(new)+int(add>0),name)
            for j in range(drop):
                require(next(lines) == b"-"+old[start+j], (name,first,j))
            cursor = start+drop
            for j in range(add):
                line = next(lines)
                require(line.startswith(b"+"),name)
                new.append(line[1:])
            here = next(lines,b"")
        new.extend(old[cursor:])
        hashes[name] = digest(b"".join(new))
    require(not here,"Contenido después del parche")
    return hashes


def expected_exes(name):
    paths = {}
    if name in ("base","merge","writer","reserve","clock","cli","direct","sortby"):
        paths["bench"] = "out/data-bench"
    if name in ("base","select","encode","lookup"):
        paths["operations"] = "operations/operations"
    if name in ("select","encode","sortby","lookup"):
        paths["contracts"] = "client/contracts"
    if name=="direct":
        paths["extended"] = "client/extended"
    if name=="consumer":
        paths["consumer"] = "out/sources/consumer"
    if name=="types":
        paths = {k:k+"/"+k for k in ("layout","reserve","compact")}
    if name=="fifo":
        paths = {k:"out/mixed-build/"+k for k in ("integrated","original","integrated-flush","original-flush")}
    return paths


def writer_checks():
    result = []
    for size in (0,3,8192,8195):
        errors = [None,"close:error=EIO:when=1"]
        if size:
            errors.append("write:error=EIO:when=1")
        if size>8192:
            errors.append("write:error=EIO:when=2")
        for error in errors:
            count = (size+8191)//8192
            n = size
            if error and error.startswith("write"):
                count = int(error[-1])
                n = (count-1)*8192
            output = digest(b"".join(i.to_bytes(8,"little") for i in range(n)))
            stderr = "error: falló la operación de archivo: $WORK/studies/writer/out/output (-9299)\n" if error else ""
            result.append(dict(ids=size,fault=error,output=output,open=1,close=1,read=0,write=count,
                               injected=int(bool(error)),status=int(bool(error)),stderr=stderr))
    return result


def orders(name):
    expected = []
    project = "Nexo.Data"
    out = "$WORK/studies/"+name+"/out"

    def add(cwd,*lines):
        expected.extend((cwd,line.split()) for line in lines)

    if CASES[name]:
        add(project,"patch -p1 --batch --forward --fuzz=0","nexo fmt . --check")
    if any(p.startswith("engine/") for p in CASES[name]):
        for rel in ("bench","examples/consumer"):
            add(project+"/"+rel,"nexo lock --check","nexo lock","nexo lock --check")
        add(project,"nexo test --json","nexo test --doc --json","nexo doc --json")
    programs = expected_exes(name)
    if "consumer" in programs:
        add(project,"$PY -B tests/sources.py",out+"/sources/consumer","nexo run --no-hot examples/consumer")
    if "bench" in programs:
        add(project+"/bench","nexo lock --check")
        add(project,"nexo check bench","nexo build --no-hot bench -o ../out/data-bench")
        for case,workers,rows in CHECKS:
            add(project,f"{out}/data-bench {case} $INPUT/csv-6400/shards {out}/output {workers} {rows}")
        if name=="cli":
            add(project,f"$PY -B tests/parallel_errors.py --binary {out}/data-bench")
        if name=="merge":
            add(project,f"{out}/data-bench C2 {out}/shards {out}/output 4")
    if "operations" in programs:
        add("operations","nexo lock","nexo check","nexo build --no-hot -o operations")
    if "contracts" in programs:
        add("client","nexo lock","nexo fmt .","nexo check --costs --json","nexo build --no-hot -o contracts")
        for mode in ("bounds","f64","mixed","integers"):
            add("client",f"./contracts {mode} {mode}.csv")
            if mode!="integers":
                add("client",f"nexo run --no-hot . {mode} {mode}.csv")
    if "extended" in programs:
        add("client","nexo lock","nexo build --no-hot -o extended",*(["./extended all","nexo run --no-hot"]*4))
    if name=="types":
        for part in ("reserve","compact","layout"):
            add(part,"nexo check main.n",f"nexo build --no-hot main.n -o {part}")
            if part=="reserve":
                add(part,"./reserve","nexo run --no-hot main.n")
            if part=="compact":
                for n in (23,24):
                    for label in ("compact","raw"):
                        add(part,f"./compact {label} {n} 2",f"nexo run --no-hot main.n {label} {n} 2")
            if part=="layout":
                for layout in ("list","aos","soa"):
                    add(part,f"./layout {layout} 1 8192 7697")
    if name=="fifo":
        home = out+"/mixed-build"
        add(project,"$PY -B bench/adapt.py --nexo-ref $NEXO_SRC_BASE",
            f"nexo build --no-hot {home}/adapter -o {home}/integrated-flush",
            f"nexo build --no-hot {home}/control/otra.n -o {home}/original-flush")
    return expected



def checks(name, trial):
    commands = trial["commands"]
    same_record([(c["cwd"],c["cmd"]) for c in commands],orders(name),"Órdenes de "+name)
    paths = expected_exes(name)
    same_record({k:v["path"] for k,v in trial["executables"].items()},paths,"Ejecutables")
    require(set(trial["templates"]) == set(paths).intersection(("operations","layout","compact","reserve")),
            "Plantillas")
    if any(p.startswith("engine/") for p in CASES[name]):
        require(sum(c.get("name")=="old-lock" for c in commands)==2,"Rechazos de lock")
        for key in ("bench","examples/consumer"):
            before = digest(git("show",f"{BASE}:Nexo.Data/{key}/nexo.lock"))
            change = trial["locks"][key]
            same_record(before,change["before"],key)
            hash_record(change["after"])
            require(change["after"]!=before,key)
        for position, passed in ((8,21),(9,1)):
            obj = parse(commands[position]["stdout"])
            same_record([obj["passed"],obj["failed"]],[passed,0],"Pruebas")
            require(not obj["errors"] and not obj["warnings"] and len(obj["tests"])==passed and
                    all(t["passed"] is True for t in obj["tests"]),name)
            if passed==21:
                same_record([t["name"] for t in obj["tests"]],["Test"+k for k in TESTS],name)
    if name=="consumer":
        expected = digest("product,count,valid_count,sum,min,max\ncafé,2,2,150,50,100\nagua,1,1,120,120,120\n".encode())
        pipe = dict(status=1,stderr="error: no se pudo escribir en la consola (-9002)\n")
        same_record(trial["example"], {k:dict(report=expected,closed=pipe) for k in ("exe","run")},name)
    elif name=="merge":
        expected = b"1,64,64,2016,0,63\n" + b"".join(
            f"{p},1,1,{65-p},{65-p},{65-p}\n".encode() for p in range(2,66))
        same_record(trial["merge"],digest(expected),name)
    elif name=="cli":
        errors = read(HERE/"evidence/compiler/functional-B.json")["errors"]
        same_record(trial["cli"],dict(previous=read(HISTORY/"parallel-errors.json"),races=errors["races"]),name)
    elif name=="writer":
        same_record(trial["writer"],writer_checks(),name)
    elif name=="types":
        require(set(trial["capacity"])=={"exe","run"} and all(integer(x,65539) for x in trial["capacity"].values()),
                "Capacidad después de TryReserve")
    elif name=="fifo":
        for label, original in (("integrated",ADAPTER), ("original",CONTROL)):
            result = trial["fifo"][label]
            require(result["source"]["sha256"]==original and result["patched"]["sha256"]!=original,label)
            hash_record(result["patched"])
            entries = [dict(workers=n,flush=f,before_query=f,output=digest(FIFO)) for n in (1,4) for f in (False,True)]
            same_record(result["cases"],entries,label)



def builds(folder, identity):
    require({p.name for p in (folder/"checks").iterdir()}=={k+".json" for k in CASES},"Conjunto de comprobaciones")
    same_record(files(folder,["base-guard.json","lookup-guard.json"]),identity["guard"],"Controles de esquema")
    for name in ("base","lookup"):
        report = read(folder/(name+"-guard.json"))
        require(report["label"]==name and stamp(report["start"])<stamp(report["end"]),name)
        same_record(report["source"],identity["scripts"]["guard.n.in"],"Sonda de duplicados")
        same_record(report["compiler"],identity["compiler"],"Compilador de planes")
        hash_record(report["executable"])
        commands = report["commands"]
        same_record([c["cmd"] for c in commands],guard_orders(),"Órdenes de la sonda de duplicados")
        same_record([c["status"] for c in commands],[0]*len(commands),"Estado de la sonda de duplicados")
        require(commands[2]["stdout"]=="OK\n" and commands[4]["stdout"]=="1024\nOK\n","Prueba de duplicados")
    same_record(files(folder/"checks",[name+".json" for name in CASES]),identity["checks"],"Pruebas")
    programs = {}
    for name, paths in CASES.items():
        record = programs[name] = read(folder/"checks"/(name+".json"))
        require(record["label"] == name and record["package"] == BASE and record["tree"] == TREE, name)
        require(stamp(record["start"])<stamp(record["end"]), name)
        same_record(record["compiler"],identity["compiler"],name)
        raw = {p:git("show",f"{BASE}:Nexo.Data/{p}") for p in paths}
        before = {p:digest(value) for p,value in raw.items()}
        same_record(record["before"],before,name)
        require(set(record["after"])==set(paths), name)
        if paths:
            same_record(record["patch"],identity["scripts"]["studies/"+name+".diff"], name)
            patch_bytes = (HERE / "studies" / (name+".diff")).read_bytes()
            same_record(digest(patch_bytes),record["patch"],"Parche local")
            same_record(patched(raw,patch_bytes),record["after"],"Aplicación del parche")
            patch = record["commands"][0]
            same_record(record["patch"],patch["input"],"Lectura del parche")
            require(patch["cmd"]==["patch","-p1","--batch","--forward","--fuzz=0"], name)
        for path in paths:
            require(valid_hash(record["after"][path]["sha256"]) and record["after"][path]!=before[path],path)
        checks(name,record)
        for cmd in record["commands"]:
            same_record(cmd["status"], int(cmd.get("name")=="old-lock"), "Estado de la orden")
        require([i for i,c in enumerate(record["commands"]) if c.get("name")=="old-lock"] ==
                ([2,5] if any(p.startswith("engine/") for p in paths) else []), "Rechazo del lock obsoleto")
        for k, fp in record["templates"].items():
            same_record(fp,identity["scripts"]["studies/"+k+".n.in"],k)
        for k, fp in record["executables"].items():
            require(valid_hash(fp["sha256"]) and integer(fp["bytes"],1) and
                    ".." not in Path(fp["path"]).parts and not Path(fp["path"]).is_absolute(),k)
        if "bench" in record["executables"]:
            small = corpus_expected("csv-6400")["oracle"]["outputs"]
            rows = [dict(case=c,workers=w,rows=r,output=small[c]) for c,w,r in CHECKS]
            same_record(record["checks"],rows,name)
        if name=="direct":
            same_record(record["vectors"],read(HERE/"evidence/compiler/functional-B.json")["vectors"],name)
        elif name in ("select","encode","sortby","lookup"):
            same_record(record["client"],read(HERE/"evidence/compiler/functional-B.json")["client"],name)
    return programs


def item(cell, row, side, count, checks, identity, turn=None, high=None):
    tag, case, workers = cell
    cmd, expected = command(cell,side,count,checks)
    same_record(row["cmd"],cmd,"Orden de lanzamiento")
    require(row["side"]==side and stamp(row["started"])<stamp(row["end"]),cell)
    launch_row(row,False,0)
    keys = {"status","rss_kib","cpu_s","elapsed_ns","lines","ready_ns","answers_ns","eof_ns",
            "started","end","cmd","side","executable"}
    if side == "control":
        binary = identity["host"]["true_bin"]
    else:
        project, kind, _, _ = arguments(cell,side,count)
        fp = checks[project]["executables"][kind]
        binary = {k:fp[k] for k in ("bytes","sha256")}
        if turn is not None:
            keys.update(("turn","launch_dominated"))
            same_record(row["turn"],turn,"Número de par")
            require(row["launch_dominated"] is (row["rss_kib"]<=high+2048), "RSS de arranque")
        require(row["rss_kib"] < (1536 if case=="C3" else 256)*1024, "RSS")
        if expected:
            keys.add("result")
            same_record(row["result"],expected,"Trabajo realizado")
        else:
            keys.update(("workers","capacity","batch_rows","output"))
            same_record(row["output"],identity["large"]["oracle"]["outputs"][case], case)
            same_record(row["workers"],workers,"Trabajadores")
            same_record(row["batch_rows"],8192,"Bloque")
            require(integer(row["capacity"],65536), "Capacidad")
        if tag!="compact":
            keys.add("ns")
            threshold = LIMIT_NS if tag in MICRO and turn is not None else 1
            require(integer(row["ns"],threshold) and row["ns"]<=row["elapsed_ns"], "Duración")
            if tag in MICRO or (tag=="clock" and side=="B"):
                keys.add("cpu_ticks")
                require(integer(row["cpu_ticks"],1),"CpuTicks")
    same_record(row["executable"],binary,"Ejecutable")
    require(set(row)==keys,("Campos de muestra",set(row)^keys))


def check_series(cell, data, checks, identity, reverse):
    tag, case, workers = cell
    same_record([data[k] for k in ("variant","case","workers")],list(cell),"Caso")
    same_record(data["affinity"],identity["host"]["allowed"][:workers],"Afinidad")
    same_record(data["threads"],{k:str(workers) for k in THREADS},"Hilos")
    require(data["reverse"] is reverse and integer(data["workspace_bytes"],1) and
            data["workspace_bytes"]<=8*1024**3,"Entorno o espacio")
    high = compare_control(data)
    calibration = data["calibration"]
    require(bool(calibration)==(tag in MICRO) and len(calibration)%2==0, "Calibración")
    count = 1
    for i in range(0,len(calibration),2):
        pair = calibration[i:i+2]
        for row, side in zip(pair,"AB"):
            item(cell,row,side,count,checks,identity)
        shorter = min(r["ns"] for r in pair)
        if i+2==len(calibration):
            require(shorter>=CALIBRATION_NS,"No se alcanzó la calibración")
        else:
            require(shorter<CALIBRATION_NS,"Se siguió calibrando")
            count = min(count*32,max(count*2,(count*CALIBRATION_NS+shorter-1)//shorter))
    same_record(data["count"],count,"Repeticiones")
    for k in ("before","after"):
        item(cell,data[k],"control",count,checks,identity)
    rows = data["samples"]
    require(len(rows)==14,"Calentamiento y seis pares")
    order = ["AB" if bool(i%2)!=reverse else "BA" for i in range(7)]
    for i, row in enumerate(rows):
        item(cell,row,order[i//2][i%2],count,checks,identity,i//2,high)
    previous = telemetry(data["start"])
    for row in [*calibration,data["before"],*rows,data["after"]]:
        require(previous<=stamp(row["started"]),"Cronología")
        previous = stamp(row["end"])
    require(previous<=telemetry(data["end"]),"Fin")
    result = dict(sides={},paired={})
    metrics = ["rss_kib"]
    if tag!="compact":
        metrics += ["ns","elapsed_ns","cpu_s"]
    for side in "AB":
        entries = [r for r in rows if r["side"]==side]
        others = {m:distribution([r[m] for r in entries[1:]]) for m in metrics}
        if case.startswith("C"):
            size = identity["large"]["manifest"]["inputs"]["csv"]["bytes"]
            others["rows_per_s"] = distribution([SEED*1e9/r["ns"] for r in entries[1:]])
            others["mib_per_s"] = distribution([size*1e9/(2**20*r["ns"]) for r in entries[1:]])
        elif tag in MICRO:
            others["operations_per_s"] = distribution([count*1e9/r["ns"] for r in entries[1:]])
        if "cpu_ticks" in entries[0]:
            others["cpu_ticks"] = distribution([r["cpu_ticks"] for r in entries[1:]])
            others["wait4_minus_ticks_ns"] = distribution(
                [round(r["cpu_s"]*1e9)-r["cpu_ticks"] for r in entries[1:]])
        result["sides"][side] = dict(max_kib=max(r["rss_kib"] for r in entries),**others)
    for metric in metrics:
        if metric=="rss_kib" and any(r["launch_dominated"] for r in rows):
            continue
        a, b = [result["sides"][s][metric]["values"] for s in "AB"]
        result["paired"][metric] = paired(a,b,order[1:])
    return result


def alterations(cell, data, checks, identity, reverse):
    """Cambios de contenido tras leer el registro auténtico, sin recalcular un sello de integridad."""
    edits = [
        (["before","rss_kib"],24577),
        (["affinity"],[]),
        (["samples",0,"turn"],False),
        (["samples",1,"cmd"],[]),
        (["samples",2,"side"],data["samples"][3]["side"]),
        (["samples",3,"rss_kib"],0),
        (["samples",4,"elapsed_ns"],0),
        (["samples",5,"launch_dominated"],not data["samples"][5]["launch_dominated"]),
        (["samples",6,"executable","sha256"],"0"*64),
        (["samples",7,"output","bytes"],1) if cell[1].startswith("C") else (["samples",7,"result"],[]),
        (["samples"],data["samples"][:-1]),
    ]
    if cell[0] in MICRO:
        edits.extend([(["samples",8,"ns"],LIMIT_NS-1),(["calibration"],[])])
    if cell[0]=="clock":
        i = next(i for i,r in enumerate(data["samples"]) if r["side"]=="B")
        edits.append((["samples",i,"cpu_ticks"],-1))
    rejected = []
    for path,bad in edits:
        trial = deepcopy(data)
        value = trial
        for index in path[:-1]:
            value = value[index]
        value[path[-1]] = bad
        try:
            check_series(cell,trial,checks,identity,reverse)
        except ValueError:
            rejected.append(path)
        else:
            raise ValueError(("Alteración aceptada",cell,path))
    return rejected


def verify(folder, write=False):
    source = folder/"manifest.json"
    manifest = read(source)
    identity = manifest["identity"]
    tool = identity["compiler"]
    same_record(tool,read(HERE/"evidence/compiler/B.json")["compiler"],"Compilador de destino")
    require(tool["revision"]==DEST and tool["executable"]["sha256"]==COMPILERS[DEST],"Compilador")
    require(type(manifest["reverse"]) is bool and re.fullmatch("[0-9a-f]{40}",identity["protocol"]),"Protocolo")
    closing = read(folder/"end.json")
    previous = telemetry(manifest["start"])
    for data in (manifest,closing):
        require(integer(data["workspace_bytes"],1) and data["workspace_bytes"]<=8*1024**3,"Espacio")
    original = read(HISTORY/"csv-6400000.json")["environment"]
    for k in ("platform","cpu","python","gcc","cpu_max","memory_max","disk","allowed"):
        same_record(identity["host"][k],original[k],k)
    require(set(identity["scripts"])==set(tools()),"Herramientas de atribución")
    for name, fp in identity["scripts"].items():
        same_record(fp,digest(git("show",f"{identity['protocol']}:Nexo.Data/migration/{name}")),name)
    same_record(identity["bench"],{k:digest(git("show",f"{BASE}:Nexo.Data/bench/{k}")) for k in BENCH},
                "Dependencias del lanzador")
    same_record(identity["large"],corpus_expected("csv-"+str(SEED)),"Datos grandes")
    auxiliary = {name:digest(raw) for mode in ("short","long") for name,raw in fixtures(mode)[1].items()}
    same_record(identity["fixtures"],auxiliary,"Controles de texto")
    same_record(closing["identity"],digest(source.read_bytes()),"Cierre")
    checks = builds(folder,identity)
    results = {}
    series = folder / "series"
    for cell in CELLS:
        paths = sorted(series.glob(key(cell)+".*.json"))
        require(0<len(paths)<=3,cell)
        for i, p in enumerate(paths,1):
            row = read(p)
            require(integer(row["attempt"]) and row["attempt"]==i and p.name==key(cell)+f".{i}.json",cell)
            require(row["state"] in (("valid",) if i==len(paths) else ("unstable","interrupted")),cell)
            require(previous <= telemetry(row["start"]), "Inicio de serie")
            previous = telemetry(row["end"]) if "end" in row else telemetry(row["start"])
        results[key(cell)] = check_series(cell,row,checks,identity,manifest["reverse"])
        results[key(cell)]["rejected"] = alterations(cell,row,checks,identity,manifest["reverse"])
    require(previous<=telemetry(closing["end"]),"Cierre de la campaña")
    require({p.name.rsplit(".",2)[0] for p in series.iterdir()}==set(results),"Series de más")
    path = folder/"summary.json"
    if write and not path.exists():
        save(path,results)
    same_record(read(path),results,"Resumen")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder",type=Path,default=OUT)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    verify(args.folder,args.write)
