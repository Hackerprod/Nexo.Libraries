"""Controlador reproducible de LangArena."""
import argparse
import json
import os
import platform
import subprocess
from pathlib import Path

from corpora import CONFIG, ROOT, WORK, digest, prepare


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def environment(cpu):
    values = {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "cpu": next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")),
        "affinity": cpu,
        "nexo": command("nexo", "--version"),
        "compiler": command("gcc", "--version").splitlines()[0],
        "python": platform.python_version(),
        "flags": "nexo build --no-hot",
    }
    return values


def execute(args, cpu):
    # El lanzador aísla la marca de agua de memoria del generador.
    pin = ["taskset", "-c", str(cpu)] if cpu is not None else []
    result = subprocess.run([*pin, WORK / "measure", *args], cwd=ROOT,
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(result.stderr or f"Código de salida {result.returncode}")
    report = result.stderr.splitlines()
    if len(report) != 1 or not report[0].startswith("RSS_KiB "):
        raise RuntimeError(result.stderr)
    return result.stdout.strip(), int(report[0].split()[1])


def check(raw, mode, case, base, directory):
    config = CONFIG[mode]
    lines, warm, runs, expected = config[case]
    head, sep, fields = raw.partition("[")
    values = json.loads(sep + fields)
    ns, checksum, size, *extra = map(int, head.split())
    assert checksum == expected and ns > 0
    if case == "log":
        parts = config["counts"]
        assert values == parts * (warm + runs)
        selected = sum(parts)
        files = ["log"]
    else:
        assert values == [config["length"]] * (warm + runs)
        selected = 1 + 3 * lines
        assert extra == [config["hash"], selected]
        files = ["tpl", "out"]
    hashes = {}
    for suffix in files:
        data = base.with_suffix("." + suffix).read_bytes()
        assert data == (directory / ("original." + suffix)).read_bytes()
        hashes[suffix] = digest(data)
        assert hashes[suffix] == config["files"][suffix]
        if suffix != "out":
            assert len(data) == size
    result = dict(mode=mode, case=case, input_bytes=size, warmup=warm, runs=runs,
                  checksum=checksum, selected=selected, sha256=hashes, ns=ns,
                  mib_s=size * runs / (ns * 1e-9 * 2**20), values=values)
    if case == "log":
        result["mib_s_13"] = result["mib_s"] * 13
    else:
        result["djb2"] = extra[0]
    return result


def langarena(mode, cpu):
    directory = WORK / mode
    binary = WORK / "nexo-regex"
    subprocess.run(["nexo", "build", "--no-hot", "bench/main.n", "-o", binary], cwd=ROOT, check=True)
    prepare(mode, directory)
    rows = []
    for case in ["log", "template"]:
        base = directory / "observed"
        raw, rss = execute([binary, mode, case, base], cpu)
        row = check(raw, mode, case, base, directory)
        row.update(engine="nexo", rss_kib=rss)
        rows.append(row)
        print(f"{mode} {case} {row['warmup']} + {row['runs']} control {row['checksum']} "
              f"tiempo {row['ns']/1e9:.6f} s", flush=True)
    report = dict(environment=environment(cpu), samples=rows)
    (directory / "results.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["langarena"], default="langarena")
    parser.add_argument("--mode", choices=CONFIG, default="test")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    opts = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    subprocess.run(["gcc", "-O2", "bench/measure.c", "-o", WORK / "measure"], cwd=ROOT, check=True)
    langarena(opts.mode, opts.cpu)
