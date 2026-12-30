"""Oráculo independiente para propiedad de texto, desescape, cuotas y fragmentos."""
import argparse
from collections import Counter
from pathlib import Path
import shutil
import struct

from common import (DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, require, read,
                    same_record, save, setup, utc)
from repair_elf import origin
from repair_sources import Recorder, paths
from vectors import Case, Malformed, parse_csv, output, surround
from verify import hash_record, stamp

TOOLS = ["repair_text.py","repair_text.n.in","vectors.py","../tests/differential.py"]
CODES = ("UnclosedQuote","InvalidUtf8","FieldLimit","RecordLimit","TrailingText","UnexpectedQuote")
WORKDIR = WORK / "text"


def inputs(full):
    words=["","NA","á","€","𐀀","🔃\0a","\n","\r\n","a,b","\ufeff","x"*22,"x"*23,"x"*24]
    for count in (0,1,2,4):
        quotes='"'*count
        words.extend([quotes+"a","ab"+quotes+"e","b"+quotes,quotes,"á"+quotes+"€"+quotes+"𐀀"])
    words.extend(['a"\x00á"b','a"\r\n""b','""\n"','\ufeff""',"a🎯b"])
    for value in dict.fromkeys(words):
        literal=surround(value).encode()
        yield literal+b",7\r\n", len(literal), len(literal)+2, "exact"
        if full or value in ('""','a"\r\n""b','á',"x"*23):
            yield literal+b",7\n", len(literal)-1, len(literal)+2, "field"
            yield literal+b",7\n", len(literal), len(literal)+1, "record"
    yield b"NA,7\n",2,4,"null"
    yield b'"NA",7',4,6,"quoted-null"
    for suffix in (b'"a""',b'"a\n""',b'"a"""b,7\n', b'a",7\n',b'"\xc3",7\n',b'"\xf0\x9f",7\n',
                   b'"\xed\xa0\x80",7\n',b'"\xe2\x82', b'"\xf0\x9f\x99""",7\n',b'"\xff\n""",7\n'):
        yield suffix,120,120,"invalid"
    if full:
        # La primera comilla interior o el primer byte multibyte cae junto a la división de 64 KiB.
        for start in (65534,65535,65536):
            for literal in (b'""',b'""""',b'\xf0\x90\x80\x80',b'\xc3\xa9""\xe2\x82\xac',b'\xf0\x90\x80'):
                raw=b'"'+b'x'*(start-1)+literal+b'"'
                yield raw+b",7\r\n",len(raw),len(raw)+2,"edge"
            tail=b'"'+b'x'*(start-1)+b'""'
            yield tail, len(tail),len(tail)+2,"open"


def number(n):
    return struct.pack(">I",n)


def payload(value):
    return number(len(value))+value


def encoded_sample(body,field,record,mode):
    case=Case("tI",body,"",token="NA",field=field,record=record)
    try:
        values,=parse_csv(case)
    except Malformed as error:
        code,offset,line,ordinal,column,name,limit=str(error).split(",")
        require(ordinal=="1" and name=="ab"[int(column)-1],"Ubicación de la referencia")
        bad=CODES.index(code.removeprefix("Code."))+1
        detail=[bad,int(offset),int(line),int(column),max(0,int(limit))]
        return b"",b"",False,detail
    require(values[1]==7,"Entero de control")
    answer=[values,values[::-1],values[1:],None][mode]
    text=values[0]
    encoded=bytes.fromhex(output([answer],",","NA")) if answer is not None else b""
    return (text or "").encode(),encoded,text is None,[0]


