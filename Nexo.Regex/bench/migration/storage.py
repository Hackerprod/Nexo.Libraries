"""Controles directos de capacidad, solicitudes vivas y RSS de procesos nuevos."""
import argparse
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

from diagnostic import layout
from journal import failure, failures
from pairs import order, records, seal
from sources import HERE, Log, activate, hashes, sha, write
import audit
import reports

HOLD = ("name", "escape", "absent", "zero", "literal", "callback")
OUTPUT = dict(expand=67108864, fill=67108864, repeated=67108864, contract=0, trim=0,
              shrink=0, escaped=65536, shorttemplate=4, shortliteral=2, shortcallback=2, shortescape=2)
COMPILE = {"single": "abc", "ambiguous": "abc|xyz", "run": "[a-z]+@"}
FIELDS = ("calls", "allocations", "first_live", "api_peak", "api_extra", "largest", "peak",
          "live", "values", "buffers", "visible", "capacity", "filter_bytes", "program_bytes")
MARKERS = {
    "Begin": ("nx_i64 l0", "start_measurement();"),
    "Finish": ("nx_i64 l0", "finish_measurement();"),
    "KeepProgram": ("nx_t_Regex* l0,nx_i64 l1", "if(l0->f0.f5.n!=1) abort(); note_buffer(&l0->f0.f5.p[0]);"),
    "KeepText": ("nx_str* l0,nx_i64 l1", "note_buffer(l0);"),
    "KeepOutput": ("nx_str* l0,nx_i64 l1", "note_buffer(l0);"),
    "Snapshot": ("nx_i64 l0", "show_memory();"),
}
# Se retienen solo estas cadenas, una vez sueltos sus documentos de origen.
KEEP = r"""
static nx_strbuf *kept[16];
static size_t unique_buffers, visible, capacity, values_checked;
static void note_buffer(const nx_str *s) {
    ++values_checked;
    visible += nx_str_n(s);
    nx_strbuf *b = nx_str_buf(s);
    if(!b) return;
    for (size_t i=0; i<unique_buffers; ++i) if(kept[i] == b) return;
    if (unique_buffers == 16) abort();
    kept[unique_buffers++] = b;
    capacity += b->cap;
}
static void show_memory(void) {
    if(within || !invocations) abort();
    fprintf(stderr, "MEM %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu\n",
        invocations, allocations, initiated, highest, max_extra, largest, observed_peak, outstanding,
        values_checked, unique_buffers, visible, capacity, sizeof(nx_t_Filter), sizeof(nx_t_Program));
}
"""


def cases():
    for kind, n, mode in itertools.product(HOLD, (23, 24, 64), ("ordinary", "retain", "release")):
        yield kind, n, mode
    for kind, n in OUTPUT.items():
        yield kind, n, "output"
    for kind, pattern in COMPILE.items():
        yield kind, len(pattern), "compile"


def expected(kind, n, mode):
    if mode == "output":
        return OUTPUT[kind]
    if mode == "compile":
        return 1
    return 0 if mode == "release" else 10


def adapt(root, src):
    compact = layout(root, src)
    for item in audit.LAYOUT:
        if compact and "nx_t_Filter{" in item:
            continue
        assert src.count(item) == 1
    anchor = "static NX_APARTE void* nx_alloc(size_t n) { void* p = nx_get(n); NX_COUNT();"
    assert src.count(anchor) == 1
    src = src.replace(anchor, (HERE / "requests.h").read_text() + "\n" + anchor)
    at = []
    for name, (args, code) in MARKERS.items():
        pattern = r"^static (?:inline )?nx_unit f\d+_" + name + r"\(" + re.escape(args) + r"\)\{"
        src, count = re.subn(pattern, r"\g<0>" + code, src, flags=re.M)
        assert count == 1, name
        at.append(re.search(pattern, src, re.M).start())
    return src[:min(at)] + KEEP + src[min(at):]


def checked(txt, kind, n, mode):
    tag, *fields = txt.split()
    assert tag == "MEM"
    row = dict(zip(FIELDS, map(int, fields), strict=True))
    assert row["calls"] == (1 if mode in ("output", "compile") else 10)
    assert row["peak"] >= row["api_peak"] >= row["first_live"]
    assert row["peak"] >= row["live"] >= row["capacity"]
    if mode == "compile":
        assert row["allocations"] > 0 and row["filter_bytes"] > 0 and row["program_bytes"] > row["filter_bytes"]
        assert row["values"] == row["buffers"] == row["visible"] == row["capacity"] == 0
    elif mode != "output":
        assert row["values"] == expected(kind, n, mode)
        assert row["visible"] == n * row["values"]
        assert row["buffers"] == (0 if n == 23 else row["values"])
        if not row["buffers"]:
            assert row["capacity"] == 0
    else:
        assert row["values"] == 1 and row["visible"] == n
        assert row["buffers"] in (0, 1)
        if row["buffers"]:
            assert row["capacity"] >= n
        else:
            assert row["capacity"] == 0 and n <= 23
    return row


