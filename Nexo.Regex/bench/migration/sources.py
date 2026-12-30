"""Extracciones y contratos. Mantiene fuera del proyecto binarios, caché y datos."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1]
BASE = "142e0be56c4ead06e9ec0c28fc455f3c37dfa58b"
TREE = "062e14463a1a2f614f000d8031d3a6fb7f1a790c"
OLD = "b87b8031c08f1e1afec119aa438cf64d5ae7d989"
NEW = "07ac8865adada732f82f264d90a5fce9d33709a0"
SWITCH = "const Optimize: Bool = comptime true;"
HISTORY = PACKAGE / "bench/results"
DRIVERS = json.loads((HISTORY / "operations/environment.json").read_text())
VARIANTS = ("nexo", "general")
if not __debug__:
    raise RuntimeError("Se necesitan las aserciones de Python")


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def hashes(root, names):
    return {str(n): sha(root / n) for n in sorted(names)}


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def git(root, *cmd):
    return subprocess.check_output(["git", *cmd], cwd=root, text=True).strip()


def extract(out, revision, variant):
    assert re.fullmatch("[a-f0-9]{40}", revision)
    tree = git(PACKAGE, "rev-parse", revision + ":Nexo.Regex")
    if revision == BASE:
        assert tree == TREE
    raw = subprocess.check_output(["git", "archive", revision, "Nexo.Regex"], cwd=PACKAGE.parent)
    with tarfile.open(fileobj=io.BytesIO(raw)) as ar:
        names = [Path(m.name).relative_to("Nexo.Regex") for m in ar if m.isfile()]
        with tarfile.open(fileobj=io.BytesIO(raw)) as files:
            files.extractall(out, filter="data")
    root = out / "Nexo.Regex"
    if variant == "general":
        file = root / "engine.n"
        code = file.read_text()
        assert code.count(SWITCH) == 1
        file.write_text(code.replace(SWITCH, SWITCH.replace("true", "false")))
    files = hashes(root, names)
    original = dict(DRIVERS["package_sources"])
    if variant == "general":
        code = (root / "engine.n").read_text().replace(SWITCH.replace("true", "false"), SWITCH)
        assert revision != BASE or hashlib.sha256(code.encode()).hexdigest() == original["engine.n"]
        original.pop("engine.n")
    if revision == BASE:
        assert all(files[n] == h for n, h in original.items())
    assert all(files["bench/" + n] == h for n, h in DRIVERS["benchmark_sources"].items())
    return dict(revision=revision, tree=tree, variant=variant, files=files)


def activate(work, binary, compiler_tree):
    work.mkdir(parents=True, exist_ok=True)
    binary = binary.resolve(strict=True)
    revision = git(compiler_tree, "rev-parse", "HEAD")
    assert revision in (OLD, NEW)
    assert not git(compiler_tree, "diff", "--name-only", "HEAD", "--", "compilador")
    (work / "local.txt").write_text(f"{binary}\n{compiler_tree.resolve()}\n")
    for name in ("NEXO_CACHE", "TMPDIR", "CARGO_TARGET_DIR", "XDG_CACHE_HOME", "PYTHONPYCACHEPREFIX"):
        os.environ[name] = str(work / name)
        (work / name).mkdir(exist_ok=True)
    os.environ["PATH"] = str(binary.parent) + os.pathsep + os.environ["PATH"]
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    assert Path(shutil.which("nexo")).resolve() == binary
    version = subprocess.check_output(["nexo", "--version"], text=True).strip()
    assert version == "nexo 0.9.0"
    meta = dict(compiler=revision, version=version, sha256=sha(binary))
    if revision == NEW:
        meta["json"] = json.loads(subprocess.check_output(["nexo", "version", "--json"]))
        assert meta["json"] == dict(version="0.9.0", revision=revision, dirty=False)
    return meta


class Log:
    def __init__(self, root, target, label):
        self.root = root
        self.target = target
        self.path = target / (label + ".json")
        self.log = []

    def run(self, *args, cwd=None, want=0, timeout=600, keep=None, stdin=None):
        cwd = cwd or self.root
        args = list(map(str, args))
        proc = subprocess.run(args, cwd=cwd, text=True, capture_output=True, input=stdin, timeout=timeout)
        if keep:
            (self.target / keep).write_text(proc.stdout)
        def clean(x):
            return x.replace(str(self.target.parent), "$WORK").replace(str(HERE), "$TOOLS").replace(sys.executable, "python3")
        item = dict(cwd=clean(str(cwd)), cmd=list(map(clean, args)), code=proc.returncode,
                    stdout=clean(proc.stdout) if not keep else {"file": keep, "sha256": sha(self.target / keep)},
                    stderr=clean(proc.stderr))
        if "bench/native.cc" in item["cmd"]:
            cmd = item["cmd"]
            item["cmd"] = cmd[:cmd.index("bench/native.cc") + 1] + ["$(pkg-config --cflags --libs re2 libpcre2-8)", *cmd[-2:]]
        self.log.append(item)
        write(self.path, self.log)
        if proc.returncode != want:
            raise RuntimeError(item)
        return proc.stdout + proc.stderr


def negatives(log):
    root = log.root
    source = root / "examples/consumer"
    neg = root / "examples/negative"
    shutil.copytree(source, neg)
    try:
        tests = re.findall(r"```nexo compile_fail (NX-E\d+)\n(.*?)\n```", (root / "tests/README.md").read_text(), re.S)
        assert [x[0] for x in tests] == ["NX-E1308", "NX-E0415"]
        for member in ("r.program", "c.slots"):
            tests.append(("NX-E1308", "fn Check(r: view regex.Regex, c: view regex.Captures) { Print(" + member + "); }"))
        for code, body in tests:
            (neg / "main.n").write_text(body.replace("use regex;", ""))
            assert code in log.run("nexo", "check", cwd=neg, want=1)
        shutil.copyfile(source / "main.n", neg / "main.n")
        spec = neg / "nexo.toml"
        spec.write_text(spec.read_text().replace('path = "../.."', 'path = "../..", version = "9.9.9"'))
        assert "NX-E1311" in log.run("nexo", "check", cwd=neg, want=1)
        shutil.copyfile(source / "nexo.toml", spec)
        lock = neg / "nexo.lock"
        lock.write_text(re.sub(r"(?<=sha256:)[0-9a-f]", lambda m: "1" if m[0] == "0" else "0", lock.read_text()))
        assert "ha cambiado" in log.run("nexo", "lock", "--check", cwd=neg, want=1)
    finally:
        shutil.rmtree(neg)


def contracts(work, evidence, meta, history):
    root = work / "Nexo.Regex"
    general = work / "general/Nexo.Regex"
    log = Log(root, evidence, "contracts")
    run = log.run
    if history:
        assert meta["revision"] == BASE
        run(sys.executable, "bench/verify_results.py")
    run("nexo", "check")
    run("nexo", "doc", "--json", keep="api.json")
    costs = json.loads(run("nexo", "check", "--costs", "--json", keep="costs.json"))
    trust = json.loads(run("nexo", "check", "--trust", "--json", keep="trust.json"))
    assert not costs["errors"] and not trust["errors"] and all(m["library"] for m in trust["modules"])
    if meta["revision"] == BASE:
        assert sha(evidence / "api.json") == "312c1986c132eb33d9a90d911784d13979f04ba62823017617c8cc580fe95bcf"
        assert sha(evidence / "costs.json") == "1380788d26fe94649bab76c2e38a14dfd1d159adacdd318dc3d3a83c781e6f71"
    run("nexo", "fmt", ".", "--check")
    for cwd, variant in ((root, "nexo"), (general, "general")):
        t = json.loads(run("nexo", "test", "--json", cwd=cwd, keep=f"{variant}-tests.json"))
        assert t["passed"] >= 21 and not t["failed"]
    assert "5 pruebas: 5 bien" in run("nexo", "test", "--doc")
    run("nexo", "check", "examples/consumer")
    run("nexo", "lock", "--check", cwd=root / "examples/consumer")
    assert run("nexo", "run", "--no-hot", "examples/consumer") == "hola $1\n"
    run("nexo", "build", "--no-hot", "examples/consumer", "-o", work / "consumer")
    assert run(work / "consumer") == "hola $1\n"
    negatives(log)
    print(work.name, "contratos y negativos", flush=True)
    run(sys.executable, "tests/differential.py", "--seed", "20261228")
    results = root / "tests/.work"
    run("sha256sum", "-c", "../../docs/evidencia/lotes.sha256", cwd=results)
    run("cmp", "tests/.work/summary.json", "docs/evidencia/summary.json")
    run(sys.executable, "tests/prefixes.py")
    run("cmp", "tests/.work/prefixes.jsonl", "docs/evidencia/prefixes.jsonl")
    assert (results / "prefix-divergences.jsonl").stat().st_size == 0
    print(work.name, "lotes y prefijos", flush=True)
    for cwd, variant in ((root, "nexo"), (general, "general")):
        run(sys.executable, "tests/verify.py", cwd=cwd)
        file = cwd / "tests/.work/verify/verified.json"
        shutil.copyfile(file, evidence / (variant + "-verified.json"))
        if variant == "nexo" and meta["revision"] == BASE:
            run("cmp", "tests/.work/verify/verified.json", "docs/evidencia/verified.json")
    meta["checks"] = hashes(work, ["consumer", *["Nexo.Regex/tests/.work/" + n for n in
        ("oracle", "probe", "probe-general", "summary.json", "prefixes.jsonl", "prefix-divergences.jsonl")],
        *[p + "Nexo.Regex/tests/.work/verify/" + n for p in ("", "general/") for n in ("stress", "metrics", "audit")]])
    assert hashes(root, meta["files"]) == meta["files"]
    assert hashes(general, meta["general"]) == meta["general"]
    write(evidence / "sources.json", meta)
    print(work.name, "estrés y métricas", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("binary", type=Path)
    parser.add_argument("tree", type=Path)
    parser.add_argument("--revision", default=BASE)
    parser.add_argument("--history", action="store_true")
    opts = parser.parse_args()
    work = opts.work.resolve()
    meta = activate(work, opts.binary, opts.tree)
    evidence = work / "evidence"
    meta.update(extract(work, opts.revision, "nexo"))
    meta["general"] = extract(work / "general", opts.revision, "general")["files"]
    assert {k for k in meta["files"] if meta["files"][k] != meta["general"][k]} == {"engine.n"}
    write(evidence / "sources.json", meta)
    contracts(work, evidence, meta, opts.history)


if __name__ == "__main__":
    main()
