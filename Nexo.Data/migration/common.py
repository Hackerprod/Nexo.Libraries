"""Piezas comunes del contraste de compiladores e implementación. Solo herramientas."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "bench"))
from fixtures import CONTROL, SEED, REVISION, SIZES, checked, fingerprint, require
from adapt import METER
from verify_results import unique

BASE = "142e0be56c4ead06e9ec0c28fc455f3c37dfa58b"
TREE = "cb92ce787561a6ccf45d95bda7c4d96c670fcbd1"
DEST = "07ac8865adada732f82f264d90a5fce9d33709a0"
COMPILERS = {REVISION: "42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0",
             DEST: "186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d"}
ADAPTER = "24966aa2a07a6d80005a281262cfda452282123cf2046a05833ec50fe3ef90d6"
PATCH = "7d8a745f98eec4e1ace8da999b46a5412732927bdda85c76a2864f9965a17887"
ONE = "b5f9e78fe640c0ba794a24bdce301d7432d49d5c5cdf4f0ff96863ef9bdfd875"
SETS = [f"csv-{n}" for n in SIZES] + ["mixed-6400", f"mixed-{SEED}"]
HISTORY = ROOT / "bench/results"
WORK = Path(os.environ.get("NEXO_DATA_WORK", ".work/migration")).resolve()
RESULTS = Path(os.environ.get("NEXO_DATA_RESULTS", WORK / "results")).resolve()
INPUT = Path(os.environ.get("NEXO_DATA_INPUTS", ".work")).resolve()
PHASES = ("compiler", "implementation")
PY = sys.executable


def setup():
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 14)
            and not sys.flags.optimize, sys.version)
    for folder in WORK, RESULTS:
        require(not any(folder.is_relative_to(x) or x.is_relative_to(folder)
                        for x in (INPUT, HISTORY)), "Separar entradas, histórico y salidas")
        folder.mkdir(exist_ok=True, parents=True)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def parse(raw):
    def finite(value):
        x = float(value)
        require(math.isfinite(x), value)
        return x
    return json.loads(raw, object_pairs_hook=unique, parse_constant=finite, parse_float=finite)


def read(path):
    return parse(path.read_bytes())


def canon(record):
    return json.dumps(record, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def same_record(x, y, name):
    require(canon(x) == canon(y), name)


def save(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".new")
    tmp.write_text(json.dumps(body, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def digest(content):
    return dict(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())


def files(folder, names):
    return {k: fingerprint([folder / k]) for k in sorted(names)}


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=cwd)


def inventory(revision):
    """Contrasta todos los ficheros de la extracción con sus blobs sin depender del árbol activo."""
    require(re.fullmatch("[0-9a-f]{40}", revision), revision)
    paths = git("ls-tree", "-r", "--name-only", revision, "--", ".").decode().splitlines()
    return {p: digest(git("show", f"{revision}:Nexo.Data/{p}"))
            for p in paths if not p.startswith("migration/")}


def tree(revision):
    return git("rev-parse", revision + ":Nexo.Data").decode().strip()


def compiler(revision):
    label = "BASE" if revision == REVISION else "DEST"
    exe = Path(os.environ["NEXO_" + label]).resolve()
    ref = Path(os.environ["NEXO_SRC_" + label]).resolve()
    require(exe.name == "nexo" and fingerprint([exe])["sha256"] == COMPILERS[revision], label)
    require(git("rev-parse", "HEAD", cwd=ref).decode().strip() == revision and
            not git("status", "--porcelain", cwd=ref), ref)
    env = dict(os.environ, PATH=str(exe.parent) + os.pathsep + os.environ["PATH"], NEXO_REF=str(ref),
               NEXO_CACHE="no", PYTHONDONTWRITEBYTECODE="1")
    env.pop("NEXO_STABLE_REV", None)
    if revision == DEST:
        env["NEXO_STABLE_REV"] = revision
    for cmd in (["sh", "-c", "command -v nexo"],
                [PY, "-B", "-c", "import shutil; print(shutil.which('nexo'))"]):
        require(subprocess.check_output(cmd, env=env, text=True).strip() == str(exe), cmd)
    version = subprocess.check_output(["nexo", "--version"], env=env, text=True).strip()
    require(version == "nexo 0.9.0", version)
    report = dict(revision=revision, executable=fingerprint([exe]), version=version,
                  tree=git("rev-parse", "HEAD^{tree}", cwd=ref).decode().strip())
    if revision == DEST:
        details = parse(subprocess.check_output(["nexo", "version", "--json"], env=env))
        same_record(details, dict(version="0.9.0", revision=revision, dirty=False), details)
        report["details"] = details
    return env, report


def scrub(text):
    """Usa variables en vez de incluir las rutas privadas en las órdenes e informes."""
    paths = [(str(v), k) for k, v in os.environ.items() if k in {
        "NEXO_SRC_BASE", "NEXO_SRC_DEST", "NEXO_BASE", "NEXO_DEST", "TMPDIR"}]
    paths.extend([(str(ROOT), "DATA"), (str(WORK), "WORK"), (str(INPUT), "INPUT"),
                  (str(RESULTS), "RESULTS"), (PY, "PY")])
    for path, label in sorted(paths, reverse=True, key=lambda x: len(x[0])):
        if path:
            text = text.replace(path, "$" + label)
    return text
