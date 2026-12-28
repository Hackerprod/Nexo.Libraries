#!/usr/bin/env python3
"""Prueba D6 en una copia desechable de la distribución, incluidos los directorios vacíos."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from distribucion import LIBRARY, external, preflight, require, snapshot, unchanged


def entries(root):
    # Incluir también scripts que procesan argumentos al importar, como el
    # diagnóstico de ISA. Solo carga.py lee sin recibir un directorio.
    for script in sorted(root.rglob("*.py")):
        module = ast.parse(script.read_bytes(), filename=str(script))
        main = any(isinstance(stmt,ast.If) and ast.unparse(stmt.test) == "__name__ == '__main__'"
                   for stmt in module.body)
        arguments = any(isinstance(node,ast.Attribute) and node.attr in ("parse_args","argv")
                        for node in ast.walk(module))
        name = script.relative_to(root).as_posix()
        if arguments or (main and name != "benchmarks/carga.py"):
            yield name


def inventory(root):
    # snapshot se aplica a árboles de código sin enlaces. En los escenarios
    # de prueba también se conservan directorios vacíos y destinos de enlace.
    paths = {}
    for file in root.rglob("*"):
        if file.is_symlink():
            entry = ("enlace",file.readlink())
        elif file.is_file():
            entry = ("archivo",hashlib.sha256(file.read_bytes()).hexdigest(),file.stat().st_mtime_ns)
        else:
            entry = ("directorio",file.stat().st_mtime_ns)
        paths[file.relative_to(root)] = entry
    return paths


def run(target):
    external(target)
    target.mkdir(parents=True,exist_ok=True)
    require(not any(target.iterdir()), "elige un directorio vacío")
    original = snapshot(complete=True)
    preflight()
    project = target/"fuentes/Nexo.Math"
    shutil.copytree(LIBRARY,project,ignore=shutil.ignore_patterns("__pycache__"))
    require(snapshot(project,complete=True)==original, "copia distinta")
    preflight(project)
    result = dict(lanzadores={}, informe={}, bloqueo={})

    def execute(*args):
        return subprocess.run([sys.executable,"-B",*args], text=True, cwd=project, capture_output=True)

    def reject(*args):
        before = inventory(target)
        proc = execute(*args)
        require(proc.returncode != 0 and "fuera del repositorio" in proc.stderr.lower(),
                f"rechazo inesperado de {args[0]} {proc.stderr}")
        require(before==inventory(target), f"{args[0]} alteró los archivos o directorios")
        return proc.returncode

    for name in entries(project):
        options = ["--referencia",target/"referencia"] if name.endswith("/coste.py") else []
        result["lanzadores"][name] = reject(name,project/"interna",*options)
    script = "benchmarks/informe.py"
    require({script,"benchmarks/isa/medir.py"} <= set(result["lanzadores"]), "faltan entradas")
    historical = project/"benchmarks/historico/traslado"
    backup = target/"banco"
    shutil.copytree(historical,backup)
    alias = target/"enlace"
    alias.symlink_to(historical,target_is_directory=True)
    for name, path in (("histórico",historical.relative_to(project)), ("raíz",".."),
                       ("relativa","benchmarks/../docs"), ("enlace",alias)):
        result["informe"][name] = reject(script,path)

    # La carpeta de campaña es externa. Solo parte de los resultados se
    # redirige a la copia del proyecto, tanto a directorios como a archivos.
    output = backup/"resultados"
    output.symlink_to(historical,target_is_directory=True)
    result["informe"]["directorio de salida"] = reject(script,backup)
    output.unlink()
    output.mkdir()
    for name,path in (("subdirectorio","confirmación"), ("archivo","informe.md")):
        edge = output/path
        edge.symlink_to(historical/path,target_is_directory=(historical/path).is_dir())
        result["informe"][name] = reject(script,backup)
        edge.unlink()
    module = ("from pathlib import Path; import sys; sys.path.insert(0, 'benchmarks'); "
              "from informe import report; report(Path(sys.argv[1]), Path(sys.argv[2]))")
    result["informe"]["salida explícita"] = reject("-c",module,backup,project/"otra")

    # El mismo informe sí se puede regenerar fuera del proyecto. No se
    # ejecutan programas cronometrados ni se reinterpreta el paquete medido.
    proc = execute(script,backup)
    require(proc.returncode==0, proc.stderr)
    files = snapshot(historical,complete=True)
    for key in ("contraste.json","reproducción.json"):
        del files[key]
    require(snapshot(output,complete=True)==files, "informe distinto de la referencia histórica")
    result["informe"]["archivos_externos_idénticos"] = len(files)
    unchanged(original,project,complete=True)

    # Un bloqueo obsoleto debe fallar antes de una orden que lo regenere.
    source = project/"valores.n"
    source.write_text(source.read_text()+"\n// Cambio solo en la copia de control.\n")
    modified = inventory(project)
    proc = execute("pruebas/comprobar.py",target/"obsoleto")
    require(proc.returncode != 0 and "lock" in proc.stderr and not (target/"obsoleto/check.txt").exists(),
            "no se rechazó el bloqueo antes de comprobar")
    require(inventory(project)==modified, "la copia con bloqueo obsoleto cambió")
    result["bloqueo"]["obsoleto"] = "rechazado sin alterar archivos"
    unchanged(original,complete=True)
    (target/"destinos.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(len(result["lanzadores"]), "lanzadores verificados, informe externo idéntico y bloqueo rechazado")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino",type=Path,help="directorio vacío fuera del repositorio")
    run(parser.parse_args().destino.resolve())
