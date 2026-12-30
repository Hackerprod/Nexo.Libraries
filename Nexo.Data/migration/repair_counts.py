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
from repair_sources import BUILD, Recorder, load
from repair_elf import ELF, FLAGS, SUMMARY, origin
from verify import hash_record, stamp

AUX = WORK / "counts"
RECORDS = RESULTS / "counts"
TOOLS = ["repair_counts.py", "repair_counts.h.in", "repair_mixed.h.in", "repair_ownership.n.in"]
FIELDS = """Own Int Null Success Rejected Invalid Convert Problem Speculative
            Cells TextCells Escape Pairs Retained Span Elsewhere Header EndText
            Appends AppendsEsc Grew GrewEsc Decode Scanned Filtered Selected Omitted Discarded
            ReadPart ReadCsv Keep KeepBlock PartGrowth CharsGrowth Query
            Reduce Insert Replace Held Candidates Consider
            Reserve SortedRows Position Create Mapped MapSet MapMixed Groups Merge EditOr Lookup
            TotalInsert TotalOverwrite TotalFind BytesWritten Writes Sealed
            """.split()
OFFSETS = struct.Struct("<6Q")
SUMMARY_VALUES = ("rows","texts","map_entries","map_slots","map_slots_len","entries_growth","slots_growth")
INTERNAL = "Texto retenido después del bloque.\n".encode()
CASES = ("own", "M", "C1", "C2", "C2one", "C3", "C4")


def hook(text, name, before="", after=""):
    pattern = re.compile(r"(^static (?:inline )?\w+\*? f\d+_"+name+r"\([^\n]*?\)\{\n)(.*?)(^\}\n)",
                         re.M|re.S)
    found = list(pattern.finditer(text))
    if name=="Reduce":
        found=[m for m in found if "nx_t_Batch" in m[1]]
    if name=="Join":
        found=[m for m in found if "nx_t_List_Part" in m[1]]
    require(len(found)==1, ("Punto de inserción ambiguo", name, len(found)))
    item = found[0]
    body = item[2]
    if after:
        body, hits = re.subn(r"^ return (l\d+|0|1);$",lambda m:" "+after.replace("RETURN_VALUE",m[1])+"\n"+m[0],
                             body, flags=re.M)
        require(hits>0 and len(re.findall(r"^ return ",body,re.M))==hits,("Retornos incompletos",name))
    return text[:item.start()]+item[1]+before+"\n"+body+item[3]+text[item.end():]


