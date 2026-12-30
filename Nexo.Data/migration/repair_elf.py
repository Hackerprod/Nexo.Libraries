"""Código emitido y ELF de la invocación ordinaria. Las réplicas de GCC son auxiliares."""
import argparse
from collections import Counter
from pathlib import Path
import re
import struct

from common import (BASE, DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint, read, require,
                    same_record, save, scrub, setup, utc)
from inspect_reduction import FLAGS
from repair_sources import BUILD, OUT, TARGETS, Recorder, load
from verify import hash_record, stamp

TOOLS = ["repair_elf.py", "repair_sources.py", "inspect_reduction.py"]
ELF = WORK / "native"
SUMMARY = RESULTS / "native"
WATCH = {
    "C": ("Worker_Add", "Worker_Read", "Reduce", "Integer", "Batch_Int", "Batch_TextBytes", "Column_View",
          "Append", "Span_Text", "Decode", "Cursor_Scan", "Write", "Ids", "Combine", "Ranker_Consider",
          "Ranker_Add", "Ranker_Seal", "Reducer_Add", "Products", "Finish", "Slice_U8_ToText", "Main"),
    "M": ("Batch_Text", "OwnedText", "Problem", "Column_View", "Batch_Int", "KeepBlock", "DataCsv",
          "ReadPart", "Query", "QueryJob", "Batch", "BatchParallel", "Append", "Span_Text", "Decode",
          "Cursor_Scan", "Slice_U8_ToText", "Keep", "Main", "Ready", "Report", "GetRow", "Account",
          "JsonPart", "Join", "IdsOf", "OrderBy", "Load", "LoadParallel", "Console_Println", "Println"),
}
ARCHIVE = ["programa.c", "programa.s", "inline.txt", "programa", "symbols.txt", "calls.txt",
           "sections.txt", "relocs.txt", "instructions.txt"]
SECTIONS = (".text", ".rodata", ".data.rel.ro", ".note.gnu.build-id")
HEADER = re.compile(r"^([a-f0-9]+) <([^>]+)>:$")
LINE = re.compile(r"^\s*([a-f0-9]+):\s+(\S+)(?:\s+(.*))?$")
ZONE = re.compile(r"^([.][^\s]+)\s+([a-f0-9]+)\s+([a-f0-9]+)\s+([a-f0-9]+)$")
SYMBOL = re.compile(r"(?<!\w)f\d+_(?=\w)")


def origin(label):
    if label in ("final-A", "final-F"):
        side = "A" if label == "final-A" else "B"
        rec = read(RESULTS / "implementation" / (side + ".json"))
        return WORK / "implementation" / side, rec["executables"]
    rec = load(label, local=True)
    return BUILD / label, rec["binaries"]


def symbol(key):
    return re.sub(r"\.(?:isra|part|constprop)\.\d+", "", SYMBOL.sub("", key))


def regions(path):
    """Los desplazamientos en los programas PIE son direcciones virtuales dentro del ELF."""
    data = path.read_bytes()
    require(data[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", data, 18)[0] == 62, "ELF x86-64")
    start = struct.unpack_from("<Q", data, 40)[0]
    stride, count, table = struct.unpack_from("<HHH", data, 58)
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, start+i*stride) for i in range(count)]
    pool = headers[table]
    names = data[pool[4]:pool[4]+pool[5]]
    result = {}
    for offset, kind, flags, addr, pos, size, *_ in headers:
        if not flags & 2 or kind == 8:
            continue
        name = names[offset:names.index(b"\0", offset)].decode()
        result[name] = (addr, data[pos:pos+size])
    return result


def sections(image):
    return {k:dict(address=a, **digest(data)) for k,(a,data) in regions(image).items()}


def listing(text):
    groups = {}
    active = None
    for line in text.splitlines():
        hit = HEADER.fullmatch(line)
        if hit:
            active = hit[2]
            require(active not in groups, active)
            groups[active] = []
            continue
        item = LINE.fullmatch(line)
        if item and active:
            groups[active].append((int(item[1], 16), item[2], (item[3] or "").strip()))
    return groups


def normalize(body, name):
    """Conserva destinos resueltos y aristas. Las constantes RIP se revisan aparte."""
    calls = Counter()
    lines = []
    for addr, op, args in body:
        if op.startswith(("j", "call")):
            match = re.search(r"^([0-9a-f]+) <([^>]+)>$", args)
            if match:
                dest = match[2]
                args = (f"local{int(match[1],16)-addr:+d}" if dest.split("+")[0] == name
                        else symbol(dest))
                if not args.startswith("local"):
                    calls[args] += 1
        if "[rip" in args:
            args = re.sub(r"\[rip[^\]]*\]", "[rip]", args.split("#")[0].rstrip())
        lines.append(op+" "+args)
    return dict(calls=dict(sorted(calls.items())), instructions=len(lines),
                shape=digest("\n".join(lines).encode()))


def symbols(body):
    records = {}
    for row in body.splitlines():
        cols = row.split()
        if len(cols) == 4 and cols[2].lower() == "t":
            addr, size, _, key = cols
            records[key] = dict(address=int(addr,16), bytes=int(size,16))
    return records


def selected(directory, kind):
    sizes = symbols((directory/"symbols.txt").read_text())
    assembly = listing((directory/"calls.txt").read_text())
    result = {}
    for key, section in sizes.items():
        if symbol(key) in WATCH[kind] or (kind == "M" and any(
                name in key for name in ("BatchParallel", "QueryJob", "Console_Println", "Console_Write"))):
            if key in assembly:
                result[key] = dict(**section, **normalize(assembly[key], key))
    return result


