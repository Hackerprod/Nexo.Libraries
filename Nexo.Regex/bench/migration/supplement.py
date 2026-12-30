"""Ensayos suplementarios desde copias privadas, sin medir velocidades."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from corpora_extra import SIZES, family
from inventory import arena_source
from sources import HERE, NEW, VARIANTS, Log, activate, hashes, sha, write
import corpora


def standard(work, compiler, log):
    directory = work / "extra/standard"
    directory.mkdir(exist_ok=True, parents=True)
    for name, expr, code in [
        ("boundary", "s.IsBoundary(0)", "NX-E1402"),
        ("scalar", "text.ScalarAt(s, 0)", "NX-E0101"),
        ("byte", "s.IndexOfByte(97, 0, 2)", "NX-E1402"),
        ("compact", "s.Compact()", "NX-E1402"),
        ("hidden", "s.FindByte(97, 0)", "NX-E1402"),
        ("method", "s.ScalarAt(0)", "NX-E1402"),
        ("arity", 's.IndexOf("a", 1)', "NX-E0111"),
        ("slice", 's.SliceBytes(0, 1).Or("")', "NX-E0412"),
        ("allocation", "s.Compact()", "NX-E0412" if compiler == NEW else "NX-E1402"),
    ]:
        text = 'use std.text; fn Main() { let s = "a"; Print(' + expr + '); }\n'
        if name in ("slice", "allocation"):
            text = 'fn Cut(s: view String) -> String with no_alloc { return ' + expr + '; }\n'
        (directory / (name + ".n")).write_text(text)
        want = int(compiler != NEW or name not in ("boundary", "scalar", "byte", "compact"))
        result = log.run("nexo", "check", name + ".n", cwd=directory, want=want)
        assert not want or code in result
    if compiler == NEW:
        shutil.copyfile(HERE / "standard.n.in", directory / "standard.n")
        costs = json.loads(log.run("nexo", "check", "standard.n", "--costs", "--json", cwd=directory))
        bound = [f for f in costs["functions"] if f["name"] in ("Boundary", "Point", "Lookup")]
        assert len(bound) == 3
        for f in bound:
            assert f["allocates"] == "never" and f["certainty"] == "verified"
            assert set(f["promises"]) == {"no_alloc", "no_io", "no_block", "no_suspend"}
        assert log.run("nexo", "run", "--no-hot", "standard.n", cwd=directory) == "consultas 16335\n"
        log.run("nexo", "build", "--no-hot", "standard.n", "-o", "standard", cwd=directory)
        assert log.run("./standard", "all", cwd=directory) == "consultas 278784\n"
    return hashes(directory, [f.name for f in directory.iterdir() if f.is_file()])


def lang_reference(folder):
    doc = (folder / "original.log").read_text()
    source = (folder / "original.tpl").read_text()
    digest = hashlib.sha256()
    counts = []
    for i, p in enumerate(corpora.PATTERNS):
        size = 0
        for match in re.finditer(p, source if i == 13 else doc, re.ASCII):
            row = [i, *match.span()]
            if i == 13:
                row.extend(match.span(1))
            digest.update((" ".join(map(str, row)) + "\n").encode())
            size += 1
        counts.append(size)
    return dict(counts=counts, sha256=digest.hexdigest())


def prepare(work):
    evidence = work / "evidence"
    meta = json.loads((evidence / "sources.json").read_text())
    binary, compiler = map(Path, (work / "local.txt").read_text().splitlines())
    assert all(meta[k] == v for k, v in activate(work, binary, compiler).items())
    root = work / "Nexo.Regex"
    log = Log(root, evidence, "supplement-build")
    info = {"standard": standard(work, meta["compiler"], log)}
    temp = work / "extra"
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "re2"], text=True).split()
    subprocess.run(["g++", "-O3", "-std=c++17", HERE / "offsets.cc", *flags,
                    "-o", temp / "oracle"], check=True)
    info["oracle"] = sha(temp / "oracle")
    api = (root / "tests/api.n").read_text()
    failure = api[api.index("fn Failure"):api.index("fn Group")]
    probe = (root / "tests/probe.n").read_text()
    references = {mode: lang_reference(arena_source(work.parent / "data", mode)) for mode in corpora.CONFIG}
    for variant in VARIANTS:
        local = (work if variant == "nexo" else work / "general") / "Nexo.Regex"
        folder = temp / variant
        folder.mkdir(exist_ok=True)
        for name in ("regex.n", "engine.n", "nexo.toml"):
            shutil.copyfile(local / name, folder / name)
        shutil.copytree(local / "engine", folder / "engine", dirs_exist_ok=True)
        files = meta["files" if variant == "nexo" else "general"]
        assert all(sha(folder / name) == files[name] for name in ["regex.n", "engine.n", "nexo.toml",
                   *[str(f.relative_to(folder)) for f in (folder / "engine").glob("*.n")]])
        for name, start in (("offsets", probe[:probe.index("fn Probe")] + failure),
                            ("unicode", api[:api.index("fn Pattern")] + "use std.atomic;\n" + failure),
                            ("lang-ranges", "")):
            (folder / (name + ".n")).write_text(start + (HERE / (name + ".n.in")).read_text())
            log.run("nexo", "build", "--no-hot", name + ".n", "-o", name, cwd=folder)
        (folder / "regex.n").write_text((local / "regex.n").read_text() + "\n" +
                                         (HERE / "thresholds.n.in").read_text())
        log.run("nexo", "build", "--no-hot", "-o", "thresholds", cwd=folder)
        result = log.run("./thresholds", cwd=folder, keep=variant + "-thresholds.txt")
        assert len(re.findall(r"^umbral ", result, re.M)) == 50
        assert len(re.findall(r"^límites ", result, re.M)) == 22
        assert len(re.findall(r"^extremo ", result, re.M)) == 66
        log.run("./unicode", cwd=folder, keep=variant + "-unicode.txt")
        for mode, expected in references.items():
            data = arena_source(work.parent / "data", mode)
            out = folder / "spans"
            log.run(folder / "lang-ranges", os.path.relpath(data, root), out)
            assert sha(out) == expected["sha256"]
            out.unlink()
        info[variant] = hashes(folder, ["offsets", "unicode", "thresholds", "lang-ranges", "regex.n"])
        print(work.name, variant, "umbrales, 1 112 064 escalares, cierres y rangos", flush=True)
    info["langarena"] = references
    write(evidence / "supplement.json", info)


def batch(program, data, count):
    proc = subprocess.run([program], input=data, capture_output=True, timeout=180)
    if proc.returncode:
        raise RuntimeError((program.name, proc.returncode, proc.stderr[:400], proc.stdout[-300:]))
    output = [json.loads(line) for line in proc.stdout.splitlines()]
    assert len(output) == count
    return output


def stream(work, names):
    output = work / "evidence"
    temp = work / "extra"
    active = json.loads((output / "supplement.json").read_text())
    assert sha(temp / "oracle") == active["oracle"]
    assert all(sha(temp / v / "offsets") == active[v]["offsets"] for v in VARIANTS)
    for key in names:
        inputs = hashlib.sha256()
        answers = hashlib.sha256()
        status = Counter()
        checked = good = bad = 0
        for jobs in itertools.batched(family(key), 1024):
            raw = "".join(f"{p.encode().hex()}\t{s.encode().hex()}\t{flag}\n"
                          for p, s, flag in jobs).encode()
            inputs.update(raw)
            reference = batch(temp / "oracle", raw, len(jobs)) if key not in ("mixed", "operators") else None
            values = {v: batch(temp / v / "offsets", raw, len(jobs)) for v in VARIANTS}
            for i, (pattern, doc, flag) in enumerate(jobs):
                checked += 1
                result = values["nexo"][i]
                valid = values["general"][i] == result
                if reference is not None:
                    good += len(doc) + 1
                    bad += len(doc.encode()) - len(doc)
                    valid &= result == reference[i]
                    if key == "literals":
                        valid &= result[0] is True
                elif key == "operators":
                    valid &= result == ["Code.Unsupported", "Source.Pattern", flag, -1,
                                       list("Operación de conjuntos no disponible".encode())]
                else:
                    valid &= (len(result) == 1 and 0 <= result[0] <= 32) or (
                        len(result) == 5 and result[1] == "Source.Pattern" and
                        0 <= result[2] <= len(pattern.encode()) and bool(result[4]))
                if not valid:
                    failure = dict(family=key, index=checked-1, pattern=pattern, text=doc, flag=flag,
                                   nexo=result, general=values["general"][i],
                                   re2=reference[i] if reference is not None else None)
                    write(output / ("difference-" + key + ".json"), failure)
                    raise ValueError(failure)
                status[result[0] if isinstance(result[0], str) else "ok"] += 1
                answers.update((json.dumps(result, separators=(",", ":")) + "\n").encode())
        assert checked == SIZES[key]
        write(output / ("extra-" + key + ".json"),
              dict(family=key, rows=checked, boundaries=good, inner=bad, status=status,
                   inputs=inputs.hexdigest(), answers=answers.hexdigest()))
        print(work.name, key, checked, good, bad, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--only", choices=["prepare", "stream"])
    p.add_argument("--family", choices=SIZES, nargs="+")
    args = p.parse_args()
    if args.only != "stream":
        prepare(args.work.resolve())
    if args.only != "prepare":
        stream(args.work.resolve(), args.family or SIZES)
