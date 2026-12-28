"""Comparar los tres modos aislados con secciones verificadas de las doce etapas."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from cascade_transport import catalog, records, require, seam, OUTPUT
from media_hashes import verify

TESTS = Path(__file__).resolve().parents[1]/"tests"


def extract(path):
    sections = {k: bytearray() for k in ("variables", "media")}
    active = None
    for line in records(path, max(OUTPUT.values())):
        if line == b"@cascade\n":
            break
        if line in (b"@variables\n", b"@media\n"):
            active = sections[line[1:-1].decode()]
        elif active is not None:
            active.extend(line)
    require(all(sections.values()), "faltan tramos")
    return sections


def check(root, name):
    path = root/name
    verify(path)
    src = {key: path/(key+"-input") for key in ("variables", "media")}
    joined = path/"variables-media-input"
    joined.write_bytes(src["variables"].read_bytes()+b"@media\n"+src["media"].read_bytes())
    seam(joined, src["variables"], src["media"], "media")
    for key, p in src.items():
        for _ in catalog(p, key):
            pass
    src["variables-media"] = joined
    results = {part: extract(path/part) for part in ("expected", "run", "build")}
    for sections in results.values():
        sections["variables-media"] = sections["variables"] + sections["media"]
    for key, source in src.items():
        for mode, cmd in (("run", ["nexo", "run", "--no-hot", "main.n", "--"]),
                          ("build", [root/"compiled"])):
            out = path/(key+"-"+mode)
            with source.open("rb") as entry, out.open("wb") as sink:
                subprocess.run(cmd+["--"+key], cwd=TESTS, stdin=entry, stdout=sink, check=True)
            for line in records(out, max(OUTPUT.values())):
                require(not line.startswith(b"@"), "cabecera de más")
            data = out.read_bytes()
            for part, expected in results.items():
                require(data == expected[key], f"{name}/{key}/{mode} distinto de {part}")
            print("Aislado", name, key, mode, data.count(b"\n"), "filas", sha256(data).hexdigest(), flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    for series in sys.argv[2:] or ["habitual", "ampliada"]:
        check(root, series)