def inlining(directory, kind):
    choices = (("Column_View", "Batch_TextBytes"), ("Batch_TextBytes", "Reduce"),
               ("Reduce", "Worker_Add"), ("Integer", "Reduce"), ("Span_Text","Append"),
               ("Append", "Decode")) if kind == "C" else (
                   ("Problem","Batch_Text"), ("Problem","OwnedText"), ("OwnedText","Batch_Text"),
                   ("Batch_Text","KeepBlock"), ("Slice_U8_ToText","Batch_Text"),
                   ("Slice_U8_ToText","OwnedText"), ("KeepBlock","DataCsv"), ("DataCsv","ReadPart"),
                   ("Span_Text","Append"), ("Append","Decode"), ("Query","Batch"), ("Query","QueryJob"))
    out = []
    for line in (directory/"inline.txt").read_text().splitlines():
        if not any(("_"+a+"/") in line and ("_"+b+"/") in line for a, b in choices):
            continue
        if "optimized:" in line or "missed:" in line:
            out.append(scrub(line.split(" which now")[0]))
    return out


def collect(label, kind):
    setup()
    env, identity = compiler(DEST)
    env.update(LC_ALL="C")
    base, binaries = origin(label)
    normal = base / "out" / TARGETS[kind]
    folder = ELF / label / kind
    folder.mkdir(parents=True)
    key = base / "out/mixed-build/adapter" if kind == "M" else "bench"
    root = base / "Nexo.Data"
    row = dict(start=utc(), variant=label, case=kind, compiler=identity, tools=files(HERE, TOOLS),
               flags=FLAGS, commands=[], binary=fingerprint([normal]))
    same_record(binaries[TARGETS[kind]], row["binary"], "El binario normal no es el indicado")
    exe = Recorder(folder, env, row["commands"])
    try:
        row["gcc"] = exe.run("gcc","--version").decode().splitlines()[0]
        require("14.2.0" in row["gcc"], "Versión de GCC")
        exe.nexo("build","--no-hot","--emit-c",key,"-o",folder/"programa.c",cwd=root)
        exe.run("gcc", *FLAGS, "-fverbose-asm", "-fopt-info-inline-all=inline.txt", "programa.c", "-o", "programa.s")
        exe.run("gcc","programa.s","-o","programa","-pthread","-lm","-ldl")
        for name, cmd in [
            ("symbols.txt", ["nm","-S","-n"]), ("sections.txt",["readelf","-SW"]),
            ("relocs.txt",["readelf","-rW"]), ("calls.txt",["objdump","-dw","-M","intel","--no-show-raw-insn"]),
            ("instructions.txt",["objdump","-drw","-M","intel"])]:
            (folder/name).write_bytes(exe.run(*cmd, normal, keep=False))
        row["sections"] = sections(normal)
        row["diagnostic"] = sections(folder/"programa")
        row["artifacts"] = files(folder, ARCHIVE)
        row["symbols"] = selected(folder, kind)
        row["decisions"] = inlining(folder, kind)
        row["end"] = utc()
        same_record(fingerprint([normal]), row["binary"], "Cambió el programa normal")
        same_record(files(HERE, TOOLS), row["tools"], "Cambió la inspección")
        validate(row, label, kind, local=True)
    except BaseException:
        save(folder/"incomplete.json", row)
        raise
    return row


def validate(row, label, kind, local=False, records=RESULTS):
    require(row["case"] == kind and row["variant"] == label and stamp(row["start"]) < stamp(row["end"]),
            "Identidad y orden del diagnóstico")
    require(kind in WATCH and "14.2.0" in row["gcc"], "Compilador de C")
    same_record(row["flags"], FLAGS, "Opciones de inspección")
    same_record(row["tools"], files(HERE, TOOLS), "Herramientas de inspección")
    if label.startswith("final-"):
        side = "A" if label == "final-A" else "B"
        source = read(records / "implementation" / (side+".json"))
        bins = source["executables"]
    else:
        source = read(records / "choices" / (label+".json"))
        bins = source["binaries"]
    same_record(row["binary"], bins[TARGETS[kind]], "Ejecutable de origen")
    same_record(source["compiler"], row["compiler"], "Compilador")
    require(set(row["artifacts"]) == set(ARCHIVE) and all(c["status"] == 0 for c in row["commands"]),
            "Faltan observaciones")
    for item in row["artifacts"].values():
        hash_record(item)
    # El mapa de la segunda compilación se puede usar solo si coincide el código del binario normal.
    for name in (".text", ".rodata"):
        same_record(row["sections"][name], row["diagnostic"][name], "Correspondencia GCC "+name)
    require(row["symbols"], "Sin símbolos de interés")
    if local:
        folder = ELF / label / kind
        same_record(row["artifacts"], files(folder, ARCHIVE), "Revisión de artefactos")
        same_record(row["symbols"], selected(folder, kind), "Llamadas y tamaños")
        same_record(row["decisions"], inlining(folder, kind), "Informe de GCC")
        same_record(row["sections"], sections(origin(label)[0]/"out"/TARGETS[kind]), "Programa normal")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("labels", nargs="+", choices=[*"ABRLTF", "final-A", "final-F"])
    parser.add_argument("--kind", choices=["C","M","both"], default="both")
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    for label in args.labels:
        for kind in ("CM" if args.kind == "both" else args.kind):
            root = args.check or RESULTS
            path = root / "native" / (label+"-"+kind+".json")
            if args.check or path.exists():
                validate(read(path), label, kind, not args.check, root)
            else:
                print("Inspección", label, kind, utc(), flush=True)
                save(path, collect(label, kind))
            print("ELF y diagnóstico cotejados", label, kind, flush=True)

