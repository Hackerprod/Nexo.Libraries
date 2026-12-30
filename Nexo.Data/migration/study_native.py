"""Inspección estática de los ensayos ya construidos. Requiere GNU nm y objdump."""
import argparse
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from common import (DEST, HERE, RESULTS, WORK, compiler, digest, fingerprint, parse,
                    read, require, same_record, save, setup)
from study_build import JOBS
from verify import hash_record

PROBE = """use std.table;
struct Pair { a: I64; b: I64; }
fn Main() {
    var rows = table.New<Pair, table.LAYOUT>();
    edit rows.METHOD(65536);
    edit rows.Push(Pair(1,2));
    Print(rows.Len());
}
"""
LAYOUTS = ("Aos", "Soa")
METHODS = ("Reserve", "TryReserve")
BODIES = ("Reduce", "Batch_TextBytes", "Column_View")


def trial(folder, name):
    return read(folder / "studies/checks" / (name + ".json"))


def body(code, name):
    # También existe Reduce(double). La función del banco recibe una vista del bloque.
    candidates = re.findall(r"^static [^\n]+ f\d+_" + name + r"\([^\n]*\)\{\n.*?^\}",
                            code, flags=re.S | re.M)
    if name == "Reduce":
        candidates = [s for s in candidates if "nx_t_Batch*" in s.splitlines()[0]]
    require(len(candidates) == 1, name)
    return re.sub(r"\bf\d+_", "f_", candidates[0]).encode()


def assembly(binary):
    table = subprocess.check_output(["nm", "-S", binary], text=True)
    [(size, symbol)] = re.findall(r"^\w+ (\w+) t (f\d+_Reduce)$", table, flags=re.M)
    raw = subprocess.check_output(["objdump", "-d", "--disassemble=" + symbol, binary], text=True)
    require("<" + symbol + ">:" in raw, symbol)
    calls = re.findall(r"\bcallq?\s+[a-f0-9]+ <f\d+_Column_View>", raw)
    return dict(symbol=symbol, bytes=int(size, 16), view_calls=len(calls))


def verify(folder, result):
    require(result["compiler"]["revision"] == DEST, "Compilador")
    same_record(result["tools"], fingerprint([HERE / "study_native.py"]), "Orden de inspección")
    for label in ("base", "direct", "types"):
        check = trial(folder, label)
        same_record(result["compiler"], check["compiler"], "Procedencia")
        if label == "types":
            same_record(result["layout"], check["templates"]["layout"], "Disposición")
            continue
        row = result[label]
        same_record(row["binary"], check["executables"]["bench"], "Binario")
        require(set(row["bodies"]) == set(BODIES), "Funciones")
        for value in row["bodies"].values():
            hash_record(value)
        require(re.fullmatch(r"f\d+_Reduce", row["symbol"]) and row["bytes"] > 0, "Símbolo")
        require(type(row["view_calls"]) is int and row["view_calls"] >= 0, "Llamadas")
    same_record(result["base"]["bodies"], result["direct"]["bodies"], "Código C")
    same_record(result["growth_sites"], {"Aos": 1, "Soa": 2}, "Ramas de crecimiento en Push")
    for layout in LAYOUTS:
        for method in METHODS:
            filename = f"{layout}-{method}.n"
            [err] = result["capacity"][filename]
            require(err["code"] == "NX-E1402" and err["line"] == 5 and err["file"] == filename
                    and method in err["message"] and layout in err["message"], filename)


def collect(tmp):
    env, identity = compiler(DEST)
    out = dict(compiler=identity, tools=fingerprint([HERE / "study_native.py"]), capacity={})

    def emit(cwd, arg):
        path = tmp / "program.c"
        subprocess.run(["nexo", "build", "--no-hot", "--emit-c", arg, "-o", path],
                       cwd=cwd, env=env, check=True, timeout=120)
        code = path.read_text()
        path.unlink()
        return code

    for label in ("base", "direct"):
        root = JOBS / label
        record = trial(RESULTS, label)["executables"]["bench"]
        binary = root / record["path"]
        same_record(dict(path=record["path"], **fingerprint([binary])), record, label)
        code = emit(root / "Nexo.Data", "bench")
        out[label] = dict(binary=record, bodies={k: digest(body(code, k)) for k in BODIES},
                          **assembly(binary))
    folder = JOBS / "types/layout"
    out["layout"] = fingerprint([folder / "main.n"])
    code = emit(folder, "main.n")
    out["growth_sites"] = {k: body(code, f"Table_Pair_layout_{k}_Push").count(b"nx_array_grow(")
                           for k in LAYOUTS}
    for layout in LAYOUTS:
        for method in METHODS:
            filename = f"{layout}-{method}.n"
            (tmp / filename).write_text(PROBE.replace("LAYOUT", layout).replace("METHOD", method))
            proc = subprocess.run(["nexo", "check", filename, "--json"], cwd=tmp, env=env,
                                  capture_output=True, timeout=10)
            require(proc.returncode == 1, filename)
            out["capacity"][filename] = parse(proc.stdout)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        verify(args.check, read(args.check / "native.json"))
    else:
        setup()
        require(not (RESULTS / "native.json").exists(), "Ya hay resultados")
        with TemporaryDirectory(dir=WORK) as folder:
            data = collect(Path(folder))
        verify(RESULTS, data)
        save(RESULTS / "native.json", data)
