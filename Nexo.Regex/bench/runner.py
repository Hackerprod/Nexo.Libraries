"""Lotes seriados. Varios trabajadores quedan a la espera, solo se activa uno a la vez."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import select
import shutil
import signal
import subprocess
import sys
import time

from cases import ENGINES
from corpora import ROOT, WORK

FLOOR = 100_000_000
TARGET = 140_000_000
NEXO_FLAGS = ["build", "--no-hot"]
NATIVE_FLAGS = ["-std=c++17", "-O3", "-DNDEBUG", "-Wall", "-Wextra"]
SOURCES = ["regex.n", "engine.n", "nexo.toml",
           *sorted(str(path.relative_to(ROOT)) for path in (ROOT / "engine").glob("*.n"))]


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def build(*, operations=True, arena=True):
    WORK.mkdir(exist_ok=True)
    subprocess.run(["gcc", "-O2", "bench/measure.c", "-o", WORK / "measure"], cwd=ROOT, check=True)
    flags = output("pkg-config", "--cflags", "--libs", "re2", "libpcre2-8").split()
    subprocess.run(["g++", *NATIVE_FLAGS, "bench/native.cc", *flags, "-o", WORK / "native"],
                   cwd=ROOT, check=True)
    general = WORK / "general-source"
    general.mkdir(exist_ok=True)
    for name in ("engine.n", "regex.n", "nexo.toml"):
        shutil.copyfile(ROOT / name, general / name)
    shutil.copytree(ROOT / "engine", general / "engine", dirs_exist_ok=True)
    engine = general / "engine.n"
    token = "const Optimize: Bool = comptime true;"
    src = engine.read_text()
    if src.count(token) != 1:
        raise RuntimeError("No se encuentra el interruptor de optimización")
    engine.write_text(src.replace(token, "const Optimize: Bool = comptime false;"))
    for active, source, name in [(operations, "operations.n", "operations"), (arena, "main.n", "nexo-regex")]:
        if not active:
            continue
        shutil.copyfile(ROOT / "bench" / source, general / source)
        subprocess.run(["nexo", *NEXO_FLAGS, "bench/" + source, "-o", WORK / name], cwd=ROOT, check=True)
        subprocess.run(["nexo", *NEXO_FLAGS, source, "-o", WORK / ("general-" + name)],
                       cwd=general, check=True)


def metadata(cpu):
    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    files = {name: sha(ROOT / name) for name in SOURCES}
    drivers = {name: sha(ROOT / "bench" / name) for name in (
        "main.n", "operations.n", "native.cc", "python_ref.py", "cases.py",
        "corpora.py", "run.py", "runner.py", "patterns.tsv", "measure.c")}
    return dict(system=platform.system(), release=platform.release(), machine=platform.machine(),
                platform=platform.freedesktop_os_release().get("PRETTY_NAME"),
                cpu=next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                         if line.startswith("model name")),
                affinity=cpu, nexo=output("nexo", "--version"),
                nexo_revision=os.getenv("NEXO_BENCH_REVISION"), nexo_sha256=sha(shutil.which("nexo")),
                nexo_flags="nexo " + " ".join(NEXO_FLAGS),
                c=output("gcc", "--version").splitlines()[0],
                cpp=output("g++", "--version").splitlines()[0],
                native_flags=" ".join(NATIVE_FLAGS) + " $(pkg-config --cflags --libs re2 libpcre2-8)",
                python=platform.python_version(), python_compile="re._compiler.compile / re.ASCII",
                re2=output("pkg-config", "--modversion", "re2"), re2_debian=os.getenv("NEXO_BENCH_RE2_VERSION"),
                **json.loads(output(WORK / "native", "info")), package_sources=files, benchmark_sources=drivers)


def launch(name, cpu, arena=False):
    prefix = ["taskset", "-c", str(cpu), WORK / "measure"]
    if name in ("nexo-primitives", "cpp-primitives"):
        return prefix + [WORK / name]
    if name in ("nexo", "general"):
        binary = "nexo-regex" if arena else "operations"
        return prefix + [WORK / (("general-" if name == "general" else "") + binary)]
    cmd = [sys.executable, "bench/python_ref.py"] if name == "python" else [WORK / "native", name]
    return prefix + cmd + (["arena"] if arena else [])


def run_complete(name, mode, case, base, cpu):
    args = launch(name, cpu, arena=True) + [mode, case, base]
    proc = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True, text=True)
    try:
        out, err = proc.communicate(timeout=300)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise RuntimeError("timeout")
    if proc.returncode or not err.startswith("RSS_KiB "):
        raise RuntimeError(err or f"salida {proc.returncode}")
    return out.strip(), int(err.split()[1])


class Worker:
    def __init__(self, case, name, cpu):
        self.name = name
        self.case = case
        self.count = 1
        self.epoch = 0
        self.phase = "calibrate"
        self.index = 0
        self.error = ""
        self.rss = 0
        self.proc = subprocess.Popen([*launch(name, cpu), *case.args()], cwd=ROOT,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, start_new_session=True)
        try:
            if self.receive() != "READY":
                raise ValueError("trabajador sin preparar")
        except Exception:
            self.close()
            raise

    def receive(self):
        if not select.select([self.proc.stdout], [], [], 90)[0]:
            os.killpg(self.proc.pid, signal.SIGKILL)
            raise TimeoutError("timeout")
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(self.proc.stderr.read() or "fin de proceso")
        return line.strip()

    def batch(self):
        print(self.count, file=self.proc.stdin, flush=True)
        row = tuple(map(int, self.receive().split()))
        if len(row) != 4 or row[0] <= 0:
            raise ValueError("respuesta inválida")
        self.case.check(row[1:], self.count)
        return row

    def close(self):
        try:
            _, message = self.proc.communicate("0\n", timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(self.proc.pid, signal.SIGKILL)
            _, message = self.proc.communicate()
        if message.startswith("RSS_KiB "):
            self.rss = int(message.split()[1])
        if self.proc.returncode or not self.rss:
            self.error = message.strip() or f"salida {self.proc.returncode}"

    def advance(self, ns, samples):
        if samples == 0:
            self.phase = "done"
        elif self.phase == "calibrate":
            if ns < 10_000_000:
                self.count = min(self.count * 100, max(self.count + 1, math.ceil(self.count * 15_000_000 / ns)))
            else:
                self.count = max(1, math.ceil(self.count * TARGET / ns))
                self.phase = "warmup"
                self.index = 0
        elif ns < FLOOR:
            # Invalidar el intento entero, incluidos calentamientos y cualquier
            # muestra anterior. La nueva serie vuelve a usar un lote constante.
            self.epoch += 1
            if self.epoch > 8:
                raise RuntimeError("no se pudo estabilizar el lote")
            self.count = max(self.count + 1, math.ceil(self.count * TARGET / ns))
            self.phase = "warmup"
            self.index = 0
        else:
            self.index += 1
            if self.phase == "warmup" and self.index == 2:
                self.phase = "sample"
                self.index = 0
            if self.phase == "sample" and self.index == samples:
                self.phase = "done"


def clean_error(error):
    return str(error).replace(str(ROOT), ".").replace("\n", " ")[:500]


def series(case, engines, cpu, samples, writer, status, case_no):
    workers = []
    failures = {}
    for name in engines:
        try:
            workers.append(Worker(case, name, cpu))
        except Exception as error:
            failures[name] = clean_error(error)
    try:
        round_id = 0
        for phase in ("calibrate", "warmup", "sample"):
            while True:
                active = [w for w in workers if w.phase == phase]
                if phase == "sample":
                    active += [w for w in workers if w.phase == "warmup"]
                if not active:
                    break
                if (case_no + round_id) % 2:
                    active.reverse()
                for order, w in enumerate(active):
                    try:
                        ns, a, b, c = w.batch()
                        writer.writerow((case.label, w.name, w.epoch, w.phase, w.index, round_id,
                                         order, w.count, ns, a, b, c))
                        w.advance(ns, samples)
                    except Exception as error:
                        failures[w.name] = clean_error(error)
                        w.phase = "failed"
                round_id += 1
    finally:
        for w in workers:
            w.close()
    for w in workers:
        if w.error:
            failures.setdefault(w.name, clean_error(w.error))
        state = "failed" if w.name in failures else "WorkLimit" if case.op == "limit" else "ok"
        status.writerow((case.label, w.name, w.epoch, w.rss, state, failures.get(w.name, "")))
    for name, error in failures.items():
        if all(w.name != name for w in workers):
            status.writerow((case.label, name, 0, 0, "failed", error))
    return failures


def run_operations(cases, directory, cpu, samples, *, engines=ENGINES, resume=False):
    directory.mkdir(exist_ok=True, parents=True)
    raw_path = directory / "raw.csv"
    status_path = directory / "status.csv"
    env = dict(**metadata(cpu), samples=samples, target_ns=TARGET, minimum_ns=FLOOR)
    info = directory / "environment.json"
    completed = set()
    if resume and status_path.exists():
        if json.loads(info.read_text()) != env:
            raise RuntimeError("La configuración ha cambiado desde la última serie")
        with status_path.open() as status:
            completed = {(row["case"], row["engine"]) for row in csv.DictReader(status)}
        # Una interrupción puede dejar datos de una serie incompleta.
        # Conservar solo las series de las que se llegó a registrar el estado.
        if completed:
            tmp = raw_path.with_suffix(".tmp")
            with raw_path.open() as stream, tmp.open("w", newline="") as keep:
                reader = csv.DictReader(stream)
                writer = csv.DictWriter(keep, reader.fieldnames, lineterminator="\n")
                writer.writeheader()
                for row in reader:
                    if (row["case"], row["engine"]) in completed:
                        writer.writerow(row)
            tmp.replace(raw_path)
    info.write_text(json.dumps(env, indent=2) + "\n")
    mode = "a" if completed else "w"
    with raw_path.open(mode, newline="") as raw, status_path.open(mode, newline="") as status:
        w = csv.writer(raw, lineterminator="\n")
        state = csv.writer(status, lineterminator="\n")
        if not completed:
            w.writerow(("case", "engine", "epoch", "phase", "index", "round", "order",
                        "reps", "ns", "a", "b", "c"))
            state.writerow(("case", "engine", "epoch", "rss_kib", "status", "error"))
        start = time.monotonic()
        for i, case in enumerate(cases):
            subset = [name for name in engines if name in case.engines and (case.label, name) not in completed]
            if not subset:
                continue
            failures = series(case, subset, cpu, samples, w, state, i)
            raw.flush()
            status.flush()
            elapsed = time.monotonic() - start
            print(f"{elapsed:7.1f} s {i+1:3d}/{len(cases)} {case.label} {failures or 'OK'}", flush=True)
