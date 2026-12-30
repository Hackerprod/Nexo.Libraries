"""Construye binarios ordinarios y de diagnóstico en carpetas independientes."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

import diagnostic
from inventory import read, cases, arena_source
from sources import BASE, NEW, VARIANTS, Log, activate, hashes, sha, write
import audit
import reports
import runner
import run


def primitive(text):
    a = text.index("        while at < end and")
    b = text.index("        if not all", a)
    return text[:a] + "        at = s.IndexOfByte(target, at, end).Or(end);\n" + text[b:]


def build(work, variant, meta):
    root = (work if variant == "nexo" else work / "general") / "Nexo.Regex"
    evidence = work / "evidence"
    files = meta["files" if variant == "nexo" else "general"]
    assert hashes(root, files) == files
    log = Log(root, evidence, "build-" + variant)
    output = work / "bin" / variant
    output.mkdir(parents=True, exist_ok=True)
    for program in ("operations", "main"):
        log.run("nexo", "build", "--no-hot", "bench/" + program + ".n", "-o", output / program)
    trace = diagnostic.compile_trace(log, output, meta["compiler"])
    # Copia funcional sin interés cronométrico que coteja los bytes de cada vuelta.
    src = (root / "bench/main.n").read_text()
    line = "        rendered = Render(r, doc, vars)?;"
    assert src.count(line) == 1
    src = src.replace('    var rendered = "";', '    let expected = test.Value(fs.ReadText(cli.Get(3).Or("")));\n    var rendered = "";')
    src = src.replace(line, line + "\n        AssertEq(rendered, expected);")
    extra = root / "bench/every.n"
    extra.write_text(src)
    log.run("nexo", "build", "--no-hot", "bench/every.n", "-o", output / "every")
    trace["every_source"] = sha(extra)
    extra.unlink()
    if variant == "nexo":
        folder = work / "bin"
        log.run("gcc", "-O2", "bench/measure.c", "-o", folder / "measure")
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "re2", "libpcre2-8"], text=True).split()
        log.run("g++", *runner.NATIVE_FLAGS, "bench/native.cc", *flags, "-o", folder / "native")
        trace["native"] = json.loads(log.run(folder / "native", "info"))
        assert trace["native"]["jit"] == 1
        log.run("nexo", "build", "--no-hot", "bench/primitives.n", "-o", folder / "loop")
        log.run("g++", *runner.NATIVE_FLAGS, "bench/primitives.cc", "-o", folder / "memchr")
        if meta["compiler"] == NEW:
            probe = work / "index.n"
            probe.write_text(primitive((root / "bench/primitives.n").read_text()))
            log.run("nexo", "build", "--no-hot", probe, "-o", folder / "index")
            trace["index_source"] = sha(probe)
    write(evidence / ("instrument-" + variant + ".json"), trace)


def functional(work, data, meta):
    jobs = read(data)
    evidence = work / "evidence"
    audit.DATA = cases.DATA
    visits, ordinary, poison, arena = [], [], [], []
    for variant in VARIANTS:
        folder = work / "bin" / variant
        for job in jobs.values():
            if "nexo" not in job.engines:
                continue
            def once(name):
                proc = subprocess.run([folder / name, *job.args()], input="1\n0\n", text=True,
                                      timeout=90, capture_output=True, check=True)
                ready, totals = proc.stdout.splitlines()
                assert ready == "READY"
                ns, a, b, c = map(int, totals.split())
                job.check((a, b, c), 1)
                return (a, b, c), proc.stderr
            control, err = once("operations")
            assert not err
            ordinary.append(dict(case=job.label, engine=variant, code=0,
                                 a=control[0], b=control[1], c=control[2]))
            row = audit.run(folder / "audit", variant, job)
            visits.append(row)
            if job.label in ("find.missing.4096", "count.letters.4096", "quadratic.1024"):
                actual, err = once("poison")
                assert actual == control
                label, *fields = err.split()
                m = dict(zip(audit.FIELDS, map(int, fields), strict=True))
                assert label == "AUDIT" and m["alloc_search"] == m["searches"] == row["searches"] > 0
                poison.append(dict(case=job.label, engine=variant, injected=m["alloc_search"]))
        print(work.name, variant, "197 operaciones y contadores", flush=True)
        for mode in ("test", "run"):
            source = arena_source(data, mode)
            for case in ("log", "template"):
                prefix = work / "observed"
                for ext in (".log", ".tpl", ".out"):
                    prefix.with_suffix(ext).unlink(missing_ok=True)
                # Las grandes ordinarias se validan además en cada ronda medida.
                binary = folder / ("every" if case == "template" else "main")
                output = subprocess.check_output([binary, mode, case, prefix, source / "original.out"],
                                                 text=True, timeout=300, cwd=work / "Nexo.Regex")
                summary = run.check(output, mode, case, prefix, source)
                for key in ("ns", "mib_s", "mib_s_13"):
                    summary.pop(key, None)
                arena.append(dict(**summary, engine=variant, code=0))
        print(work.name, variant, "LangArena funcional", flush=True)
    reports.save(evidence / "visits.csv", visits)
    reports.save(evidence / "controls.csv", ordinary)
    write(evidence / "poison.json", poison)
    write(evidence / "arena.json", arena)
    if meta["revision"] == BASE:
        historical = work / "Nexo.Regex/bench/results/visits.csv"
        if historical.read_bytes() != (evidence / "visits.csv").read_bytes():
            print("Hay diferencias en los contadores. Revisar las reservas", flush=True)
        for row, old in zip(visits, reports.rows(historical), strict=True):
            assert all(str(v) == old[k] for k, v in row.items() if k != "alloc_total"), (row, old)
    read(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--only", choices=["build", "checks"])
    opts = parser.parse_args()
    work = opts.work.resolve()
    root = work / "Nexo.Regex"
    binary, tree = (work / "local.txt").read_text().splitlines()
    meta = json.loads((work / "evidence/sources.json").read_text())
    assert all(meta[k] == v for k, v in activate(work, Path(binary), Path(tree)).items())
    if opts.only != "checks":
        for variant in VARIANTS:
            build(work, variant, meta)
        files = [p.relative_to(work) for p in (work / "bin").rglob("*") if p.is_file()]
        write(work / "evidence/binaries.json", hashes(work, files))
    if opts.only != "build":
        functional(work, opts.data.resolve(), meta)


if __name__ == "__main__":
    main()
