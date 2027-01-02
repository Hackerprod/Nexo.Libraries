#!/usr/bin/env python3
"""Sondas independientes del instrumental congelado. Solo usa procesos sintéticos."""
import argparse
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from reconstruir import CASES, MAX_BATCH, PROGRAMS, expected_control, exact_distribution

INSTRUMENT = Path(__file__).resolve().parents[1] / "estabilidad-C3" / "serie_estabilidad.py"
spec = importlib.util.spec_from_file_location("instrumento_c3", INSTRUMENT)
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)


def simulated_config():
    case_names = (*CASES, "QR-16", "QR-96", *(f"Sintético-{i}" for i in range(17)))
    sample = {"args": [1], "entrada": "entrada-sintética", "entrada_sha256": "prueba",
              "lote": 1, "sumas": {p: [0.5, -0.25] for p in ("b87", "66", "Eigen", "nalgebra")},
              "salidas_sin_reloj_sha256": {}}
    cases = [dict(sample, nombre=name, qr=name.startswith("QR-")) for name in case_names]
    programs = {p + suffix: {"path": p + suffix, "sha256": "prueba"}
                for p in ("b87", "66", "Eigen", "nalgebra") for suffix in ("", "_QR")}
    return {"casos": cases, "programas": programs, "medidor": {"sha256": "prueba"}}


