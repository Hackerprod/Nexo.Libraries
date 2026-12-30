"""Selección, codificación y búsqueda sobre A y F completas en copias con contadores por sitio."""
import argparse
from pathlib import Path
import shutil

from common import (DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, parse, read,
                    require, same_record, save, setup, utc)
from repair_equiv import origin
from repair_sources import Recorder, paths
from study_copies import BLANK, PARAM, change, instrument, wrap
from study_measure import fixtures
from verify import hash_record, stamp

LABELS=["A","F","final-A","final-F"]
TOOLS=["repair_sites.py","repair_names.n.in","study_copies.py","copies.n.in","study_measure.py"]
SITES=["edit names.Reserve(","if names.Get(","edit names.Set(","if fields[j].Name == fields[i].Name",
       "edit seen.Reserve(","if seen.Get(","edit seen.Set(","if indices[i] == indices[j]"]


def combined(project):
    root=project/"data.n"
    api=change(root.read_text(),"return Ok(Batch(self.block.Select(scan)?));",
               BLANK+"\n        return Ok(Batch(self.block.Select(scan, edit meter)?));")
    api=change(api,"return engine.writer.Encode(batch.block, options, includeHeader, limits);",
               BLANK+"\n    return engine.writer.Encode(batch.block, options, includeHeader, limits, edit meter);")
    root.write_text(api+"\n"+(HERE/"copies.n.in").read_text())
    table=project/"engine/table.n"
    body=change(table.read_text(),"test: view plan.TestAt) -> Bool","test: view plan.TestAt, "+PARAM+") -> Bool")
    body=change(body,"scan: view plan.Scan) -> Result<Block","scan: view plan.Scan, "+PARAM+") -> Result<Block")
    body=change(body,".Matches(row, test)",".Matches(row, test, edit meter)")
    table.write_text(wrap(body,"self.View(row)",True,"return plan.Accept(test.Op, plan.CompareText(bytes, t));"))
    writer=project/"engine/writer.n"
    body=change(writer.read_text(),"fn Emit(out: edit Bytes,","fn Emit("+PARAM+", out: edit Bytes,")
    body=change(body,"includeHeader: view Bool, limits: view Limits)",
                "includeHeader: view Bool, limits: view Limits, "+PARAM+")")
    body=change(body,"Emit(edit out,","Emit(edit meter, edit out,",2)
    body=change(body,"fn Value(out: edit Bytes,","fn Value("+PARAM+", out: edit Bytes,")
    body=change(body,"Value(edit out,","Value(edit meter, edit out,")
    writer.write_text(wrap(body,"column.View(row)",True,
                           "return Validated(edit out, column.View(row), options, origin, limits);"))


def attach_names(project,modern):
    plan=project/"engine/plan.n"
    body=plan.read_text()
    signature=("pub fn Distinct(fields: view List<Field>, indices: view List<I64>)"
               " -> Result<(), Error> with no_io, no_block, no_suspend {")
    counted=signature.replace("Distinct(","Counted(").replace("I64>)","I64>, counter: edit Array<I64, length: 8>)")
    inserted=(signature+"\n    var counter: Array<I64, length: 8> = [0,0,0,0,0,0,0,0];\n"
              "    return Counted(fields, indices, edit counter);\n}\n\n"+counted)
    body=change(body,signature,inserted)
    for i,needle in enumerate(SITES):
        if modern or i in (3,7):
            body=change(body,needle,f"counter[{i}] += 1;\n            "+needle)
        else:
            require(needle not in body,"Mapa de nombres inesperado")
    plan.write_text(body)
    root=project/"data.n"
    anchor="let operation = test.Value(cli.Require(0));"
    body=change(root.read_text(),anchor,anchor+"""
    if operation == "names" {
        CheckNames(64)?;
        CheckNames(65)?;
        CheckNames(1024)?;
        return Ok(());
    }""")
    root.write_text(body+"\n"+(HERE/"repair_names.n.in").read_text())


