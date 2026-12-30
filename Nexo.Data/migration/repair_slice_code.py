"""Conecta las comprobaciones del banco con las fuentes validadas del desescape por tramos."""
import argparse
from contextlib import contextmanager
from pathlib import Path

from common import HERE, RESULTS, files, read, require, same_record, save
import repair_counts as counts
import repair_elf as elf
import repair_map as mapping
import repair_sources as owned
import repair_slices as slices
import repair_text as text

LABELS = [*"ABRLTF", "final-A", "final-F"]
TOOLS = ["repair_slices.py", "repair_slices.n.in", "repair_slice_code.py",
         "repair_elf.py", "repair_map.py", "repair_text.py", "repair_counts.py"]


@contextmanager
def sources():
    """Mantiene los inspectores publicados y selecciona únicamente su validador de procedencia."""
    require(elf.load is counts.load is owned.load, "El selector de fuentes requiere un ámbito separado")
    elf.load = counts.load = slices.load
    try:
        yield
    finally:
        elf.load = counts.load = owned.load


def run(labels, kinds, root, archive, mode):
    before = files(HERE, TOOLS)
    for name in labels:
        if not name.startswith("final-"):
            slices.load(name, root / "choices", local=not archive)
        if mode == "text":
            path = root / "text" / (name + ".json")
            if not archive and not path.exists():
                save(path, text.inspect(name))
            rec = read(path)
            text.check(name, rec, root)
            print("Casos de texto", name, rec["cases"]["compiled"]["total"],
                  rec["cases"]["interpreted"]["total"], flush=True)
            continue
        for kind in kinds:
            key = f"{name}-{kind}.json"
            path = root / "native" / key
            if not archive and not path.exists():
                save(path, elf.collect(name, kind))
            elf.validate(read(path), name, kind, not archive, root)
            print("Ejecutable normal comprobado", name, kind, flush=True)
            path = root / "addresses" / key
            if not archive and not path.exists():
                save(path, mapping.collect(name, kind))
            mapping.check(read(path), name, kind, root, not archive)
            print("Mapa de direcciones comprobado", name, kind, flush=True)
    same_record(files(HERE, TOOLS), before, "Cambio de herramientas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["code", "text"])
    parser.add_argument("labels", nargs="+", choices=LABELS)
    parser.add_argument("--kind", choices=("C", "M", "both"), default="both")
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    with sources():
        run(args.labels, "MC" if args.kind == "both" else args.kind,
            args.check or RESULTS, bool(args.check), args.mode)
