#!/usr/bin/env python3
"""Isolate temporary copies when returning two identical fixed arrays from Nexo."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess

HERE = Path(__file__).resolve().parent
FLAGS = ["-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG"]
LINK = ["-pthread", "-lm", "-ldl"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(test, why):
    if not test:
        raise RuntimeError(why)


def external(path):
    for parent in HERE.parents:
        if parent.name == "Nexo.Math":
            check(not path.is_relative_to(parent.parent), "El destino debe quedar fuera del repositorio")


def modify(text, name, result):
    pattern = (r"(static inline nx_t_"+result+r" f\d+_"+name+r"\(void\)\{\n"
               r"[^}]*?nx_caller=UINT64_C\(\d+\);)(.*? return l3;)(\n NX_UNREACHABLE\(\);\n\})")
    part = re.search(pattern, text, re.S)
    check(part and part[2].endswith(" l1=l0;\n l2=l0;\n l3.f0=l1;l3.f1=l2;\n return l3;"), "unexpected C output")
    lean = part[2].split("\n")[0]+"\n l3.f0=l0;l3.f1=l0;\n return l3;"
    zero = "return (nx_t_"+result+"){0};"
    changed = lambda body:text[:part.start(2)]+body+text[part.end(2):]
    return {"fields":changed(lean), "zero":changed(zero)}


def stats(values):
    mid = statistics.median(values)
    mad = statistics.median(abs(t-mid) for t in values)
    return dict(median_ns=mid, mad_ns=mad, relative_mad=mad/mid, min_ns=min(values), max_ns=max(values))


def run(out, cpu, n):
    external(out)
    out.mkdir(parents=True, exist_ok=True)
    check(not any(out.iterdir()), "choose an empty directory")
    check(0 < n <= 100000000 and cpu in os.sched_getaffinity(0), "iterations or CPU")
    commands = []

    def call(*args):
        commands.append(" ".join(args))
        return subprocess.check_output(args, cwd=out, text=True)

    src = (HERE/"pair.n").read_text().replace("0..<1000000", "0..<"+str(n))
    (out/"pair.n").write_text(src)
    report = dict(cpu=cpu, iterations=n, nexo=call("nexo","--version").strip(),
                  gcc=call("gcc","--version").splitlines()[0], source=digest(src.encode()),
                  script=digest(Path(__file__).read_bytes()), variants={})
    call("nexo","build","--no-hot","--cc","gcc","pair.n","-o","nexo-bin")
    call("nexo","build","--no-hot","--emit-c","pair.n","-o","normal.c")
    text = (out/"normal.c").read_text()
    for label, source in {"normal":text, **modify(text, "Empty", "Pair")}.items():
        (out/(label+".c")).write_text(source)
        call("gcc", *FLAGS, label+".c", *LINK, "-o",label)
        asm = call("objdump","-d","-Mintel","--no-show-raw-insn",label)
        blocks = re.findall(r"^\w+ <f\d+_Main[^>]*>:\n(.*?)(?=\n\n)", asm, re.S|re.M)
        hot = [b for b in blocks if b.count("<clock_gettime@plt>") == 2]
        check(len(hot)==1, "expected one Main function with two clock reads")
        body = hot[0].split("<clock_gettime@plt>")
        stack = int(re.search(r"sub +rsp,0x([0-9a-f]+)",body[0])[1],16)
        loop = body[1]
        show = [s.strip() for s in (body[0]+"<clock_gettime@plt>"+loop+"<clock_gettime@plt>").splitlines() if re.search(r"sub +rsp,|mov +ecx,0x(?:d2|1a4)|rep (?:movs|stos)|clock_gettime", s)]
        (out/(label+".txt")).write_text("\n".join(show)+"\n")
        report["variants"][label] = dict(c=digest(source.encode()), executable=digest((out/label).read_bytes()),
                                        sub_rsp=stack, rep_movs=loop.count("rep movs"), rep_stos=loop.count("rep stos"))
    for label in ("normal", "nexo-bin"):
        call("objcopy","--dump-section",".text="+label+".text",label,label+".copy")
    check((out/"normal.text").read_bytes() == (out/"nexo-bin.text").read_bytes(), "different machine code")
    report["text_sha256"] = digest((out/"normal.text").read_bytes())
    expected = sum((i if i%210==i%17 else 0)+(i+1 if 3*i%210==i%19 else 0) for i in range(n))
    order = list(report["variants"])
    times = {k:[] for k in order}
    with (out/"samples.csv").open("w",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["round","program","ns","checksum"])
        for i in range(-2,15):
            for label in order[i%3:]+order[:i%3]:
                t, value = map(int,call("taskset","-c",str(cpu),"./"+label).split())
                writer.writerow([i+1,label,t,value])
                f.flush()
                check(value==expected, "wrong checksum")
                if i>=0:
                    times[label].append(t)
    for label, values in times.items():
        report["variants"][label].update(stats(values))
    report["checksum"] = expected
    report["build_commands"] = [s for s in commands if not s.startswith("taskset")]
    (out/"result.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--cpu",type=int,default=min(os.sched_getaffinity(0)))
    p.add_argument("--iterations",type=int,default=4000000)
    args = p.parse_args()
    run(args.directory.resolve(),args.cpu,args.iterations)
