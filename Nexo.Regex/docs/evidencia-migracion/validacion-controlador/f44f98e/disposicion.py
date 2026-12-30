"""Prueba de correspondencia semántica entre campos, sin tocar las fuentes ni los binarios."""
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0,str(Path("bench/migration").resolve()))
import diagnostic
import audit

MUTATIONS = {
    "engine/classes.n": ("pub Low: U64;", "pub High: U64;"),
    "engine/prefix.n": ("pub Simple: I64;", "pub Single: I64;"),
    "engine/vm.n": ("pub Visits: I64;", "pub Boundaries: I64;"),
    "engine.n": ("pub Start: I64;", "pub Initial: I64;"),
    "regex.n": ("program: engine.Program;", "compiled: engine.Program;"),
}


def rejected(fn):
    try:
        fn()
    except (ValueError,RuntimeError,AssertionError):
        return
    raise AssertionError("Se aceptó una declaración o reloj incorrectos")


def main(work):
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    summary = {}
    for compiler in ("old","new"):
        for variant in ("nexo","general"):
            files = work/compiler/"bin"/variant
            root = work/compiler/("general" if variant=="general" else "")/"Nexo.Regex"
            raw = (files/"op.c").read_text()
            emitted = (files/"audit.c").read_text()
            compact = diagnostic.layout(root,raw)
            assert not compact
            assert diagnostic.adapt(raw,compact) == emitted
            if compiler=="old":
                assert audit.instrument(raw)==emitted
            else:
                rejected(lambda: audit.instrument(raw))
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp)
                (copy/"engine").mkdir()
                for name in MUTATIONS:
                    (copy/name).write_bytes((root/name).read_bytes())
                for name,(a,b) in MUTATIONS.items():
                    f = copy/name
                    text = f.read_text()
                    assert text.count(a)==1
                    f.write_text(text.replace(a,"__temp__").replace(b,a).replace("__temp__",b))
                    rejected(lambda: diagnostic.layout(copy,raw))
                    f.write_text(text)
            batch = re.search(r"^static nx_t_Result_\d+ f\d+_Batch\([^)]*\)\{",raw,re.M)
            assert batch
            start = batch.end()
            stop = raw.index("\n}\nstatic ",start)
            inside = raw[start:stop]
            assert inside.count("nx_time_ticks()")==2
            two_bad = inside.replace("nx_time_ticks()","nx_timer()",1)
            rejected(lambda: diagnostic.adapt(raw[:start]+two_bad+raw[stop:],False))
            rejected(lambda: diagnostic.adapt(raw[:start]+"\nl77=nx_time_ticks();"+raw[start:],False))
            summary[compiler+"-"+variant] = dict(fields=len(MUTATIONS), same_type_swaps=3, clocks=2,
                                                 emitted_ticks=raw.count("=nx_time_ticks();"))
    print(json.dumps(summary,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
