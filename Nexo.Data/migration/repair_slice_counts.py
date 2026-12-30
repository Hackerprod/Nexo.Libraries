"""Contadores en copias de C generado. Los ejecutables normales no se instrumentan."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import struct
import subprocess
from threading import Timer

from common import (DEST, HERE, HISTORY, INPUT, RESULTS, SEED, WORK, compiler, digest, files, fingerprint,
                    parse, read, require, same_record, save, scrub, setup, utc)
from repair_slices import Recorder, load
from repair_slice_code import sources
from repair_elf import ELF, FLAGS, SUMMARY, origin
from verify import hash_record, stamp

AUX = WORK / "counts"
RECORDS = RESULTS / "counts"
TOOLS = ["repair_slice_counts.py", "repair_slice_code.py", "repair_slices.py", "repair_counts.py", "repair_counts.h.in", "repair_mixed.h.in", "repair_ownership.n.in"]
from repair_counts import (FIELDS as PREVIOUS, OFFSETS, SUMMARY_VALUES, INTERNAL, CASES, hook,
                           inject as previous_trace, arguments, internal_project, quote_count, require_counts)

EXTRA = ["Slices", "Replaces", "SliceBytes", "ReplaceBytes", "EscapedBytes", "Copied", "Search"]
FIELDS = PREVIOUS + EXTRA


def inject(source, kind):
    changed, points = previous_trace(source, kind)
    require(changed.count(", rpSize };") == 1, "Enumeración de contadores")
    changed = changed.replace(", rpSize };", ", "+", ".join(["rp"+k for k in EXTRA])+", rpSize };")
    if kind != "own":
        extra = {
            "String_SliceBytes": ("", """if(rp_app && rp_escape) {
                rp_require(RETURN_VALUE.tag==0); rp_add(rpSlices,1);
                rp_add(rpSliceBytes,nx_str_n(&RETURN_VALUE.u.v0.f0));
            }"""),
            "String_Replace": ("", """if(rp_app && rp_escape) {
                rp_add(rpReplaces,1); rp_add(rpReplaceBytes,nx_str_n(&RETURN_VALUE));
            }"""),
            "Append": ("""if(l0->f0.tag==3 && l1->f5 && l1->f4)
                rp_add(rpEscapedBytes,l1->f1-l1->f0);
            nx_i64 rp_start=l0->f6.n;""",
                """if(l0->f0.tag==3 && l1->f5 && l1->f4) rp_add(rpCopied,l0->f6.n-rp_start);""")
        }
        if re.search(r"^static .* f\d+_String_IndexOfByte\(",source,re.M):
            extra["String_IndexOfByte"] = ("if(rp_app && rp_escape) rp_add(rpSearch,1);", "")
        for name,(before,after) in extra.items():
            changed = hook(changed, name, before, after)
            points["extra_"+name] = [before,after]
    return changed,points


def prepare(label, kind, home):
    env, identity = compiler(DEST)
    row = dict(start=utc(),compiler=identity,label=label,kind=kind,commands=[],tools=files(HERE,TOOLS))
    exe = Recorder(home,env,row["commands"])
    if kind == "own":
        source = internal_project(label, home, exe)
        row["binary"] = fingerprint([home/"internal-probe"])
        from repair_sources import paths
        row["product"] = files(origin(label)[0]/"Nexo.Data",paths("B"))
    else:
        rec = read(SUMMARY/(label+"-"+kind+".json"))
        base, normal = origin(label)
        row["binary"] = normal["data-bench" if kind=="C" else "mixed-build/integrated"]
        same_record(rec["binary"], row["binary"], "Mismo ejecutable examinado")
        path = ELF/label/kind/"programa.c"
        source = path.read_text()
        same_record(rec["artifacts"]["programa.c"], digest(source.encode()),"C emitido")
    changed, points = inject(source,kind)
    (home/"trace.c").write_text(changed)
    exe.run("gcc", *FLAGS[:-1], "trace.c", "-o", "trace", "-lm", "-ldl")
    row.update(source=digest(source.encode()), points=sorted(points), hooks=digest(str(points).encode()),
               generated=digest(changed.encode()), trace=fingerprint([home/"trace"]), end=utc())
    return row


def check_build(rec, label, kind, records):
    require(rec["label"]==label and rec["kind"]==kind and stamp(rec["start"])<stamp(rec["end"]),
            "Identidad de la instrumentación")
    same_record(rec["tools"],files(HERE,TOOLS),"Pruebas de alcance")
    for key in ("source","generated","trace","binary","hooks"):
        hash_record(rec[key])
    if kind=="own":
        if label.startswith("final-"):
            base=read(records/"implementation"/("A.json" if label=="final-A" else "B.json"))
            base=dict(base,product={k:base["files"][k] for k in rec["product"]})
        else:
            base=load(label, records/"choices")
        same_record(rec["product"],base["product"],"Caso de intervalo inválido")
        for c in rec["commands"][-3:-1]:
            same_record(c["stdout"],INTERNAL.decode(),"Texto después de destruir el bloque")
    else:
        base=read(records/"native"/(label+"-"+kind+".json"))
        same_record(rec["binary"],base["binary"],"Binario normal")
        same_record(rec["source"],base["artifacts"]["programa.c"],"Registro del C emitido")
    same_record(rec["compiler"],base["compiler"],"Compilador de la copia")
    require(all(c["status"]==0 for c in rec["commands"]),"Construcción fallida")
    same_record(rec["commands"][-1]["cmd"],["gcc",*FLAGS[:-1],"trace.c","-o","trace","-lm","-ldl"],
                "Opciones de la copia")
    required = {"Batch_Text","Problem","Slice_U8_ToText"}
    if kind != "own":
        required.update(("extra_String_SliceBytes","extra_String_Replace","extra_Append"))
        required.update(("Batch_Int","Span_Text","Append","Decode","List_U8_AppendText","Column_EndText"))
    if kind == "M":
        required.update(("Keep","KeepBlock","Ready","Query","Join","IdsOf","ReadPart","DataCsv","Map_I64_I64_Set"))
    if kind == "C":
        required.update(("Worker_Read","Ranker_Consider","List_Candidate_Push","CopyCandidate","Sink",
                         "Map_I64_I64_Set","Reducer_Position","Reducer_Create","Combine"))
    require(required<=set(rec["points"]), "Falta un contador")


def executable(label,kind):
    path = RECORDS/(label+"-"+kind+"-build.json")
    home = AUX/label/kind
    if not path.exists():
        home.mkdir(parents=True)
        rec = prepare(label,kind,home)
        check_build(rec,label,kind,RESULTS)
        save(path,rec)
    else:
        rec = read(path)
        check_build(rec,label,kind,RESULTS)
    same_record(rec["trace"],fingerprint([home/"trace"]),"Copia instrumentada")
    return home,rec


def decode_trace(stream):
    """Consume fragmentos de la tubería sin materializar una segunda copia de los textos de M."""
    result = dict(parts=[], order=[], counters={})
    primary = hashlib.sha256()
    positions = 0
    while True:
        item = stream.read(OFFSETS.size)
        require(len(item)==OFFSETS.size, ("Fin anticipado de la instrumentación", item))
        magic,code,num,n,cap,size = OFFSETS.unpack(item)
        require(magic==0x64617461 and 0<size<=32*1024*1024, ("Cabecera de instrumentación",item))
        chunk = stream.read(size)
        require(len(chunk)==size,"Tubería truncada")
        if code==99:
            require(not stream.read(1) and n==130 and cap==len(FIELDS), "Final de registro")
            raw = list(struct.iter_unpack("<"+"Q"*cap,chunk))
            require(len(raw)==130,"Número de particiones")
            result["counters"] = {str(i):{k:v for k,v in zip(FIELDS,values,strict=True) if v}
                                  for i,values in enumerate(raw) if any(values)}
            break
        if code in (1,2,3,4):
            require(num<128 and ((code%2 and size==40*n) or (not code%2 and size==n)), "Parte de M")
            if code == 1:
                require(len(result["parts"])==num,"Orden de archivo de M")
                result["parts"].append(dict(rows=n, capacity=cap, values=digest(chunk)))
            elif code == 2:
                result["parts"][num].update(text=digest(chunk), allocated=cap)
            else:
                expected = result["parts"][num]
                same_record(expected["values" if code==3 else "text"],digest(chunk),"Unión de M")
                require(code!=4 or cap==expected["allocated"],"Capacidad de texto al unir")
                key="rows_checked" if code==3 else "text_checked"
                require(key not in expected, "Parte duplicada")
                expected[key]=True
        elif code==5:
            require(num*4096==positions and size==16*n and n<=4096,"Orden de inserción")
            primary.update(chunk)
            positions+=n
        elif code in (6,7):
            require(n<=cap and size==n*4,"Capacidad de índice")
            result["order"].append(dict(key=["accounts","days"][num],part=["starts","rows"][code-6],
                                        length=n,capacity=cap,content=digest(chunk)))
        elif code==8:
            require("capacity" not in result and n==positions and cap==7,"Resumen de M")
            result["capacity"]=dict(zip(SUMMARY_VALUES,struct.unpack("<7Q",chunk),strict=True))
            result["primary"]=dict(rows=positions,sha256=primary.hexdigest())
        else:
            raise ValueError("Registro inesperado")
    return result


def totals(record):
    return {key:(max if key=="Held" else sum)(x.get(key,0) for x in record["counters"].values())
            for key in FIELDS}


def observe(label, case, rows, workers, home, rec):
    folder = INPUT/f"{'mixed' if case=='M' else 'csv'}-{rows}"
    path = home/f"{case}-{rows}-{workers}.out"
    response = home/f"{case}-{rows}-{workers}.console"
    cmd = arguments(home/"trace",case,workers,folder,path)
    record = dict(label=label,case=case,rows=rows,workers=workers,source=rec["source"],binary=rec["binary"],
                  trace=rec["trace"],cmd=[scrub(str(item)) for item in cmd],start=utc())
    if case!="own":
        manifest=read(folder/"manifest.json")
        same_record(manifest["inputs"],read(HISTORY/(folder.name+".json"))["manifest"]["inputs"],"Entradas")
        record["inputs"]=manifest["inputs"]
    with response.open("wb") as output,subprocess.Popen(cmd,cwd=home,stdout=output,stderr=subprocess.PIPE) as child:
        timer=Timer(300,child.kill)
        timer.start()
        try:
            record.update(decode_trace(child.stderr))
            record["status"]=child.wait(timeout=10)
            require(record["status"]==0, "Estado de la copia instrumentada")
        except BaseException:
            child.kill()
            raise
        finally:
            timer.cancel()
    if case=="own":
        same_record(digest(response.read_bytes()),digest(INTERNAL),"Caso interno")
        record["output"]=digest(INTERNAL)
    elif case=="M":
        require(response.read_bytes()==(folder/"M").read_bytes(),"Respuesta completa de M")
        record["output"]=fingerprint([response])
    else:
        reported=parse(response.read_bytes())
        require(reported["ns"]==0 and reported["workers"]==workers and reported["capacity"]>=65536, "Ajuste de la copia")
        record["capacity"]=reported["capacity"]
        import run
        record["output"]=run.same(path,folder/("C2" if case=="C2one" else case))
        path.unlink()
    record["end"]=utc()
    return record


def part_stats(row, n, owner, data, slices):
    shard=owner//2 if data else owner
    first=n//64*shard
    stop=first+n//64
    count=n//(128 if data else 64)
    escapes=quote_count(first,stop,data)
    copies=0 if slices else escapes
    appended=3*escapes if slices else escapes
    size=row.get("EscapedBytes",0)
    require(size>=2*escapes, "Longitud interior")
    require_counts(row, Slices=copies, Replaces=copies, SliceBytes=0 if slices else size,
                   ReplaceBytes=0 if slices else size-2*escapes,Copied=size-2*escapes,
                   Search=2*escapes if slices else 0,Elsewhere=0)
    require_counts(row,Scanned=count,Selected=count,Filtered=0,Header=10,Decode=count+1,Cells=count*10,
                   TextCells=3*count,EndText=3*count,Escape=escapes,Pairs=escapes*2,
                   Span=copies,Appends=3*count+appended-escapes,AppendsEsc=appended,Omitted=0,Discarded=0)
    require(0<row["Grew"]<row["Appends"] and 0<=row.get("GrewEsc",0)<=appended,"Ampliaciones de texto")


def validate_m(row, slices):
    n=row["rows"]
    counts=totals(row)
    csv=n//2
    require_counts(counts,Own=3*csv,Int=7*csv,Success=3*csv,Null=0,Rejected=0,Invalid=0,
                   Convert=3*csv,Problem=3*csv,Speculative=3*csv,
                   ReadPart=128,ReadCsv=64,Mapped=n,Query=1200)
    same_record(row["counters"]["129"],{"Query":1200},"Acceso de Data después de ready")
    require(len(row["parts"])==128 and len(row["order"])==4,"Partes de M")
    for i,part in enumerate(row["parts"]):
        count=n//128
        require(part["rows"]==count and part["capacity"]>=count and part["values"]["bytes"]==40*count and
                part["text"]["bytes"]<=part["allocated"] and part["rows_checked"] and part["text_checked"],
                "Instantáneas de las filas y los textos")
        hash_record(part["text"])
        hash_record(part["values"])
        local=row["counters"][str(i)]
        require_counts(local,ReadPart=1)
        require(0<local["PartGrowth"]<=count+1 and 0<local["CharsGrowth"]<=count+1, "Capacidad por parte")
        if i%2:
            part_stats(local,n,i,True,slices)
            require_counts(local,ReadCsv=1,Int=count*7,Own=count*3,Success=count*3,Convert=count*3,Keep=count,
                           KeepBlock=(count+8191)//8192,Retained=part["text"]["bytes"]+3*count)
        else:
            require_counts(local,ReadCsv=0,Own=0,Int=0,Decode=0,KeepBlock=0)
    same_record([p["key"]+"/"+p["part"] for p in row["order"]],
                ["accounts/starts","accounts/rows","days/starts","days/rows"], "Índices de M")
    for item,size in zip(row["order"],[1000003,n,32*47483+2,n],strict=True):
        hash_record(item["content"])
        require(item["length"]==size and item["capacity"]>=size and item["content"]["bytes"]==size*4,
                "Longitud de índice")
    require(row["primary"]["rows"]==n and re.fullmatch("[a-f0-9]{64}",row["primary"]["sha256"]),
            "Mapa de identificadores")
    cap=row["capacity"]
    require(cap["rows"]>=n and cap["texts"]>=128 and cap["map_entries"]>=n and
            cap["map_slots"]>=cap["map_slots_len"]>=n and cap["entries_growth"]>0 and cap["slots_growth"]>0,
            "Capacidades de la aplicación")


def validate_csv(row, counts, slices):
    n,case,workers=row["rows"],row["case"],row["workers"]
    all_counts=totals(row)
    files=1 if case=="C2one" else 64
    selected=counts["selected"] if case.startswith("C2") else n
    total_quotes=quote_count(0,n,False)
    require_counts(all_counts,Own=0,ReadCsv=files,Header=files*10,Scanned=n,Filtered=n-selected,
                   Selected=selected,Decode=n+files,Cells=selected*(10 if case=="C1" else 2),
                   TextCells=n*3 if case=="C1" else 0,Reduce=n if case=="C1" else 0,
                   SortedRows=n if case in ("C3","C4") else counts["groups"] if case.startswith("C2") and workers==1 else 0)
    require(all_counts["Omitted"]+all_counts["Discarded"]+all_counts["Escape"]==total_quotes,
            "Escapes de columnas proyectadas, omitidas y filas descartadas")
    if case!="C1":
        require_counts(all_counts,Escape=0,Span=0,Slices=0,Replaces=0,Search=0,Appends=0,EndText=0,Elsewhere=0)
    if case=="C1":
        require_counts(all_counts,Int=7*n,Span=0 if slices else total_quotes,Escape=total_quotes,Pairs=2*total_quotes)
        for i in range(64):
            part_stats(row["counters"][str(i)],n,i,False,slices)
    elif case.startswith("C2"):
        require_counts(all_counts,Groups=selected,Position=selected,MapMixed=0,Span=0)
        unique=counts["groups"]
        if workers==1:
            require_counts(all_counts,Create=unique,MapSet=unique,Merge=0)
        else:
            combined=all_counts["Merge"]
            require(unique<=combined<=selected,"Grupos antes de la unión")
            modern=row["label"] not in ("A","L","final-A")
            require_counts(all_counts,Create=combined,MapSet=combined,TotalInsert=unique,Int=6*combined,
                           EditOr=combined if modern else 0,Lookup=0 if modern else combined,
                           TotalOverwrite=0 if modern else combined,TotalFind=combined if modern else 2*combined)
    else:
        cells=100 if case=="C4" else n
        modern=row["label"] not in ("A","L","final-A")
        require_counts(all_counts,Span=0,Int=cells,BytesWritten=8*cells,Writes=(8*cells+65535)//65536,
                       Reserve=int(modern),Consider=n if case=="C4" else 0,Sealed=1)
        if case=="C4":
            require_counts(all_counts,Insert=100,Held=100,Candidates=100+all_counts["Replace"])
            require(0<all_counts["Replace"]<n-100,"Renovación de candidatos")


def validate(row,build,case,n,workers,label):
    kind=case if case in ("own","M") else "C"
    home=AUX/label/kind
    folder=INPUT/f"{'mixed' if case=='M' else 'csv'}-{n}"
    command=arguments(home/"trace",case,workers,folder,home/f"{case}-{n}-{workers}.out")
    same_record(row["cmd"],[scrub(str(x)) for x in command],"Orden de la copia de alcance")
    require((row["case"],row["workers"],row["rows"],row["label"])==(case,workers,n,label),
            "Condición de la copia")
    require(row["status"]==0 and stamp(build["end"]) < stamp(row["start"]) < stamp(row["end"]),
            "Cronología de la copia")
    for key in ("trace","source","binary"):
        same_record(build[key],row[key],"Identidad de ejecución")
    for key,values in row["counters"].items():
        require(key in {str(i) for i in range(130)} and values and set(values)<=set(FIELDS)
                and all(type(v) is int and v>0 for v in values.values()),"Contador de alcance inválido")
    slices=label in ("T","F","final-F")
    if case=="own":
        same_record(row["output"],digest(INTERNAL),"Diagnóstico interno")
        require_counts(totals(row),Own=8,Success=1,Null=1,Rejected=5,Invalid=1,Convert=2,
                       Problem=2,Speculative=1)
        return
    historical=read(HISTORY/f"{'mixed' if case=='M' else 'csv'}-{n}.json")
    same_record(row["inputs"],historical["manifest"]["inputs"],"Insumos de alcance")
    same_record(row["output"],historical["oracle"]["outputs"]["C2" if case=="C2one" else case],"Salida contrastada")
    if case=="M":
        validate_m(row,slices)
    else:
        validate_csv(row,historical["oracle"]["counts"],slices)


def collect(label,case,rows,workers,check):
    kind = case if case in ("own","M") else "C"
    if case=="own":
        rows=0
    require(workers==1 or case in ("M","C2"),"Caso sin trabajadores múltiples")
    require(case!="M" or rows in (6400,SEED),"Escala de M")
    dest=(check or RESULTS)/"counts"/f"{label}-{case}-{rows}-{workers}.json"
    if check:
        rec=read(check/"counts"/(label+"-"+kind+"-build.json"))
        check_build(rec,label,kind,check)
    else:
        setup()
        home,rec=executable(label,kind)
    if check or dest.exists():
        row=read(dest)
    else:
        row=observe(label,case,rows,workers,home,rec)
        save(dest,row)
    validate(row,rec,case,rows,workers,label)
    print("Contadores",label,case,rows,workers,{k:v for k,v in totals(row).items() if v},flush=True)


if __name__=="__main__":
    arg=argparse.ArgumentParser()
    arg.add_argument("labels",nargs="+",choices=[*"ABRLTF","final-A","final-F"])
    arg.add_argument("--cases",nargs="+",choices=CASES,required=True)
    arg.add_argument("--rows",type=int,choices=[6400,640000,SEED],default=6400)
    arg.add_argument("--workers",type=int,choices=[1,4],default=1)
    arg.add_argument("--check",type=Path)
    args=arg.parse_args()
    with sources():
        for label in args.labels:
            for case in args.cases:
                collect(label,case,args.rows,args.workers,args.check)
