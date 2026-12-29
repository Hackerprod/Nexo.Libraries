"""Fronteras de decisión y registros sintéticos. No requieren ejecutar el banco."""

from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest

import analysis as a
import design as d
import verify


def fixture():
    matrix = d.correction()
    status = {"state": "completo", "completed": 252, "utc_ns": 1,
              "start_ns": 1, "end_ns": 26_000_000_000,
              "budget_ns": d.BUDGET_NS, "child_limit_ns": d.LIMIT_NS}
    rows = []
    for i, step in enumerate(d.schedule()):
        row = step.identity(i, 2, matrix)
        start = 100_000_000 * i + 2
        got = {**row["expected"], "internal_ns": 900_000}
        row.update(pid=i + 50, exit=0, load=[0.0] * 3, threads=1, resolution_ns=1,
                   start_ns=start, utc_ns=start, end_ns=start + 30_000_000, affinity=[2],
                   observed=got, stdout=" ".join(str(got[k]) for k in d.OUTPUT) + "\n",
                   stderr="", signals={})
        cpu, wall, anon = 0, start, 300
        work = {"nexo": 20000, "rust": 10000, "go": 40000}[row["engine"]]
        for mark in d.MARKS:
            wall += 1_000_000
            signal = {"wall_in_ns": wall, "wall_out_ns": wall + 10}
            if mark != "A":
                if mark == "P":
                    anon += 16210 if step.route.job.j == 11 else 100
                if mark == "W" and row["engine"] == "go":
                    anon += 200
                if mark == "F":
                    anon -= 10
                cpu += step.factor * work if mark == "F" else 100
                signal.update(cpu_in_ns=cpu, cpu_out_ns=cpu + 9,
                              KiB={"Rss": anon + 10, "Anonymous": anon, "Swap": 0})
                cpu += 9
            wall += 10 + (d.WAIT_NS if mark == "E" and step.round == 0 else 0)
            signal["ack_ns"] = wall
            row["signals"][mark] = signal
        rows.append(row)
    return rows, status


class Boundaries(unittest.TestCase):
    def test_statistics(self):
        self.assertEqual(a.stats([1, 2, 3, 4, 5, 6]),
                         {"q1": F(9, 4), "median": F(7, 2), "q3": F(19, 4), "mad": F(3, 2)})
        self.assertEqual(a.relative(a.stats([95] * 3 + [105] * 3)), 5)
        self.assertIsNone(a.relative(a.stats([0] * 6)))
        self.assertIsNone(a.ratio(1, 0))

    def test_cpu(self):
        wait = {"cpu_ES_ns": 24, "wall_ES_ns": 100}
        values = [{"cpu_SF_ns": v, "cpu_ES_ns": 4, "resolution_ns": 4}
                  for v in [95] * 3 + [105] * 3]
        for scaling in [F(5, 4), 3]:
            self.assertEqual(a.cpu_flags(values, wait, scaling), "")
        for scaling in [F(12499, 10000), F(30001, 10000), None]:
            self.assertEqual(a.cpu_flags(values, wait, scaling), "escala")
        wait["cpu_ES_ns"] = 25
        self.assertEqual(a.cpu_flags(values, wait, 2), "reloj")
        wait["cpu_ES_ns"] = 24
        for item in values:
            item["cpu_SF_ns"] = 100
        for metric in ["cpu_ES_ns", "resolution_ns"]:
            values[0][metric] = 5
        self.assertEqual(a.cpu_flags(values, wait, 2), "vacio|resolucion")
        values[0]["cpu_SF_ns"] = 0
        self.assertIn("cero", a.cpu_flags(values, wait, 2))
        for item, ns in zip(values, [94] * 3 + [106] * 3):
            item["cpu_SF_ns"] = ns
        self.assertIn("dispersion", a.cpu_flags(values, wait, 2))

    def test_ram(self):
        reference = F(16_599_626, 1024)
        for sign in (-1, 1):
            limit = reference + sign * reference / 10
            self.assertEqual(a.ram_flags(False, limit), "")
            self.assertEqual(a.ram_flags(True, limit + sign), "swap|preparacion")
        self.assertEqual(a.memory_margin([{"SE_KiB": -65}, {"SE_KiB": 64}]), 65)
        self.assertEqual(a.memory_margin([{"SE_KiB": 0}]), 64)
        self.assertEqual(a.change(-64, 64), "base")
        self.assertEqual(a.change(-65, 64), "descenso")

    def test_signs(self):
        mixed = a.pair_counts([-137, -136, -10, 0, 136, 137], 64 + 72, True)
        self.assertEqual((mixed["below"], mixed["inside"], mixed["above"]), (1, 4, 1))
        self.assertEqual((mixed["negative"], mixed["zero"], mixed["positive"]), (3, 1, 2))
        neg = a.pair_counts([-1] * 5 + [0], 0, True)
        pos = a.pair_counts([1] * 5 + [0], 0, True)
        self.assertEqual(a.reproduced([neg] * 4), "negativo")
        self.assertEqual(a.reproduced([pos] * 4), "positivo")
        for invalid in (mixed, pos, a.pair_counts([-1] * 4 + [0, 0], 0, True),
                        a.pair_counts([-1] * 6, 0, False)):
            self.assertEqual(a.reproduced([neg] * 3 + [invalid]), "inconcluyente")


