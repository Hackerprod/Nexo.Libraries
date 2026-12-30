"""Controlar la identidad de la sonda de byte y sus resultados sin medir una serie."""
import json
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from piloto import C, digest, load
from funcional import EXPECTED


def sections(binary):
    text = subprocess.check_output(["readelf","-SW",binary],text=True)
    lines = re.findall(r"\[ *\d+\]\s+(\S+)\s+\w+\s+[a-f0-9]+\s+([a-f0-9]+)\s+([a-f0-9]+)",text)
    return {name:slice(int(start,16),int(start,16)+int(length,16)) for name,start,length in lines}


def normalize(binary, source):
    info = sections(binary)
    data = bytearray(binary.read_bytes())
    path = str(source).encode()
    assert path in data[info[".rodata"]]
    code = sha256(data[info[".text"]]).hexdigest()
    part = info[".note.gnu.build-id"]
    data[part] = bytes(len(data[part]))
    normalized = data.replace(path,bytes(len(path)))
    return dict(machine_code=code,normalized=sha256(normalized).hexdigest())


def controls(work, programs):
    cases = load(C/"derived/time-plan.json")
    jobs = {j["label"]:j for j in load(work/"data/jobs.json")}
    values = {}
    for spec in cases:
        if spec["group"]!="primitive":
            continue
        label = spec["case"]
        job = jobs[label]
        file = work/"data/data"/job["source"]
        source = file.read_bytes()
        end = len(source)-2 if label.startswith("bounded.") else len(source)
        first = source.find(b"a",1,end)
        total = len(source) if first==-1 else first
        if label.startswith("sparse."):
            total = sum(m.start()+1 for m in re.finditer(b"a",source[1:end]))
        expected = [total,0,0]
        assert job["expected"] == expected
        for program in programs:
            command = [program,job["op"],job["pattern"],file,"-","-","-"]
            p = subprocess.run(command,input="1\n0\n",capture_output=True,text=True,timeout=90,check=True)
            ready, answer = p.stdout.splitlines()
            assert ready=="READY" and not p.stderr and list(map(int,answer.split()[1:]))==expected
        values[label] = expected
    assert len(values)==6
    return values


def main(work):
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    new = work/"new"
    initial = new/"index.n"
    assert digest(initial)==load(C/"new/instrument-nexo.json")["index_source"]
    compiler,tree = map(Path,(new/"local.txt").read_text().splitlines())
    assert digest(compiler)==EXPECTED["new"][1]
    assert json.loads(subprocess.check_output([compiler,"version","--json"])) == dict(
        version="0.9.0",revision=EXPECTED["new"][0],dirty=False)
    alt = work/"aux"
    alt.mkdir()
    try:
        copy = alt/"index.n"
        copy.write_bytes(initial.read_bytes())
        another = alt/"index"
        env = os.environ.copy()
        for key in ("NEXO_CACHE","TMPDIR","CARGO_TARGET_DIR","XDG_CACHE_HOME"):
            (alt/key).mkdir()
            env[key] = str(alt/key)
        subprocess.run([compiler,"build","--no-hot",copy,"-o",another],cwd=new/"Nexo.Regex",env=env,
                       check=True,capture_output=True,timeout=150)
        original = new/"bin/index"
        a = normalize(original,initial)
        b = normalize(another,copy)
        assert a==b and digest(original)!=digest(another)
        values = controls(work,[new/"bin/loop",original,new/"bin/memchr",another])
        print(json.dumps(dict(diagnostic=a,source=digest(initial),pilot=load(C/"new/binaries.json")["bin/index"],
                              independent=digest(original),twin=digest(another),cases=values,controls=24),
                         sort_keys=True,indent=2))
    finally:
        shutil.rmtree(alt)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
