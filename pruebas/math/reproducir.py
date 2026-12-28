#!/usr/bin/env python3
"""Reconstruye el paquete, los corpus y el banco en una copia limpia."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


def verify(folder, names):
    result = {}
    for name, expected in names.items():
        path = folder / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise AssertionError(f"SHA-256 distinto para {path}")
        result[name] = actual
    return result


def reproduce(out, binaries):
    if out.is_relative_to(REPO):
        raise ValueError("el destino debe quedar fuera del repositorio")
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        raise ValueError("elige un directorio vacío")
    copy = out / "fuentes"
    for name in ("Nexo.Math", "ejemplos/math", "pruebas/math", "benchmarks/math"):
        shutil.copytree(REPO / name, copy / name,
                        ignore=shutil.ignore_patterns("resultados", "__pycache__", "target"))
    expected = json.loads((HERE / "resultados/reproducción.json").read_text())
    lock = tomllib.loads((copy / "pruebas/math/corpus/nexo.lock").read_text())
    if lock["package"][0]["checksum"] != expected["paquete"]:
        raise AssertionError("el informe corresponde a otra revisión de nexomath")

    def command(program, destination, *options):
        subprocess.run([sys.executable, program, out / destination, *options], cwd=copy, check=True)

    command("pruebas/math/comprobar.py", "distribución")
    command("pruebas/math/verificar.py", "principal")
    command("pruebas/math/verificar.py", "ampliado", "--ampliado")
    command("benchmarks/math/medir.py", "banco", "--solo-validar")

    principal = expected["huellas_iguales_en_copia_limpia"]
    bank = {k: v for k, v in principal.items() if k.startswith("entrada") or k == "validación.json"}
    regular = {k: v for k, v in principal.items() if k not in bank}
    report = dict(paquete=expected["paquete"], principal=verify(out/"principal", regular),
                  banco=verify(out/"banco", bank),
                  ampliado=verify(out/"ampliado", expected["ampliado_igual_en_copia_limpia"]))
    if binaries:
        report["compilación"] = verify(out/"banco", expected["compilaciones_iguales_en_copia_limpia"])
    (out/"reproducción.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    total = sum(len(v) for k, v in report.items() if k != "paquete")
    print(f"{total} huellas coincidentes en copia limpia")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--binarios", action="store_true",
                        help="comprobar las huellas de los compiladores y opciones de la medición publicada")
    args = parser.parse_args()
    reproduce(args.destino.resolve(), args.binarios)
