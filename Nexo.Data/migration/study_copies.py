"""Cuenta las llamadas a ToText en Select y EncodeCsv. No obtiene tiempos ni RSS."""
import argparse
from pathlib import Path
import shutil
import subprocess

from common import (BASE, DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, git, inventory,
                    parse, read, require, same_record, save, scrub, setup, utc)
from study_build import JOBS
from study_measure import fixtures
from study_verify import patched

PARAM = "meter: edit Array<I64,length:4>"
BLANK = "var meter: Array<I64,length:4> = [0,0,0,0];"
OLD = """
fn Measured(s: view Slice<U8>, meter: edit Array<I64,length:4>) -> String {
    meter[0] += 1;
    meter[1] += Len(s);
    return s.ToText().Or("");
}
"""
ACTUAL = ("base","select","encode")
TOOLS = Path(__file__).resolve().parent


def change(source, before, after, count=1):
    require(source.count(before)==count,before)
    return source.replace(before,after)


def wrap(source, view, alternate, destination):
    # Si reaparece una conversión en el motor alternativo, la sonda debe fallar.
    require(source.count(".ToText(")==int(not alternate),"Sitios de conversión")
    if not alternate:
        return change(source,view+'.ToText().Or("")',"Measured("+view+", edit meter)")+OLD
    return change(source,destination,
                  "meter[2] += 1;\n            meter[3] += Len("+view+");\n            "+destination)


def instrument(project, label):
    root = project/"data.n"
    api = root.read_text()
    api = change(api,"return Ok(Batch(self.block.Select(scan)?));",
                BLANK+"\n        return Ok(Batch(self.block.Select(scan, edit meter)?));")
    api = change(api,"return engine.writer.Encode(batch.block, options, includeHeader, limits);",
                BLANK+"\n    return engine.writer.Encode(batch.block, options, includeHeader, limits, edit meter);")
    root.write_text(api+"\n"+(TOOLS/"copies.n.in").read_text())
    table = project/"engine/table.n"
    body = table.read_text()
    body = change(body,"test: view plan.TestAt) -> Bool","test: view plan.TestAt, "+PARAM+") -> Bool")
    body = change(body,"scan: view plan.Scan) -> Result<Block","scan: view plan.Scan, "+PARAM+") -> Result<Block")
    body = change(body,".Matches(row, test)",".Matches(row, test, edit meter)")
    table.write_text(wrap(body,"self.View(row)",label=="select",
                          "return plan.Accept(test.Op, plan.CompareText(bytes, t));"))
    writer = project/"engine/writer.n"
    body = writer.read_text()
    body = change(body,"fn Emit(out: edit Bytes,","fn Emit("+PARAM+", out: edit Bytes,")
    body = change(body,"includeHeader: view Bool, limits: view Limits)",
                  "includeHeader: view Bool, limits: view Limits, "+PARAM+")")
    body = change(body,"Emit(edit out,","Emit(edit meter, edit out,",2)
    if label=="encode":
        body = change(body,"fn Value(out: edit Bytes,","fn Value("+PARAM+", out: edit Bytes,")
        body = change(body,"Value(edit out,","Value(edit meter, edit out,")
    else:
        body = change(body,"fn Format(column:","fn Format("+PARAM+", column:")
        body = change(body,"Format(block.Columns[i], row)","Format(edit meter, block.Columns[i], row)")
    writer.write_text(wrap(body,"column.View(row)",label=="encode",
                           "return Validated(edit out, column.View(row), options, origin, limits);"))


def names(label):
    return ("select","encode") if label=="base" else (label,)


def verify(folder, report):
    for key in ("study_copies.py","copies.n.in"):
        same_record(report["tools"][key],fingerprint([TOOLS/key]),key)
    require(set(report["builds"])==set(ACTUAL),"Variantes de copia")
    for label in ACTUAL:
        study = read(folder/"studies/checks"/(label+".json"))
        build = report["builds"][label]
        require(study["package"]==BASE and study["compiler"]["revision"]==DEST,label)
        same_record(study["compiler"],report["compiler"],"Compilador")
        same_record(study["after"],build["after"],"Archivos del parche")
        expected = []
        for op in names(label):
            for size, n in (("short",6),("long",196)):
                literal, data = fixtures(size)
                payload = data[size+".csv"]
                answer = data[size+".out"] if op=="select" else payload
                require(len(literal.encode())==n,size)
                counts = [8192,n*8192,0,0] if label=="base" else [0,0,8192,n*8192]
                expected.append(dict(operation=op,fixture=size,input=digest(payload),output=digest(answer),
                                     literal=literal,counters=counts))
        same_record(build["samples"],expected,label)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    if args.check:
        verify(args.check, read(args.check/"copies.json"))
        return
    setup()
    target=RESULTS/"copies.json"
    require(not target.exists(),"La prueba de copias ya tiene resultados")
    env,tool=compiler(DEST)
    report=dict(start=utc(),compiler=tool,tools=files(TOOLS,["study_copies.py","copies.n.in"]),builds={})
    sources={p:fp for p,fp in inventory(BASE).items() if p in ("data.n","engine.n","nexo.toml") or p.startswith("engine/")}
    for label in ACTUAL:
        trial = read(RESULTS/"studies/checks"/(label+".json"))
        original = JOBS/label/"Nexo.Data"
        if label!="base":
            fragment=(HERE/"studies"/(label+".diff")).read_bytes()
            raw={name:git("show",f"{BASE}:Nexo.Data/{name}") for name in trial["after"]}
            same_record(digest(fragment),trial["patch"],"Cambio incompleto")
            same_record(patched(raw,fragment),trial["after"],"Fuentes alteradas")
        package=WORK/"tracking"/label/"Nexo.Data"
        package.mkdir(parents=True,exist_ok=False)
        for name in sources:
            path=package/name
            path.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(original/name,path)
        same_record(files(package,sources),{**sources,**trial["after"]},"Paquete de entrada")
        instrument(package,label)
        home=package.parent
        binary=home/"measure"
        command=["nexo","build","--no-hot","Nexo.Data","-o","measure"]
        subprocess.run(command,cwd=home,env=env,check=True)
        records=[]
        report["builds"][label]=dict(after=trial["after"],instrumented=files(package,sources),
                                     executable=fingerprint([binary]),command=command,samples=records)
        for op in names(label):
            for size in ("short","long"):
                literal, data=fixtures(size)
                for name,raw in data.items():
                    (home/name).write_bytes(raw)
                src=size+".csv"
                dest=size+".out" if op=="select" else src
                cmd=[binary,op,src,dest,literal]
                run=subprocess.run(cmd,cwd=home,capture_output=True,timeout=120,check=True)
                require(not run.stderr,scrub(run.stderr.decode()))
                records.append(dict(operation=op,fixture=size,input=digest(data[src]),output=digest(data[dest]),
                                    literal=literal,counters=parse(run.stdout)))
    report["end"]=utc()
    verify(RESULTS,report)
    save(target,report)


if __name__=="__main__":
    main()
