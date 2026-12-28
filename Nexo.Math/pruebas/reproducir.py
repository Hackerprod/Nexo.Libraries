#!/usr/bin/env python3
"""Reconstruye el paquete, los corpus y el banco en una copia limpia."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tomllib

from distribucion import LIBRARY, external, preflight, snapshot, unchanged

HERE = Path(__file__).resolve().parent


def verify(folder, names):
    result = {}
    for name, expected in names.items():
        path = folder / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise AssertionError(f"SHA-256 distinto para {path}")
        result[name] = actual
    return result


def qr_identity(folder):
    # Mantener las mismas claves que en el control funcional previo a la medición.
    meta = json.loads((folder/"entorno.json").read_text())
    keys = ("C_sha256","ejecutables","fuentes","nexomath_lock","ampliada_lock","factor_ampliado_sha256")
    identity = {key:meta[key] for key in keys}
    external(folder/"identidad-qr.json")
    (folder/"identidad-qr.json").write_text(json.dumps(identity,ensure_ascii=False,indent=2)+"\n")


def audit_qr(source, folder):
    """Recalcular los controles publicados y recompilar el perfil sin medir tiempos."""
    scripts = source/"benchmarks/qr"
    for name in ("comparar.py", "variantes.py"):
        subprocess.run([sys.executable, "-B", scripts/name, "--auditar"], cwd=source, check=True)

    def read(path):
        return json.loads(path.read_bytes())

    meta = read(folder/"entorno.json")
    valid = read(folder/"validación.json")
    profile = read(scripts/"perfil/control.json")
    if set(profile["casos"]) != set(valid):
        raise AssertionError("casos distintos en el perfil")
    verify(folder, {"nexo.c":profile["C"], "rss":read(scripts/"variantes/condiciones.json")["rss"]})
    verify(scripts, {"perfil.py":profile["fuentes"]})
    target = folder/"comprobación-perfil"
    external(target)
    target.mkdir()
    command = ["gcc", "-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG",
               "-pg", "../nexo.c", "-pthread", "-lm", "-ldl", "-o", "instrumentado"]
    if command != profile["compilación"] or profile["C"] != meta["C_sha256"]["nexo.c"]:
        raise AssertionError("compilación del perfil distinta de la registrada")
    env = {**os.environ, "LC_ALL":"C"}
    subprocess.run(command, cwd=target, env=env, check=True)
    symbols = subprocess.check_output(["nm", "-n", "--defined-only", "instrumentado"], cwd=target, env=env)
    (target/"símbolos.txt").write_bytes(symbols.replace(b".", b"_"))
    verify(target, {"instrumentado":profile["ejecutable"], "símbolos.txt":profile["símbolos"]})
    for name, item in profile["casos"].items():
        verify(scripts/"perfil", {name+".txt":item["perfil"]})
        order = int(name.split("-")[1])
        rows = (scripts/"perfil"/(name+".txt")).read_text().splitlines()
        for proc, count in (("Qr", 1), ("Apply", order)):
            matches = [line.split() for line in rows if re.search(r"\bf[0-9]+_"+proc+r"(_|$)", line)]
            if len(matches) != 1 or int(matches[0][3]) != item["repeticiones"]*count:
                raise AssertionError("número de llamadas inesperado de "+proc+" en "+name)
        output = valid[name]["Nexo"]
        total = 0.
        for i in range(item["repeticiones"]):
            total += output["sumas"][i%2]
        control = struct.unpack("<Q", struct.pack("<d", total))[0]
        if item["solución"] != output["sha256"] or item["control"] != control:
            raise AssertionError("control del perfil distinto para "+name)
    print("Comprobados el ejecutable instrumentado, los símbolos y los tres perfiles")


def reproduce(out, binaries, qr):
    external(out)
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        raise ValueError("elige un directorio vacío")
    copy = out/"fuentes/Nexo.Math"
    shutil.copytree(LIBRARY, copy, ignore=shutil.ignore_patterns("__pycache__"))
    original = snapshot(copy, complete=True)
    preflight(copy)
    expected = json.loads((HERE / "resultados/reproducción.json").read_text())
    lock = tomllib.loads((copy / "pruebas/corpus/nexo.lock").read_text())
    if lock["package"][0]["checksum"] != expected["paquete"]:
        raise AssertionError("el informe corresponde a otra revisión de nexomath")

    def command(program, destination, *options):
        subprocess.run([sys.executable, "-B", program, out / destination, *options], cwd=copy, check=True)

    command("pruebas/comprobar.py", "distribución")
    command("pruebas/destinos.py", "destinos")
    command("pruebas/verificar.py", "principal")
    command("pruebas/verificar.py", "ampliado", "--ampliado")
    command("benchmarks/medir.py", "banco", "--solo-validar")

    principal = expected["huellas_iguales_en_copia_limpia"]
    bank = {k: v for k, v in principal.items() if k.startswith("entrada") or k == "validación.json"}
    regular = {k: v for k, v in principal.items() if k not in bank}
    report = dict(paquete=expected["paquete"], principal=verify(out/"principal", regular),
                  banco=verify(out/"banco", bank),
                  ampliado=verify(out/"ampliado", expected["ampliado_igual_en_copia_limpia"]))
    report["distribución"] = verify(out/"distribución", expected["distribución"])
    report["destinos"] = verify(out/"destinos", expected["destinos"])
    sys.path.insert(0, str(copy/"pruebas"))
    if binaries:
        import equivalencia
        equivalencia.validate(copy,out/"banco")
        report["evidencia"] = verify(out/"banco", expected["evidencia"])
        report["variantes"] = verify(out/"banco", expected["variantes"])
        report["compilación"] = verify(out/"banco", expected["compilaciones_iguales_en_copia_limpia"])
    if qr:
        options = ["--solo-validar"]
        if binaries:
            options.append("--contrastar")
        command("benchmarks/qr/comparar.py", "qr", *options)
        report["qr"] = verify(out/"qr", expected["datos_qr"])
        import bloques
        bloques.run(out/"qr", out/"principal"/"debug")
        report["bloques"] = verify(out/"qr", expected["bloques"])
        if binaries:
            verify(copy/"pruebas/resultados", expected["identidad_qr"])
            qr_identity(out/"qr")
            report["identidad_qr"] = verify(out/"qr", expected["identidad_qr"])
            report["compilación_qr"] = verify(out/"qr", expected["compilaciones_qr"])
            audit_qr(copy, out/"qr")
    unchanged(original, copy, complete=True)
    (out/"reproducción.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    total = sum(len(v) for k, v in report.items() if k != "paquete")
    print(f"{total} huellas coincidentes en copia limpia")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--binarios", action="store_true",
                        help="comprobar binarios, C emitido y equivalencia del banco principal")
    parser.add_argument("--qr", action="store_true", help="incluir el ensayo adicional de QR")
    args = parser.parse_args()
    reproduce(args.destino.resolve(), args.binarios, args.qr)
