"""Regenera todos los vectores funcionales y contrasta los bytes del paquete real."""

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import vectors

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "tests"
PINNED = {
    "layouts.csv": "b514a2203dd9ba542442f2ffec75b100375d0ea0060d282df5b0ce66c98f639e",
    "rects.csv": "bad133d3a8fe481f8905df0f2310ccdcac870c664a896291c6d99f068c8c1522",
    "sequence1.bin": "ecdc4851013d2abf966d4880f5697a942cd10197506cb1bd5d270c78e4a04736",
    "sequence2.bin": "dd1ecb788c5283cfd7c57fd150789519b9f6a12463a6b7294cc0b661aff4d6a5",
    "sequence3.bin": "91a5e922dbaf48d5341c0a80f7314803b5ce9898e91b5d5f88246ebb7a255a93",
    "sequence4.bin": "b2b9c8f02c60ee61d86dbe942a6047196ef581932d3ae253ca3e52eef0d00691",
}
FLAGS = ("--no-hot", "--stack", "8")
CONSUMERS = ("examples/consumer", "examples/uses", "tests/storage", "tests/properties")


def run(*cmd, cwd=ROOT, expected=0, timeout=180):
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    if result.returncode != expected:
        raise RuntimeError(f"{cmd}: estado {result.returncode}\n{result.stdout}{result.stderr}")
    return result


def verify_costs(out):
    for project in ("", *CONSUMERS):
        cwd = ROOT / project
        name = cwd.name
        if project:
            run("nexo", "lock", "--check", cwd=cwd)
        run("nexo", "check", cwd=cwd)
        for option in ("--costs", "--trust"):
            raw = run("nexo", "check", option, "--json", cwd=cwd).stdout
            (out / f"{name}.{option[2:]}.json").write_text(raw)
            report = json.loads(raw)
            assert report["errors"] == []
            if option == "--trust":
                assert all(m["library"] and not m["links"] for m in report["modules"]), report
                if not project:
                    allowed = {"list_room", "list_append", "mem_capacity"}
                    assert {fn["symbol"] for fn in report["functions"]} <= allowed
                continue
            items = {fn["name"]: fn for fn in report["functions"]}
            required = {"storage": ["RoundTrip", "Kernels"], "uses": ["Serve", "Channels"]}
            if not project:
                allocate = {"New", "View<P>.ToBuffer", "View<P>.ToRgba8", "rows.Compact"}
                assert all(items[fn]["allocates"] != "never" for fn in allocate)
                names = {k for k in items if not k.startswith("Test")} - allocate
                assert {"Tight", "Strided", "Adopt", "ExpandInto", "View<P>.Sub"} <= names
            else:
                names = required.get(name, [])
            for key in names:
                fn = items[key]
                assert fn["allocates"] == "never" and fn["certainty"] == "verified", fn
                assert all(u["allocates"] == "never" for u in fn["uses"]), fn
                if project or fn["promises"]:
                    assert set(fn["promises"]) == {"no_alloc", "no_io", "no_suspend", "no_block"}, fn
        doc = run("nexo", "doc", "--json", cwd=cwd).stdout
        assert json.loads(doc)["version"] == "0.1.0"
        (out / f"{name}.doc.json").write_text(doc)