def inject(source, kind):
    controls = {}
    def add(name, before="", after=""):
        nonlocal source
        source = hook(source, name, before, after)
        controls[name] = [before, after]
    add("Batch_Text","rp_text_entry();",
        "rp_text_return(RETURN_VALUE.tag!=0, !RETURN_VALUE.tag && !RETURN_VALUE.u.v0.f0.tag);")
    add("Problem","rp_problem(l1);")
    add("Slice_U8_ToText","if(rp_text) { rp_add(rpConvert,1); rp_conv++; }")
    if kind != "own":
        add("Batch_Int","rp_add(rpInt,1);")
        add("Span_Text","rp_add(rp_app ? rpSpan : rp_headers ? rpHeader : rpElsewhere,1);")
        add("List_U8_AppendText", "nx_i64 rp_prior=l0->c;",
            """if(rp_app) {
                rp_add(rpAppends,1); rp_add(rpAppendsEsc,rp_escape);
                rp_add(rpGrew,l0->c>rp_prior); rp_add(rpGrewEsc,rp_escape && l0->c>rp_prior);
            }""")
        add("Column_EndText","if(rp_app)rp_add(rpEndText,1);")
        add("Append", """rp_add(rpCells,1);
            rp_app=1;
            rp_escape=(l0->f0.tag==3 && l1->f5 && l1->f4);
            rp_add(rpTextCells,l0->f0.tag==3);
            rp_add(rpEscape,rp_escape);
            nx_i64 rp_initial=l0->f6.n;
            if(rp_escape) {
                const char *s=nx_str_p(l2);
                for(nx_i64 i=l1->f0;i<l1->f1;i++) if(s[i]=='"') {
                    rp_require(++i<l1->f1 && s[i]=='"'); rp_add(rpPairs,1);
                }
            }""", """rp_add(rpRetained,l0->f6.n-rp_initial); rp_app=0; rp_escape=0;""")
        add("Decode","""rp_headers=(l1->f2==1 && l3->f0);
            rp_add(rpDecode,1);
            nx_i64 rp_was=l4->f2;
            """, """if(!rp_headers && !RETURN_VALUE.tag) {
                rp_add(rpScanned,1);
                int keep=l4->f2>rp_was;
                rp_add(rpFiltered,!keep);
                rp_add(rpSelected,keep);
                for(nx_i64 i=0;i<l1->f11.n;i++) if(l1->f11.p[i].f4) {
                    int used=0;
                    for(nx_i64 j=0;j<l2->f2.n;j++) used|=(l2->f2.p[j]==i);
                    if(!keep) rp_add(rpDiscarded,1); else if(!used) rp_add(rpOmitted,1);
                }
            }
            rp_headers=0;""")
    if kind == "M":
        add("ReadPart","rp_require(l1>=0 && l1<128);rp_part=l1;rp_add(rpReadPart,1);")
        add("DataCsv","rp_require(l0->f2==rp_part);rp_add(rpReadCsv,1);")
        add("Keep","rp_capacity(l0);", "if(RETURN_VALUE)rp_add(rpKeep,1);")
        add("KeepBlock","rp_add(rpKeepBlock,1);")
        add("IdsOf", "rp_part=128;rp_index=1;", "rp_index=0;")
        add("Map_I64_I64_Set", "nx_i64 old_e=l0->f0.c,old_s=l0->f1.c;",
            """if(rp_index) {
                rp_map_growth[0]+=l0->f0.c>old_e;
                rp_map_growth[1]+=l0->f1.c>old_s;
                rp_add(rpMapped,1);
            }""")
        add("Join", "rp_before_join(l0.p,l0.n);")
        add("Ready","rp_at_ready(l0);")
        add("Query","rp_add(rpQuery,1);")
    if kind == "C":
        source, clocks = re.subn(r"^( l\d+=)nx_time_ticks\(\);$", r"\g<1>0;", source, flags=re.M)
        require(clocks==2, "La copia de contadores no usa el reloj de C")
        csv_counts(add, source)
    template = (HERE/"repair_counts.h.in").read_text()
    template = template.replace("RP_FIELDS",", ".join("rp"+name for name in FIELDS))
    if kind == "M":
        template += (HERE/"repair_mixed.h.in").read_text()
    start = re.search(r"^static (?:inline )?\w+\*? f\d+_\w+\([^\n]*\)\{\n", source, flags=re.M)
    require(start, "Cabecera para instrumentación")
    return source[:start.start()]+template+"\n"+source[start.start():],controls


def csv_counts(add, source):
    add("Worker_Read","""const char* p=nx_str_p(l1);
        int n=nx_str_n(l1); rp_part=0;
        if(n>=12 && !memcmp(p+n-12,"shard",5)) {
            rp_part=(p[n-7]-48)*100+(p[n-6]-48)*10+(p[n-5]-48);
        }
        rp_require(rp_part<64);rp_add(rpReadCsv,1);""", "rp_part=128;")
    add("Reduce", "rp_add(rpReduce,l1->f0.f2);")
    add("Ranker_Consider","rp_add(rpConsider,1);",
        "rp_peak(rpHeld,l0->f4.n); rp_require(l0->f4.n<=l3);")
    add("CopyCandidate", "rp_add(rpCandidates,1);")
    add("List_Candidate_Push", "rp_add(rpInsert,1);",
        "rp_peak(rpHeld,l0->n);rp_require(l0->n<=100);")
    add("Sink", "rp_add(rpReplace,1);")
    add("Ranker_Seal", "rp_add(rpSealed,1);")
    add("Ranker_Add", "rp_add(rpSortedRows,l1->f2);")
    add("Reducer_Add", "rp_add(rpGroups,l1->f2);")
    add("Reducer_Position", "rp_add(rpPosition,1);")
    add("Reducer_Create", "rp_add(rpCreate,1);")
    add("Map_I64_I64_Set", "rp_add(rpMapSet,1);")
    add("Map_List_Key_I64_Set", "rp_add(rpMapMixed,1);")
    add("Combine","rp_add(rpMerge,l1->f0.f2);")
    add("Map_I64_Totals_Add", "rp_add(rpTotalInsert,1);")
    add("Map_I64_Totals_Find", "rp_add(rpTotalFind,1);")
    for name,counter in [("List_U8_TryReserve","Reserve"),("Map_I64_Totals_EditOr_fn_edit_Totals","EditOr"),
                         ("Map_I64_Totals_Get","Lookup"),("Map_I64_Totals_Set","TotalOverwrite")]:
        if re.search(r"^static .* f\d+_"+name+r"\(",source,re.M):
            add(name,"rp_add(rp"+counter+",1);")
    data = "l2" if re.search(r"_Write\(nx_t_Option_?\d*\* l0,nx_str\* l1,nx_u8s\* l2\)",source) else "l1"
    add("Write",f"rp_add(rpWrites,1);rp_add(rpBytesWritten,{data}->n);")


