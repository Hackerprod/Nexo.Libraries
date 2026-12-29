"""Latencia de las tres aplicaciones. Compilar antes del perfil largo y ejecutar al terminar."""

import argparse
from datetime import timedelta
import json
import math
import os
from pathlib import Path
import re
import selectors
from statistics import median
import subprocess
import time

import build
from measure import now, save
from protocol import utc

PKG = build.HERE / "apps"
CASE = ("ficha", "cuadro", "servidor")


def origin(folder):
    return {"binary": build.digest(folder / "latency"),
            "source": {p.name: build.digest(p) for p in sorted(PKG.iterdir()) if p.is_file()},
            "launcher": build.digest(folder / "launch"),
            "script": build.digest(Path(__file__))}


def spawn(folder, name, cpu):
    return subprocess.Popen([folder / "launch", str(cpu), "60", "0", folder / "latency", name],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, bufsize=1)


def barrier(children, deadline):
    """La señal a cada trabajador solo se da cuando todos han terminado ocho solicitudes."""
    with selectors.DefaultSelector() as selector:
        for child in children:
            selector.register(child.stdout, selectors.EVENT_READ)
        while selector.get_map():
            ready = selector.select(max(0, deadline - time.monotonic()))
            if not ready:
                raise TimeoutError("Barrera de servidores")
            for key, _ in ready:
                assert key.fileobj.readline().strip() == "READY"
                selector.unregister(key.fileobj)
    stamps = []
    for child in children:
        stamps.append(time.monotonic_ns())
        child.stdin.write("GO\n")
        child.stdin.flush()
    return stamps[-1] - stamps[0]


def prepare(folder, cpu):
    for cmd in (("lock", "--check"), ("check",), ("fmt", ".", "--check"), ("test",)):
        build.run("nexo", *cmd, cwd=PKG)
    for report in ("costs", "trust"):
        payload = build.run("nexo", "check", f"--{report}", "--json", cwd=PKG)
        (folder / f"apps.{report}.json").write_text(payload + "\n")
    build.run("nexo", "doc", "--json", cwd=PKG)
    build.run("nexo", "build", "--no-hot", "-o", folder / "latency", cwd=PKG)
    expected = build.run("nexo", "run", "--no-hot", cwd=PKG)
    # Comprueba el protocolo con una única ficha pequeña fuera de las cargas de aplicación.
    with spawn(folder, "barrera", cpu) as proc:
        barrier([proc], time.monotonic() + 10)
        output, _ = proc.communicate(timeout=10)
        assert proc.returncode == 0 and output.strip() == expected
    save(folder / "app_build.json", origin(folder))


