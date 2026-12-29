"""Ejecución intercalada, con un proceso a la vez y reanudación sobre la misma compilación."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import subprocess
import sys
import time

import build
import protocol
from reference import cycle

BUDGET = {"breve": 180, "completo": 2700}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    os.replace(temp, path)


def machine(folder, cpu):
    build_info = build.check(folder)
    info = Path("/proc/cpuinfo").read_text()
    online = sorted(os.sched_getaffinity(0))
    assert cpu in online
    gov = Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor")
    quota = Path("/sys/fs/cgroup/cpu.max")
    memory = Path("/sys/fs/cgroup/memory.max")
    return {"platform": platform.platform(), "python": platform.python_version(),
            "nexo_sha256": build.digest(Path(shutil.which("nexo"))),
            "cpu_quota": quota.read_text().strip() if quota.exists() else None,
            "memory_limit": memory.read_text().strip() if memory.exists() else None,
            "rlimit_as_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_stack_bytes": list(resource.getrlimit(resource.RLIMIT_STACK)),
            "cpu": cpu, "available": online, "model": re.search(r"model name\s*:\s*([^\n]+)", info)[1],
            "governor": gov.read_text().strip() if gov.exists() else None,
            "build": build_info, "runner": {p.name: build.digest(p) for p in (
                Path(__file__), Path(protocol.__file__))},
            "env": {k: os.environ.get(k) for k in ("GOMAXPROCS", "GOGC", "GOMEMLIMIT",
                    "MALLOC_ARENA_MAX", "OMP_NUM_THREADS", "RAYON_NUM_THREADS")}}


def invoke(folder, cpu, step, counts):
    n = step.count(counts)
    expected = cycle(step.route.job) if step.phase not in ("vacio", "paginas") else 0
    cmd = [str(folder / "launch"), str(cpu), "10", "0",
           *step.route.command(folder, step.phase, n, expected)]
    stamp = now()
    start = time.monotonic_ns()
    proc = subprocess.run(cmd, text=True, capture_output=True, timeout=13)
    wall = time.monotonic_ns() - start
    if proc.returncode:
        raise RuntimeError(f"{cmd} exit {proc.returncode}\n{proc.stdout}\n{proc.stderr}")
    match = re.fullmatch(r"@usage (\d+) (\d+) (\d+) (\d+) (\d+)", proc.stderr.strip())
    assert match, (cmd, proc.stderr)
    user, system, rss, status, timeout = map(int, match.groups())
    batches = [list(map(int, line.split())) for line in proc.stdout.splitlines()]
    result = {**step.values(counts, batches), "batches": batches, "status": status,
              "timeout": timeout, "user_us": user, "system_us": system, "cpu_us": user + system,
              "rss_KiB": rss, "wall_ns": wall, "utc": stamp}
    protocol.validate(step, counts, result)
    return result


def read_data(path):
    if not path.exists():
        return []
    raw = path.read_bytes()
    if not raw.endswith(b"\n") and raw:
        # Solo se retira un fragmento de escritura interrumpido y se conserva para auditoría.
        end = raw.rfind(b"\n") + 1
        with path.with_suffix(".partial").open("ab") as partial:
            partial.write(raw[end:] + b"\n")
        with path.open("r+b") as stream:
            stream.truncate(end)
        raw = raw[:end]
    return [json.loads(line) for line in raw.splitlines()]


def line(stream, row):
    stream.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
    stream.flush()


def execute(folder, out, profile, cpu, resume):
    assert sys.version_info[:3] == (3, 12, 14)
    os.environ.update(GOMAXPROCS="1", OMP_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol.manifest(profile)
    identity = machine(folder, cpu)
    for name, data in (("manifest", plan), ("environment", identity)):
        path = out / (name + ".json")
        if path.exists():
            if data != json.loads(path.read_text()):
                raise RuntimeError(f"Cambió {name}. Empieza en una carpeta nueva y recalibra.")
        else:
            save(path, data)
    path = out / "records.jsonl"
    records = read_data(path)
    if records and not resume:
        raise RuntimeError("Ya hay registros. Usa --reanudar tras revisar el diagnóstico.")
    position = 0
    counts = {}
    begin = time.monotonic()
    history = out / "history.jsonl"
    start_at = len(records)

    def event(label, **extra):
        entry = {"utc": now(), "event": label, "records": position, "load": os.getloadavg(),
                 "elapsed_s": time.monotonic() - begin, **extra}
        with history.open("a") as f:
            line(f, entry)
        print(f"{entry['utc']} {label}, {position} procesos", flush=True)

    def advance(step, stream):
        nonlocal position
        if position < start_at:
            protocol.validate(step, counts, records[position])
        else:
            try:
                if time.monotonic() - begin >= BUDGET[profile]:
                    raise TimeoutError(f"Presupuesto de {BUDGET[profile]} s agotado antes del siguiente hijo.")
                row = invoke(folder, cpu, step, counts)
                line(stream, row)
                records.append(row)
            except Exception as exc:
                event("incompleto", step=step.identity, reason=repr(exc))
                save(out / "status.json", {"state": "incompleto", "completed": position,
                                          "step": step.identity, "reason": repr(exc)})
                raise
        position += 1

    event("inicio", existing=start_at)
    with path.open("a") as stream:
        for step in protocol.pilot_steps(profile):
            advance(step, stream)
        counts = protocol.allocations(profile, records[:position])
        save(out / "lots.json", [{"job": j, "route": r, "phase": phase, "cycles": n}
                                 for (j, r, phase), n in counts.items()])
        if position >= start_at:
            event("pilotos")
        for s in range(2):
            first = position
            for step in protocol.steps(profile, s):
                if step.order == 0 and position >= start_at:
                    event(f"serie {s} ronda {step.round}")
                advance(step, stream)
            flags = protocol.repeat(records[first:position])
            save(out / f"noise{s}.json", flags)
            if not flags:
                break
    _, series = protocol.validate_all(records, profile)
    save(out / "status.json", {"state": "completo", "completed": position, "series": len(series),
                              "budget_s": BUDGET[profile], "sha256": build.digest(path)})
    event("completo", series=len(series))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=tuple(BUDGET))
    parser.add_argument("bin", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cpu", type=int, default=3)
    parser.add_argument("--reanudar", action="store_true")
    parser.add_argument("--manifiesto", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    if args.manifiesto:
        print(json.dumps(protocol.manifest(args.profile), ensure_ascii=False, indent=2))
        return
    execute(args.bin.resolve(), args.out.resolve(), args.profile, args.cpu, args.reanudar)


if __name__ == "__main__":
    main()
