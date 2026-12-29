"""Mide una sola serie en Linux. Cada hijo queda detenido hasta recibir su acuse."""

import argparse
import ctypes
import gzip
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import select
import subprocess
import tempfile
import time

import design
import instrument
from design import BUDGET_NS, LIMIT_NS, MARKS, RAM, WAIT_NS, require
from reference import final_bytes

now = time.monotonic_ns


class Timespec(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_long), ("ns", ctypes.c_long)]


def process_clock(pid):
    libc = ctypes.CDLL(None, use_errno=True)
    clock = ctypes.c_int()
    code = libc.clock_getcpuclockid(pid, ctypes.byref(clock))
    if code:
        raise OSError(code, f"clock_getcpuclockid({pid}): {os.strerror(code)}")
    resolution = Timespec()
    if libc.clock_getres(clock.value, ctypes.byref(resolution)):
        code = ctypes.get_errno()
        raise OSError(code, f"clock_getres: {os.strerror(code)}")
    return clock.value, design.integer(resolution.seconds * 10**9 + resolution.ns, 1)


def memory(pid):
    data = Path(f"/proc/{pid}/smaps_rollup").read_text()
    result = {}
    for key in RAM:
        match = re.findall(rf"^{key}:\s+(\d+) kB$", data, re.MULTILINE)
        require(len(match) == 1, f"Falta un único {key} en smaps_rollup de {pid}")
        result[key] = int(match[0])
    return result


def remaining(deadline):
    ns = deadline - now()
    if ns <= 0:
        raise TimeoutError("Plazo de hijo o serie agotado")
    return ns / 10**9


def receive(stream, deadline, mark):
    data = b""
    while len(data) < 2:
        if not select.select([stream], [], [], remaining(deadline))[0]:
            raise TimeoutError(f"Se esperaba {mark}")
        chunk = os.read(stream.fileno(), 80)
        if not chunk:
            break
        data += chunk
    if data != mark.encode() + b"\n":
        raise ValueError(f"Se esperaba {mark}, llegó {data!r}")


def exchange(proc, row, deadline):
    for mark in MARKS:
        receive(proc.stdout, deadline, mark)
        signal = {"wall_in_ns": now()}
        row["signals"][mark] = signal
        if mark == "A":
            row["affinity"] = sorted(os.sched_getaffinity(proc.pid))
            require(row["affinity"] == [int(row["argv"][2])], "Afinidad incorrecta")
            row["threads"] = len(list(Path(f"/proc/{proc.pid}/task").iterdir()))
            clock, row["resolution_ns"] = process_clock(proc.pid)
        else:
            signal["cpu_in_ns"] = time.clock_gettime_ns(clock)
            signal["KiB"] = memory(proc.pid)
            signal["cpu_out_ns"] = time.clock_gettime_ns(clock)
        signal["wall_out_ns"] = now()
        if row["round"] == 0 and mark == "E":
            time.sleep(WAIT_NS / 10**9)
        remaining(deadline)
        signal["ack_ns"] = now()
        require(proc.stdin.write(b"GO\n") == 3, "Acuse incompleto")


def record_output(proc, row, output):
    row.update(exit=proc.returncode, end_ns=now(), stdout=output[0].decode(errors="replace"),
               stderr=output[1].decode(errors="replace"))


