"""Pruebas sintéticas adversariales; solo usan invocaciones falsas, no los ELF."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import serie_estabilidad as s

PROGRAMS = ("b87", "66", "Eigen", "nalgebra")
PILOT_NAMES = list(s.PILOT_CASES)


def synthetic_config():
    names = PILOT_NAMES + [f"case-{i:02}" for i in range(17)] + ["QR-16", "QR-96"]
    programs = {name: {"path": f"/synthetic/{name}", "sha256": hashlib.sha256(name.encode()).hexdigest()}
                for name in PROGRAMS}
    programs.update({name + "_QR": {"path": f"/synthetic/{name}_QR",
                                   "sha256": hashlib.sha256((name + "_QR").encode()).hexdigest()}
                     for name in PROGRAMS})
    cases = []
    for index, name in enumerate(names):
        qr = name.startswith("QR-")
        cases.append({"nombre": name, "qr": qr, "entrada": f"/synthetic/{name}.dat",
                      "entrada_sha256": hashlib.sha256(name.encode()).hexdigest(),
                      "args": [1, 2, 3], "lote": 1,
                      "sumas": {program: [float(index + 1), float(index + 2)] for program in PROGRAMS},
                      "salidas_sin_reloj_sha256": {program: hashlib.sha256(program.encode()).hexdigest()
                                                    for program in PROGRAMS}})
    return {"programas": programs, "casos": cases,
            "medidor": {"sha256": "synthetic-wait4"}}


class FakeLauncher(s.Launcher):
    def __init__(self, *args, cal_ns=None, useful_ns=500_000_000, fail_on=None, **kwargs):
        super().__init__(*args, simulate=True, **kwargs)
        self.cal_ns = cal_ns or {1: 500_000_000}
        self.useful_ns = useful_ns
        self.fail_on = fail_on

    def invoke(self, case, program, repetitions, stage, attempt, round_no, position, expected):
        if self.fail_on == (stage, attempt, round_no, position):
            row = {"estado": 7, "fase": stage, "stdout": "", "stderr": "bad", "ns": 1}
            s.append_json(self.samples, row)
            raise RuntimeError("synthetic invocation failure")
        if stage == "calentamiento":
            ns = 100_000_000
        elif stage == "calibración":
            ns = self.cal_ns.get(attempt, 125_000_000)
        else:
            ns = self.useful_ns
        row = {"caso": case["nombre"], "serie": case["serie"], "ronda": round_no,
               "intento": attempt, "fase": stage, "posición": position, "programa": program,
               "repeticiones": repetitions, "lote": case["lote"], "estado": 0,
               "ns": ns, "control": expected, "control_esperado": expected,
               "control_correcto": True, "rss_kib": 512}
        s.append_json(self.samples, row)
        self.counts[{"útil": "útiles", "calentamiento": "calentamientos",
                     "calibración": "calibraciones"}[stage]] += 1
        return row


class CalibrationArithmeticTests(unittest.TestCase):
    def test_next_lot_uses_exact_integer_ratio_and_even_rounding(self):
        self.assertEqual(s.even_repetitions_for_target(250_000_000, 4), 8)
        self.assertEqual(s.even_repetitions_for_target(400_000_000, 4), 6)
        self.assertEqual(s.even_repetitions_for_target(499_999_999, 4), 6)

    def test_adjustment_rejects_nonincreasing_or_invalid_calibration(self):
        for duration in (0, -1, 500_000_000):
            with self.assertRaises(ValueError):
                s.even_repetitions_for_target(duration, 4)

    def test_exact_target_acceptance_and_one_ns_under(self):
        self.assertTrue(s.calibration_accepted([500_000_000, 500_000_000]))
        self.assertFalse(s.calibration_accepted([500_000_000, 499_999_999]))

    def test_common_integer_limit_rejected(self):
        with self.assertRaises(OverflowError):
            s.even_repetitions_for_target(1, s.MAX_REPETITIONS)

    def test_initial_target_uses_slowest_warmup(self):
        rows = [{"ns": 100_000_000, "repeticiones": 2},
                {"ns": 80_000_000, "repeticiones": 2}]
        self.assertEqual(s.initial_repetitions(rows), 14)


class StabilityCutsTests(unittest.TestCase):
    def test_mad_exactly_five_percent_passes_and_one_ns_more_fails(self):
        exact = s.mad_summary([95, 95, 100, 105, 105])
        above = s.mad_summary([94, 94, 95, 100, 105, 106, 106])
        self.assertEqual(exact["MAD_rel"], 0.05)
        self.assertTrue(exact["cumple_MAD_5_pct"])
        self.assertGreater(above["MAD_rel"], 0.05)
        self.assertFalse(above["cumple_MAD_5_pct"])
        edge = s.mad_summary([95_000_000, 100_000_000, 105_000_000])
        over = s.mad_summary([94_999_999, 100_000_000, 105_000_001])
        self.assertTrue(edge["cumple_MAD_5_pct"])
        self.assertFalse(over["cumple_MAD_5_pct"])

    def test_useful_duration_boundary_and_one_ns_below(self):
        self.assertFalse(s.mad_summary([100_000_000] * 15)["muestra_menor_100ms"])
        self.assertTrue(s.mad_summary([99_999_999] * 15)["muestra_menor_100ms"])

    def test_position_order_and_pair_references(self):
        rows = []
        for round_no in range(1, 16):
            order = "XYYX" if round_no % 2 else "YXXY"
            names = tuple("b87" if c == "X" else "66" for c in order)
            for position, name in enumerate(names):
                rows.append({"ns": 500_000_000 + round_no, "programa": name,
                             "posición": position, "orden": order, "ronda": round_no})
        summary = s.summarize_stability({"nombre": "case"}, "compiladores", 8, rows, [])
        self.assertIn("b87|pos0|XYYX", summary["MAD_por_posición_y_orden"])
        self.assertIn("66|pos1|XYYX", summary["MAD_por_posición_y_orden"])
        self.assertEqual(len(summary["pareos_compiladores"]), 30)
        self.assertTrue(all("delta_ns" not in pair for pair in summary["pareos_compiladores"]))
        self.assertEqual(summary["muestras_útiles_esperadas"], 60)
        self.assertEqual(summary["muestras_por_programa"], {"b87": 30, "66": 30})

    def test_exact_projection_and_counts(self):
        self.assertEqual(s.expected_counts(), {"casos": 4, "grupos": 12, "útiles": 600,
                         "calentamientos": 64, "calibraciones_min": 32,
                         "calibraciones_max": 128})


class FullSyntheticFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ["NEXO_TEST_TMP"])
        self.root = Path(self.temp.name)
        self.config_path = self.root / "config.json"
        self.config = synthetic_config()
        raw = json.dumps(self.config, separators=(",", ":")).encode()
        self.config_path.write_bytes(raw)
        self.old_sha = s.SOURCE_CONFIG_SHA256
        s.SOURCE_CONFIG_SHA256 = hashlib.sha256(raw).hexdigest()
        self.pilot = s.validate_source_config(self.config, self.config_path)

    def tearDown(self):
        s.SOURCE_CONFIG_SHA256 = self.old_sha
        self.temp.cleanup()

    def launcher(self, out_name, **kwargs):
        out = self.root / out_name
        out.mkdir()
        return FakeLauncher(self.config, self.pilot, self.config_path, Path("unused-wait4"),
                            out, 1, **kwargs)

    def test_full_positive_pilot_counts_600_64_32(self):
        launcher = self.launcher("positive")
        result = launcher.run()
        self.assertEqual(result["estado"], "PASS piloto")
        self.assertEqual(result["conteos_observados"],
                         {"útiles": 600, "calentamientos": 64, "calibraciones": 32})
        self.assertEqual(len(result["grupos"]), 12)
        self.assertTrue(all(group["estado"] == "estable" for group in result["grupos"]))

    def test_fourth_calibration_attempt_can_pass(self):
        case = dict(self.pilot[0], serie="compiladores")
        launcher = self.launcher("fourth-pass", cal_ns={1: 125_000_000, 2: 125_000_000,
                                                           3: 125_000_000, 4: 500_000_000})
        summary = launcher.one_case(case, "compiladores")
        self.assertEqual(len(summary["intentos_calibración"]), 4)
        self.assertEqual(summary["intentos_calibración"][-1]["t_fast_ns"], 500_000_000)
        self.assertEqual(summary["muestras_útiles"], 60)

    def test_four_failed_calibration_attempts_stop_without_useful_rows(self):
        case = dict(self.pilot[0], serie="compiladores")
        launcher = self.launcher("fourth-fail", cal_ns={1: 125_000_000, 2: 125_000_000,
                                                           3: 125_000_000, 4: 499_999_999})
        summary = launcher.one_case(case, "compiladores")
        self.assertEqual(summary["estado"], "inconcluso")
        self.assertEqual(len(summary["intentos_calibración"]), 4)
        self.assertEqual(launcher.counts["útiles"], 0)

    def test_invalid_identity_missing_and_corrupt_hash_are_rejected(self):
        missing = json.loads(json.dumps(self.config))
        missing["casos"].pop()
        with self.assertRaises(ValueError):
            s.validate_source_config(missing, self.config_path)
        self.config_path.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            s.validate_source_config(self.config, self.config_path)

    def test_quota_or_affinity_change_is_explicit_failure(self):
        out = self.root / "context-change"
        out.mkdir()
        launcher = FakeLauncher(self.config, self.pilot, self.config_path,
                                Path("unused-wait4"), out, 1)
        launcher.environment_anchor = {"affinity": [1], "cpu.max": "max 100000"}
        before = {"affinity": [1], "cpu.max": "max 100000"}
        # El siguiente bloque ya es estable internamente, pero cambió entre bloques.
        after = {"affinity": [1], "cpu.max": "50000 100000"}
        case = self.pilot[0]
        with self.assertRaises(RuntimeError):
            launcher.check_block_context(after, after, case, "compiladores", 3)
        self.assertEqual(launcher.failures[-1]["fase"], "identidad/contexto")


class InvocationFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ["NEXO_TEST_TMP"])
        self.root = Path(self.temp.name)
        self.config = synthetic_config()
        self.case = next(c for c in self.config["casos"] if c["nombre"] == "MM-32x32x32-nueva")
        self.case["serie"] = "compiladores"
        self.out = self.root / "out"
        self.out.mkdir()
        self.launcher = s.Launcher(self.config, [self.case], Path("unused-config"),
                                   Path("unused-wait4"), self.out, 1, simulate=False)

    def tearDown(self):
        self.temp.cleanup()

    def run_fake(self, rc, stdout, stderr):
        class Proc:
            returncode = rc
        Proc.stdout, Proc.stderr = stdout, stderr
        with patch.object(s.subprocess, "run", return_value=Proc):
            return self.launcher.invoke(self.case, "b87", 2, "calibración", 1, 0, 0, 123)

    def test_extra_line_is_rejected_and_raw_bytes_preserved(self):
        with self.assertRaises(RuntimeError):
            self.run_fake(0, b"100 123\nextra\n", b"rss_kib=1 user_us=2 system_us=3\n")
        row = json.loads((self.out / "muestras.jsonl").read_text().splitlines()[-1])
        self.assertEqual(row["stdout_base64"], "MTAwIDEyMwpleHRyYQo=")
        self.assertIn("error_parseo", row)

    def test_truncated_line_is_rejected(self):
        with self.assertRaises(RuntimeError):
            self.run_fake(0, b"100 123", b"rss_kib=1 user_us=2 system_us=3\n")
        row = json.loads((self.out / "muestras.jsonl").read_text().splitlines()[-1])
        self.assertIn("benchmark stdout must be exactly one complete", row["error_parseo"])

    def test_wait4_duplicate_or_truncated_lines_are_rejected(self):
        valid = b"rss_kib=1 user_us=2 system_us=3\n"
        self.assertEqual(s.parse_wait4(valid), {"rss_kib": 1, "user_us": 2, "system_us": 3})
        for malformed in (valid + valid, valid.rstrip(b"\n"), b"rss_kib=1 rss_kib=2 user_us=3 system_us=4\n"):
            with self.assertRaises(ValueError):
                s.parse_wait4(malformed)

    def test_invalid_bytes_are_recoverable(self):
        with self.assertRaises(RuntimeError):
            self.run_fake(0, b"\xff\x00", b"bad\xff")
        row = json.loads((self.out / "muestras.jsonl").read_text().splitlines()[-1])
        self.assertEqual(row["stdout_base64"], "/wA=")
        self.assertEqual(row["stderr_base64"], "YmFk/w==")

    def test_control_mismatch_and_nonzero_signal_convention(self):
        with self.assertRaises(RuntimeError):
            self.run_fake(0, b"100 999\n", b"rss_kib=1 user_us=2 system_us=3\n")
        with self.assertRaises(RuntimeError):
            self.run_fake(143, b"100 123\n", b"rss_kib=1 user_us=2 system_us=3\n")
        row = json.loads((self.out / "muestras.jsonl").read_text().splitlines()[-1])
        self.assertEqual(row["wait4_return_code"], 143)
        self.assertIn("ambiguous", row["wait4_exit_convention"])


if __name__ == "__main__":
    unittest.main()