class Series(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.status = fixture()

    def test_regenerate(self):
        verify.validate_records(self.rows, self.status, 2)
        tables, pairs = verify.tables(self.rows, self.status)
        self.assertEqual([len(tables[name].splitlines()) - 1 for name in verify.TABLES],
                         [252, 36 * 35, 36, 54])
        report = json.loads(tables["totals.json"])
        self.assertEqual(report["dump_bytes"], 181148286)
        self.assertEqual(report["cpu_readings"], 3024)
        self.assertEqual(report["memory_readings"], 1512)
        self.assertEqual(report["cpu_uncertain"] + report["ram_uncertain"], 0)
        self.assertFalse(any(p["job"].startswith(("6,", "9,", "14,")) and
                             p["external"] == "go" for p in pairs))
        counts = Counter((r["metric"], r["reproduced"]) for r in a.comparison(pairs, pairs))
        self.assertEqual(counts["cpu_ns_op", "positivo"], 6)
        self.assertEqual(counts["cpu_ns_op", "negativo"], 3)
        self.assertEqual(counts["WP_KiB", "negativo"], 3)
        with self.assertRaisesRegex(ValueError, "comparten"):
            verify.contrast((self.rows, pairs), (self.rows, pairs))

    def test_controls(self):
        rows = deepcopy(self.rows)
        for row in rows:
            if row["factor"] == 1 and row["engine"] == "nexo" and row["job"].startswith("11,"):
                row["signals"]["P"]["KiB"]["Anonymous"] = 300
            if row["engine"] == "rust" and row["job"].startswith("9,") and row["round"] == 1:
                row["signals"]["W"]["KiB"]["Swap"] = 4
        _, _, controls, pairs = a.analyze(rows)
        self.assertEqual(sum("preparacion" in c["ram_flags"] for c in controls), 6)
        self.assertEqual(sum("swap" in c["ram_flags"] for c in controls), 2)
        self.assertEqual(sum(not c["valid"] for c in pairs), 20)

    def test_handoff(self):
        row = next(r for r in self.rows if not r["discard"] and r["engine"] == "nexo")
        values = a.readings(row)
        self.assertEqual(values["cpu_SF_ns"], 20000 * row["factor"])
        self.assertEqual(values["cpu_ES_ns"], 100)
        self.assertEqual(values["FS_KiB"], -10)
        self.assertEqual(values["cpu_ns_op"], F(values["cpu_SF_ns"], row["operations"]))

    def test_reject_changes(self):
        for path, value in [
            ("factor", True), ("argv", []), ("index", 1), ("discard", 1),
            ("load", [0, 0, float("nan")]), ("exit", 1), ("affinity", [0]),
            ("observed.dumps", []), ("expected.sum", 0), ("observed.src_cap", 0),
            ("signals.E.ack_ns", 1), ("signals.P.cpu_in_ns", 0),
            ("signals.B.cpu_out_ns", 1.0), ("signals.F.KiB.Swap", -1),
            ("signals.S.KiB.Anonymous", 999999), ("end_ns", d.LIMIT_NS * 2),
        ]:
            first = deepcopy(self.rows[0])
            target = first
            *keys, last = path.split(".")
            for k in keys:
                target = target[k]
            target[last] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify.validate_records([first, *self.rows[1:]], self.status, 2)
        with self.assertRaises(ValueError):
            verify.validate_records(self.rows[:-1], self.status, 2)
        with self.assertRaises(ValueError):
            verify.validate_records(self.rows, dict(self.status, end_ns=2 + d.BUDGET_NS), 2)
        with self.assertRaises(ValueError):
            verify.validate_records(self.rows, dict(self.status, state="incompleto"), 2)


class Evidence(unittest.TestCase):
    def test_regeneration_and_mismatch(self):
        with TemporaryDirectory() as directory:
            out = Path(directory)
            for name in verify.ORIGINALS:
                copyfile(verify.PUBLISHED / name, out / name)
            verify.verify(out, generate=True)
            for name in (*verify.TABLES, "totals.json", "SHA256SUMS"):
                self.assertEqual((out / name).read_bytes(), (verify.PUBLISHED / name).read_bytes())
            for name in ("pairs.csv", "manifest.csv", "environment.json", "SHA256SUMS"):
                path = out / name
                before = path.read_bytes()
                path.write_bytes(before + b" ")
                with self.subTest(name=name), self.assertRaises(ValueError):
                    verify.verify(out, generate=True)
                path.write_bytes(before)

    def test_another_series(self):
        rows, _ = fixture()
        pairs = a.analyze(rows)[-1]
        other = deepcopy(rows)
        for row in other:
            row["signals"]["B"]["KiB"]["Rss"] += 4
        comparison = verify.contrast((rows, pairs), (other, a.analyze(other)[-1]))
        self.assertEqual(len(comparison), 27)
        other[100] = rows[100]
        with self.assertRaises(ValueError):
            verify.contrast((rows, pairs), (other, pairs))


if __name__ == "__main__":
    unittest.main()
