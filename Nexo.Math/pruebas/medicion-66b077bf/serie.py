#!/usr/bin/env python3
"""Reproducible paired timing and RSS launcher for the 66 migration."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import struct
import subprocess
import time

MINIMUM_NS = 100_000_000
TARGET_NS = 125_000_000
ROUNDS = 15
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


def order_for(series: str, round_no: int) -> tuple[str, ...]:
    if series == "compiladores":
        return tuple("XYYX" if round_no % 2 else "YXXY")
    rotation = ROTATIONS[series][(round_no - 1) % 3]
    return rotation


def expected_counts(cases: int) -> dict[str, int]:
    useful = cases * (4 * ROUNDS + 2 * 3 * ROUNDS)
    warmups = cases * (2 + 3 + 3) * 2
    calibrations = cases * (2 + 3 + 3)
    return {"casos": cases, "series": 3, "rondas_por_serie": ROUNDS,
            "útiles": useful, "calentamientos": warmups, "calibraciones_min": calibrations,
            "invocaciones_min": useful + warmups + calibrations}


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
    return state


def append_json(path: Path, obj: dict):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
        stream.flush()


def parse_wait4(stderr: bytes) -> dict:
    values = {key.decode(): int(value) for key, value in
              re.findall(rb"([a-z_]+)=(\d+)", stderr)}
    required = {"rss_kib", "user_us", "system_us"}
    if not required <= values.keys():
        raise ValueError(f"wait4 fields missing: {required - values.keys()}")
    return values


class Launcher:
    def __init__(self, config: dict, wait4: Path, out: Path, cpu: int, simulate: bool):
        self.config, self.wait4, self.out, self.cpu, self.simulate = config, wait4, out, cpu, simulate
        self.samples = out / "muestras.jsonl"
        self.conditions = out / "contexto.jsonl"
        self.samples.write_text("", encoding="utf-8")
        self.conditions.write_text("", encoding="utf-8")
        self.counts = {"útiles": 0, "calentamientos": 0, "calibraciones": 0}
        self.simulated_calls = 0

    def validate_identity(self):
        if len(self.config.get("casos", [])) != 23 or len({c.get("nombre") for c in self.config["casos"]}) != 23:
            raise ValueError("expected 20 main cases and 3 QR cases, each with a unique name")
        if sum(bool(c.get("qr")) for c in self.config["casos"]) != 3:
            raise ValueError("expected exactly three QR cases")
        if set(self.config.get("programas", {})) != {
                "b87", "66", "Eigen", "nalgebra", "b87_QR", "66_QR", "Eigen_QR", "nalgebra_QR"}:
            raise ValueError("program map is incomplete")
        if self.simulate:
            return
        if not self.wait4.is_file():
            raise ValueError("wait4 launcher missing")
        if self.config.get("medidor", {}).get("sha256") != sha_file(self.wait4):
            raise ValueError("wait4 launcher hash mismatch")
        for name, item in self.config["programas"].items():
            path = Path(item["path"])
            if sha_file(path) != item["sha256"]:
                raise ValueError(f"binary hash mismatch: {name}")
        for case in self.config["casos"]:
            path = Path(case["entrada"])
            if sha_file(path) != case["entrada_sha256"]:
                raise ValueError(f"input hash mismatch: {case['nombre']}")
            required_programs = set(SERIES["eigen"]) | set(SERIES["nalgebra"])
            if set(case.get("sumas", {})) != required_programs:
                raise ValueError(f"control values incomplete: {case['nombre']}")
            if set(case.get("salidas_sin_reloj_sha256", {})) != required_programs:
                raise ValueError(f"zero-repetition output hashes incomplete: {case['nombre']}")

    def invoke(self, case: dict, program: str, repetitions: int, stage: str,
               attempt: int, round_no: int, position: int, expected: int | None = None) -> dict:
        if self.simulate:
            self.simulated_calls += 1
            ns = 120_000_000 if stage == "calibración" else 110_000_000
            observed = expected if expected is not None else 0
            stdout = f"{ns} {observed}\n".encode()
            stderr = b"rss_kib=512 user_us=9000 system_us=1000\n"
            rc = 0
        else:
            program_key = program + "_QR" if case.get("qr") else program
            program_path = Path(self.config["programas"][program_key]["path"])
            args = [str(case["entrada"]), *map(str, case["args"]), str(repetitions)]
            proc = subprocess.run([str(self.wait4), str(program_path), *args],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        record = {
            "caso": case["nombre"], "serie": case["serie"], "ronda": round_no,
            "intento": attempt, "fase": stage, "posición": position, "programa": program,
            "repeticiones": repetitions, "lote": case["lote"],
            "entrada_sha256": case["entrada_sha256"], "estado": rc,
            "stdout": stdout.decode("ascii", errors="backslashreplace"),
            "stdout_sha256": sha(stdout), "stderr": stderr.decode("utf-8", errors="replace"),
            "stderr_sha256": sha(stderr),
        }
        program_key = program + "_QR" if case.get("qr") else program
        if self.simulate:
            record["programa_sha256"] = self.config["programas"][program_key]["sha256"]
            record["medidor_sha256"] = "simulation"
        else:
            record["programa_sha256"] = self.config["programas"][program_key]["sha256"]
            record["medidor_sha256"] = self.config["medidor"]["sha256"]
        fields = {}
        try:
            words = stdout.decode("ascii", errors="strict").split()
            if len(words) != 2:
                raise ValueError("benchmark stdout must contain elapsed_ns and control word")
            fields["ns"], fields["control"] = map(int, words)
            fields.update(parse_wait4(stderr))
            fields["control_esperado"] = expected
            fields["control_correcto"] = expected is not None and fields["control"] == expected
        except Exception as exc:
            record["error_parseo"] = str(exc)
        record.update(fields)
        append_json(self.samples, record)
        if rc != 0 or "ns" not in fields or fields["ns"] <= 0 or not fields.get("control_correcto"):
            raise RuntimeError(f"invalid sample preserved in {self.samples}: {record}")
        count_key = {"útil": "útiles", "calentamiento": "calentamientos",
                     "calibración": "calibraciones"}[stage]
        self.counts[count_key] += 1
        return record

    def one_case(self, case: dict, series: str):
        case = dict(case, serie=series)
        programs = SERIES[series]
        if series == "compiladores":
            x, y = "b87", "66"
        else:
            x, y = "b87", "66"
        # Every series has two warmups per program. No warmup is counted in the result.
        rates = {}
        for pos, program in enumerate(programs):
            sums = case["sumas"][program]
            for warm in range(2):
                row = self.invoke(case, program, 2, "calentamiento", 1, warm + 1, pos,
                                  control_word(sums, 2))
                rates.setdefault(program, []).append(row["ns"] / 2)
        reps = max(2, math.ceil(TARGET_NS / min(v for pair in rates.values() for v in pair)))
        reps += reps % 2
        while True:
            calibrations = []
            too_short = False
            for pos, program in enumerate(programs):
                row = self.invoke(case, program, reps, "calibración", 1, 0, pos,
                                  control_word(case["sumas"][program], reps))
                calibrations.append(row)
                too_short |= row["ns"] < MINIMUM_NS
            if not too_short:
                break
            reps = max(reps + 2, math.ceil(reps * 1.5))
            reps += reps % 2
        useful_rows = []
        for round_no in range(1, ROUNDS + 1):
            order = order_for(series, round_no)
            if series == "compiladores":
                order = tuple("b87" if side == "X" else "66" for side in order)
            else:
                # Three programs are visited once per round in a fixed rotation.
                order = ROTATIONS[series][(round_no - 1) % 3]
            append_json(self.conditions, {"caso": case["nombre"], "serie": series,
                         "ronda": round_no, "momento": "inicio", **context(self.cpu)})
            round_rows = []
            for position, program in enumerate(order):
                row = self.invoke(case, program, reps, "útil", 1, round_no, position,
                                  control_word(case["sumas"][program], reps))
                round_rows.append(row)
            append_json(self.conditions, {"caso": case["nombre"], "serie": series,
                         "ronda": round_no, "momento": "fin", **context(self.cpu)})
            useful_rows.extend(round_rows)
            if min(row["ns"] for row in round_rows) < MINIMUM_NS:
                case.setdefault("alertas", []).append({"ronda": round_no, "motivo": "sample below 100 ms"})
        stats = summarize(case, series, useful_rows, reps)
        append_json(self.out / "resumenes.jsonl", stats)
        return stats

    def run(self):
        self.validate_identity()
        config_bytes = json.dumps(self.config, ensure_ascii=False, sort_keys=True,
                                  separators=(",", ":")).encode()
        (self.out / "configuracion.json").write_bytes(config_bytes)
        summaries = []
        for case in self.config["casos"]:
            for series in SERIES:
                summaries.append(self.one_case(case, series))
        expected = expected_counts(len(self.config["casos"]))
        complete = (self.counts["útiles"] == expected["útiles"] and
                    self.counts["calentamientos"] == expected["calentamientos"] and
                    self.counts["calibraciones"] >= expected["calibraciones_min"])
        result = {
            "estado": "simulación reproducible" if self.simulate else
                      "ejecutado" if complete else "incompleto",
            "counts_expected": expected,
            "counts_observed": self.counts,
            "conteos_completos": complete,
            "config_sha256": sha(config_bytes),
            "summaries": summaries,
            "simulated_calls": self.simulated_calls,
        }
        (self.out / "resumen.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        return result


def summarize(case: dict, series: str, rows: list[dict], reps: int) -> dict:
    if series == "compiladores":
        program_order = ("b87", "66")
    else:
        program_order = SERIES[series]
    times = {name: [r["ns"] for r in rows if r["programa"] == name] for name in program_order}
    rstats = {}
    for name, values in times.items():
        med = statistics.median(values)
        mad = statistics.median(abs(x - med) for x in values)
        rstats[name] = {"mediana_ns": med, "MAD_ns": mad, "MAD_rel": mad / med,
                        "p90_ns": percentile(values), "ns_op": med / (reps * case["lote"]),
                        "rss_kib_max": max(r["rss_kib"] for r in rows if r["programa"] == name)}
    ratios = {name: [] for name in program_order[1:]}
    if series == "compiladores":
        block_ratios = []
        pair_ratios = []
        for block in range(ROUNDS):
            block_rows = rows[block * 4:block * 4 + 4]
            pair = []
            for first, second in ((block_rows[0], block_rows[1]), (block_rows[2], block_rows[3])):
                xrow, yrow = (first, second) if first["programa"] == "b87" else (second, first)
                pair.append(yrow["ns"] / xrow["ns"])
            pair_ratios.append(pair)
            block_ratios.append(math.sqrt(pair[0] * pair[1]))
        ratios["66/b87"] = block_ratios
        denominator = rstats["b87"]["mediana_ns"]
        ratio_summary = {"t66/tb87": rstats["66"]["mediana_ns"] / denominator,
                         "mediana_razon_pareada": statistics.median(block_ratios),
                         "medianas_dos_ordenes": [statistics.median(row[i] for row in pair_ratios)
                                                  for i in range(2)],
                         "razones_pareadas_por_bloque": pair_ratios,
                         "razones_pareadas": block_ratios}
    else:
        names = program_order
        per_round = {name: [] for name in names}
        for round_no in range(ROUNDS):
            group = rows[round_no * 3:round_no * 3 + 3]
            by_program = {row["programa"]: row["ns"] for row in group}
            comp = names[2]
            per_round["66"].append(by_program["66"] / by_program[comp])
            per_round["b87"].append(by_program["b87"] / by_program[comp])
        ratio_summary = {f"t{name}/t{names[2]}": rstats[name]["mediana_ns"] / rstats[names[2]]["mediana_ns"]
                         for name in names[:2]}
        ratio_summary.update({f"mediana_razon_pareada_{name}/{names[2]}": statistics.median(values)
                              for name, values in per_round.items() if name in names[:2]})
        ratio_summary["razones_pareadas_por_ronda"] = per_round
    short = any(r["ns"] < MINIMUM_NS for r in rows)
    noisy = any(s["MAD_rel"] > 0.05 for s in rstats.values())
    return {"caso": case["nombre"], "serie": series, "repeticiones": reps, "lote": case["lote"],
            "rondas": {"útiles": len(rows), "rondas": ROUNDS}, "programas": rstats,
            "razones": ratio_summary,
            "estado": "repetir serie completa" if short or noisy else "verificado",
            "muestra_corta": short, "MAD_supera_5_pct": noisy}


def percentile(values: list[float], p: float = 0.90) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    i = int(position)
    return ordered[i] + (ordered[min(i + 1, len(ordered) - 1)] - ordered[i]) * (position - i)


def simulation_config(case_count: int = 23) -> dict:
    programs = {name: {"path": name, "sha256": sha(name.encode())}
                for name in ("b87", "66", "Eigen", "nalgebra")}
    programs.update({name + "_QR": {"path": name + "_QR", "sha256": sha((name + "_QR").encode())}
                     for name in ("b87", "66", "Eigen", "nalgebra")})
    cases = []
    for i in range(case_count):
        sums = {name: [float(i + 1), float(i + 2)] for name in programs}
        cases.append({"nombre": f"case-{i + 1:02}", "entrada": "simulated",
                      "entrada_sha256": sha(f"input-{i}".encode()), "args": [1, 1, 1, 1],
                      "lote": 1, "sumas": sums, "qr": i >= case_count - 3})
    return {"programas": programs, "casos": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--wait4", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cpu", type=int, default=2)
    parser.add_argument("--simulate", action="store_true")
    args = parser.parse_args()
    if not args.simulate and (args.config is None or args.wait4 is None):
        parser.error("--config and --wait4 are required outside simulation")
    config = simulation_config() if args.simulate else json.loads(args.config.read_text())
    if not args.simulate:
        available = os.sched_getaffinity(0)
        if args.cpu not in available:
            parser.error(f"CPU {args.cpu} is outside the inherited affinity")
        os.sched_setaffinity(0, {args.cpu})
    args.out.mkdir(parents=True, exist_ok=False)
    result = Launcher(config, args.wait4 or Path("/dev/null"), args.out, args.cpu, args.simulate).run()
    print(json.dumps({"estado": result["estado"], "counts_expected": result["counts_expected"],
                      "counts_observed": result["counts_observed"], "simulated_calls": result["simulated_calls"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
