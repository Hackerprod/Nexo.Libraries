"""Copias del desescape por tramos tras el descarte publicado de OwnedText."""
import argparse
import difflib
import os
from pathlib import Path
import re
import shutil
import subprocess

from common import (ADAPTER, BASE, CONTROL, DEST, HERE, INPUT, METER, PATCH, PY, RESULTS, REVISION, ROOT,
                    WORK, compiler, digest, files, fingerprint, git, parse, read, require, same_record,
                    save, scrub, setup, tree, utc)
from history import extract
from build import GEN, PROJECTS, normalize
from matrix import space
from verify import DOC, hash_record, stamp


from repair_sources import (REJECTED, PRIOR, PROPOSAL, APPROVAL, BUILD, OUT, HIST, TARGETS, LOCKS,
                            PATCHES, original, historical, original_text, changes, paths, variant_main,
                            Recorder, recheck_lock, patch_text, unify_locks, preflight)
DISCARD = "78bc34e93a79192547d88e94b24ab7a82880fe10"
TOOLS = ["repair_slices.py", "repair_slices.n.in", "repair_sources.py", "common.py", "history.py", "build.py",
         *("studies/" + p + ".diff" for lab in "LR" for p in PATCHES[lab])]
OLD = '                    edit column.Bytes.AppendText(span.Text(record));'


def variant_source(original):
    require(original.count(OLD) == 1, "Una sola rama de texto con escapes")
    return original.replace(OLD, (HERE / "repair_slices.n.in").read_text().rstrip())


def discarded():
    for key in ("docs/diagnostico-texto-migracion.md", "migration/evidence/owned/problem.json",
                "migration/evidence/owned/alias-B.json"):
        same_record((ROOT / key).read_text(), original_text(DISCARD, key), "Descarte previo")
    return DISCARD


def prepare(exe, label):
    root = exe.cwd
    main = root / "bench/main.n"
    if label in PATCHES:
        main.write_text(original_text(BASE, "bench/main.n"))
        for patch in PATCHES[label]:
            diff = (HERE / f"studies/{patch}.diff").read_bytes()
            changed = exe.run("patch", "-p1", "--batch", "--forward", "--fuzz=0", data=diff)
            require(b"fuzz" not in changed.lower(), "Parche aplicado con tolerancia")
        exe.nexo("fmt", "main.n", cwd=main.parent)
    same_record(digest(main.read_bytes()), variant_main(label), "Identidad del consumidor")
    locks = {}
    if label in "TF":
        target = root / "engine/csv.n"
        target.write_text(variant_source(target.read_text()))
        for p in LOCKS:
            old = {k: original_text(original(k), p).encode() for k in "AB"}
            locks[p] = recheck_lock(exe, (root / p).parent, old)
    return locks


def build(label):
    previous = discarded()
    before = preflight()
    revision = original(label)
    env, compiler_info = compiler(DEST)
    directory = BUILD / label
    require(not directory.exists(), "Conservar la extracción anterior")
    root = extract(revision, directory)
    out = directory / "out"
    out.mkdir()
    mixed = out / "mixed-build"
    env.update(NEXO_DATA_WORK=str(out), NEXO_DATA_RESULTS=str(directory / "reports"))
    rec = dict(label=label, before=before, source=revision, tree=tree(revision), compiler=compiler_info,
               tools=files(HERE, TOOLS), commands=[], approval=APPROVAL, previous=previous)
    exe = Recorder(root, env, rec["commands"])
    baseline = historical(label)["files"]
    require(digest((root / "bench/adapter.n.in").read_bytes()) == baseline["bench/adapter.n.in"], "Adaptador")
    try:
        rec["locks"] = prepare(exe, label)
        rec["product"] = files(root, paths(label))
        rec["changed"] = sorted(changes(files(root, baseline), baseline))
        rec["diff"] = patch_text(root, revision, rec["changed"])
        exe.nexo("fmt", ".", "--check")
        for name, args, expected in (("library", [], 21), ("example", ["--doc"], 1)):
            test = parse(exe.nexo("test", *args, "--json", keep=False))
            require(test["passed"] == expected and not test["failed"] and not test["errors"]
                    and not test["warnings"], name)
            rec[name+"_tests"] = test["passed"]
        docs = exe.nexo("doc", "--json", keep=False)
        same_record(normalize(parse(docs)), historical(label)["api"], "API")
        rec["docs"] = digest(docs)
        exe.run(PY, "-B", "bench/adapt.py", "--nexo-ref", env["NEXO_SRC_BASE"])
        unify_locks(exe, label, mixed, root, rec)
        rec["generated"] = files(mixed, GEN)
        rec["identity"] = read(mixed / "manifest.json")
        for name, path in PROJECTS.items():
            folder = directory / path
            trust = parse(exe.nexo("check", "--trust", "--json", cwd=folder, keep=False))
            costs = parse(exe.nexo("check", "--costs", "--json", cwd=folder, keep=False))
            require(not trust.get("errors") and not costs.get("errors"), name)
            rec.setdefault("trust", {})[name] = {r["name"]:[r["symbol"], r["effects"], r["promises"], r["why"]]
                                                 for r in trust["functions"]}
            rec.setdefault("costs", {})[name] = [[r["name"], r["allocates"], r["promises"], r["keeps"]]
                                                 for r in costs["functions"]]
        exe.nexo("build", "--no-hot", "bench", "-o", "../out/data-bench")
        rec["binaries"] = files(out, TARGETS.values())
        rec["after"] = preflight()
        same_record(files(HERE, TOOLS), rec["tools"], "Cambió el constructor")
        same_record(compiler(DEST)[1], compiler_info, "Compilador")
        same_record(files(root, paths(label)), rec["product"], "Fuentes de salida")
        check(label, rec)
    except BaseException:
        save(directory / "incomplete.json", rec)
        raise
    return rec


