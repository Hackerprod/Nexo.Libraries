"""Sustituir solo la unidad de entrada del objetivo privado en una copia del enlace."""
from pathlib import Path
import shlex
import subprocess
import sys

build, native = map(Path, sys.argv[1:])
root = Path(__file__).resolve().parents[1]
name = "aether_stylesheet_source_order_runtime_test"
folder = Path("CMakeFiles", name + ".dir")
flags = dict(line.split(" = ", 1) for line in (build/folder/"flags.make").read_text().splitlines() if " = " in line)
link = shlex.split((build/folder/"link.txt").read_text())
entry = str(folder/"tests/test_stylesheet_source_order_runtime.cpp.o")
if link.count(entry) != 1 or any(t.endswith(("/style_source_compiler.cpp.o", "/style_runtime_core.cpp.o"))
                               for t in link) or link[-2:] != ["-o", name]:
    raise SystemExit("Revisar el enlace del objetivo privado")
options = [arg for key in ("CXX_DEFINES", "CXX_INCLUDES", "CXX_FLAGS") for arg in shlex.split(flags[key])]
# La búsqueda del original incluido equivale al directorio de su unidad.
subprocess.run([link[0], *options, "-iquote", native/"tests", "-c", root/"tests/cascade_partial.cpp",
                "-o", "partial.o"], cwd=build, check=True)
link[link.index(entry)] = "partial.o"
link[-1] = "partial"
for i, token in enumerate(link):
    if token.startswith("-Wl,--dependency-file,"):
        link[i] = "-Wl,--dependency-file,partial.d"
print("Enlace parcial", shlex.join(link), flush=True)
subprocess.run(link, cwd=build, check=True)