def build(out):
    verify_costs(out)
    run("nexo", "fmt", ".", "--check")
    for args in [(), ("--doc",)]:
        tests = run("nexo", "test", *args)
        print(tests.stdout.rstrip().splitlines()[-1], flush=True)
    run("gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "bench/launch.c", "-o", out / "launch")
    for project in CONSUMERS:
        cwd = ROOT / project
        exe = out / cwd.name
        run("nexo", "build", *FLAGS, "-o", exe, cwd=cwd)
        interpreted = run("nexo", "run", "--no-hot", cwd=cwd).stdout
        actual = run(exe, cwd=cwd).stdout
        assert actual == interpreted, (project, actual, interpreted)
        print(f"{project}: intérprete y ejecutable coinciden.", flush=True)


def measure(out, seconds, limit, *cmd, expected=0):
    p = run(out / "launch", "-1", str(seconds), str(limit), *cmd,
            expected=expected, timeout=seconds + 5)
    match = re.search(r"@usage (\d+) (\d+) (\d+) (\d+) 0$", p.stderr.rstrip())
    assert match, p.stderr
    user, system, rss, code = map(int, match.groups())
    assert code == expected
    return {"user_us": user, "system_us": system, "rss_KiB": rss,
            "limit_KiB": limit, "status": code, "stdout": p.stdout.strip()}


def verify_storage(out):
    results = []
    for w in (1024, 2048, 4096):
        n = w * w * 4
        for mode in ("pages", "kernels", "transfer", "clone"):
            limit = (n if mode == "transfer" else n * 2) // 1024 + 32768
            report = measure(out, 10, limit, out / "storage", mode, str(w))
            live = n * (1 if mode == "transfer" else 2)
            reported, cap, checksum = map(int, report["stdout"].split())
            assert reported == cap == (n if mode in ("transfer", "clone") else live)
            if mode == "pages":
                assert checksum == 64 * n
            elif mode == "clone":
                assert checksum == 54 * n - 27
            elif mode == "transfer":
                assert checksum == 27 * (n - 64 * 4) + sum(range(64)) + 64 * (19 + 71)
            else:
                # En la primera pareja YA de cada fila de origen, Y vale y % 256.
                # La salida consume la primera mitad de las filas del original RGBA.
                source = n // 4 * (12 + 13 + 14 + 15) + sum(y % 256 - 12 for y in range(w))
                first = (3 * 12 + 13) + (3 * 14 + 15)
                dest = w * w // 2 * first + sum(3 * (y % 256 - 12) for y in range(w // 2))
                assert checksum == source + dest
            assert report["rss_KiB"] < live // 1024 + 16384, report
            results.append({"mode": mode, "width": w, "bytes": live, **report})
    # El control duplicado tiene que fallar donde la transferencia sí cupo.
    control = measure(out, 10, 98304, out / "storage", "clone", "4096", expected=101)
    results.append({"mode": "clone_limit", "width": 4096, "bytes": 2 * n, **control})
    (out / "storage.json").write_text(json.dumps(results, indent=2) + "\n")
    return results


def verify_external(out):
    """Un caso manual independiente del generador. Se exige que no invente una semilla."""
    path = out / "external"
    path.mkdir(exist_ok=True)
    frame = bytes([37] * 55)  # Gray8 de 7 × 5 con origen 3, paso 10 y sufijo 5.
    record = bytes([7, 15, 16, 17, 17, 16, 16, 0, 2, 0, 0])  # Fila 0, x = −1.
    (path / "sequence1.bin").write_bytes(frame + record + frame)
    for cmd in (["nexo", "run", "--no-hot", "--"], [out / "properties"]):
        result = run(*cmd, "case", path, "1", cwd=SPEC / "properties")
        assert result.stdout.strip() == "Operaciones de secuencia verificadas: 1."
    invalid = run(out / "properties", "case", path, "5", expected=101)
    assert "Formato de secuencia desconocido" in invalid.stderr


def save_reduced(out, message):
    """Una operación y el estado original bastan para reproducir el primer desacuerdo."""
    failure = re.search(r"CASE (\d+) (\d+)", message)
    if not failure:
        return
    b, k = map(int, failure.groups())
    path = out / "reduced"
    path.mkdir(exist_ok=True)
    data = (out / f"sequence{b}.bin").read_bytes()
    n = 3 + (vectors.SEQ_H - 1) * 3 + vectors.SEQ_H * vectors.SEQ_W * b + 5
    size = n + vectors.SEQ_HEADER
    start = k * size
    (path / f"sequence{b}.bin").write_bytes(data[start:start + n + size])
    for label, command in [("interpreter", ["nexo", "run", "--no-hot", "--"]),
                           ("native", [out / "properties"])]:
        p = subprocess.run([*command, "case", path, str(b)], cwd=SPEC / "properties",
                           text=True, capture_output=True, timeout=20)
        (path / f"{label}.txt").write_text(p.stdout + p.stderr)


def equal_bytes(path, expected):
    data = path.read_bytes()
    assert len(data) == len(expected), path
    for i, (a, b) in enumerate(zip(data, expected, strict=True)):
        if a != b:
            raise AssertionError(f"{path.name} byte {i}: {a} frente a {b}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Directorio temporal de trabajo")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("La verificación exige activar assert en Python.")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.environ.update(VIPS_CONCURRENCY="1", OPENBLAS_NUM_THREADS="1", MALLOC_ARENA_MAX="1")
    assert sys.version_info[:3] == (3, 12, 14)
    for line in (SPEC / "requirements.txt").read_text().splitlines():
        package, expected = line.split("==")
        assert version(package) == expected, (package, expected, version(package))
    print(run("nexo", "--version").stdout.strip(), flush=True)
    vectors.write_rows(out / "layouts.csv", vectors.layouts())
    vectors.write_rows(out / "rects.csv", vectors.rects())
    assert vectors.sequences(out) == [7040, 750, 2033, 177]
    for name, digest in PINNED.items():
        assert sha256((out / name).read_bytes()).hexdigest() == digest, name
    direct, rgba, _ = vectors.crops()
    build(out)
    verify_external(out)
    limited = measure(out, 3, 49152, out / "properties", "limits", out)
    print(limited, flush=True)
    (out / "limits.json").write_text(json.dumps(limited, indent=2) + "\n")
    for name in ("crops.bin", "expanded.bin"):
        (out / name).unlink(missing_ok=True)
    try:
        result = run(out / "properties", "all", out, timeout=30)
    except RuntimeError as exc:
        save_reduced(out, str(exc))
        raise
    assert "Operaciones de secuencia verificadas: 10000." in result.stdout
    print(result.stdout.strip())
    equal_bytes(out / "crops.bin", direct)
    equal_bytes(out / "expanded.bin", rgba)
    for row in verify_storage(out):
        print(row["mode"], row["width"], row["rss_KiB"], "KiB", row["status"])
    print("Verificación funcional correcta. Ver también el perfil de corrección de bench/.")


if __name__ == "__main__":
    main()
