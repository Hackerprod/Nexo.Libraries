"""Efecto de reservar hasta 256 entradas en la ruta de una clave entera."""
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("NEXO_DATA_WORK", ROOT / "bench" / ".work")).resolve() / "reserve"


def build(name):
    folder = WORK / name
    folder.mkdir(parents=True, exist_ok=True)
    for file in ("data.n", "engine.n", "nexo.toml"):
        shutil.copy(ROOT / file, folder)
    shutil.copytree(ROOT / "engine", folder / "engine", dirs_exist_ok=True)
    if name == "without":
        source = folder / "engine" / "groups.n"
        old = "edit self.integers.Reserve(if room < 256 then room else 256);"
        assert source.read_text().count(old) == 1
        source.write_text(source.read_text().replace(old, ""))
    probe = folder / "probe.n"
    shutil.copy(ROOT / "tests" / "reduction.n", probe)
    binary = folder / "probe"
    subprocess.run(["nexo", "build", "--no-hot", probe, "-o", binary], check=True)
    return binary


binaries = {name: build(name) for name in ("with", "without")}
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
result = {}
for trial in range(2):
    for name in list(binaries)[::1 if trial == 0 else -1]:
        rows = subprocess.check_output([binaries[name]], text=True).splitlines()
        assert len(rows) == 15
        for line in rows:
            keys, ns = line.split()
            result.setdefault(keys, {}).setdefault(name, []).append(int(ns))
for entry in result.values():
    entry["median_ns"] = {name: median(entry[name]) for name in binaries}
(WORK / "summary.json").write_text(json.dumps(result, indent=2)+"\n")
print({keys: entry["median_ns"] for keys, entry in result.items()})
