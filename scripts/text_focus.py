"""Diagnóstico de lectura en la base y las tres candidatas."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from text_measure import ALLOCATOR, ROOT, check, digest, quartiles, throttles, verify
from text_process import execute
from text_probe import inject
from text_summary import save

PREVIOUS = "7d2b934e4725c2ea92910bd075c66b9f21878e116495a4d542d28ef7d468650a"
SECOND = "dadac9ca9af3926b51a0c38f71fcf2f1c384f567dd43cb59e074d4038fb333e9"
VERSIONS = ("base", "previous", "second", "candidate")


def previous(ui, dest):
    """Revertir únicamente la búsqueda inicial en una copia y exigir el bloqueo anterior."""
    shutil.copytree(ui, dest)
    path = dest / "selector/parser.n"
    source = path.read_text()
    for before, after in [
        ('use std.text;\n\nconst nul: String = comptime text.FromBytes([0]).Or("");\n', ''),
        ('    let end = s.IndexOf(nul).Or(s.ByteLen());', '''    var end = 0;
    while end < s.ByteLen() and s.ByteAt(end) != 0 {
        end += 1;
    }'''),
    ]:
        check(source.count(before) == 1, "Revisar la primera variante")
        source = source.replace(before, after)
    path.write_text(source)


def observe(src):
    probes = [
        ("Index", r"nx_str\* l0,nx_i64 l1", 'fprintf(stderr, "I %lld %lld\\n", (long long)nx_str_n(l0), (long long)l1);'),
        ("ReadName_Free", r"nx_str\* l0,nx_i64\* l1,.*", 'if (nx_str_n(l0)==262144) fprintf(stderr,"N %lld\\n",(long long)*l1);'),
        ("String_SliceBytes", r"nx_str\* l0,nx_i64 l1,nx_i64 l2",
         'if (nx_str_n(l0)==262144) fprintf(stderr,"S %lld %lld\\n",(long long)l1,(long long)l2);'),
        ("String_Concat", r"nx_str\* l0,nx_str\* l1",
         'if (nx_str_n(l1)==262144) fprintf(stderr,"C %lld\\n",(long long)nx_str_n(l0));'),
    ]
    for name, args, effect in probes:
        src = inject(src, rf"^static .* f[0-9]+_{name}\({args}\)\{{", lambda match: match + " " + effect)
    return src


def prepare(root, bench):
    root.mkdir()
    shutil.copyfile(ROOT / "tests/textfocus.n", root / "controller.n")
    second = root / "second-ui"
    shutil.copytree(bench / "candidate-ui", second)
    # El parche solo deshace los cambios de la tercera candidata.
    subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1",
                    "-i", ROOT / "scripts/text_second.patch"], cwd=second, check=True)
    previous(second, root / "previous-ui")
    paths = [Path("controller.n")]
    traces = {}
    for version in VERSIONS:
        directory = root / version
        directory.mkdir()
        earlier = {"previous": PREVIOUS, "second": SECOND}
        ui = (root if version in earlier else bench) / (version + "-ui")
        checksum = earlier.get(version) or (bench/version/"nexo.lock").read_text().split("sha256:")[1][:64]
        shutil.copyfile(root / "controller.n", directory / "main.n")
        (directory / "nexo.toml").write_text('[package]\nname = "focus"\nversion = "0.1.0"\nroot = "main.n"\n\n'
                                            '[dependencies]\nui = { path = ' + json.dumps(os.path.relpath(ui, directory)) + ' }\n')
        subprocess.run(["nexo", "lock"], cwd=directory, check=True)
        check(f'sha256:{checksum}"' in (directory / "nexo.lock").read_text(), f"Revisar la copia de {version}")
        subprocess.run(["nexo", "build", "--no-hot", "-o", "normal"], cwd=directory, check=True)
        subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "-o", "consumer.c"], cwd=directory, check=True)
        (directory / "observed.c").write_text(observe((directory / "consumer.c").read_text()))
        subprocess.run(["gcc", "-std=gnu11", "-O2", "-fno-strict-aliasing", "-ffp-contract=off", "-pthread",
                        "observed.c", "-lm", "-ldl", "-o", "observed"], cwd=directory, check=True)
        paths.extend(Path(version) / file for file in ("main.n", "nexo.lock", "consumer.c", "observed.c", "normal", "observed"))
        log = directory / "trace.txt"
        with log.open("wb") as err:
            output, process = execute(bench, directory, ["./observed", "inspect"], err)
        traces[version] = dict(process, rows=output)
        events = log.read_text().splitlines()
        indexes = [row for row in events if row.startswith("I ")]
        expected = ["I 262144 262144", "I 1 1", *[f"I {(mib << 20) + 2} 1" for mib in [1, 2, 4]]]
        check(indexes == expected * 2, f"{version}, índices inesperados {indexes}")
        check(sum(row.startswith("N ") for row in events) == 3, f"{version}, revisar el recorrido léxico")
        print(version, checksum, events, flush=True)
    (root / "traces.json").write_text(json.dumps(traces, indent=1))
    (root / "files.json").write_text(json.dumps({str(p): digest(root/p) for p in paths}, indent=1))


def study(root, bench, mode, summarize):
    path = root / f"focus-{mode}.jsonl"
    count = 12 if mode == "build" else 4
    if not summarize:
        args = ["./normal", mode] if mode == "build" else ["nexo", "run", "--no-hot", "main.n", "--", mode]
        with path.open("x") as log:
            for pair in range(-2, count):
                for version in VERSIONS if pair % 2 == 0 else VERSIONS[::-1]:
                    before = throttles()
                    out, proc = execute(bench, root / version, args, None)
                    sample = dict(pair=pair, version=version, mode=mode, throttled=throttles() - before,
                                  rows=out, **proc)
                    log.write(json.dumps(sample, separators=(",", ":")) + "\n")
                    log.flush()
    data = [json.loads(line) for line in path.read_text().splitlines()]
    expected = [(p, v) for p in range(-2, count) for v in (VERSIONS if p % 2 == 0 else VERSIONS[::-1])]
    check([(s["pair"], s["version"]) for s in data] == expected, "Faltan muestras del diagnóstico")
    layout = [row.split()[:-1] for row in data[0]["rows"]]
    check(len(layout) == 18 and all([row.split()[:-1] for row in s["rows"]] == layout for s in data),
          "Salidas del diagnóstico distintas")
    rows = []
    for index, (_, name, size, visible, fields, repeats) in enumerate(layout):
        times = {(s["pair"], s["version"]): int(s["rows"][index].split()[-1]) for s in data if s["pair"] >= 0}
        row = dict(name=name, size=size, visible=visible, fields=fields, repeats=repeats)
        for v in VERSIONS:
            sample = [times[i, v] / 1e6 for i in range(count)]
            row[v+"_q1"], row[v+"_median"], row[v+"_q3"] = quartiles(sample)
        for v in VERSIONS[:-1]:
            ratios = [times[i, "candidate"]/times[i, v] for i in range(count)]
            row["vs_"+v] = quartiles(ratios)[1]
            row["first_"+v] = quartiles(ratios[1::2])[1]
            row["last_"+v] = quartiles(ratios[::2])[1]
        rows.append(row)
    save(root, f"focus-{mode}", rows)
    print(mode, len(rows), "cargas", sum(s["throttled"] for s in data if s["pair"] >= 0), "periodos limitados")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "timing", "summary"))
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()
    os.environ.update(ALLOCATOR, LC_ALL="C")
    os.sched_setaffinity(0, {args.cpu})
    bench, root = args.benchmark.resolve(), args.dest.resolve()
    verify(bench)
    if args.phase == "prepare":
        prepare(root, bench)
    else:
        for file, expected in json.loads((root / "files.json").read_text()).items():
            check(digest(root/file) == expected, f"Cambió {file}")
        for mode in ("build", "run"):
            study(root, bench, mode, args.phase == "summary")