def frames(full):
    body=bytearray()
    families=Counter()
    errors=Counter()
    splits=Counter()
    modes=Counter()
    for chunk, max_field, max_record, label in inputs(full):
        if len(chunk)>512:
            cuts=[i for i in (65535,65536,65537) if i<=len(chunk)]
        elif full:
            cuts=range(len(chunk)+1)
        else:
            cuts=sorted(set([0,len(chunk)//2])) if label=="invalid" else [max(1,len(chunk)//2)]
        for mode in range(4):
            raw,encoded,missing,expected=encoded_sample(chunk,max_field,max_record,mode)
            for cut in cuts:
                require(cut<=len(chunk),cut)
                body.extend(payload(chunk)+payload(raw)+payload(encoded))
                body.extend(b"".join(number(i) for i in [int(missing),mode,cut,max_field,max_record,*expected]))
                modes[str(mode)]+=1
                families[label]+=1
                splits[str(cut) if cut>512 else "unit" if cut==0 else "short"]+=1
                if expected[0]:
                    errors[CODES[expected[0]-1]]+=1
    total=sum(modes.values())
    output_line=f"{total} {sum(errors.values())}\n"
    return body,dict(total=total,families=dict(families),errors=dict(errors),cuts=dict(splits),
                     modes=dict(modes),frames=digest(body),expected=output_line)


def inspect(label):
    setup()
    root=origin(label)[0]/"Nexo.Data"
    env,identity=compiler(DEST)
    home=WORKDIR/label
    app=home/"probe"
    app.mkdir(parents=True)
    package=[n for n in paths("B") if n.endswith(".n") and "/" not in n or n.startswith("engine/") or n=="nexo.toml"]
    rec=dict(start=utc(),label=label,sources=files(root,package),tools=files(HERE,TOOLS),
             compiler=identity,commands=[],cases={})
    shutil.copytree(root/"engine",app/"engine")
    for p in ("engine.n","nexo.toml"):
        shutil.copyfile(root/p,app/p)
    (app/"data.n").write_bytes((root/"data.n").read_bytes()+b"\n"+(HERE/"repair_text.n.in").read_bytes())
    rec["internal"]=fingerprint([app/"data.n"])
    job=Recorder(home,env,rec["commands"])
    job.nexo("build","--no-hot","probe","-o","cases")
    rec["executable"]=fingerprint([home/"cases"])
    for mode,args in (("compiled",["./cases"]),("interpreted",["nexo","run","--no-hot","probe"])):
        body,expected=frames(mode=="compiled")
        (home/"frames").write_bytes(body)
        # Conservar el mismo archivo accesible si el intérprete entra en el directorio del proyecto.
        (app/"frames").write_bytes(body)
        observed=job.run(*args)
        require(observed.decode()==expected["expected"],"Casos omitidos")
        rec["cases"][mode]=expected
    same_record(files(root,package),rec["sources"],"Cambio de fuentes")
    rec["end"]=utc()
    return rec


def check(label,record,folder):
    same_record(record["tools"],files(HERE,TOOLS),"Herramientas del control de texto")
    if label.startswith("final-"):
        side="A" if label=="final-A" else "B"
        base=read(folder/"implementation"/(side+".json"))
        sources=base["files"]
    else:
        base=read(folder/"choices"/(label+".json"))
        sources=base["product"]
    same_record(record["compiler"],base["compiler"],"Compilador")
    wanted={p:s for p,s in sources.items() if p.startswith("engine/") or p in ("engine.n","data.n","nexo.toml")}
    same_record(record["sources"],wanted,"Biblioteca examinada")
    require(record["label"]==label and stamp(record["start"])<stamp(record["end"]),"Cronología")
    for key in ("internal","executable"):
        hash_record(record[key])
    same_record([e["cmd"] for e in record["commands"]],
                [["nexo","build","--no-hot","probe","-o","cases"],["./cases"],["nexo","run","--no-hot","probe"]],
                "Modalidades")
    require(all(r["status"]==0 and not r["stderr"] for r in record["commands"]),"Control de texto")
    for mode,cmd in zip(("compiled","interpreted"),record["commands"][1:],strict=True):
        _,expected=frames(mode=="compiled")
        same_record(record["cases"][mode],expected,"Referencia independiente")
        require(cmd["stdout"]==expected["expected"],"Cobertura de cortes")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("labels",nargs="+",choices=[*"ABRLTF","final-A","final-F"])
    parser.add_argument("--check",type=Path)
    opts=parser.parse_args()
    for label in opts.labels:
        root=opts.check or RESULTS
        path=root/"text"/(label+".json")
        if not opts.check and not path.exists():
            save(path,inspect(label))
        rec=read(path)
        check(label,rec,root)
        print("Casos de texto",label,rec["cases"]["compiled"]["total"],rec["cases"]["interpreted"]["total"])

