#!/usr/bin/env python3
"""Piloto prospectivo de estabilidad, derivado de serie.py original 6113ee8."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import struct
import subprocess
import time

SOURCE_CONFIG_SHA256 = "1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035"
PILOT_CASES = (
    "MM-32x32x32-nueva",
    "MM-128x128x128-nueva",
    "MM-256x256x256-nueva",
    "QR-48",
)
TARGET_NS = 500_000_000
MINIMUM_NS = 100_000_000
MAD_LIMIT = 0.05
ROUNDS = 15
WARMUPS = 2
MAX_ATTEMPTS = 4
MAX_REPETITIONS = 2_147_483_646
SERIES = {
    "compiladores": ("b87", "66"),
    "eigen": ("b87", "66", "Eigen"),
    "nalgebra": ("b87", "66", "nalgebra"),
}
ROTATIONS = {
    "eigen": (("66", "b87", "Eigen"), ("b87", "Eigen", "66"), ("Eigen", "66", "b87")),
    "nalgebra": (("66", "b87", "nalgebra"), ("b87", "nalgebra", "66"), ("nalgebra", "66", "b87")),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def bits(value: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def serial_sum(values) -> float:
    total = 0.0
    for value in values:
        total += float(value)
    return total


def control_word(sums: list[float], repetitions: int) -> int:
    return bits(serial_sum(sums[i % 2] for i in range(repetitions)))


def ceil_div(a: int, b: int) -> int:
    if a < 0 or b <= 0:
        raise ValueError("ceil_div requires a nonnegative numerator and positive denominator")
    return (a + b - 1) // b


def even_repetitions_for_target(ns: int, repetitions: int) -> int:
    """Equivalent to ceil(repetitions*TARGET/(2*ns))*2, using integers only."""
    if ns <= 0 or repetitions <= 0:
        raise ValueError("calibration duration and repetitions must be positive")
    result = 2 * ceil_div(repetitions * TARGET_NS, 2 * ns)
    if result % 2:
        raise ValueError("calibration adjustment is not an even batch")
    if result <= repetitions:
        raise ValueError("calibration adjustment is not strictly increasing")
    if result > MAX_REPETITIONS:
        raise OverflowError("calibration repetitions exceed common launcher range")
    return result


def initial_repetitions(warmup_rows: list[dict]) -> int:
    per_rep = min(row["ns"] // row["repeticiones"] for row in warmup_rows)
    if per_rep <= 0:
        raise ValueError("warmups do not yield a positive integer duration per repetition")
    result = 2 * ceil_div(TARGET_NS, 2 * per_rep)
    result = max(2, result)
    if result > MAX_REPETITIONS:
        raise OverflowError("initial calibration exceeds common launcher range")
    return result


def calibration_accepted(durations_ns: list[int]) -> bool:
    return bool(durations_ns) and min(durations_ns) >= TARGET_NS


def validate_source_config(config: dict, source_path: Path) -> list[dict]:
    if sha_file(source_path) != SOURCE_CONFIG_SHA256:
        raise ValueError("source configuration SHA-256 mismatch")
    cases = config.get("casos", [])
    names = [c.get("nombre") for c in cases]
    if len(cases) != 23 or len(set(names)) != 23:
        raise ValueError("source configuration must contain 23 unique real entries")
    if sum(bool(c.get("qr")) for c in cases) != 3:
        raise ValueError("source configuration must retain exactly three QR entries")
    programs = config.get("programas", {})
    expected_programs = {"b87", "66", "Eigen", "nalgebra", "b87_QR", "66_QR", "Eigen_QR", "nalgebra_QR"}
    if set(programs) != expected_programs:
        raise ValueError("source configuration must retain the same eight programs")
    by_name = {case["nombre"]: case for case in cases}
    if not set(PILOT_CASES) <= by_name.keys():
        raise ValueError("pilot projection names are missing from source configuration")
    pilot = [by_name[name] for name in PILOT_CASES]
    if [case["nombre"] for case in pilot] != list(PILOT_CASES):
        raise ValueError("pilot projection order or identity mismatch")
    if [bool(case.get("qr")) for case in pilot] != [False, False, False, True]:
        raise ValueError("pilot must contain three main cases followed by QR-48")
    for case in cases:
        required = {"args", "entrada", "entrada_sha256", "lote", "nombre", "sumas", "salidas_sin_reloj_sha256"}
        if not required <= case.keys():
            raise ValueError(f"incomplete real case identity: {case.get('nombre')}")
    return pilot


def expected_counts(case_count: int = 4) -> dict:
    groups = case_count * len(SERIES)
    participants = sum(map(len, SERIES.values()))
    useful_per_case = ROUNDS * (4 + len(SERIES["eigen"]) + len(SERIES["nalgebra"]))
    return {"casos": case_count, "grupos": groups, "útiles": case_count * useful_per_case,
            "calentamientos": case_count * WARMUPS * participants,
            "calibraciones_min": case_count * participants,
            "calibraciones_max": case_count * participants * MAX_ATTEMPTS}


def order_for(series: str, round_no: int) -> tuple[str, ...]:
    if series == "compiladores":
        return tuple("XYYX" if round_no % 2 else "YXXY")
    return ROTATIONS[series][(round_no - 1) % 3]


def context(cpu: int) -> dict:
    proc = Path("/proc/stat").read_text().splitlines()
    line = next(x for x in proc if x.startswith(f"cpu{cpu} "))
    names = ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal", "guest", "guest_nice")
    state = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "monotonic_ns": time.monotonic_ns(), "cpu": cpu,
             "ticks": dict(zip(names, map(int, line.split()[1:]))),
             "loadavg": list(os.getloadavg()), "affinity": sorted(os.sched_getaffinity(0))}
    for key, path in (("cpu.stat", Path("/sys/fs/cgroup/cpu.stat")),
                      ("cpu.max", Path("/sys/fs/cgroup/cpu.max")),
                      ("cgroup_cpu_pressure", Path("/sys/fs/cgroup/cpu.pressure")),
                      ("host_cpu_pressure", Path("/proc/pressure/cpu"))):
        state[key] = path.read_text().strip() if path.is_file() else None
    cpufreq = Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq")
    for key, filename in (("governor", "scaling_governor"), ("frequency_khz", "scaling_cur_freq"),
                          ("frequency_min_khz", "scaling_min_freq"),
                          ("frequency_max_khz", "scaling_max_freq")):
        path = cpufreq / filename
        state[key] = path.read_text().strip() if path.is_file() else None
    return state


def append_json(path: Path, obj: dict) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
        stream.flush()


def parse_wait4(stderr: bytes) -> dict:
    match = re.fullmatch(rb"rss_kib=([0-9]+) user_us=([0-9]+) system_us=([0-9]+)\n", stderr)
    if match is None:
        raise ValueError("wait4 stderr must be exactly one complete original-format line")
    return dict(zip(("rss_kib", "user_us", "system_us"), map(int, match.groups())))


class Launcher:
    def __init__(self, source_config: dict, pilot_cases: list[dict], source_path: Path,
                 wait4: Path, out: Path, cpu: int, simulate: bool = False):
        self.config = source_config
        self.cases = pilot_cases
        self.source_path, self.wait4, self.out, self.cpu = source_path, wait4, out, cpu
        self.simulate = simulate
        self.samples = out / "muestras.jsonl"
        self.conditions = out / "contexto.jsonl"
        self.samples.write_text("", encoding="utf-8")
        self.conditions.write_text("", encoding="utf-8")
        self.counts = {"útiles": 0, "calentamientos": 0, "calibraciones": 0}
        self.failures = []
        self.environment_anchor = None

    def validate_runtime_identity(self) -> None:
        # Valida toda la identidad declarada; solo el piloto se ejecuta.
        if not self.simulate:
            if sha_file(self.source_path) != SOURCE_CONFIG_SHA256:
                raise ValueError("source configuration SHA-256 changed")
            if self.config.get("medidor", {}).get("sha256") != sha_file(self.wait4):
                raise ValueError("wait4 launcher hash mismatch")
            for name, item in self.config["programas"].items():
                if sha_file(Path(item["path"])) != item["sha256"]:
                    raise ValueError(f"binary hash mismatch: {name}")
            for case in self.config["casos"]:
                if sha_file(Path(case["entrada"])) != case["entrada_sha256"]:
                    raise ValueError(f"input hash mismatch: {case['nombre']}")
        if os.sched_getaffinity(0) != {self.cpu}:
            raise ValueError("CPU affinity differs from the exact pinned CPU set")

    def check_block_context(self, before: dict, after: dict, case: dict, series: str, round_no: int) -> None:
        changed = {}
        for key in ("affinity", "cpu.max"):
            if before.get(key) != after.get(key):
                changed[key] = {"inicio": before.get(key), "fin": after.get(key)}
            elif self.environment_anchor is not None and before.get(key) != self.environment_anchor.get(key):
                changed[key] = {"ancla": self.environment_anchor.get(key),
                                "bloque": before.get(key)}
        if changed:
            failure = {"caso": case["nombre"], "serie": series, "ronda": round_no,
                       "fase": "identidad/contexto", "motivo": "afinidad o cuota cambió",
                       "cambios": changed}
            self.failures.append(failure)
            append_json(self.out / "fallos.jsonl", failure)
            raise RuntimeError(failure["motivo"])

    def context_boundary(self, case: dict, series: str, stage: str, label: str) -> dict:
        snapshot = context(self.cpu)
        append_json(self.conditions, {"caso": case["nombre"], "serie": series,
                     "fase": stage, "bloque": label, "momento": "inicio", **snapshot})
        return snapshot

    def context_boundary_end(self, case: dict, series: str, stage: str, label: str,
                             before: dict) -> None:
        after = context(self.cpu)
        append_json(self.conditions, {"caso": case["nombre"], "serie": series,
                     "fase": stage, "bloque": label, "momento": "fin", **after})
        self.check_block_context(before, after, case, series, 0)

    def invoke(self, case: dict, program: str, repetitions: int, stage: str,
               attempt: int, round_no: int, position: int, expected: int) -> dict:
        case = dict(case)
        key = program + "_QR" if case.get("qr") else program
        if self.simulate:
            # Synthetic values are supplied only by adversarial tests, never by the CLI.
            raise RuntimeError("simulated invocation requires an injected test double")
        program_path = Path(self.config["programas"][key]["path"])
        args = [str(case["entrada"]), *map(str, case["args"]), str(repetitions)]
        proc = subprocess.run([str(self.wait4), str(program_path), *args],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        record = {"caso": case["nombre"], "serie": case.get("serie"), "ronda": round_no,
                  "intento": attempt, "fase": stage, "posición": position, "programa": program,
                  "repeticiones": repetitions, "lote": case["lote"],
                  "entrada_sha256": case["entrada_sha256"], "estado": rc,
                  "wait4_return_code": rc,
                  "wait4_exit_convention": "128+signal for signal termination; values >=128 are ambiguous with ordinary exit codes",
                  "stdout": stdout.decode("ascii", errors="backslashreplace"),
                  "stdout_base64": base64.b64encode(stdout).decode("ascii"),
                  "stdout_sha256": sha(stdout),
                  "stderr": stderr.decode("utf-8", errors="replace"),
                  "stderr_base64": base64.b64encode(stderr).decode("ascii"),
                  "stderr_sha256": sha(stderr),
                  "programa_sha256": self.config["programas"][key]["sha256"],
                  "medidor_sha256": self.config["medidor"]["sha256"]}
        fields = {}
        try:
            match = re.fullmatch(rb"([0-9]+) ([0-9]+)\n", stdout)
            if match is None:
                raise ValueError("benchmark stdout must be exactly one complete ASCII measurement line")
            fields["ns"], fields["control"] = int(match.group(1)), int(match.group(2))
            fields.update(parse_wait4(stderr))
            fields["control_esperado"] = expected
            fields["control_correcto"] = fields["control"] == expected
        except Exception as exc:
            record["error_parseo"] = str(exc)
        record.update(fields)
        append_json(self.samples, record)
        if rc != 0 or "ns" not in fields or fields["ns"] <= 0 or not fields.get("control_correcto"):
            raise RuntimeError(f"invalid sample preserved in {self.samples}: {record}")
        self.counts[{"útil": "útiles", "calentamiento": "calentamientos",
                     "calibración": "calibraciones"}[stage]] += 1
        return record

    def one_case(self, case: dict, series: str) -> dict:
        case = dict(case, serie=series)
        programs = SERIES[series]
        warm_rows = []
        boundary = self.context_boundary(case, series, "calentamiento", "pareja-2x")
        for pos, program in enumerate(programs):
            for warm_no in range(1, WARMUPS + 1):
                row = self.invoke(case, program, 2, "calentamiento", 0, warm_no, pos,
                                  control_word(case["sumas"][program], 2))
                warm_rows.append(row)
        self.context_boundary_end(case, series, "calentamiento", "pareja-2x", boundary)

        try:
            repetitions = initial_repetitions(warm_rows)
        except Exception as exc:
            self.failures.append({"caso": case["nombre"], "serie": series,
                                  "fase": "calibración", "motivo": str(exc)})
            return {"caso": case["nombre"], "serie": series, "estado": "bloqueado",
                    "motivo": str(exc), "calentamientos": warm_rows}

        calibration_attempts = []
        accepted = False
        for attempt in range(1, MAX_ATTEMPTS + 1):
            rows = []
            boundary = self.context_boundary(case, series, "calibración", f"intento-{attempt}")
            # Una fila por participante con el mismo lote par en cada intento.
            for pos, program in enumerate(programs):
                row = self.invoke(case, program, repetitions, "calibración", attempt, 0, pos,
                                  control_word(case["sumas"][program], repetitions))
                rows.append(row)
            self.context_boundary_end(case, series, "calibración", f"intento-{attempt}", boundary)
            durations = [row["ns"] for row in rows]
            t_fast = min(durations)
            calibration_attempts.append({"intento": attempt, "repeticiones": repetitions,
                                         "t_fast_ns": t_fast, "filas": rows})
            if calibration_accepted(durations):
                accepted = True
                break
            if attempt == MAX_ATTEMPTS:
                break
            try:
                repetitions = even_repetitions_for_target(t_fast, repetitions)
            except Exception as exc:
                self.failures.append({"caso": case["nombre"], "serie": series,
                                      "fase": "calibración", "intento": attempt,
                                      "motivo": str(exc)})
                break
        if not accepted:
            reason = "no se confirmó mínimo de 500 ms en cuatro intentos o menos"
            self.failures.append({"caso": case["nombre"], "serie": series,
                                  "fase": "calibración", "motivo": reason})
            return {"caso": case["nombre"], "serie": series, "estado": "inconcluso",
                    "intentos_calibración": calibration_attempts, "motivo": reason}

        useful_rows = []
        for round_no in range(1, ROUNDS + 1):
            order = order_for(series, round_no)
            if series == "compiladores":
                order = tuple("b87" if value == "X" else "66" for value in order)
            signature = "".join("X" if name == "b87" else "Y" if name == "66" else name for name in order)
            before = context(self.cpu)
            append_json(self.conditions, {"caso": case["nombre"], "serie": series,
                         "ronda": round_no, "momento": "inicio", "orden": list(order), **before})
            round_rows = []
            for position, program in enumerate(order):
                row = self.invoke(case, program, repetitions, "útil", 1, round_no, position,
                                  control_word(case["sumas"][program], repetitions))
                row["orden"] = signature
                round_rows.append(row)
            after = context(self.cpu)
            append_json(self.conditions, {"caso": case["nombre"], "serie": series,
                         "ronda": round_no, "momento": "fin", "orden": list(order), **after})
            self.check_block_context(before, after, case, series, round_no)
            useful_rows.extend(round_rows)
        summary = summarize_stability(case, series, repetitions, useful_rows, calibration_attempts)
        append_json(self.out / "resumenes.jsonl", summary)
        return summary

    def run(self) -> dict:
        self.validate_runtime_identity()
        self.environment_anchor = context(self.cpu)
        if self.environment_anchor["affinity"] != [self.cpu]:
            raise ValueError("initial affinity is not the exact requested singleton CPU")
        cases = []
        for case in self.cases:
            for series in SERIES:
                try:
                    cases.append(self.one_case(case, series))
                except Exception as exc:
                    # invoke() ya anexó stdout/stderr/retorno de la fila que falló.
                    failure = {"caso": case["nombre"], "serie": series,
                               "fase": "ejecución", "motivo": str(exc),
                               "conteos_hasta_fallo": dict(self.counts)}
                    self.failures.append(failure)
                    append_json(self.out / "fallos.jsonl", failure)
                    break
            if self.failures and self.failures[-1].get("fase") == "ejecución":
                break
        expected = expected_counts()
        # Recomprueba fuentes, ejecutables, entradas, medidor y afinidad al cierre.
        try:
            self.validate_runtime_identity()
            final_environment = context(self.cpu)
            if any(final_environment.get(key) != self.environment_anchor.get(key)
                   for key in ("affinity", "cpu.max")):
                raise ValueError("final affinity or cpu.max differs from the initial anchor")
        except Exception as exc:
            failure = {"fase": "identidad_final", "motivo": str(exc)}
            self.failures.append(failure)
            append_json(self.out / "fallos.jsonl", failure)
        complete_data = (self.counts["útiles"] == expected["útiles"] and
                         len(cases) == expected["grupos"] and
                         all(x.get("estado") in ("estable", "fallido") for x in cases))
        result_state = ("PASS piloto" if complete_data and not self.failures and
                        all(x["estado"] == "estable" for x in cases) else
                        "fallido" if complete_data and not self.failures else "inconcluso")
        result = {"estado": result_state, "config_fuente_sha256": SOURCE_CONFIG_SHA256,
                  "selección": list(PILOT_CASES), "conteos_esperados": expected,
                  "conteos_observados": self.counts, "fallos": self.failures, "grupos": cases}
        (self.out / "resumen.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        return result


def mad_summary(values: list[int]) -> dict:
    median = statistics.median(values)
    mad = statistics.median(abs(value - median) for value in values)
    return {"n": len(values), "mediana_ns": median, "MAD_ns": mad,
            "MAD_rel": mad / median if median else None,
            "cumple_MAD_5_pct": bool(median and mad / median <= MAD_LIMIT),
            "muestra_menor_100ms": any(value < MINIMUM_NS for value in values)}


def summarize_stability(case: dict, series: str, reps: int, rows: list[dict], attempts: list[dict]) -> dict:
    participants = SERIES[series]
    by_program = {name: mad_summary([row["ns"] for row in rows if row["programa"] == name])
                  for name in participants}
    by_position_order = {}
    for name in participants:
        for position in sorted({row["posición"] for row in rows if row["programa"] == name}):
            for order in sorted({row.get("orden", "") for row in rows
                                 if row["programa"] == name and row["posición"] == position}):
                values = [row["ns"] for row in rows if row["programa"] == name
                          and row["posición"] == position and row.get("orden") == order]
                if values:
                    by_position_order[f"{name}|pos{position}|{order}"] = mad_summary(values)
    pairs = []
    if series == "compiladores":
        for round_no in range(1, ROUNDS + 1):
            round_rows = [row for row in rows if row["ronda"] == round_no]
            for pair_no, indexes in enumerate(((0, 1), (2, 3)), 1):
                first, second = (round_rows[i] for i in indexes)
                xrow, yrow = (first, second) if first["programa"] == "b87" else (second, first)
                pairs.append({"ronda": round_no, "orden": xrow["orden"], "pareja": pair_no,
                              "posición_X": xrow["posición"], "posición_Y": yrow["posición"],
                              "tipo_orden": "XY" if xrow["posición"] < yrow["posición"] else "YX",
                              "X_fila": [xrow["ronda"], xrow["posición"]],
                              "Y_fila": [yrow["ronda"], yrow["posición"]]})
    short = any(row["ns"] < MINIMUM_NS for row in rows)
    noisy = any(not summary["cumple_MAD_5_pct"] for summary in by_program.values())
    expected_rows = ROUNDS * (4 if series == "compiladores" else len(participants))
    expected_per_program = 30 if series == "compiladores" else ROUNDS
    counts_per_program = {name: sum(row["programa"] == name for row in rows) for name in participants}
    participant_rows_complete = all(counts_per_program[name] == expected_per_program for name in participants)
    return {"caso": case["nombre"], "serie": series, "repeticiones": reps,
            "intentos_calibración": [{"intento": x["intento"], "repeticiones": x["repeticiones"],
                                      "t_fast_ns": x["t_fast_ns"]} for x in attempts],
            "programas": by_program, "MAD_por_posición_y_orden": by_position_order,
            "pareos_compiladores": pairs,
            "muestras_útiles": len(rows), "muestras_útiles_esperadas": expected_rows,
            "muestras_por_programa": counts_per_program,
            "muestra_menor_100ms": short,
            "MAD_supera_5_pct": noisy,
            "estado": "estable" if len(rows) == expected_rows and participant_rows_complete and not short and not noisy
                      else "fallido"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True,
                        help="configuración C original, SHA-256 fijado en el instrumento")
    parser.add_argument("--wait4", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    pilot_cases = validate_source_config(config, args.config)
    available = os.sched_getaffinity(0)
    if args.cpu not in available:
        parser.error(f"CPU {args.cpu} is outside inherited affinity")
    os.sched_setaffinity(0, {args.cpu})
    args.out.mkdir(parents=True, exist_ok=False)
    launcher = Launcher(config, pilot_cases, args.config, args.wait4, args.out, args.cpu)
    result = launcher.run()
    print(json.dumps({"estado": result["estado"], "conteos_observados": result["conteos_observados"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
