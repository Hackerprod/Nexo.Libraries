"""Exporta los dos árboles y comprueba los contratos antes de medirlos."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess

from common import (ADAPTER, BASE, CONTROL, DEST, HERE, HISTORY, METER, PATCH, PHASES, PY, RESULTS,
                    REVISION, TREE, WORK, compiler, digest, files, fingerprint, git, inventory,
                    parse, read, require, same_record, save, scrub, setup, tree, utc)
from history import extract

PROJECTS = {"library": "Nexo.Data", "example": "Nexo.Data/examples/consumer", "bench": "Nexo.Data/bench",
            "adapter": "out/mixed-build/adapter"}
GEN = ["adapter/main.n", "adapter/nexo.toml", "adapter/nexo.lock", "adapter/LICENSE",
       "control/otra.n", "adapter.diff", "manifest.json"]
EXES = ["consumer", "data-bench", "mixed-build/original", "mixed-build/integrated", "dialect/dialect"]
READER = "fn Main() { Print(data.DefaultLimits().MaxColumns); }\n"
NEGATIVE = {
    "NX-E1308-module": "fn Main() { Drop(data.engine.Closed()); }",
    "NX-E1308-field": "fn Bad(b: view data.Batch) { Print(b.block.Rows); }\n" + READER,
    "NX-E0202": "fn Bad(b: move data.Batch) { Drop(move b); Print(b.Len()); }\n" + READER,
    "NX-E1318": """fn Bad(b: move data.Batch) -> Result<Option<Slice<U8>>,data.Error> {
        return b.TextBytes(0, 0);
    }
    """ + READER,
}
MANIFEST = """[package]
name = "client"
version = "0.1.0"
root = "main.n"

[dependencies]
data = { path = "../Nexo.Data", version = "0.1.0" }
"""


def normalize(obj):
    if isinstance(obj, dict):
        return {k: normalize(v) for k, v in obj.items() if k not in {"file", "line", "column", "doc", "start", "end"}}
    if isinstance(obj, list):
        return [normalize(v) for v in obj]
    return obj


class Check:
    def __init__(self, phase, side, revision, product, source=None):
        self.env, identity = compiler(revision)
        self.dir = WORK / phase / side
        self.out = self.dir / "out"
        self.out.mkdir(exist_ok=True, parents=True)
        self.env.update(NEXO_DATA_WORK=str(self.out), NEXO_DATA_RESULTS=str(self.dir / "results"))
        self.root = extract(product, self.dir)
        self.mixed = self.out / "mixed-build"
        if source:
            for name in GEN:
                dest = self.mixed / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(source / name, dest)
        self.records = dict(start=utc(), side=side, compiler=identity, package=product,
                            tree=tree(product), files=inventory(product), commands=[], projects={})

    def run(self, cmd, cwd=None, expected=0, data=None, keep=True, name=None):
        folder = cwd or self.root
        require(Path(shutil.which("nexo", path=self.env["PATH"])).resolve() ==
                Path(self.env["PATH"].split(os.pathsep)[0]) / "nexo", "PATH")
        require(fingerprint([Path(shutil.which("nexo", path=self.env["PATH"]))]) ==
                self.records["compiler"]["executable"], "Cambió el binario activo")
        proc = subprocess.run(cmd, cwd=folder, env=self.env, input=data, capture_output=True, timeout=300)
        record = dict(cwd=str(folder.relative_to(self.dir)), cmd=[scrub(str(p)) for p in cmd],
                      status=proc.returncode)
        if name:
            record["name"] = name
        if data is not None:
            record["input"] = digest(data)
        for key in ("stdout", "stderr"):
            value = getattr(proc, key)
            text = scrub(value.decode("utf-8", errors="backslashreplace"))
            record[key] = text if keep or len(text) < 512 else digest(value)
        self.records["commands"].append(record)
        require(proc.returncode == expected, (record, scrub(proc.stderr.decode()[:1000])))
        return proc.stdout

    def nexo(self, *cmd, **kw):
        return self.run(["nexo", *cmd], **kw)

    def python(self, *cmd):
        return self.run([PY, "-B", *cmd])

    def invalid(self):
        old = self.records["compiler"]["revision"] == REVISION
        folder = self.dir / "client"
        folder.mkdir()
        toml = folder / "nexo.toml"
        toml.write_text(MANIFEST)
        source = folder / "main.n"
        source.write_text(READER)
        self.nexo("lock", cwd=folder)
        self.nexo("check", "--json", cwd=folder)
        for key, program in NEGATIVE.items():
            source.write_text(program + "\n")
            raw = self.nexo("check", "--json", cwd=folder, expected=1, name=key)
            require(key[:8].encode() in raw, raw)
        source.write_text(READER)
        toml.write_text(MANIFEST.replace('version = "0.1.0" }', 'version = "0.1.1" }'))
        require(b"NX-E1311" in self.nexo("check", "--json", cwd=folder, expected=1, name="NX-E1311"),
                "Versión incorrecta")
        toml.write_text(MANIFEST)
        lock = folder / "nexo.lock"
        original = lock.read_text()
        lock.write_text(re.sub(r"sha256:[0-9a-f]{64}", "sha256:" + "a"*64, original))
        self.nexo("lock", "--check", cwd=folder, expected=1, name="checksum")
        lock.write_text(original.replace("[[package]]", "[package]"))
        self.nexo("lock", "--check", cwd=folder, expected=0 if old else 1, name="lock-table")
        if not old:
            last = self.records["commands"][-1]
            require("NX-E0002" in last["stdout"] + last["stderr"], last)
        lock.write_text(original)
        self.nexo("lock", "--check", cwd=folder)
        source.write_text("""use std.cli;
