"""Cruce exhaustivo propio de documentos breves sobre el subconjunto compartido.

La semántica de los vacíos se implementa explícitamente. Los anclajes y la
prioridad se aplican al sujeto completo. Los intervalos se convierten a bytes.
"""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess

ALPHABET = ["a","b","ñ","🙂","\0","\n"," "]
PATTERNS = [
    "", ".", "(?s:.)", "a*", "a*?", "a|aa", "aa|a", "(?:a|ab)b?", "(ab|a)b", "(a(b)?)+",
    "(a)?(b*)", "(a?)", "(?P<first>ñ)|(🙂)", r"\A", r"\z", r"\b", r"\B", r"\ba", r"\Ba",
    "(?m:^a)", "(?m:a$)", "(?i:añ)", "(?i:[a-z]+)", "(?s:.(.))", "[^ ]+ ", "([^ñ]+)?",
    r"\x00+", "(🙂|ñ)*", "a(ñ)?", "(a)|(b)", "(a{1,2}?)(a?)", "((a)|ab)+", "ñ🙂", "(a*)|b",
    "(?:|a)", "(a+?)(b*)", "[\u0300-\u036f]+", "(?P<alpha>a+)?b?", "(?s:^(.{0,2}))",
]


def inputs():
    docs = ["".join(chars) for n in range(4) for chars in product(ALPHABET,repeat=n)]
    docs.extend(["a🙂bñaa","\r\na\r\n","n\u0303","ñ","\U0010ffffñ🙂\0","e\u0301é","a a a ","ßAAñÑ"])
    for pattern in PATTERNS:
        # En Python anterior a 3.14 el final absoluto es \Z. Para \B en vacío se fija
        # de forma explícita el resultado de Nexo.
        rx = re.compile(pattern.replace(r"\z",r"\Z"),re.ASCII)
        for doc in docs:
            active = re.compile("") if pattern == r"\B" and not doc else rx
            yield pattern,doc,active


def expected(doc,rx):
    pos = [0]
    for ch in doc:
        pos.append(pos[-1]+len(ch.encode()))
    def spans(hit):
        return [pos[v] if v >= 0 else -1 for pair in hit.regs for v in pair]
    starts = []
    for i in range(len(pos)):
        found = rx.search(doc,i)
        starts.extend(spans(found) if found else [-1,-1])
    rendered, literal, captures = [], [], []
    start, previous = 0, -1
    while start < len(pos):
        m = rx.search(doc,start)
        if m is None:
            break
        a,b = m.span()
        if a != b or a != previous:
            prefix = doc[max(0,previous):a]
            rendered.extend([prefix,"<$:",m[0]])
            for field in m.groups():
                rendered.extend(["/",field or "","a"])
            rendered.append(">")
            literal.extend([prefix,"$1"])
            captures.extend(spans(m))
            previous = b
        start = b+int(a==b)
    rendered.append(doc[max(0,previous):])
    literal.append(doc[max(0,previous):])
    whole = rx.fullmatch(doc) is not None
    return ([bool(captures),whole,rx.groups,captures,list("".join(rendered).encode()),list("".join(literal).encode())],
            [whole,rx.groups,starts,captures])


def test(work,offsets):
    requests, answers, ids = [], [], []
    boundaries = inner = 0
    for pat,s,r in inputs():
        ids.append((pat,s))
        tpl = "<$$:${0}" + "".join(f"/${g}a" for g in range(1,r.groups+1)) + ">"
        arg = "search" if offsets else tpl.encode().hex()
        requests.append("\t".join([pat.encode().hex(),s.encode().hex(),arg])+"\n")
        answers.append(expected(s,r)[int(offsets)])
        boundaries += len(s)+1
        inner += len(s.encode())-len(s)
    data = "".join(requests).encode()
    result = {}
    for name in ("old","new"):
        for variant in ("nexo","general"):
            if offsets:
                binary = work/name/"extra"/variant/"offsets"
            else:
                binary = work/name/"Nexo.Regex/tests/.work"/("probe" if variant=="nexo" else "probe-general")
            p = subprocess.run([binary],input=data,capture_output=True,check=True,timeout=180)
            assert not p.stderr
            for i,(wanted,raw) in enumerate(zip(answers,p.stdout.splitlines(),strict=True)):
                actual = json.loads(raw)
                assert wanted == actual, (name,variant,i,ids[i],wanted,actual)
            result[name+"-"+variant] = sha256(p.stdout).hexdigest()
    assert len(set(result.values())) == 1
    return dict(patterns=len(PATTERNS),cases=len(answers),boundaries=boundaries,inner=inner,
                requested_offsets=offsets,input_sha256=sha256(data).hexdigest(),outputs=result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--offsets",action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    print(json.dumps(test(args.work,args.offsets),sort_keys=True,indent=2))