def build(work):
    output = work / "evidence"
    binary, tree = map(Path, (work / "local.txt").read_text().splitlines())
    active = activate(work, binary, tree)
    meta = json.loads((output / "sources.json").read_text())
    assert all(meta[k] == v for k, v in active.items())
    root = work / "Nexo.Regex"
    folder = work / "storage"
    folder.mkdir(exist_ok=True)
    for name in ("regex.n", "engine.n", "nexo.toml"):
        shutil.copyfile(root / name, folder / name)
    shutil.copytree(root / "engine", folder / "engine", dirs_exist_ok=True)
    shutil.copyfile(HERE / "storage.n.in", folder / "storage.n")
    log = Log(folder, output, "storage-build")
    log.run("nexo", "build", "--no-hot", "storage.n", "-o", "plain")
    log.run("nexo", "build", "--no-hot", "--emit-c", "storage.n", "-o", "raw.c")
    (folder / "trace.c").write_text(adapt(root, (folder / "raw.c").read_text()))
    log.run("gcc", "-std=gnu11", "-O3", "-DNX_AUDIT", "trace.c", "-o", "trace", "-pthread", "-lm")
    rows = []
    for kind, n, mode in cases():
        result = subprocess.run([folder / "trace", kind, str(n), mode], text=True,
                                capture_output=True, timeout=90)
        assert result.returncode == 0 and result.stdout == f"valores {expected(kind, n, mode)}\n", (
            kind, n, mode, result.returncode, result.stdout, result.stderr)
        rows.append(dict(kind=kind, n=n, mode=mode, **checked(result.stderr, kind, n, mode)))
    reports.save(output / "requests.csv", rows)
    write(output / "storage.json", hashes(folder, ["storage.n", "plain", "trace", "raw.c", "trace.c"]))
    print(work.name, len(rows), "controles de memoria", flush=True)


def run(work, cpu, case):
    kind, n, mode = case
    args = ["taskset", "-c", str(cpu), work / "bin/measure", work / "storage/plain", kind, str(n), mode]
    proc = subprocess.Popen(args, text=True, start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, stderr = proc.communicate(timeout=90)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise
    assert proc.returncode == 0 and stderr.startswith("RSS_KiB "), (case, stdout, stderr)
    assert stdout == f"valores {expected(kind, n, mode)}\n"
    rss = int(stderr.split()[1])
    assert rss > 0
    return [rss, int(stdout.split()[1]), proc.returncode]


def measure(root, output, names, cpu, specs):
    assert cpu in os.sched_getaffinity(0) and len(names) >= 2
    output.mkdir(exist_ok=True, parents=True)
    sources = {}
    for name in names:
        work = root / name
        bins = json.loads((work / "evidence/storage.json").read_text())
        assert hashes(work / "storage", bins) == bins
        sources[name] = dict(binaries=bins, measure=sha(work / "bin/measure"))
    meta = dict(sources=sources, names=names, cpu=cpu, tasks=specs, tool=sha(__file__))
    config = output / "environment.json"
    if config.exists():
        assert json.loads(config.read_text()) == meta
    else:
        write(config, meta)
    failures(output, specs)
    completed = list(records(output))
    for i, spec in enumerate(specs):
        if i < len(completed):
            assert completed[i]["spec"] == spec and completed[i]["status"] == "ok"
            continue
        if (output / "STOP").exists():
            break
        row = dict(index=i, spec=spec, status="ok", start_ns=time.time_ns(), memory=[])
        try:
            for k in range(spec["n"]):
                trial = {}
                row["memory"].append(trial)
                for side in order(names, i, k):
                    trial[side] = run(root / side, cpu, spec["case"])
        except BaseException as exc:
            failure(output, root, row, exc)
            raise
        row.update(end_ns=time.time_ns())
        with (output / "raw.jsonl").open("a") as f:
            print(json.dumps(dict(sha256=seal(row), series=row), separators=(",", ":")), file=f)
            f.flush()
            os.fsync(f.fileno())
        print(i + 1, len(specs), *spec["case"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("build", "measure"))
    p.add_argument("root", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--names", nargs="+", default=["old", "new"])
    p.add_argument("--cpu", type=int)
    p.add_argument("--plan", type=Path)
    a = p.parse_args()
    if a.mode == "build":
        for side in a.names:
            build(a.root.resolve() / side)
    else:
        specs = json.loads(a.plan.read_text()) if a.plan else [dict(case=list(c), n=10) for c in cases()]
        measure(a.root.resolve(), a.output.resolve(), a.names, a.cpu, specs)
