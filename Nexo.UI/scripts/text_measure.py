"""Comparación de memoria y coste con la etapa 10. Ejecutar en Linux."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import tarfile

from text_counts import COLUMNS, instrument_counts
from text_loads import generate, loads, reference
from text_process import control, execute
from text_summary import report
from ui_paths import LocalHistory, aether_path

ROOT = Path(__file__).resolve().parents[1]
REV = "9f4922c6aee82333dde27c1e95512641d2f77a2a"
BASE_TREE = "3a47f2829a7ada91fc202fc86a4c47508dbb0455"
NEXO = "bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd"
ALLOCATOR = {"MALLOC_MMAP_THRESHOLD_": "4096", "MALLOC_TRIM_THRESHOLD_": "8192", "MALLOC_ARENA_MAX": "1"}
VERSIONS = ("base", "candidate", "material")
CPU_STAT = Path("/sys/fs/cgroup/cpu.stat")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 18), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def prepare_base(dest, source=ROOT):
    """Extrae en una carpeta vacía la etapa 10, publicada antes del traslado."""
    history = LocalHistory(source, REV, BASE_TREE)
    check(not any(dest.iterdir()), f"El destino debe estar vacío ({dest})")
    expected = history.read("ls-tree", "-rz", "--name-only", "--full-tree", REV).split(b"\0")
    names = {os.fsdecode(name) for name in expected if name}
    archive = history.read("archive", "--format=tar", REV)
    try:
        with tarfile.open(fileobj=BytesIO(archive), mode="r:") as tar:
            files = [entry for entry in tar if not entry.isdir()]
            check(len(files) == len(names) == 117 and {f.name for f in files} == names
                  and all(f.isfile() for f in files), f"{history.required} Tar incompleto o alterado.")
            for entry in files:
                path = dest / entry.name
                path.parent.mkdir(parents=True, exist_ok=True)
                data = tar.extractfile(entry).read()
                check(data == history.read("cat-file", "blob", f"{REV}:{entry.name}"),
                      f"{history.required} Revisar {entry.name}.")
                path.write_bytes(data)
                if entry.mode & 0o100:
                    path.chmod(path.stat().st_mode | 0o100)
    except tarfile.TarError as exc:
        raise ValueError(f"{history.required} Tar vacío o inválido.") from exc
    for name in ("ui.n", "nexo.toml", "tests/nexo.lock"):
        data = (dest / name).read_bytes()
        check(data and data == history.read("cat-file", "blob", f"{REV}:{name}"),
              f"{history.required} Revisar {name}.")


def build(root, aether):
    root.mkdir(parents=True)
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", ROOT / "tests/textmeasure.cpp",
                    "-o", root / "launch"], check=True)
    control(root)
    generate(root, aether)
    for version in VERSIONS[:2]:
        ui = root / (version + "-ui")
        ui.mkdir()
        if version == "base":
            prepare_base(ui)
        else:
            for src in [ROOT / "nexo.toml", *ROOT.rglob("*.n")]:
                path = src.relative_to(ROOT)
                if path.parts[0] != "tests":
                    (ui / path).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, ui / path)
        directory = root / version
        directory.mkdir()
        shutil.copyfile(ROOT / "tests/textmeasure.n", directory / "main.n")
        (directory / "nexo.toml").write_text('[package]\nname = "cost"\nversion = "0.1.0"\nroot = "main.n"\n\n'
                                            '[dependencies]\nui = { path = "../' + ui.name + '" }\n')
        subprocess.run(["nexo", "lock"], cwd=directory, check=True)
        lock = (ui if version == "base" else ROOT) / "tests/nexo.lock"
        check((directory / "nexo.lock").read_text().split("checksum = ")[1] == lock.read_text().split("checksum = ")[1],
              f"Revisar bloqueo de {version}")
        subprocess.run(["nexo", "build", "--no-hot", "-o", "normal"], cwd=directory, check=True)
        subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "-o", "consumer.c"], cwd=directory, check=True)
        counted = directory / "counted.c"
        counted.write_text(instrument_counts((directory / "consumer.c").read_text()))
        subprocess.run(["gcc", "-std=gnu11", "-O2", "-fno-strict-aliasing", "-ffp-contract=off",
                        "-pthread", "counted.c", "-lm", "-ldl", "-o", "counted"], cwd=directory, check=True)
    paths = [Path(version) / name for version in VERSIONS[:2]
             for name in ("normal", "consumer.c", "counted.c", "counted", "main.n", "nexo.lock")]
    paths += [Path("jobs.json"), Path("inputs.sha256"), Path("launch"), Path("control.json")]
    check(digest(root / "jobs.json") == "29372e6bc6f89e2435c5bd1e2665b66db40e925ad7fcce1e9e7f979b909b3b19",
          "Cambió la selección de 188 cargas")
    check(digest(root / "inputs.sha256") == "9e52cfc82488521e91b22220fee551cce6e2e77f2a42487b594594c090cf969a",
          "Cambiaron las entradas de la comparación")
    (root / "files.json").write_text(json.dumps({str(p): digest(root/p) for p in paths}, indent=1))


def verify(root):
    check(digest(shutil.which("nexo")) == NEXO, "Revisar la versión del compilador")
    for path, sha in json.loads((root / "files.json").read_text()).items():
        check(digest(root / path) == sha, f"Cambió {path}")
    check(digest(ROOT / "tests/textmeasure.n") == digest(root / "candidate/main.n"), "Cambió el controlador")
    return loads(root)


def command(mode, version, pause, slot):
    args = ["nexo", "run", "--no-hot", "main.n", "--"] if mode == "run" else ["./counted" if mode == "counts" else "./normal"]
    return [*args, f"../batch{slot}.txt", version, "pause" if pause else "go"]


def resident(pid):
    folder = Path("/proc") / str(pid)
    status = {}
    for line in (folder / "status").read_text().splitlines():
        if line.startswith(("VmData:", "VmSize:", "VmRSS:")):
            key, amount, unit = line.split()
            check(unit == "kB", line)
            status[key[:-1]] = int(amount)
    check(len(status) == 3, f"Faltan medidas de {pid}")
    spans = []
    for line in (folder / "maps").read_text().splitlines():
        addr, perms, *_ = line.split()
        begin, end = [int(i, 16) for i in addr.split("-")]
        if perms.startswith("---") and end - begin > 32 << 30:
            spans.append(line)
    status["spans"] = spans
    return status


def throttles():
    if CPU_STAT.is_file():
        return int(dict(line.split() for line in CPU_STAT.read_text().splitlines())["nr_throttled"])
    return 0


def run(root, mode, version, cases, pause=False, slot=""):
    directory = root / ("base" if version == "material" else version)
    (root / f"batch{slot}.txt").write_text("".join(job.row(reps) for job, reps in cases))
    limit = throttles()
    errors = root / ("stderr" + slot)
    with errors.open("wb") as err:
        output, process = execute(root, directory, command(mode, version, pause, slot), err, resident if pause else None)
    limited = throttles() - limit
    log = errors.read_text()
    check(not pause or len(process["snapshots"]) == 5, f"Faltan pausas en {mode} {version}")
    check(len(output) == len(cases), f"Salida incompleta {output[-3:]}")
    stats = []
    if mode == "counts":
        for line in log.splitlines():
            stats.append(dict(zip(COLUMNS, map(int, line.split()), strict=True)))
        check(len(stats) == 4 * len(cases), f"Contadores omitidos {version}")
    else:
        check(not log, f"Error de {mode} {log[-500:]}")
    rows = []
    for i, (line, (job, reps)) in enumerate(zip(output, cases, strict=True)):
        mark, name, repeats, count, size, content, prep, read, release = line.split()
        check(mark == "R" and name == job.name and int(repeats) == reps, line)
        check(job.fields == int(count), f"{job.name} esperaba {job.fields}, recibió {line}")
        row = dict(name=name, repeats=reps, fields=int(count), size=int(size), content=content,
                   prep=int(prep), read=int(read), release=int(release))
        if stats:
            phases = stats[i*4:i*4+4]
            live = count = 0
            for phase, s in enumerate(phases, 1):
                live += s["requested"] - s["gone"]
                count += s["born"] - s["freed"]
                check((s["phase"], s["live"], s["count"]) == (phase, live, count), f"{name} balance {s}")
                check(0 <= live <= s["peak"] and 0 <= count <= s["count_peak"], f"{name} pico {s}")
            check(live == count == 0, f"{name} quedan reservas tras soltar la salida {phases}")
            row["phases"] = phases
        rows.append(row)
    return dict(mode=mode, version=version, throttled=limited, rows=rows, **process)


def record(log, sample, answers):
    for row in sample["rows"]:
        result = [row[k] for k in ("fields", "size", "content")]
        expected = answers.setdefault(row["name"], result)
        check(result == expected, f"{sample['mode']} {sample['version']} {row['name']} {result} != {expected}")
    log.write(json.dumps(sample, separators=(",", ":")) + "\n")
    log.flush()


def counts(root, jobs):
    answers = {}
    with (root / "counts.jsonl").open("w") as log:
        for version in VERSIONS:
            sample = run(root, "counts", version, [(j, 1) for j in jobs])
            record(log, sample, answers)
            print(version, len(sample["rows"]), "cargas instrumentadas", flush=True)
    (root / "answers.json").write_text(json.dumps(answers, indent=1))


def compare_counts(root, jobs):
    reports = [json.loads(line) for line in (root / "counts.jsonl").read_text().splitlines()]
    check([r["version"] for r in reports] == list(VERSIONS), "Falta una versión instrumentada")
    check(all(len(r["rows"]) == len(jobs) for r in reports), "Faltan cargas")
    for i, j in enumerate(jobs):
        a, b, control = [r["rows"][i] for r in reports]
        check(a["name"] == b["name"] == control["name"] == j.name, "Cargas desordenadas")
        old, new, wanted = [r["phases"][1]["written"] for r in (a, b, control)]
        if j.name.startswith("nul-block"):
            # La base copia además el prefijo entero antes de analizarlo.
            check(new == 24 and old == 26 and wanted == 50, j.name)
        else:
            check(new == wanted, f"{j.name} la candidata escribe {new}, el control {wanted}")
        if not j.material:
            check(new == old, f"{j.name} añade una copia en la lectura")
        live = b["phases"][2]["live"]
        if j.shape in ("cut", "reduced"):
            large = j.operation in {"hold", "manual"} or j.operation == "append" and j.shape == "reduced"
            expected = (j.size + 24) * (8 if j.shape == "cut" else 4) if large else 24 * j.fields
            check(live == expected, f"{j.name} {live} != {expected}")
        if j.name.startswith("reuse-"):
            check(live == j.size and new == 0, f"{j.name} respaldo duplicado")
        if j.name.startswith("repeat-"):
            check(live == new == j.size * j.count, f"{j.name} número de copias incorrecto")
        if j.name.startswith(("block-", "split-", "late-")) and j.name.split("-")[1] in {"1024", "2048", "4096"}:
            width = int(j.name.split("-")[2])
            check(live == (width * j.fields if width > 23 else 0), f"{j.name} conserva {live}")
    print("Reservas verificadas en", len(jobs), "cargas", flush=True)


def measurements(root, jobs, mode):
    """Primera pasada de todas las entradas, incluida la comprobación sin instrumentar."""
    answers = json.loads((root / "answers.json").read_text())
    with (root / f"matrix-{mode}.jsonl").open("w") as log:
        for version in VERSIONS[:2]:
            for i in range(0, len(jobs), 20):
                group = [(j, 1) for j in jobs[i:i+20]]
                result = run(root, mode, version, group)
                record(log, result, answers)
                print(mode, version, i + len(group), "cargas", flush=True)


def memory_jobs(jobs):
    return [j for j in jobs if j.shape in ("cut", "reduced", "nul") or j.name.startswith(("reuse-", "repeat-"))
                or j.name in ("small-1024k", "large-1024k", "block-4096-24-comment", "split-4096-24", "documents")]


def observe_pair(root, selected, mode, step, cpu):
    os.sched_setaffinity(0, {cpu})
    answers = json.loads((root / "answers.json").read_text())
    output = root / f"pair-{mode}-{step}.jsonl"
    with output.open("w") as log:
        for i, job in enumerate(selected):
            order = VERSIONS[:2] if (i + step) % 2 == 0 else VERSIONS[1::-1]
            for version in order:
                sample = run(root, mode, version, [(job, 1)], True, f"-{mode}-{step}")
                record(log, dict(pair=step, **sample), answers)
            if (i + 1) % 10 == 0 or i + 1 == len(selected):
                print(mode, "memoria", step + 1, "CPU", cpu, i + 1, "/", len(selected), flush=True)
    return output


def memory(root, jobs, mode, cpus):
    """Una ronda de parejas por CPU, sin compartir archivos de trabajo."""
    selected = memory_jobs(jobs)
    check(len(cpus) in (1, 3) and len(set(cpus)) == len(cpus), "Indicar una o tres CPU distintas")
    with ProcessPoolExecutor(max_workers=len(cpus)) as workers:
        results = [workers.submit(observe_pair, root, selected, mode, step, cpus[step % len(cpus)])
                   for step in range(3)]
        with (root / f"memory-{mode}.jsonl").open("wb") as log:
            for result in results:
                log.write(result.result().read_bytes())


def timed(root, jobs, mode, again, subset):
    """Mismas tandas por pareja. Se cambia el orden de las tres variantes."""
    answers = json.loads((root / "answers.json").read_text())
    selected = [(j, getattr(j, mode) * (2 if again else 1)) for j in jobs
                if getattr(j, mode) and (not subset or j.name in subset)]
    check(selected and (not subset or len(selected) == len(subset)), "Selección de tiempos inválida")
    pairs = (12 if mode == "build" else 4) * (2 if again else 1)
    path = root / f"{'repeat' if again else 'timing'}-{mode}.jsonl"
    with path.open("x") as log:
        for step in range(-2, pairs):
            order = ("base", "material", "candidate") if step % 2 == 0 else ("candidate", "material", "base")
            # Las cargas con el mismo número de repeticiones siguen el mismo
            # orden dentro de una pareja. Calentamientos -2 y -1 registrados.
            for version in order:
                sample = run(root, mode, version, selected)
                record(log, dict(pair=step, **sample), answers)
                print(mode, "repetición" if again else "serie", step, version, round(sample["wall"]/1e9, 3),
                      "s, periodos limitados", sample["throttled"], flush=True)


def quartiles(values):
    return statistics.quantiles(values, method="inclusive")


def summary(root, jobs, mode, again):
    path = root / f"{'repeat' if again else 'timing'}-{mode}.jsonl"
    samples = [json.loads(line) for line in path.read_text().splitlines()]
    pairs = (12 if mode == "build" else 4) * (2 if again else 1)
    names = [row["name"] for row in samples[0]["rows"]]
    counters = Counter((sample["pair"], sample["version"]) for sample in samples)
    expected = Counter((pair, version) for pair in range(-2, pairs) for version in VERSIONS)
    check(counters == expected, f"Serie de tiempos incompleta {path}")
    check(all([row["name"] for row in s["rows"]] == names for s in samples), "Cargas distintas entre parejas")
    limited = sum(s["throttled"] for s in samples if s["pair"] >= 0)
    if limited:
        print(f"Se registraron {limited} periodos con cuota limitada en el grupo")
    table = []
    print(f"{mode}, {pairs} parejas, tiempos por tanda en ms. Cocientes de la candidata frente a la base y al control.")
    for i, name in enumerate(names):
        control = reference(next(j for j in jobs if j.name == name), mode)
        check(len({s["rows"][i]["repeats"] for s in samples}) == 1, f"Cambian los tamaños en {name}")
        row = dict(name=name, reference=control, repeats=samples[0]["rows"][i]["repeats"])
        entries = {(s["pair"], s["version"]): s["rows"][i]["read"]/1e6 for s in samples if s["pair"] >= 0}
        for version in VERSIONS:
            row[version] = quartiles([entries[p, version] for p in range(pairs)])
        for version in ("base", "material"):
            ratios = [entries[p, "candidate"] / entries[p, version] for p in range(pairs)]
            row["vs_" + version] = dict(quartiles=quartiles(ratios), first=statistics.median(ratios[1::2]),
                                        last=statistics.median(ratios[::2]), slower=sum(x > 1 for x in ratios))
        ref = row["vs_" + control]
        print(f"{name:24s} {row['base'][1]:8.3f} {row['candidate'][1]:8.3f} {row['material'][1]:8.3f} "
              f"{row['vs_base']['quartiles'][1]:.4f} {row['vs_material']['quartiles'][1]:.4f} "
              f"por orden {ref['first']:.4f} {ref['last']:.4f}, {ref['slower']}/{pairs}")
        table.append(row)
    path.with_suffix(".summary.json").write_text(json.dumps(table, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "counts", "matrix", "memory", "timing", "repeat", "summary", "all"))
    parser.add_argument("dest", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--memory-cpus", type=int, nargs="+", help="una CPU o tres distintas para las pausas")
    parser.add_argument("--mode", choices=("build", "run", "both"), default="both")
    parser.add_argument("--only", nargs="+", help="cargas para repetir de forma aislada")
    args = parser.parse_args()
    root = args.dest.resolve()
    aether = aether_path()
    os.environ.update(ALLOCATOR, LC_ALL="C")
    os.sched_setaffinity(0, {args.cpu})
    check(digest(shutil.which("nexo")) == NEXO, "Revisar la versión del compilador")
    check(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=aether).decode().strip()
          == "8e40bce9006dee8a6cf98426c47b456ecbc02c25", "Revisar la versión de AetherUI")
    if args.phase in ("prepare", "all"):
        build(root, aether)
    settings = {"cpu": args.cpu, "platform": platform.platform(), "libc": list(platform.libc_ver()),
                "quota": Path("/sys/fs/cgroup/cpu.max").read_text().strip(), "env": ALLOCATOR,
                "gcc": subprocess.check_output(["gcc", "--version"]).decode().splitlines()[0],
                "nexo": NEXO, "base": REV}
    environment = root / "environment.json"
    if args.phase == "prepare" or not environment.is_file():
        environment.write_text(json.dumps(settings, indent=1))
    else:
        check(json.loads(environment.read_text()) == settings, "Cambió el entorno respecto a la preparación")
    jobs = verify(root)
    if args.phase in ("counts", "all"):
        counts(root, jobs)
    if args.phase == "prepare":
        return
    compare_counts(root, jobs)
    for mode in ("build", "run") if args.mode == "both" else (args.mode,):
        if args.phase in ("matrix", "all"):
            measurements(root, jobs, mode)
        if args.phase in ("memory", "all"):
            memory(root, jobs, mode, args.memory_cpus or [args.cpu])
        for again, phase in enumerate(("timing", "repeat")):
            if args.phase in (phase, "all"):
                timed(root, jobs, mode, again, args.only)
            if args.phase in (phase, "all", "summary") and (root / f"{phase}-{mode}.jsonl").exists():
                summary(root, jobs, mode, again)
    if args.phase in ("summary", "all"):
        report(root, jobs, {j.name for j in memory_jobs(jobs)})


if __name__ == "__main__":
    main()
