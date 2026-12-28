#!/usr/bin/env python3
"""Verifica la distribución aislada, contratos y consumidores. Solo requiere Nexo y Python."""
import argparse
import hashlib
import re
import json
from pathlib import Path
import shutil
import subprocess

from distribucion import CONSUMERS, LIBRARY, external, preflight, read, snapshot, unchanged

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


def normalized(value, key=""):
    """El único cambio del alias debe ser el prefijo de módulo o de archivo."""
    if isinstance(value, dict):
        return {name:normalized(field, name) for name, field in value.items()}
    if isinstance(value, list):
        return [normalized(field, key) for field in value]
    if key == "file":
        return value.removeprefix("../../")
    if key in ("path", "name", "signature") and isinstance(value, str):
        return re.sub(r"\bnm(?=\.|$)", "nexomath", value)
    return value


def tests(text):
    return re.findall(r"^  bien   (.+)$", text, re.M)


def save(evidence, name, text):
    (evidence/(name+".txt")).write_text(text)


def package(path, evidence):
    results = {}
    for name, args in {
        "check": ("check",), "costes": ("check","--costs"), "confianza": ("check","--trust"),
        "formato": ("fmt",".","--check"), "pruebas-recursivas": ("test",),
        "documentación-recursiva": ("test","--doc"), "pruebas": ("test","nexomath.n"),
        "ejemplos-doc": ("test","--doc","README.md")
    }.items():
        text = run(path,"nexo",*args)
        save(evidence, name, text)
        if name == "confianza":
            check("no tiene módulos de confianza ni librerías de C" in text, "dependencias externas")
        if args[0] == "test":
            results[name] = tests(text)
    docs = json.loads(run(path,"nexo","doc","--json"))
    functions = surface(docs)
    exported = json.loads(run(path/"pruebas/contratos","nexo","doc","nm","--json"))
    check(docs == normalized(exported) and functions == surface(exported), "diferencia documental con un alias")
    canonical = json.dumps(docs, sort_keys=True, ensure_ascii=False).encode()
    return functions, results, hashlib.sha256(canonical).hexdigest()


def consume(path, evidence):
    for args in (("lock","--check"),("check",),("fmt",".","--check")):
        run(path,"nexo",*args)
    for name, args in {"costes-ejemplos": ("check","--costs"), "pruebas-ejemplos": ("test",)}.items():
        save(evidence, name, run(path,"nexo",*args))
    standard = run(path,"nexo","run","--no-hot")
    check(standard == "Nexo.Math 0.1.0\n", "salida del consumidor")
    for name, flags in (("ejemplos-normal",[]), ("ejemplos-debug",["--debug"])):
        exe = evidence / name
        run(path,"nexo","build","--no-hot",*flags,"-o",exe)
        check(run(path,exe) == standard, "diferencia de modos")
    return standard


def negatives(path, evidence):
    text = run(path,"nexo","test")
    save(evidence, "contratos", text)
    checks = {}
    for name, positive, code, line in (
        ("privado","publico","NX-E1308",6), ("alias","separado","NX-E1105",9),
        ("escapa","prestado","NX-E1318",7), ("reserva","copia","NX-E0412",5)
    ):
        source = name+".n"
        check((path/source).read_text().startswith("// compile_fail "+code), source)
        check(f"compile_fail {code}" in text, code)
        command = ["nexo","check",source,"--json"]
        result = subprocess.run(command, cwd=path, capture_output=True, text=True)
        check(result.returncode == 1, source)
        diagnostics = json.loads(result.stdout)
        check(len(diagnostics) == 1 and diagnostics[0]["code"] == code
              and diagnostics[0]["file"] == source and diagnostics[0]["line"] == line, source)
        run(path,"nexo","run","--no-hot",positive+".n")
        checks[source] = dict(positivo=positive+".n", diagnóstico=diagnostics[0])
    run(path,"nexo","run","--no-hot","main.n")
    costs = run(path,"nexo","check","--costs")
    save(evidence, "costes-contratos", costs)
    for item in ("Calcular","Controles","Escalares","Transformar"):
        check(f"`{item}` no reserva memoria (comprobado)" in costs, item)
    return tests(text), checks