class SyntheticProcess:
    """Devuelve una salida válida construida sin funciones del instrumento C3."""

    def __init__(self, outcome):
        self.outcome = iter(outcome)
        self.requests = []

    def __call__(self, args, **_):
        repetitions = int(args[-1])
        self.requests.append((args[1], repetitions))
        value = next(self.outcome, 500_000_000)
        control = expected_control((0.5, -0.25), repetitions)
        if isinstance(value, bytes):
            stdout = value
        else:
            stdout = f"{value} {control}\n".encode("ascii")
        return subprocess.CompletedProcess(args, 0, stdout, b"rss_kib=1 user_us=2 system_us=3\n")


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=self.scratch)
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.cpu = next(iter(os.sched_getaffinity(0)))
        self.config = simulated_config()
        self.launcher = c3.Launcher(self.config, self.config["casos"][:4], Path("config-sintética"),
                                   Path("medidor-sintético"), self.directory, self.cpu)
        self.epoch = 0

    def snapshot(self, _):
        self.epoch += 1
        return {"affinity": [self.cpu], "cpu.max": "400000 100000", "monotonic_ns": self.epoch}

    def run_schedule(self, outcomes, monitor=None, full=False):
        simulator = SyntheticProcess(outcomes)
        with patch.object(c3, "context", side_effect=monitor or self.snapshot), \
                patch.object(c3.subprocess, "run", side_effect=simulator), \
                patch.object(self.launcher, "validate_runtime_identity"):
            if full:
                result = self.launcher.run()
            else:
                result = self.launcher.one_case(self.config["casos"][0], "compiladores")
        return simulator.requests, result

    def read_lines(self, name):
        return [json.loads(line) for line in (self.directory / name).read_text().splitlines()]

    def test_calibration_rounds_up_pair_and_measurements_start_after_threshold(self):
        outcomes = [250_000_000, 251_000_000, 400_000_000, 450_000_000,
                    499_999_999, 900_000_000, 600_000_000, 500_000_000]
        requests, summary = self.run_schedule(outcomes)
        self.assertEqual(requests[:8], [("b87", 2), ("b87", 2), ("66", 2), ("66", 2),
                                        ("b87", 4), ("66", 4), ("b87", 6), ("66", 6)])
        self.assertEqual({reps for _, reps in requests[8:]}, {6})
        self.assertEqual(Counter(program for program, _ in requests[8:]), {"b87": 30, "66": 30})
        self.assertEqual(summary["estado"], "estable")

    def test_exhausted_four_complete_attempts_have_no_useful_rows(self):
        requests, summary = self.run_schedule([500_000_000] * 4 + [499_999_999, 800_000_000] * 4)
        self.assertEqual(len(requests), 12)
        self.assertEqual([reps for _, reps in requests[4::2]], [2, 4, 6, 8])
        self.assertEqual(summary["estado"], "inconcluso")
        self.assertEqual(len(summary["intentos_calibración"]), 4)
        self.assertFalse(any(row["fase"] == "útil" for row in self.read_lines("muestras.jsonl")))

    def test_exact_calibration_and_common_launcher_range(self):
        self.assertTrue(c3.calibration_accepted([700_000_000, 500_000_000]))
        self.assertFalse(c3.calibration_accepted([700_000_000, 499_999_999]))
        self.assertEqual(c3.even_repetitions_for_target(499_999_999, MAX_BATCH - 6), MAX_BATCH)
        with self.assertRaises(OverflowError):
            c3.even_repetitions_for_target(499_999_999, MAX_BATCH)
        with self.assertRaises(ValueError):
            c3.initial_repetitions([{"ns": 1, "repeticiones": 2}])

    def test_mad_and_minimum_on_realistic_edges(self):
        for change, passes in ((0, True), (1, False)):
            times = [190_000_000 - change] * 15 + [210_000_000 + change] * 15
            rows = [{"ns": value, "rss_kib": 1} for value in times]
            self.assertEqual(c3.mad_summary(times)["cumple_MAD_5_pct"], passes)
            self.assertEqual(exact_distribution(rows)["MAD_excede"], not passes)
        exact = c3.mad_summary([100_000_000] * 15)
        under = c3.mad_summary([100_000_000] * 14 + [99_999_999])
        self.assertFalse(exact["muestra_menor_100ms"])
        self.assertTrue(under["muestra_menor_100ms"])

    def test_observed_float_boundary_false_pass_with_extreme_input(self):
        center = 10**16
        outside = center // 20 + 1
        times = [center - outside] * 15 + [center + outside] * 15
        rows = [{"ns": ns, "rss_kib": 1} for ns in times]
        self.assertTrue(exact_distribution(rows)["MAD_excede"])
        self.assertTrue(c3.mad_summary(times)["cumple_MAD_5_pct"])
        print(f"MAD extremo: centro {center} ns, desviación {outside} ns", flush=True)

    def test_quota_change_across_blocks_stops_progress(self):
        def changed(cpu):
            state = self.snapshot(cpu)
            if self.epoch >= 4:
                state["cpu.max"] = "100000 100000"
            return state

        requests, result = self.run_schedule([], monitor=changed, full=True)
        self.assertEqual(len(requests), 6)
        self.assertEqual(result["estado"], "inconcluso")
        self.assertEqual(self.read_lines("fallos.jsonl")[0]["fase"], "identidad/contexto")

    def test_observed_aborted_block_has_no_closing_snapshot(self):
        requests, result = self.run_schedule([500_000_000] * 4 + [b"500000000"], full=True)
        self.assertEqual(len(requests), 5)
        self.assertEqual(result["estado"], "inconcluso")
        rows = self.read_lines("muestras.jsonl")
        self.assertEqual(rows[-1]["stdout_base64"], "NTAwMDAwMDAw")
        self.assertIn("error_parseo", rows[-1])
        snapshots = self.read_lines("contexto.jsonl")
        self.assertEqual(snapshots[-1]["fase"], "calibración")
        self.assertEqual(snapshots[-1]["momento"], "inicio")
        self.assertEqual(len(snapshots), 3)
        print("Salida truncada: 5 invocaciones, 3 snapshots, calibración con solo inicio", flush=True)

    def test_observed_impossible_wall_time_can_receive_full_pilot_pass(self):
        requests, summary = self.run_schedule([], full=True)
        snapshots = self.read_lines("contexto.jsonl")
        self.assertEqual(len(requests), 696)
        self.assertEqual(snapshots[1]["monotonic_ns"] - snapshots[0]["monotonic_ns"], 1)
        self.assertEqual(summary["estado"], "PASS piloto")
        print("Calibración y útiles de 500 ms, cada bloque ocupa 1 ns: PASS piloto", flush=True)

    def test_observed_repeated_rounds_can_pass_group_summary(self):
        rows = [{"programa": p, "ns": 500_000_000, "ronda": 1, "posición": pos}
                for _ in range(15) for pos, p in enumerate(PROGRAMS["eigen"])]
        summary = c3.summarize_stability({"nombre": "sintético"}, "eigen", 2, rows, [])
        self.assertEqual(summary["muestras_útiles"], 45)
        self.assertEqual(summary["estado"], "estable")
        print("45 filas de una ronda e intentos vacíos en el sumario: estable", flush=True)

    def test_native_wait4_exit_and_signal_ambiguity(self):
        script = "import os,signal,sys; os.kill(os.getpid(),signal.SIGTERM) if sys.argv[1]=='signal' else sys.exit(143)"
        child = [sys.executable, "-B", "-c", script]
        baseline = [subprocess.run([*child, arg], capture_output=True) for arg in ("exit", "signal")]
        readings = [subprocess.run([str(self.wait4), *child, arg], capture_output=True)
                    for arg in ("exit", "signal")]
        self.assertEqual([run.returncode for run in baseline], [143, -signal.SIGTERM])
        self.assertEqual([run.returncode for run in readings], [143, 143])
        for reading in readings:
            self.assertEqual(reading.stdout, b"")
            self.assertIn("rss_kib", c3.parse_wait4(reading.stderr))
        print("Terminación directa 143/-15, códigos del wait4 143/143", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--temporal", type=Path, required=True)
    parser.add_argument("--wait4", type=Path)
    options = parser.parse_args()
    with TemporaryDirectory(dir=options.temporal) as work:
        Tests.scratch = Path(work)
        Tests.wait4 = options.wait4
        if Tests.wait4 is None:
            Tests.wait4 = Tests.scratch / "wait4"
            subprocess.run(["cc", "-O2", "-x", "c", str(INSTRUMENT.with_name("wait4.c.original")),
                            "-o", str(Tests.wait4)], check=True)
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
