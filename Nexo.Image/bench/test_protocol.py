"""Verificación en memoria del calendario y del rechazo de registros incompletos o alterados."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import apps
import measure
import protocol
import report
from reference import cycle
from spec import calibrate, tests


class Clock:
    """Cronología determinista para el lanzador simulado."""

    def __init__(self):
        self.ns = 0

    def monotonic(self):
        return self.ns / 10**9

    def now(self):
        instant = datetime(2026, 12, 29, tzinfo=timezone.utc) + timedelta(microseconds=self.ns // 1000)
        return instant.isoformat(timespec="milliseconds")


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
            "wall_ns": n * 4_000_000 + 500_000, "utc": "2026-12-29T00:00:00.000+00:00"}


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

    def test_record_types_and_wall(self):
        step = protocol.pilot_steps(self.profile)[0]
        row = self.pilots[0]
        for key, bad in [("wall_ns", 0), ("wall_ns", row["elapsed_ns"] - 1),
                         ("seed", -1.0), ("order", False), ("status", False),
                         ("cpu_us", float(row["cpu_us"])), ("utc", "fecha")]:
            with self.subTest(key=key), self.assertRaises((ValueError, AssertionError)):
                protocol.validate(step, {}, {**row, key: bad})
        protocol.validate(step, {}, {**row, "wall_ns": row["elapsed_ns"]})
        # El piloto acumula todos los lotes, no solo el último.
        batches = [row["batches"][0].copy() for _ in range(2)]
        batches[0][1] = 500_000
        batches[1][0] = 4
        batches[1][2] *= 4
        many = {**row, **step.values({}, batches), "batches": batches, "wall_ns": 4_000_000}
        with self.assertRaises(AssertionError):
            protocol.validate(step, {}, many)

    def test_threshold(self):
        ns = [19000038] * 5 + [20000040] + [21000042] * 5
        self.assertEqual(protocol.stats([t / 7168 for t in ns])[3], 5)
        for shift, expected in [(-1, False), (0, False), (1, True)]:
            selected = [19000038 - shift] * 5 + [20000040] + [21000042 + shift] * 5
            self.assertEqual(protocol.noisy(protocol.stats(selected)), expected)
            rows = [dict(r) for r in self.samples]
            times = iter(selected)
            for row in rows:
                if (row["phase"] == "tiempo" and row["route"] == "nexo"
                        and row["job"] == "0,0,0,0,0" and not row["exclude"]):
                    row.update(elapsed_ns=next(times), operations=7168, cycles=7)
            flag = ["0,0,0,0,0", "nexo", "tiempo", "ns_op"]
            self.assertEqual(protocol.repeat(rows), [flag] if expected else [])
            lines, _ = report.reports(self.profile, [rows])
            self.assertEqual(sum(line["time_uncertain"] or 0 for line in lines), int(expected))

    def test_resume_and_archive(self):
        env = {"cpu": 2, "available": [2], "env": {"GOMAXPROCS": "1"}, "python": "3.12.14",
               "build": {"versions": {"python": "3.12.14"}}}
        clock = Clock()
        with (TemporaryDirectory() as tmp, patch("measure.machine", return_value=env),
              patch("measure.time", clock), patch("measure.now", clock.now)):
            path = Path(tmp) / "measure"
            target = Path(tmp) / "archive"

            def run(start, stop):
                iterator = iter(self.records[start:stop])

                def child(*args):
                    row = next(iterator, None)
                    if row is None:
                        raise TimeoutError("pausa")
                    output = dict(row, utc=clock.now())
                    clock.ns += row["wall_ns"] + 500_000
                    return output

                with patch("measure.invoke", side_effect=child):
                    measure.execute(Path(tmp), path, self.profile, 2, bool(start))

            # Interrupciones durante pilotos, en una frontera de ronda y dentro de ella.
            raw = path / "records.jsonl"
            start = 0
            for stop in (3, 48, 195, 197):
                with self.assertRaises(TimeoutError):
                    run(start, stop)
                self.assertEqual(report.read_json(path, "status")["completed"], stop)
                if stop == 3:
                    with raw.open("ab") as stream:
                        stream.write(b'{"incompleto"')
                start = stop
            run(start, len(self.records))
            self.assertEqual(raw.with_suffix(".partial").read_bytes(), b'{"incompleto"\n')
            result = report.archive(path, target)
            self.assertEqual(result["processes"], 1959)
            self.assertEqual(result, report.verify(target))
            events_file = target / "history.jsonl"
            events = events_file.read_text().splitlines()
            events_file.write_text(events[0] + "\n" + events[-1] + "\n")
            with self.assertRaises(AssertionError):
                report.verify(target)
            events_file.write_text("\n".join(events) + "\n")
            records, plan = measure.read_data(raw), report.read_json(path, "manifest")
            history = measure.read_data(events_file)
            resumed = [*history, dict(history[0], utc=clock.now(), existing=len(records)),
                       dict(history[-1], elapsed_s=0)]
            report.validate_history(resumed, plan, records, 1)
            indices = [i for i, h in enumerate(history) if h["event"] == "incompleto"]
            self.assertEqual(len(indices), 4)
            i = indices[2]
            # Un cierre abrupto no siempre deja evento de fallo, ni el primer hito
            # si se produjo justo al cambiar de ronda.
            for cut in (i, i - 1):
                report.validate_history(history[:cut] + history[i + 1:], plan, records, 1)
            for bad in (history[:i + 2] + history[i + 3:], history[:i] + [history[i - 1]] + history[i:]):
                with self.assertRaises(AssertionError):
                    report.validate_history(bad, plan, records, 1)
            late = [*records]
            late[198] = dict(late[198], utc=history[-1]["utc"])
            with self.assertRaises(AssertionError):
                report.validate_history(history, plan, late, 1)
            for key, value in [("event", "serie 0 ronda 7"), ("records", 194),
                               ("elapsed_s", -1), ("utc", "fecha"), ("load", [0, 1])]:
                bad = deepcopy(history)
                bad[i - 1][key] = value
                with self.subTest(key=key), self.assertRaises((ValueError, AssertionError)):
                    report.validate_history(bad, plan, records, 1)
            for index, key, value in [(i + 1, "existing", 194), (i, "step", {}), (-1, "series", 2)]:
                bad = deepcopy(history)
                bad[index][key] = value
                with self.subTest(key=key), self.assertRaises(AssertionError):
                    report.validate_history(bad, plan, records, 1)
            (target / "summary.csv").write_bytes(b"")
            with self.assertRaises(AssertionError):
                report.verify(target)

    def test_applications(self):
        data = {"cases": {}}
        env = {"cpu": 2, "available": [0, 1, 2, 3]}
        clock = Clock()
        for name in apps.CASE:
            server = name == "servidor"
            samples = [[k, 100_000 if server else 10_000, apps.value(name, k)]
                       for k in range(64 if server else 128)]
            workers = [{"cpu": cpu, "user_us": 100, "system_us": 2, "cpu_us": 102,
                        "rss_KiB": 500, "status": 0, "timeout": 0, "samples": deepcopy(samples)}
                       for cpu in (range(4) if server else [2])]
            start = clock.now()
            clock.ns += 10_000_000
            data["cases"][name] = {"start_utc": start, "end_utc": clock.now(), "warmup": 8,
                                   "deadline_s": 60, "processes": workers,
                                   "summary": apps.summary(name, workers),
                                   "release_span_ns": 50_000 if server else None}
        # Se suman latencias por trabajador. Entre servidores simultáneos se solapan.
        apps.verify(data)
        apps.verify(data, env)
        for path, bad in [
            (["ficha", "processes", 0, "rss_KiB"], -1), (["ficha", "processes", 0, "cpu"], 15),
            (["cuadro", "processes", 0, "cpu"], -1), (["servidor", "start_utc"], "sin fecha"),
            (["cuadro", "end_utc"], data["cases"]["ficha"]["start_utc"]),
            (["servidor", "start_utc"], data["cases"]["cuadro"]["start_utc"]),
            (["ficha", "processes", 0, "samples", 0, 1], 10**12),
            (["servidor", "processes", 0, "samples", 0, 1], 6_000_000),
            (["servidor", "processes", 2, "cpu"], 1), (["servidor", "release_span_ns"], 20_000_000),
            (["ficha", "processes", 0, "system_us"], -1), (["ficha", "warmup"], 8.0),
        ]:
            mutated = deepcopy(data)
            dest = mutated["cases"]
            for key in path[:-1]:
                dest = dest[key]
            dest[path[-1]] = bad
            with self.subTest(path=path), self.assertRaises((ValueError, AssertionError)):
                apps.verify(mutated)
        unknown = deepcopy(data)
        unknown["cases"]["servidor"]["processes"][3]["cpu"] = 15
        with self.assertRaises(AssertionError):
            apps.verify(unknown, env)
        with self.assertRaises(AssertionError):
            apps.verify(data, env, protocol.utc(clock.now()))

    def test_runner_revisions(self):
        # Una extracción sin .git debe verificar la atribución histórica y la actual.
        def local(module):
            return report.build.digest(Path(module.__file__))

        with TemporaryDirectory() as tmp, patch("build.sources", return_value={"image.n": "fija"}):
            folder = Path(tmp)
            source = {p.name: report.build.digest(p) for p in apps.PKG.iterdir() if p.is_file()}
            current = {"measure.py": local(measure), "protocol.py": local(protocol)}
            for runner, app in [(report.ORIGINAL_RUNNER, report.ORIGINAL_APPS), (current, local(apps))]:
                env = {"runner": runner, "build": {
                    "sources": {"image.n": "fija"}, "executables": {"launch": "fijo"}}}
                origin = {"script": app, "source": source, "launcher": "fijo"}
                measure.save(folder / "environment.json", env)
                measure.save(folder / "applications.json", {"origin": origin})
                report.verify_sources(folder)
                with patch("protocol.__file__", __file__), self.assertRaises(AssertionError):
                    report.verify_sources(folder)
                with patch("apps.__file__", __file__), self.assertRaises(AssertionError):
                    report.verify_sources(folder)
                measure.save(folder / "applications.json", {"origin": dict(origin, script="0" * 64)})
                with self.assertRaises(AssertionError):
                    report.verify_sources(folder)
                measure.save(folder / "applications.json", {"origin": origin})
                for label in runner:
                    bad = dict(env, runner={**runner, label: "0" * 64})
                    measure.save(folder / "environment.json", bad)
                    with self.assertRaises(AssertionError):
                        report.verify_sources(folder)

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
