#!/usr/bin/env python3
"""Validate all zero-repetition outputs and create the fixed series config."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import scipy.linalg as la


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path: Path, data: dict):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--inputs-main", type=Path, required=True)
    parser.add_argument("--inputs-qr", type=Path, required=True)
    parser.add_argument("--binaries", type=Path, required=True,
                        help="JSON with main/qr maps for b87, 66, Eigen and nalgebra")
    parser.add_argument("--wait4", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    package, main_inputs, qr_inputs = map(lambda x: x.resolve(),
                                         (args.package, args.inputs_main, args.inputs_qr))
    program_paths = json.loads(args.binaries.read_text())
    required = {"b87", "66", "Eigen", "nalgebra"}
    if set(program_paths.get("main", {})) != required or set(program_paths.get("qr", {})) != required:
        parser.error("both program maps must name b87, 66, Eigen and nalgebra")
    for name in required:
        for key in ("main", "qr"):
            path = Path(program_paths[key][name]).resolve()
            if not path.is_file():
                parser.error(f"missing {key} executable for {name}")
            program_paths[key][name] = str(path)
    wait4 = args.wait4.resolve()
    if not wait4.is_file():
        parser.error("wait4 executable is missing")
    args.out.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(package / "benchmarks"), str(package / "benchmarks/qr")]
    import datos
    import comparar

    executables = {}
    for kind in ("main", "qr"):
        for name, raw in program_paths[kind].items():
            key = name + "_QR" if kind == "qr" else name
            path = Path(raw)
            executables[key] = {"path": raw, "sha256": file_sha(path)}

    cases, report = [], {"programas": {n: e["sha256"] for n, e in executables.items()},
                        "principal": {}, "qr": {},
                        "manifiestos": {"principal": file_sha(main_inputs / "entradas.json"),
                                        "qr": file_sha(qr_inputs / "entradas.json")}}
    for case in datos.cases():
        input_path = main_inputs / case.filename
        banks = list(datos.make(case))
        expected = np.array([datos.reference(case, bank) for bank in banks])
        sums, output_hashes = {}, {}
        for name in sorted(required):
            proc = subprocess.run(
                [program_paths["main"][name], str(input_path), str(case.op), str(case.m),
                 str(case.k), str(case.n), "0"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                check=False)
            if proc.returncode:
                raise RuntimeError(f"{case.name}/{name}: exit {proc.returncode}: "
                                   f"{proc.stderr.decode('utf-8', errors='replace')}")
            result = datos.verify(case, banks, expected, proc.stdout.decode("ascii", errors="strict"))
            sums[name], output_hashes[name] = result["sumas"], digest(proc.stdout)
        report["principal"][case.name] = {"entrada_sha256": file_sha(input_path),
                                           "salidas_sha256": output_hashes, "sumas": sums}
        cases.append({"nombre": case.name, "entrada": str(input_path.resolve()),
                      "entrada_sha256": file_sha(input_path),
                      "salidas_sin_reloj_sha256": output_hashes, "args": [case.op, case.m, case.k, case.n],
                      "lote": case.batch, "sumas": sums})

    for case in comparar.CASES:
        input_path = qr_inputs / case.filename
        banks = list(comparar.banks(case))
        condition = max(float(np.linalg.cond(a)) for a, _, _ in banks)
        limit = 128 * case.m * datos.EPS
        if condition > 1000:
            raise ValueError(f"condition number too high: {case.name} {condition}")
        sums, output_hashes = {}, {}
        for name in sorted(required):
            proc = subprocess.run(
                [program_paths["qr"][name], str(input_path), str(case.m), "0"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            if proc.returncode:
                raise RuntimeError(f"{case.name}/{name}: exit {proc.returncode}: "
                                   f"{proc.stderr.decode('utf-8', errors='replace')}")
            values = np.fromstring(proc.stdout.decode("ascii", errors="strict"), sep="\n",
                                   dtype="<u8").view("<f8").reshape((2, case.m))
            errors, residuals = [], []
            for value, (matrix, rhs, solution) in zip(values, banks):
                errors.append(float(np.linalg.norm(solution - value, ord=np.inf) /
                                    np.linalg.norm(solution, ord=np.inf)))
                scale = np.linalg.norm(matrix, np.inf) * np.linalg.norm(value, np.inf) + np.linalg.norm(rhs, np.inf)
                residuals.append(float(np.linalg.norm(matrix @ value - rhs, np.inf) / scale))
            if max(errors) > limit * condition or max(residuals) > limit:
                raise ValueError(f"QR oracle mismatch: {case.name}/{name}, "
                                 f"error={max(errors)}, residual={max(residuals)}")
            sums[name] = [comparar.serial_sum(value) for value in values]
            output_hashes[name] = digest(proc.stdout)
        report["qr"][case.name] = {"entrada_sha256": file_sha(input_path),
                                    "salidas_sha256": output_hashes, "sumas": sums,
                                    "condition_2": condition, "error_max": max(errors),
                                    "residuo_max": max(residuals)}
        cases.append({"nombre": case.name, "entrada": str(input_path.resolve()),
                      "entrada_sha256": file_sha(input_path),
                      "salidas_sin_reloj_sha256": output_hashes, "args": [case.m],
                      "lote": 1, "sumas": sums, "qr": True})

    config = {"programas": executables,
              "medidor": {"path": str(wait4), "sha256": file_sha(wait4)}, "casos": cases}
    report["conteos"] = {"casos": len(cases), "series": 3, "rondas": 15,
                         "muestras_útiles": len(cases) * (4 * 15 + 2 * 3 * 15),
                         "calentamientos": len(cases) * 8 * 2,
                         "calibraciones_mínimas": len(cases) * 8,
                         "invocaciones_mínimas": len(cases) * (4 * 15 + 2 * 3 * 15 + 8 * 3)}
    report["medidor_sha256"] = file_sha(wait4)
    save(args.out / "preflight.json", report)
    save(args.out / "config.json", config)
    print(json.dumps(report["conteos"], ensure_ascii=False))


if __name__ == "__main__":
    main()