fn Main() {
    let a = cli.Exit(17,"a");
    let b = cli.Exit(23,"b");
    Print("{cli.Status(a)} {cli.Status(b)}");
}
""")
        self.nexo("build", "--no-hot", "-o", "statuses", cwd=folder)
        for cmd in [["nexo", "run", "--no-hot"], ["./statuses"]]:
            value = self.run(cmd, cwd=folder)
            require(value.strip() == (b"23 23" if old else b"17 23"), value)

    def project(self, key, path):
        folder = self.dir / path
        self.nexo("check", cwd=folder)
        if key != "library":
            self.nexo("lock", "--check", cwd=folder)
        section = {}
        reports = {}
        for name, command in (("trust", ["check", "--trust"]), ("costs", ["check", "--costs"]), ("doc", ["doc"])):
            raw = self.nexo(*command, "--json", cwd=folder, keep=False)
            body = parse(raw)
            require(not body.get("errors"), body.get("errors"))
            section[name] = digest(raw)
            reports[name] = body
        trust = reports["trust"]
        require(all(x["name"].startswith("std.") and x["library"] and not x["links"]
                    for x in trust["modules"]), trust["modules"])
        section["modules"] = [m["name"] for m in trust["modules"]]
        section["symbols"] = {i["name"]: [i["symbol"], i["effects"], i["promises"], i["why"]]
                              for i in trust["functions"]}
        require(len(section["symbols"]) == len(trust["functions"]), key)
        section["functions"] = [[i["name"], i["allocates"], i["promises"], i["keeps"]]
                                for i in reports["costs"]["functions"]]
        if key == "library":
            self.records["api"] = normalize(reports["doc"])
        self.records["projects"][key] = section

    def execute(self):
        print("Comprobando", self.dir.name, utc(), flush=True)
        self.nexo("fmt", ".", "--check")
        for cmd in [["test", "--json"], ["test", "--doc", "--json"]]:
            result = parse(self.nexo(*cmd))
            require(result["passed"] == (21 if len(cmd) == 2 else 1) and not result["failed"] and
                    not result["errors"] and not result["warnings"], result)
        if not self.mixed.exists():
            self.python("bench/adapt.py", "--nexo-ref", self.env["NEXO_SRC_BASE"])
        else:
            self.nexo("test", self.mixed / "adapter")
            for name, path in (("original", "control/otra.n"), ("integrated", "adapter")):
                self.nexo("build", "--no-hot", self.mixed / path, "-o", self.mixed / name)
        self.records["generated"] = files(self.mixed, GEN)
        self.records["provenance"] = read(self.mixed / "manifest.json")
        provenance = self.records["provenance"]
        require((provenance["reference"], provenance["meter"], provenance["control"],
                 provenance["adapter"]["sha256"], provenance["patch"]["sha256"]) ==
                (REVISION, METER, CONTROL, ADAPTER, PATCH), provenance)
        for key, path in PROJECTS.items():
            self.project(key, path)
        sample = self.nexo("run", "--no-hot", "examples/consumer")
        self.nexo("build", "--no-hot", "examples/consumer", "-o", "../out/consumer")
        require(self.run(["../out/consumer"]) == sample and digest(sample)["sha256"] ==
                "d4e3cbfb3dca6b348aa3375b8722249d8016a7d844db93033cf6eb390e0c79bb", "Consumidor")
        self.nexo("build", "--no-hot", "bench", "-o", "../out/data-bench")
        self.invalid()
        self.python("bench/baseline.py")
        self.python("tests/sources.py")
        self.python("tests/parallel_errors.py", "--binary", self.out / "data-bench")
        self.python("tests/differential.py", "--seed", "6400000")
        for name, label in (("errors", "parallel-errors"), ("dialect", "dialect")):
            result = read(self.out / name / "summary.json")
            expected = read(HISTORY / (label + ".json"))
            if name == "dialect":
                for key in ("compiled", "interpreted"):
                    require(result[key]["seconds"] > 0, key)
                    expected[key]["seconds"] = result[key]["seconds"]
            same_record(result, expected, name)
            self.records[name] = result
        self.records["executables"] = files(self.out, EXES)
        same_record(files(self.root, self.records["files"]), self.records["files"], "Cambio de fuentes")
        self.records["end"] = utc()
        return self.records


def main():
    setup()
    args = argparse.ArgumentParser()
    args.add_argument("phase", choices=PHASES)
    args.add_argument("--product")
    opts = args.parse_args()
    phase = opts.phase
    first = phase == "compiler"
    require(first == (opts.product is None), "Solo se indica --product para la implementación")
    require(tree(BASE) == TREE, BASE)
    a = Check(phase, "A", REVISION if first else DEST, BASE)
    left = a.execute()
    save(RESULTS / phase / "A.json", left)
    b = Check(phase, "B", DEST, opts.product or BASE, a.mixed if first else None)
    right = b.execute()
    same_record(left["api"], right["api"], "Cambió la API")
    if first:
        for key in ("tree", "files", "generated", "provenance"):
            same_record(left[key], right[key], key)
        for name in PROJECTS:
            for output in ("costs", "doc"):
                same_record(left["projects"][name][output], right["projects"][name][output], (name, output))
    save(RESULTS / phase / "B.json", right)
    print("Árboles y ejecutables comprobados", utc(), flush=True)


if __name__ == "__main__":
    main()