def value(name, k):
    x, y = {"ficha": (32 * (k % 128), 32 * (k // 128 % 128)),
            "cuadro": (0, 0), "servidor": (256, 128)}[name]
    p = [(11 + 17 * x + 37 * y + 61 * c) % 256 for c in range(4)]
    if x == y == 0:
        p[-1] = 0
    if name == "servidor":
        p[-1] = 255
    return sum(p)


def summary(name, processes):
    assert len(processes) == (4 if name == "servidor" else 1)
    times = []
    for p in processes:
        for key in ("user_us", "system_us", "cpu_us", "rss_KiB", "cpu", "status", "timeout"):
            assert type(p[key]) is int and p[key] >= 0
        assert p["cpu"] < 1024  # CPU_SETSIZE del lanzador Linux con glibc.
        assert p["cpu_us"] == p["user_us"] + p["system_us"]
        assert p["status"] == 0 and p["timeout"] == 0
        assert len(p["samples"]) == (64 if name == "servidor" else 128)
        for index, (k, ns, observed) in enumerate(p["samples"]):
            assert all(type(v) is int and v >= 0 for v in (k, ns, observed))
            assert index == k and observed == value(name, k)
            times.append(ns)
    return {"samples": len(times), "median_ns": median(times),
            "p95_ns": sorted(times)[math.ceil(0.95 * len(times)) - 1]}


def execute(folder, name, cpus):
    start = now()
    deadline = time.monotonic() + 60
    children = []
    records = []
    try:
        for cpu in cpus:
            children.append(spawn(folder, name, cpu))
        delta = barrier(children, deadline) if name == "servidor" else None
        for cpu, worker in zip(cpus, children, strict=True):
            out, err = worker.communicate(timeout=max(0.001, deadline - time.monotonic()))
            assert worker.returncode == 0, (worker.returncode, out, err)
            parsed = re.fullmatch(r"@usage (\d+) (\d+) (\d+) (\d+) (\d+)", err.strip())
            assert parsed, err
            user, system, rss, code, timeout = map(int, parsed.groups())
            samples = [list(map(int, line.split())) for line in out.splitlines()]
            records.append({"cpu": cpu, "user_us": user, "system_us": system,
                            "cpu_us": user + system, "rss_KiB": rss, "status": code,
                            "timeout": timeout, "samples": samples})
    finally:
        for child in children:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=61)
    return {"start_utc": start, "end_utc": now(), "deadline_s": 60, "warmup": 8,
            "processes": records, "release_span_ns": delta, "summary": summary(name, records)}


def verify(results, environment=None, previous=None):
    """La afinidad se comprueba contra la máquina medida, no contra la de lectura."""
    assert list(results["cases"]) == list(CASE)
    game_cpu = environment["cpu"] if environment is not None else None
    for name, case in results["cases"].items():
        expected = summary(name, case["processes"])
        assert case["summary"] == expected
        assert all(type(case["summary"][key]) is type(v) for key, v in expected.items())
        assert type(case["warmup"]) is int and case["warmup"] == 8
        assert type(case["deadline_s"]) is int and case["deadline_s"] == 60
        start, end = utc(case["start_utc"]), utc(case["end_utc"])
        assert start <= end and (previous is None or previous <= start)
        previous = end
        # Las dos marcas UTC se truncan a milisegundos. Los trabajadores se
        # solapan entre sí, pero cada hijo procesa sus solicitudes en serie.
        duration = (end - start) // timedelta(microseconds=1) * 1000
        assert duration <= case["deadline_s"] * 10**9 + 1_000_000
        for process in case["processes"]:
            assert sum(ns for _, ns, _ in process["samples"]) <= duration + 1_000_000
        cpus = {p["cpu"] for p in case["processes"]}
        assert len(cpus) == len(case["processes"])
        if environment is not None:
            assert cpus <= set(environment["available"])
        if name == "servidor":
            span = case["release_span_ns"]
            assert type(span) is int and 0 <= span <= duration + 1_000_000
        else:
            if game_cpu is None:
                game_cpu = case["processes"][0]["cpu"]
            assert cpus == {game_cpu}
            assert case["release_span_ns"] is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path)
    parser.add_argument("full", type=Path, nargs="?")
    parser.add_argument("--cpu", type=int, default=3)
    parser.add_argument("--servidores", default="0,1,2,3")
    parser.add_argument("--preparar", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    folder = args.bin.resolve()
    if args.preparar:
        prepare(folder, args.cpu)
        return
    full = args.full.resolve()
    environment = json.loads((full / "environment.json").read_text())
    assert build.check(folder) == environment["build"]
    assert args.cpu == environment["cpu"]
    status = json.loads((full / "status.json").read_text())
    assert status["state"] == "completo"
    assert json.loads((full / "manifest.json").read_text())["profile"] == "completo"
    cpus = [int(v) for v in args.servidores.split(",")]
    assert len(set(cpus)) == len(cpus) == 4
    assert set(cpus + [args.cpu]) <= os.sched_getaffinity(0)
    hashes = origin(folder)
    assert json.loads((folder / "app_build.json").read_text()) == hashes
    path = full / "applications.json"
    results = {"origin": hashes, "cases": {}}
    if path.exists():
        results = json.loads(path.read_text())
        assert results["origin"] == hashes
    for name in CASE:
        if name not in results["cases"]:
            results["cases"][name] = execute(folder, name, cpus if name == "servidor" else [args.cpu])
            save(path, results)
        print(name, results["cases"][name]["summary"])
    verify(results, environment)


if __name__ == "__main__":
    main()
