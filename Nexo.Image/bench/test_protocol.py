"""Verificación en memoria del calendario y del rechazo de registros incompletos o alterados."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import measure

import protocol
import report
from reference import cycle
from spec import calibrate, tests


def example(step, counts):
    r = step.route
    n = 1 if step.phase == "piloto" else step.count(counts)
    sn, dn = (0, 0) if step.phase == "vacio" else (r.job.shape(False)[-1], r.job.shape(True)[-1])
    total = cycle(r.job) * n if n else 0
    batches = [[n, n * 4_000_000, total, sn, sn, dn, dn]]
    controls = step.phase in ("paginas", "vacio")
    cpu = 10 if controls else (3300 if r.label == "nexo" else 1000)
    return {**step.values(counts, batches), "batches": batches, "status": 0, "timeout": 0,
            "cpu_us": cpu, "user_us": cpu, "system_us": 0, "rss_KiB": 1000,
            "wall_ns": 5000, "utc": "2026-12-29T00:00:00.000+00:00"}


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = "breve"
        cls.pilots = [example(step, {}) for step in protocol.pilot_steps(cls.profile)]
        cls.counts = protocol.allocations(cls.profile, cls.pilots)
        cls.samples = [example(step, cls.counts) for step in protocol.steps(cls.profile, 0)]
        cls.records = cls.pilots + cls.samples

    def test_plans(self):
        tests()
        self.assertEqual(protocol.manifest("breve")["max_processes"], 3870)
        self.assertEqual(protocol.manifest("completo")["max_processes"], 20460)
        with self.assertRaises(AssertionError):
            calibrate([(1, 4_000_000), (4, 4_000_000)])

    def test_complete(self):
        counts, series = protocol.validate_all(self.records, self.profile)
        self.assertEqual(len(series), 1)
        self.assertEqual(set(counts.values()), {2, 5})
        lines, comparison = report.reports(self.profile, series)
        self.assertEqual(len(lines), 147)
        self.assertEqual(len(comparison), 30)
        for entry in comparison:
            if not entry["best_L"]:
                self.assertIn("sin_L", entry["notes"])
                self.assertIsNone(entry["ratio"])
            elif entry["metric"] == "rss_KiB":
                self.assertIn("base", entry["notes"])
                self.assertIsNone(entry["ratio"])
            else:
                self.assertEqual(entry["over_threshold"], 1)
                self.assertAlmostEqual(entry["ratio"], 3.3)

    def test_corruption(self):
        for bad in (self.records[:-1], self.records + [self.records[-1]], self.records[::-1]):
            with self.assertRaises((AssertionError, ValueError)):
                protocol.validate_all(bad, self.profile)
        for field in ("seed", "series", "round", "elapsed_ns", "operations", "cpu_us", "sum_actual",
                      "cycles", "active_bytes", "timeout", "status", "src_bytes", "src_cap"):
            row = dict(self.records[-1])
            row[field] += 1
            with self.assertRaises(AssertionError):
                protocol.validate_all(self.records[:-1] + [row], self.profile)

    def test_resume_and_archive(self):
        env = {"cpu": 2, "available": [2], "env": {"GOMAXPROCS": "1"}, "python": "3.12.14",
               "build": {"versions": {"python": "3.12.14"}}}
        with TemporaryDirectory() as tmp, patch("measure.machine", return_value=env):
            path = Path(tmp) / "measure"
            target = Path(tmp) / "archive"
            with patch("measure.invoke", side_effect=[*self.pilots[:3], TimeoutError("pausa")]):
                with self.assertRaises(TimeoutError):
                    measure.execute(Path(tmp), path, self.profile, 2, False)
            self.assertEqual(report.read_json(path, "status")["completed"], 3)
            raw = path / "records.jsonl"
            with raw.open("ab") as stream:
                stream.write(b'{"incompleto"')
            with patch("measure.invoke", side_effect=self.records[3:]):
                measure.execute(Path(tmp), path, self.profile, 2, True)
            self.assertEqual(raw.with_suffix(".partial").read_bytes(), b'{"incompleto"\n')
            result = report.archive(path, target)
            self.assertEqual(result["processes"], 1959)
            self.assertEqual(result, report.verify(target))
            (target / "summary.csv").write_bytes(b"")
            with self.assertRaises(AssertionError):
                report.verify(target)

    def test_repeat(self):
        varied = [dict(r) for r in self.records]
        for row in varied:
            if row["phase"] == "paginas" and row["round"] >= 2:
                row["rss_KiB"] = 1000 + row["round"] * 100
        self.assertTrue(protocol.repeat(varied))
        with self.assertRaises((AssertionError, ValueError)):
            protocol.validate_all(varied, self.profile)
        second = [example(step, self.counts) for step in protocol.steps(self.profile, 1)]
        counts, series = protocol.validate_all(varied + second, self.profile)
        self.assertEqual(len(series), 2)
        self.assertEqual(self.counts, counts)
        self.assertTrue(protocol.noisy(protocol.stats([0] * 11)))
        self.assertTrue(protocol.noisy(protocol.stats(list(range(11)))))


if __name__ == "__main__":
    unittest.main()
