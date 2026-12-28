#!/usr/bin/env python3
"""Verifica la distribución aislada, contratos y consumidores. Solo requiere Nexo y Python."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
LIBRARY = REPO / "Nexo.Math"
DEMOS = REPO / "ejemplos/math"
CONTRACTS = HERE / "contratos"
TARGETS = (DEMOS, CONTRACTS, HERE/"corpus", REPO/"benchmarks/math/nexo")
RESERVES = {"dense." + name for name in ("Zeros", "Identity", "MatrixView.Copy", "Multiply")}
RESERVES.update("dense.factor." + name for name in (
    "Lu", "Solve", "Cholesky", "Qr", "LeastSquares", "LuFactor.Lower", "LuFactor.Upper",
    "LuFactor.Solve", "LuFactor.Inverse", "CholeskyFactor.Solve", "QrFactor.Upper",
    "QrFactor.Orthogonal", "QrFactor.LeastSquares"))


def run(path, *args):
    action = " ".join(map(str,args))
    print(f"[{path.name}] {action}", flush=True)
    return subprocess.check_output(args, text=True, cwd=path)


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def surface(document):
    functions = {}
    for module in document["modules"]:
        check(module["doc"], module["name"])
        for item in module["items"]:
            check(item["doc"], item["path"])
            for member in [item] + item.get("members", []):
                if member["kind"] != "fn":
                    continue
                name = member["path"].split(".",1)[1]
                expected = {"no_block", "no_suspend", "no_io"}
                if name not in RESERVES:
                    expected.add("no_alloc")
                check(set(member["contract"]) == expected, f"contrato de {name}")
                check(member["doc"], f"falta documentación de {name}")
                functions[name] = sorted(expected)
    check(RESERVES <= set(functions), "falta una operación dinámica")
    return functions


def package(path, evidence):
    for name, args in {
        "check": ("check",), "costes": ("check","--costs"), "confianza": ("check","--trust"),
        "pruebas": ("test",), "ejemplos-doc": ("test","--doc"), "formato": ("fmt",".","--check")
    }.items():
        text = run(path,"nexo",*args)
        (evidence / (name+".txt")).write_text(text)
        if name == "confianza":
            check("no tiene módulos de confianza ni librerías de C" in text, "dependencias externas")
    docs = json.loads(run(path,"nexo","doc","--json"))
    return surface(docs)


def consume(path, evidence):
    for args in (("lock","--check"),("check",),("fmt",".","--check")):
        run(path,"nexo",*args)
    for name, args in {"costes-ejemplos": ("check","--costs"), "pruebas-ejemplos": ("test",)}.items():
        (evidence/(name+".txt")).write_text(run(path,"nexo",*args))
    standard = run(path,"nexo","run","--no-hot")
    check(standard == "Nexo.Math 0.1.0\n", "salida del consumidor")
    for name, flags in (("ejemplos-normal",[]), ("ejemplos-debug",["--debug"])):
        exe = evidence / name
        run(path,"nexo","build","--no-hot",*flags,"-o",exe)
        check(run(path,exe) == standard, "diferencia de modos")
    return standard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path, help="directorio vacío fuera del repositorio")
    out = parser.parse_args().destino.resolve()
    check(not out.is_relative_to(REPO), "el destino debe quedar fuera del repositorio")
    out.mkdir(exist_ok=True, parents=True)
    check(not any(out.iterdir()), "elige un directorio vacío")
    for path in TARGETS:
        run(path,"nexo","lock","--check")
    functions = package(LIBRARY,out)
    exported = surface(json.loads(run(CONTRACTS,"nexo","doc","nm","--json")))
    check(functions == exported, "diferencia de contratos con un alias")
    run(CONTRACTS, "nexo", "fmt", ".", "--check")
    text = run(CONTRACTS,"nexo","test")
    for code in ("NX-E1105","NX-E1318","NX-E1308","NX-E0412"):
        check(f"compile_fail {code}" in text, code)
    (out/"contratos.txt").write_text(text)
    costs = run(CONTRACTS,"nexo","check","--costs")
    (out/"costes-contratos.txt").write_text(costs)
    for item in ("Calcular","Controles","Escalares","Transformar"):
        check(f"`{item}` no reserva memoria (comprobado)" in costs, item)
    for positive in ("publico","prestado","separado","copia","main"):
        run(CONTRACTS,"nexo","run","--no-hot",positive+".n")
    # Solo dos árboles de proyecto. Se mantienen las rutas relativas del manifiesto.
    distribution = out/"distribución"
    library, examples = distribution/"Nexo.Math", distribution/"ejemplos/math"
    shutil.copytree(LIBRARY, library)
    shutil.copytree(DEMOS, examples)
    run(library,"nexo","check")
    run(library,"nexo","test")
    standard = consume(examples,out)
    report = {"estado":"verificado","versión":run(LIBRARY,"nexo","--version").strip(),
              "salida_aislada":standard, "funciones":len(functions),
              "sin_reserva":sum("no_alloc" in costs for costs in functions.values()),
              "contratos":functions}
    (out/"distribución.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(f"{len(functions)} funciones públicas, {report['sin_reserva']} sin reserva. Distribución verificada.")


if __name__ == "__main__":
    main()
