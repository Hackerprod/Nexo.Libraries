"""Prepara dos ejecutables de M sin escribir en el árbol de referencia."""
import argparse
import difflib
import os
from pathlib import Path
import shutil
import subprocess

from fixtures import CONTROL, HERE, REVISION, WORK, fingerprint, require, save

METER = "354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407"
START = """    let csv = number % 2 == 1;
    match fs.ReadBytes(path) {"""
BRANCH = """    let csv = number % 2 == 1;
    if csv {
        match DataCsv(edit p, path) {
            Ok(_) => {},
            Err(code) => {
                p.error = if code < 0 then "IO" else if code == 2 then "BAD_SCHEMA" else if code == 3 then "BAD_VALUE" else "BAD_CSV";
            }
        }
        return move p;
    }
    match fs.ReadBytes(path) {"""


def source_dir(ref):
    rev = subprocess.check_output(["git", "-C", ref, "rev-parse", "HEAD"], text=True).strip()
    require(rev == REVISION, f"Revisión inesperada en {ref}")
    source = ref / "compilador" / "medidas" / "velocidad" / "transacciones"
    require(fingerprint([source / "otra.n"])["sha256"] == CONTROL, "otra.n modificado")
    require(fingerprint([source / "medir.py"])["sha256"] == METER, "medir.py modificado")
    require("Apache License" in (ref / "LICENSE").read_text(), "Comprobar licencia")
    return source


def adapt(ref):
    ref = ref.resolve()
    source = source_dir(ref)
    work = WORK / "mixed-build"
    project = work / "adapter"
    project.mkdir(parents=True, exist_ok=True)
    original = (source / "otra.n").read_text()
    snippet = (HERE / "adapter.n.in").read_text()
    require(original.count(START) == 1, "Punto de adaptación ambiguo")
    changed = original.replace(START, BRANCH).replace("fn ReadPart(", snippet + "\nfn ReadPart(")
    (project / "main.n").write_text(changed)
    path = os.path.relpath(HERE.parent, project)
    (project / "nexo.toml").write_text(
        '[package]\nname = "mixeddata"\nversion = "0.1.0"\nroot = "main.n"\n'
        f'\n[dependencies]\ndata = {{ path = "{path}" }}\n')
    shutil.copy(ref / "LICENSE", project / "LICENSE")
    patch = work / "adapter.diff"
    patch.write_text("".join(difflib.unified_diff(original.splitlines(keepends=True),
                                                 changed.splitlines(keepends=True),
                                                 fromfile="otra.n", tofile="adapter/main.n")))
    # Copia byte por byte para que ni el compilador ni la caché escriban en la referencia.
    control = work / "control"
    control.mkdir(exist_ok=True)
    shutil.copy(source / "otra.n", control / "otra.n")
    require(fingerprint([control / "otra.n"])["sha256"] == CONTROL, "Copia de control")
    subprocess.run(["nexo", "lock"], cwd=project, check=True)
    subprocess.run(["nexo", "test", project], check=True)
    for name, path in [("original", control / "otra.n"), ("integrated", project)]:
        subprocess.run(["nexo", "build", "--no-hot", path, "-o", work / name], check=True)
    manifest = dict(reference=REVISION, control=CONTROL, meter=METER, license="Apache-2.0",
                    origin="https://github.com/Hackerprod/Nexo/tree/" + REVISION +
                           "/compilador/medidas/velocidad/transacciones",
                    adapter=fingerprint([project / "main.n"]), patch=fingerprint([patch]),
                    change="Insertar adapter.n.in y desviar solo CSV al entrar en ReadPart, antes de ReadBytes.")
    save(work / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--nexo-ref", type=Path, required=True)
    print(adapt(parser.parse_args().nexo_ref))
