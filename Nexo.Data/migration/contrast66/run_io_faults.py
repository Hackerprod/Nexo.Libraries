#!/usr/bin/env python3
"""Preserva fallos C3 de escritura/cierre y prueba que strace inyectó en el archivo objetivo."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HEADER = b"id,account,ts,region,product,amount,status,channel,merchant,note\n"
CASES = {
    "finish-eio": ("close:error=EIO:when=1",),
    "write1-enospc-close-eio": ("write:error=ENOSPC:when=1", "close:error=EIO:when=1"),
    "write2-eio": ("write:error=EIO:when=2",),
    "write2-eio-close2-enospc": ("write:error=EIO:when=2", "close:error=ENOSPC:when=2"),
    "close2-eio": ("close:error=EIO:when=2",),
}


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def fingerprint(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    if not path.is_file():
        return {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            h.update(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def display(command: list[str], replacements: dict[str, str]) -> list[str]:
    result = []
    for item in command:
        for prefix, label in replacements.items():
            item = item.replace(prefix, label)
        result.append(item)
    return result


def confirmed_injections(lines: list[str], events: tuple[str, ...]) -> tuple[bool, list[str]]:
    injected = [line for line in lines if "INJECTED" in line]
    for event in events:
        operation = event.split(":", 1)[0]
        try:
            ordinal = int(event.rsplit(":when=", 1)[1])
        except (IndexError, ValueError):
            return False, injected
        calls = [line for line in lines if operation + "(" in line]
        if ordinal < 1 or ordinal > len(calls) or "INJECTED" not in calls[ordinal - 1]:
            return False, injected
    return len(injected) == len(events), injected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--side", choices=("base", "pin", "pin-cc-gcc"), required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--strace", type=Path)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    binary, evidence = args.binary.resolve(strict=True), args.evidence.resolve()
    tracer = args.strace.resolve(strict=True) if args.strace else Path(shutil.which("strace") or "")
    require(binary.is_file() and not binary.is_symlink(), "binary must be a regular file")
    require(tracer.is_file() and not tracer.is_symlink(), "strace executable not found")
    require(args.timeout > 0 and not evidence.exists(), "timeout invalid or evidence already exists")
    evidence.mkdir(parents=True, exist_ok=False)
    fixture = evidence / "fixture"
    fixture.mkdir(mode=0o700)
    for index in range(64):
        with (fixture / f"shard{index:03d}.csv").open("xb") as stream:
            stream.write(HEADER)
    with (fixture / "shard000.csv").open("wb") as stream:
        stream.write(HEADER)
        for index in range(1, 8196):
            stream.write(f"{index},1,0,0,1,6,1,pos,x,y\n".encode())

    replacements = {str(evidence): "$CASE_DIR", str(fixture): "$CASE_DIR/fixture",
                    str(binary): "$DATA_BENCH", str(tracer): "$STRACE"}
    rows = []
    names = ("control-no-injection", *CASES.keys())
    for name in names:
        injections = CASES.get(name, ())
        target = evidence / f"{name}.output"
        with target.open("wb") as stream:
            stream.write(b"old output that must be truncated")
        trace = evidence / f"{name}.strace"
        command = [str(tracer), "-f", "-qq", "-yy", "-s", "0", "-e",
                   "trace=openat,read,write,close"]
        for event in injections:
            command.extend(("-e", "inject=" + event))
        command.extend(("-P", str(target), "-o", str(trace), str(binary),
                        "C3", str(fixture), str(target), "1"))
        try:
            proc = subprocess.run(command, cwd=evidence, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=args.timeout, check=False)
            status, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            status, stdout, stderr = "timeout", exc.stdout or b"", exc.stderr or b""
        stdout_path, stderr_path = evidence / f"{name}.stdout", evidence / f"{name}.stderr"
        with stdout_path.open("xb") as stream:
            stream.write(stdout)
        with stderr_path.open("xb") as stream:
            stream.write(stderr)

        trace_text = trace.read_text(encoding="utf-8", errors="backslashreplace") if trace.exists() else ""
        target_syscalls = [line for line in trace_text.splitlines()
                           if str(target) in line and ("write(" in line or "close(" in line)]
        injection_confirmed, injected_events = confirmed_injections(target_syscalls, injections)
        writes = [line for line in target_syscalls if "write(" in line]
        closes = [line for line in target_syscalls if "close(" in line]
        control_complete = (status == 0 and not stderr and target.stat().st_size == 65560 and
                            len(writes) == 2 and len(closes) == 2 and
                            ", 65536) = 65536" in writes[0] and ", 24) = 24" in writes[1] and
                            all("= 0" in line for line in closes)) if not injections else None
        rows.append({"case": name, "side": args.side, "injections": list(injections),
                     "command": display(command, replacements), "status": status,
                     "stdout": fingerprint(stdout_path), "stderr": fingerprint(stderr_path),
                     "trace": fingerprint(trace), "target_syscalls": target_syscalls,
                     "injected_events": injected_events,
                     "injection_confirmed": injection_confirmed if injections else None,
                     "control_complete": control_complete,
                     "injection_trace_verified": injection_confirmed if injections else None,
                     "output": fingerprint(target), "files": {"stdout": stdout_path.name,
                     "stderr": stderr_path.name, "trace": trace.name, "output": target.name}})

    with (evidence / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump({"schema": "nexo-data-io-fault-v2", "cases": rows}, stream,
                  ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    controls_ok = sum(row["control_complete"] is True for row in rows if row["case"] == "control-no-injection") == 1
    injections_ok = all(row["injection_confirmed"] and row["injection_trace_verified"]
                        for row in rows if row["injections"])
    require(controls_ok and injections_ok, "control or injection evidence is incomplete; raw captures are preserved")
    print(f"PASS: control completed and all {sum(bool(row['injections']) for row in rows)} injections confirmed")


if __name__ == "__main__":
    main()
