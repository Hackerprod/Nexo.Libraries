#!/usr/bin/env python3
"""Preflight real de encaje M a 6.400 con /bin/true, fuera de toda serie cronometrada."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk); size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def run(command: list[str], cwd: Path, timeout: int) -> tuple[int | str, bytes, bytes]:
    proc = subprocess.Popen(command, cwd=cwd, env={**os.environ, "NEXO_CACHE": "no", "LC_ALL": "C.UTF-8"},
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err
    except subprocess.TimeoutExpired:
        try: os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError: pass
        try: out, err = proc.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            try: os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            out, err = proc.communicate()
        return "timeout", out, err


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--meter", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--timeout", type=int, default=300)
    args = p.parse_args()
    inputs, repo, meter = args.inputs.resolve(strict=True), args.repo.resolve(strict=True), args.meter.resolve(strict=True)
    output = args.output.resolve()
    require(args.timeout == 300, "preflight uses the full B-PASS timeout")
    require(not output.exists() and output != repo and output != inputs and inputs not in output.parents,
            "output must be new and separate from product/data")
    data = inputs / "mixed-6400"
    oracle, query = data / "M", data / "queries.jsonl"
    require(oracle.is_file() and query.is_file(), "missing M 6,400 input")
    expected_ready = b'{"ready":true,"records":6400,"json":3200,"csv":3200}\n'
    with oracle.open("rb") as stream:
        ready = stream.readline()
    with query.open("rb") as stream:
        query_count = sum(1 for _ in stream)
    require(ready == expected_ready and query_count == 1200,
            ("M inputs do not match the B-PASS 6,400 contract", ready, query_count))
    launcher = repo / "bench" / "launch.py"
    require(launcher.is_file() and not launcher.is_symlink(), "missing fixed product launcher")
    require(identity(meter)["sha256"] == "354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407",
            "meter differs from certified original")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    records.append({"case": "meter-true", "command": ["$PYTHON", "-I", "-S", "$MEDIR", "/bin/true",
                    "$DATA/shards", "$DATA/queries.jsonl", "1", "batch"],
                    "status": None})
    status, out, err = run([sys.executable, "-I", "-S", str(meter), "/bin/true", str(data / "shards"),
                            str(query), "1", "batch"], repo, args.timeout)
    (output / "meter-true.stdout").write_bytes(out); (output / "meter-true.stderr").write_bytes(err)
    records[0].update(status=status, stdout=identity(output / "meter-true.stdout"),
                      stderr=identity(output / "meter-true.stderr"))
    require(status == 0 and not err, ("meter /bin/true failed", status, err[:200]))
    result = json.loads(out)
    require(result.get("estado") == 0 and result.get("filas") == 0 and
            result.get("salida") == hashlib.sha256(b"").hexdigest()[:16] and
            all(key in result for key in ("listo", "consultas", "total", "cpu", "GiB")),
            ("unexpected meter control JSON", result))
    records[0]["result"] = result
    for mode in ("file", "tty"):
        capture = output / f"launcher-{mode}.capture"
        command = [sys.executable, "-I", "-S", str(launcher), str(capture), mode, str(args.timeout), "", "/bin/true"]
        status, out, err = run(command, repo, args.timeout + 15)
        (output / f"launcher-{mode}.stdout").write_bytes(out)
        (output / f"launcher-{mode}.stderr").write_bytes(err)
        records.append({"case": f"launcher-{mode}", "command": ["$PYTHON", "-I", "-S", "$LAUNCHER",
                        "$CAPTURE", mode, "300", "", "/bin/true"], "status": status,
                        "stdout": identity(output / f"launcher-{mode}.stdout"),
                        "stderr": identity(output / f"launcher-{mode}.stderr"),
                        "capture": identity(capture) if capture.is_file() else None})
        require(status == 0 and not err, ("launcher /bin/true failed", mode, status, err[:200]))
        info = json.loads(out)
        require(info.get("status") == 0 and info.get("lines") == 0 and
                info.get("elapsed_ns", -1) >= 0 and records[-1]["capture"] is not None and
                records[-1]["capture"]["bytes"] == 0,
                ("unexpected launcher control JSON", mode, info))
        records[-1]["result"] = info
    manifest = {"schema": "nexo-data-runtime-preflight-v1", "formal_timing": False,
                "timeout_seconds": args.timeout, "inputs": {"M": identity(oracle), "queries": identity(query),
                "ready_line": ready.decode("ascii").rstrip("\n"), "query_count": query_count},
                "meter": identity(meter), "launcher": identity(launcher), "true": identity(Path("/bin/true")),
                "records": records}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print("PASS: 6,400-row M input contract; medidor and file/PTY launcher accept /bin/true; no app sample measured")


if __name__ == "__main__":
    main()