def expected_names(modern):
    def counts(n,duplicate):
        if modern and n>64:
            return [1,n,n-int(duplicate),0]
        return [0,0,0,(n-1)*(n-2)//2+1 if duplicate else n*(n-1)//2]
    return [counts(n,step==2)+([0]*4 if step==2 else counts(n,step==1))
            for n in (64,65,1024) for step in range(3)]


def reference(modern):
    rows=[]
    for operation in ("select","encode"):
        for size,width in (("short",6),("long",196)):
            literal,data=fixtures(size)
            source=size+".csv"
            target=source if operation=="encode" else size+".out"
            require(len(literal.encode())==width,"Longitud del literal")
            numbers=[0,0,8192,width*8192] if modern else [8192,width*8192,0,0]
            rows.append((data,["./measure",operation,source,target,literal],
                         dict(operation=operation,size=size,source=digest(data[source]),
                              output=digest(data[target]),counts=numbers)))
    return rows


def collect(label):
    setup()
    root=origin(label)[0]/"Nexo.Data"
    home=WORK/"sites"/label
    project=home/"Nexo.Data"
    project.mkdir(parents=True)
    source=[k for k in paths("B") if k in ("data.n","engine.n","nexo.toml") or k.startswith("engine/")]
    env,identity=compiler(DEST)
    record=dict(label=label,start=utc(),compiler=identity,tools=files(HERE,TOOLS),sources=files(root,source),
                commands=[],rows=[])
    job=Recorder(home,env,record["commands"])
    for name in source:
        target=project/name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(root/name,target)
    modern=label.endswith("F")
    if modern:
        combined(project)
    else:
        instrument(project,"base")
    attach_names(project,modern)
    record["instrumented"]=files(project,source)
    job.nexo("build","--no-hot","Nexo.Data","-o","measure")
    record["binary"]=fingerprint([home/"measure"])
    record["names"]=[parse(line) for line in job.run("./measure","names").splitlines()]
    for data,cmd,desired in reference(modern):
        for name,raw in data.items():
            (home/name).write_bytes(raw)
        actual=parse(job.run(*cmd))
        record["rows"].append(dict(desired,counts=actual))
    record["end"]=utc()
    return record


def verify(label,record,folder):
    modern=label.endswith("F")
    if label.startswith("final-"):
        base=read(folder/"implementation"/("B.json" if modern else "A.json"))
        source=base["files"]
    else:
        base=read(folder/"choices"/(label+".json"))
        source=base["product"]
    same_record(record["sources"],{k:v for k,v in source.items() if k in ("data.n","engine.n","nexo.toml")
                                   or k.startswith("engine/")},"Fuentes de origen")
    same_record(record["compiler"],base["compiler"],"Compilador")
    same_record(record["tools"],files(HERE,TOOLS),"Herramientas")
    require(record["label"]==label and stamp(record["start"])<stamp(record["end"]),"Registro")
    for item in [record["binary"],*record["instrumented"].values()]:
        hash_record(item)
    require({k for k,v in record["sources"].items() if record["instrumented"][k]!=v}==
            {"data.n","engine/plan.n","engine/table.n","engine/writer.n"},"Sitios de inserción")
    same_record(record["names"],expected_names(modern),"Comparaciones y mapas de nombres")
    tests=reference(modern)
    same_record(record["rows"],[r[2] for r in tests],"Materializaciones por llamada")
    same_record([e["cmd"] for e in record["commands"]],
                [["nexo","build","--no-hot","Nexo.Data","-o","measure"],["./measure","names"],
                 *[row[1] for row in tests]],"Órdenes de control")
    require(all(e["status"]==0 and not e["stderr"] for e in record["commands"]),"Estado del control")
    same_record([parse(s) for s in record["commands"][1]["stdout"].splitlines()],record["names"],"Contadores")
    for row,log in zip(record["rows"],record["commands"][2:],strict=True):
        same_record(parse(log["stdout"]),row["counts"],"Contadores de textos")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("labels",nargs="+",choices=LABELS)
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    for label in args.labels:
        folder=args.check or RESULTS
        target=folder/"sites"/(label+".json")
        if not args.check and not target.exists():
            save(target,collect(label))
        verify(label,read(target),folder)
        print("Vistas, nombres y copias",label)