def internal_project(label, home, exe):
    root = origin(label)[0]/"Nexo.Data"
    dest = home / "internal"
    dest.mkdir()
    for rel in ("nexo.toml", "engine.n"):
        shutil.copyfile(root/rel, dest/rel)
    shutil.copytree(root/"engine", dest/"engine")
    code = (root/"data.n").read_text()+"\n"+(HERE/"repair_ownership.n.in").read_text()
    (dest/"data.n").write_text(code)
    exe.nexo("build", "--no-hot", dest, "-o", home/"internal-probe")
    exe.nexo("build", "--no-hot", "--emit-c", dest, "-o", home/"original.c")
    for command in [("nexo","run","--no-hot",dest), (home/"internal-probe",)]:
        same_record(digest(exe.run(*command)),digest(INTERNAL),"Errores de acceso propio")
    return (home/"original.c").read_text()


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


def arguments(app, case, workers, folder, target):
    if case=="own":
        return [app]
    if case=="M":
        return [app,"batch","--data",folder/"shards","--queries",folder/"queries.jsonl","--threads",str(workers)]
    return [app,case,folder/("one.csv" if case=="C2one" else "shards"),target,str(workers)]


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


def at_most(upto, period, odd=False):
    if not upto:
        return 0
    n=(upto-1)//period
    return (n+1)//2 if odd else n+1


def quote_count(first, end, odd):
    return at_most(end,17,odd)-at_most(first,17,odd)


def require_counts(observed, **expected):
    actual={k:observed.get(k,0) for k in expected}
    same_record(actual,expected,("Contadores de ruta",actual,expected))


def part_stats(row, n, owner, data):
    shard=owner//2 if data else owner
    first=n//64*shard
    stop=first+n//64
    count=n//(128 if data else 64)
    escapes=quote_count(first,stop,data)
    require_counts(row,Scanned=count,Selected=count,Filtered=0,Header=10,Decode=count+1,Cells=count*10,
                   TextCells=3*count,EndText=3*count,Escape=escapes,Pairs=escapes*2,
                   Span=escapes,Appends=3*count,AppendsEsc=escapes,Omitted=0,Discarded=0)
    require(0<row["Grew"]<row["Appends"] and 0<=row.get("GrewEsc",0)<=escapes,"Ampliaciones de texto")


def validate_m(row, lazy):
    n=row["rows"]
    counts=totals(row)
    csv=n//2
    require_counts(counts,Own=3*csv,Int=7*csv,Success=3*csv,Null=0,Rejected=0,Invalid=0,
                   Convert=3*csv,Problem=0 if lazy else 3*csv,Speculative=0 if lazy else 3*csv,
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
            part_stats(local,n,i,True)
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


def validate_csv(row, counts):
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
    if case=="C1":
        require_counts(all_counts,Int=7*n,Span=total_quotes,Escape=total_quotes,Pairs=2*total_quotes)
        for i in range(64):
            part_stats(row["counters"][str(i)],n,i,False)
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
    lazy=label in ("T","F","final-F")
    if case=="own":
        same_record(row["output"],digest(INTERNAL),"Diagnóstico interno")
        require_counts(totals(row),Own=8,Success=1,Null=1,Rejected=5,Invalid=1,Convert=2,
                       Problem=1 if lazy else 2,Speculative=0 if lazy else 1)
        return
    historical=read(HISTORY/f"{'mixed' if case=='M' else 'csv'}-{n}.json")
    same_record(row["inputs"],historical["manifest"]["inputs"],"Insumos de alcance")
    same_record(row["output"],historical["oracle"]["outputs"]["C2" if case=="C2one" else case],"Salida contrastada")
    if case=="M":
        validate_m(row,lazy)
    else:
        validate_csv(row,historical["oracle"]["counts"])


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
    for label in args.labels:
        for case in args.cases:
            collect(label,case,args.rows,args.workers,args.check)

