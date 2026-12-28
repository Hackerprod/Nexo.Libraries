"""Referencia adicional CPython. Un único proceso por caso, un lote por línea."""
from array import array
from pathlib import Path
import json
import re
import sys
from time import perf_counter_ns

from corpora import CONFIG, PATTERNS, djb2, log, template


def arena(mode, case, base):
    """Caso idiomático de LangArena. Ver LICENSE-LangArena."""
    lines, warm, runs, _ = CONFIG[mode][case]
    logs = case == "log"
    if logs:
        doc = log(lines)
        programs = [re.compile(p, re.ASCII) for p in PATTERNS[:13]]
    else:
        doc, table = template(lines)
        program = re.compile(PATTERNS[13], re.ASCII)

    def render():
        parts = []
        prev = 0
        for m in program.finditer(doc):
            a, b = m.span()
            parts.append(doc[prev:a])
            parts.append(table.get(m[1].strip(), ""))
            prev = b
        parts.append(doc[prev:])
        return "".join(parts)

    values = []
    total = 0
    for i in range(warm + runs):
        if i == warm:
            start = perf_counter_ns()
        if logs:
            for item in programs:
                n = len(item.findall(doc))
                total = (total + n) & 0xFFFFFFFF
                values.append(n)
        else:
            rendered = render()
            n = len(rendered)
            total = (total + n) & 0xFFFFFFFF
            values.append(n)
    ns = perf_counter_ns() - start
    suffix = []
    if not logs:
        value = rendered.encode()
        checksum = djb2(value)
        total = (total + checksum) & 0xFFFFFFFF
        suffix = [checksum, sum(1 for _ in program.finditer(doc))]
        Path(base + ".out").write_bytes(value)
    print(ns, total, len(doc), *suffix, json.dumps(values))
    Path(base + (".log" if logs else ".tpl")).write_bytes(doc.encode())


def batches(op, pattern, path, check_path, table_path, _):
    doc = Path(path).read_bytes().decode()
    expected = "" if check_path == "-" else Path(check_path).read_bytes().decode()
    table = {}
    if table_path != "-":
        table = dict(line.split("\t") for line in Path(table_path).read_text().splitlines())
    # Conversión de posiciones a bytes. En ASCII la correspondencia es la identidad.
    offsets = None
    if not doc.isascii():
        offsets = array("I", [0])
        for c in doc:
            offsets.append(offsets[-1] + len(c.encode()))
    r = re.compile(pattern, re.ASCII)
    print("READY", flush=True)
    for line in sys.stdin:
        n = int(line)
        if not n:
            break
        a = b = c = 0
        rendered = ""
        start = perf_counter_ns()
        if op == "compile":
            for _ in range(n):
                # Evitar las dos cachés de re.compile de CPython.
                r = re._compiler.compile(pattern, re.ASCII)
                a += r.groups + 1
        elif op == "exists":
            for _ in range(n):
                a += r.search(doc) is not None
        elif op == "find":
            for _ in range(n):
                m = r.search(doc)
                if m is None:
                    a -= 1
                    b -= 1
                elif offsets is not None:
                    a += offsets[m.start()]
                    b += offsets[m.end()]
                else:
                    a += m.start()
                    b += m.end()
        elif op == "count":
            for _ in range(n):
                a += sum(1 for _ in r.finditer(doc))
        elif op == "ranges":
            for _ in range(n):
                at = 0
                while (m := r.search(doc, at)) is not None:
                    lo, at = m.span()
                    a += offsets[lo] if offsets is not None else lo
                    b += offsets[at] if offsets is not None else at
                    c += 1
        elif op == "list":
            for _ in range(n):
                if offsets is None:
                    spans = [m.span() for m in r.finditer(doc)]
                else:
                    spans = [(offsets[m.start()], offsets[m.end()]) for m in r.finditer(doc)]
                for lo, hi in spans:
                    a += lo
                    b += hi
                c += len(spans)
                del spans
        elif op == "captures":
            for _ in range(n):
                at = 0
                while (m := r.search(doc, at)) is not None:
                    at = m.end()
                    for lo, hi in m.regs:
                        if lo >= 0:
                            a += lo
                            b += hi
                            c += 1
        elif op == "literal":
            for _ in range(n):
                rendered = r.sub("$1", doc)
                a += len(rendered)
        elif op == "format":
            for _ in range(n):
                rendered = r.sub(r"\g<2>:\g<1>", doc)
                a += len(rendered)
        elif op == "constant":
            for _ in range(n):
                rendered = r.sub(lambda m: "$1", doc)
                a += len(rendered)
        elif op == "map":
            for _ in range(n):
                rendered = r.sub(lambda m: table.get(m[1].strip(), ""), doc)
                a += len(rendered)
        else:
            raise ValueError(op)
        ns = perf_counter_ns() - start
        if op == "compile":
            match = r.search(doc)
            if match is None:
                b, c = -1, -1
            elif offsets is None:
                b, c = match.span()
            else:
                b, c = offsets[match.start()], offsets[match.end()]
        if rendered != expected:
            raise ValueError("diferencia de salida")
        print(ns, a, b, c, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "arena":
        arena(*sys.argv[2:])
    else:
        batches(*sys.argv[1:])