def complete(root, evidence):
    evidence.mkdir(parents=True, exist_ok=True)
    before = snapshot(root, complete=True)
    preflight(root)
    functions, results, doc_sha = package(root, evidence)
    for folder in CONSUMERS:
        run(root/folder, "nexo", "check")
        run(root/folder, "nexo", "fmt", ".", "--check")
    results["contratos"], checks = negatives(root/"pruebas/contratos", evidence)
    standard = consume(root/"ejemplos", evidence)
    results["ejemplos"] = tests((evidence/"pruebas-ejemplos.txt").read_text())
    separate = results["pruebas"] + results["ejemplos"] + results["contratos"]
    check(sorted(separate) == sorted(results["pruebas-recursivas"]), "pruebas omitidas o duplicadas")
    check(len(results["documentación-recursiva"]) >= 10 and len(results["ejemplos-doc"]) >= 5,
          "faltan ejemplos documentales")
    unchanged(before, root, complete=True)
    return dict(estado="verificado", versión=run(root,"nexo","--version").strip(),
                salida_aislada=standard, funciones=len(functions),
                sin_reserva=sum("no_alloc" in costs for costs in functions.values()),
                contratos=functions, documento_público_sha256=doc_sha, alias_íntegro=True,
                nexomath_lock=read(root/"ejemplos/nexo.lock")["package"][0]["checksum"],
                pruebas={name:len(values) for name, values in results.items()},
                rechazos=checks, fuentes_y_bloqueos_intactos=True)


def library_only(root):
    root.mkdir(parents=True)
    for source in [LIBRARY/"nexo.toml", LIBRARY/"README.md", *LIBRARY.glob("*.n")]:
        shutil.copy2(source, root/source.name)
    shutil.copytree(LIBRARY/"dense", root/"dense")


def portable(out, expected):
    minimal = out/"mínima/Nexo.Math"
    library_only(minimal)
    shutil.copytree(LIBRARY/"ejemplos", minimal/"ejemplos")
    before = snapshot(minimal, complete=True)
    run(minimal,"nexo","lock","ejemplos","--check")
    run(minimal,"nexo","lock","--check")
    run(minimal,"nexo","check")
    run(minimal,"nexo","fmt",".","--check")
    results = tests(run(minimal,"nexo","test"))
    docs = tests(run(minimal,"nexo","test","--doc"))
    counts = expected["pruebas"]
    check(len(results) == counts["pruebas"] + counts["ejemplos"], "suite mínima")
    check(len(docs) == counts["ejemplos-doc"], "documentación mínima")
    check(consume(minimal/"ejemplos", minimal.parent) == expected["salida_aislada"], "copia mínima")
    unchanged(before, minimal, complete=True)

    # Simular un usuario que instala la carpeta al lado de su propia aplicación.
    sibling = out/"independiente"
    library_only(sibling/"Nexo.Math")
    app = sibling/"aplicacion"
    shutil.copytree(LIBRARY/"ejemplos", app, ignore=shutil.ignore_patterns("nexo.lock"))
    manifest = app/"nexo.toml"
    manifest.write_text(manifest.read_text().replace('name = "ejemplos"', 'name = "aplicacion"')
                        .replace('path = ".."', 'path = "../Nexo.Math"'))
    run(app,"nexo","lock")
    lock = read(app/"nexo.lock")["package"][0]
    check(lock == dict(name="nexomath", path="../Nexo.Math", version="0.1.0",
                       checksum=expected["nexomath_lock"]), "bloqueo de aplicación hermana")
    first = snapshot(app, complete=True)
    check(consume(app, sibling) == expected["salida_aislada"], "aplicación hermana")
    unchanged(first, app, complete=True)
    return dict(mínima=dict(pruebas=len(results), documentales=len(docs)), hermana=lock,
                modos=["intérprete","normal","debug"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path, help="directorio vacío fuera del repositorio")
    out = parser.parse_args().destino.resolve()
    external(out)
    out.mkdir(exist_ok=True, parents=True)
    check(not any(out.iterdir()), "elige un directorio vacío")
    before = snapshot(complete=True)
    current = complete(LIBRARY, out)
    full = out/"completa/Nexo.Math"
    shutil.copytree(LIBRARY, full, ignore=shutil.ignore_patterns("__pycache__"))
    check(snapshot(full, complete=True) == before, "copia distinta del original")
    check(complete(full, full.parent) == current, "diferencias en la distribución aislada")
    current["copias"] = dict(completa="verificada", **portable(out, current))
    unchanged(before, complete=True)
    (out/"distribución.json").write_text(json.dumps(current,ensure_ascii=False,indent=2)+"\n")
    print(f"{current['funciones']} funciones públicas, {current['sin_reserva']} sin reserva. Distribución verificada.")


if __name__ == "__main__":
    main()