def check(label, rec, local=False):
    from study_verify import patched
    require(rec["previous"] == discarded(), "Descarte previo")
    src = original(label)
    known = historical(label)
    require(rec["label"] == label and rec["source"] == src and rec["tree"] == tree(src)
            and rec["approval"] == APPROVAL, "Procedencia de la variante")
    require(stamp(rec["before"]["at"]) < stamp(rec["after"]["at"]), "Cronología")
    for moment in ("before", "after"):
        require(0 < rec[moment]["bytes"] <= 8 * 2**30 and rec[moment]["free"] > 0, moment)
    same_record(rec["tools"], files(HERE, TOOLS), "Herramientas de construcción")
    same_record(rec["compiler"], known["compiler"], "Revisión y SHA de Nexo")
    expected = {p: known["files"][p] for p in paths(label)}
    expected["bench/main.n"] = variant_main(label)
    generated = dict(known["generated"])
    expected_failures = set()
    if label in "TF":
        expected["engine/csv.n"] = digest(variant_source(original_text(REJECTED, "engine/csv.n")).encode())
        keys = [*LOCKS, "adapter/nexo.lock"]
        same_record(sorted(rec["locks"]), sorted(keys), "Tres bloqueos")
        for name in keys:
            versions = rec["locks"][name]
            require(set(versions) == {"A","B"}, name)
            for tag in "AB":
                entry = versions[tag]
                before = historical(tag)["generated" if name.startswith("adapter/") else "files"][name]
                same_record(entry["before"], before, name)
                require(entry["after"] != before, "Huella sin actualizar")
                k = entry["index"]
                cmds = rec["commands"][k:k+3]
                same_record([c["cmd"] for c in cmds],
                            [["nexo","lock","--check"],["nexo","lock"],["nexo","lock","--check"]], name)
                require("su código ha cambiado" in cmds[0]["stdout"], "Causa del rechazo")
                same_record([c["status"] for c in cmds], [1,0,0], name)
                expected_failures.add(k)
            same_record(versions["A"]["after"], versions["B"]["after"], name)
            hash_record(versions["B"]["after"])
            (generated if name.startswith("adapter/") else expected)[name] = versions["B"]["after"]
        require(len(expected_failures) == 6, "Dos versiones anteriores por bloqueo")
        values = re.findall(r'^\+checksum = "sha256:([0-9a-f]{64})"$', rec["diff"], re.M)
        require(len(values) == 2 and len(set(values)) == 1, "Huellas de consumidor")
        for key in keys:
            name = "bench/nexo.lock" if key.startswith("adapter/") else key
            previous = original_text(REJECTED, name)
            if key.startswith("adapter/"):
                previous = previous.replace('path = ".."', 'path = "../../../Nexo.Data"')
            renewed = re.sub(r"sha256:[0-9a-f]{64}", "sha256:"+values[0], previous)
            same_record(digest(renewed.encode()), rec["locks"][key]["B"]["after"], key)
    else:
        require(not rec["locks"], label)
    changed = sorted(changes({p:known["files"][p] for p in paths(label)}, expected))
    same_record(rec["product"], expected, "Fuentes exactas")
    same_record(rec["changed"], changed, "Diferencias previstas")
    raw = {p:original_text(src, p).encode() for p in changed}
    same_record(patched(raw, rec["diff"].encode()), {p:expected[p] for p in changed}, "Parche íntegro")
    same_record(rec["generated"], generated, "Ficheros de M")
    same_record(rec["identity"], known["provenance"], "Procedencia de la integración")
    ident = rec["identity"]
    require((ident["reference"], ident["control"], ident["meter"], ident["adapter"]["sha256"],
             ident["patch"]["sha256"]) == (REVISION, CONTROL, METER, ADAPTER, PATCH), "Procedencia de M")
    same_record(rec["docs"], dict(bytes=23007, sha256=DOC), "Documentación de API")
    require((rec["library_tests"], rec["example_tests"]) == (21, 1), "Pruebas de Nexo")
    for key in PROJECTS:
        same_record(rec["trust"][key], known["projects"][key]["symbols"], key)
        if key != "bench" or label not in PATCHES:
            same_record(rec["costs"][key], known["projects"][key]["functions"], "Efectos en "+key)
    require(set(rec["binaries"]) == set(TARGETS.values()), "Ejecutables normales")
    for item in rec["binaries"].values():
        hash_record(item)
    for i, cmd in enumerate(rec["commands"]):
        require(cmd["status"] == int(i in expected_failures), cmd["cmd"])
    same_record([item["input"] for item in rec["commands"] if item["cmd"][0] == "patch"],
                [rec["tools"][f"studies/{k}.diff"] for k in PATCHES.get(label, ())], "Parches aplicados")
    if local:
        home = BUILD / label
        for root, key in [("Nexo.Data","product"), ("out","binaries"), ("out/mixed-build","generated")]:
            same_record(files(home/root, rec[key]), rec[key], root)


def load(label, root=OUT, local=False):
    rec = read(root / (label + ".json"))
    check(label, rec, local)
    return rec


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("labels", nargs="+", choices=list("ABRLTF"))
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    for label in args.labels:
        path = OUT / (label+".json")
        if args.check:
            load(label, args.check)
        elif path.exists():
            load(label, local=True)
        else:
            print("Preparando", label, utc(), flush=True)
            save(path, build(label))
        print("Fuentes comprobadas", label, flush=True)