def measure(row, cwd, budget):
    row.update(load=os.getloadavg(), signals={}, utc_ns=time.time_ns(), start_ns=now())
    deadline = min(budget, row["start_ns"] + LIMIT_NS)
    remaining(deadline)
    with subprocess.Popen(row["argv"], cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as proc:
        row["pid"] = proc.pid
        try:
            exchange(proc, row, deadline)
            output = proc.communicate(timeout=remaining(deadline))
        except BaseException:
            proc.kill()
            record_output(proc, row, proc.communicate())
            raise
        record_output(proc, row, output)
    remaining(deadline)
    require(row["exit"] == 0, f"Salida {row['exit']}: {row['stderr']}")
    values = map(int, row["stdout"].split())
    row["observed"] = dict(zip(design.OUTPUT, values, strict=True))


def dumps(row, cwd, job):
    hashes = row["observed"]["dumps"] = []
    for name, expected in zip(("src.bin", "dst.bin"), final_bytes(job), strict=True):
        actual = (cwd / name).read_bytes()
        hashes.append(sha256(actual).hexdigest())
        require(actual == expected, f"Difiere {name} del modelo de coordenadas")


def machine(folder, cpu, coordinator):
    available = sorted(os.sched_getaffinity(0))
    require(cpu in available and coordinator in available and cpu != coordinator,
            "Selecciona dos CPU distintas disponibles")
    subprocess.run(["taskset", "-pc", str(coordinator), str(os.getpid())], check=True)
    require(os.sched_getaffinity(0) == {coordinator}, "Afinidad del coordinador")
    os.environ.update(design.THREADS)
    model = re.search(r"^model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text(), re.MULTILINE)
    limits = {}
    for key, path in {
        "cpu_quota": "/sys/fs/cgroup/cpu.max",
        "memory_limit": "/sys/fs/cgroup/memory.max",
        "governor": f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor",
    }.items():
        limits[key] = Path(path).read_text().strip() if Path(path).exists() else None
    return {
        "platform": platform.platform(), "page_bytes": os.sysconf("SC_PAGE_SIZE"),
        "model": model[1], "available": available, "cpu": cpu, "coordinator": coordinator,
        "numpy": importlib.metadata.version("numpy"), "build": instrument.check(folder),
        "env": {k: os.environ.get(k) for k in (*design.THREADS, "GOGC", "GOMEMLIMIT",
                                               "MALLOC_ARENA_MAX")},
        "runner": design.fingerprints(), **limits,
    }


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    temp.replace(path)


def execute(folder, out, cpu, coordinator):
    out.mkdir(parents=True)
    status = {"state": "incompleto", "completed": 0, "start_ns": now(),
              "utc_ns": time.time_ns(), "child_limit_ns": LIMIT_NS, "budget_ns": BUDGET_NS}
    budget = status["start_ns"] + BUDGET_NS
    save(out / "status.json", status)
    attempt = {}
    try:
        (out / "manifest.csv").write_bytes(design.manifest())
        matrix = design.correction()
        environment = machine(folder, cpu, coordinator)
        save(out / "environment.json", environment)
        status["environment_sha256"] = instrument.build.digest(out / "environment.json")
        status["manifest_sha256"] = design.PLAN
        design.check_machine(environment)
        path = out / "records.jsonl"
        previous = status["start_ns"]
        with path.open("xb") as stream:
            for i, step in enumerate(design.schedule()):
                identity = step.identity(i, cpu, matrix)
                attempt = dict(identity)
                if i % 18 == 0:
                    print(f"Ronda {step.round}, {i} hijos completos", flush=True)
                with tempfile.TemporaryDirectory(dir=folder) as temp:
                    measure(attempt, Path(temp), budget)
                    if step.round == 0:
                        design.check_result(attempt, before_dumps=True)
                        dumps(attempt, Path(temp), step.route.job)
                previous = design.validate(attempt, identity, previous)
                remaining(budget)
                stream.write((json.dumps(attempt, separators=(",", ":")) + "\n").encode())
                stream.flush()
                status["completed"] += 1
        require(status["completed"] == 252, "Calendario incompleto")
        raw = path.read_bytes()
        status["records_sha256"] = sha256(raw).hexdigest()
        (out / "records.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
        status["end_ns"] = now()
        remaining(budget)
        status["state"] = "completo"
        save(out / "status.json", status)
        path.unlink()
    except BaseException as exc:
        status.update(state="incompleto", reason=f"{type(exc).__name__}: {exc}",
                      end_ns=now(), attempt=attempt)
        save(out / "status.json", status)
        raise
    print(f"252 hijos en {(status['end_ns'] - status['start_ns']) / 10**9:.3f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cpu", type=int, default=2)
    parser.add_argument("--coordinador", type=int, default=0)
    args = parser.parse_args()
    execute(args.bin.resolve(), args.out.resolve(), args.cpu, args.coordinador)
