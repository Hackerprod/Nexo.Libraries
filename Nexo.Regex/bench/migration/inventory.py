"""Única generación común de entradas. Ambas revisiones reciben los mismos archivos."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys

from sources import HERE, HISTORY, sha, write

sys.path.insert(0, str(HERE.parent))
import cases
import corpora
import primitives


def chosen(job):
    return bool(re.fullmatch(
        r"compile\.(errors|template|class256|alt512)|count\.log\..+|"
        r"(exists|find)\.(begin|end|missing)\.(4096|8388608)|"
        r"(count|ranges)\.(letters|dot|words)\.(4096|8388608)|"
        r"list\.(letters|dot|words)\.(4096|1048576)|"
        r"(captures|literal|format|constant|map)\.pairs\.(4096|8388608)|"
        r"(captures|literal|constant|map)\.template|adverse\.\w+\.1048576", job.label))


def generate(folder):
    folder.mkdir(parents=True)
    cases.DATA = folder / "data"
    jobs = cases.matrix()
    primitive = primitives.matrix()
    corpora.prepare("test", folder / "test")
    assert len(jobs) == 215 and sum("nexo" in j.engines for j in jobs) == 197
    assert len(primitive) == 28 and sum(map(chosen, jobs)) == 65
    for title, group in (("operations", jobs), ("primitives", primitive)):
        file = folder / (title + ".csv")
        cases.manifest(group, file)
        assert file.read_bytes() == (HISTORY / title / "cases.csv").read_bytes()
    write(folder / "jobs.json", [asdict(job) for job in jobs + primitive])
    inputs = {str(f.relative_to(folder)): [f.stat().st_size, sha(f)]
              for f in sorted(folder.rglob("*")) if f.is_file()}
    write(folder / "inputs.json", inputs)
    return inputs


def read(folder):
    inputs = json.loads((folder / "inputs.json").read_text())
    for file, (size, digest) in inputs.items():
        path = folder / file
        assert path.stat().st_size == size and sha(path) == digest, file
    cases.DATA = folder / "data"
    entries = json.loads((folder / "jobs.json").read_text())
    jobs = {entry["label"]: cases.Case(**entry) for entry in entries}
    assert len(jobs) == 215 + 28
    return jobs


def arena_source(data, mode):
    return data / ("test" if mode == "test" else "data")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    info = generate(args.folder.resolve())
    print(len(info), "archivos", sum(v[0] for v in info.values()), "bytes")
