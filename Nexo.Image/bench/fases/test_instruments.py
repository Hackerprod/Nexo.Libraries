"""Pruebas de instrumentos y fallos. No ejecutan la serie de la propuesta."""

from collections import Counter
from itertools import permutations, product
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import design
import instrument
import run
from spec import ENGINES, Job, Route
from reference import cycle


class Plan(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual(len(design.manifest()), 5238)
        full = list(design.schedule())
        self.assertEqual(len(full), 252)
        counts = Counter()
        operations = Counter()
        kinds = Counter()
        for start in range(0, 252, 3):
            block = full[start:start + 3]
            first = block[0]
            self.assertEqual({s.round for s in block}, {start // 18})
            self.assertEqual({s.route.job for s in block}, {first.route.job})
            self.assertEqual({s.cycles for s in block}, {first.cycles})
            engines = tuple(s.route.engine for s in block)
            if first.round < 2:
                self.assertEqual(engines, ENGINES if first.round == 0 else ENGINES[::-1])
                self.assertEqual(first.round + 1, first.factor)
            else:
                counts[first.route.job, first.factor, engines] += 1
                for step in block:
                    operations[step.route.engine] += step.cycles * step.route.job.per_cycle
                    kinds[step.route.kind] += 1
        self.assertEqual(counts, Counter(product(design.JOBS, (1, 2), permutations(ENGINES))))
        self.assertEqual(operations, {e: 37_754_532 for e in ENGINES})
        self.assertEqual(kinds, {"L": 180, "C": 36})
        self.assertEqual([cycle(job) for job in design.JOBS], [17408, 180, 867, 592, 12, 391680])

    def test_only_entrypoints(self):
        base = instrument.baseline()
        self.assertEqual({k for k, v in instrument.sources(base).items()
                          if v != base["build"]["sources"][k]},
                         {"bench/nexo/main.n", "bench/go/main.go", "bench/rust/src/main.rs"})

    def test_process_clock(self):
        clock, resolution = run.process_clock(os.getpid())
        self.assertGreater(resolution, 0)
        begin = time.process_time_ns()
        measured = time.clock_gettime_ns(clock)
        self.assertLessEqual(begin, measured)
        self.assertLessEqual(measured, time.process_time_ns())
        self.assertGreater(run.memory(os.getpid())["Anonymous"], 0)
        proc = subprocess.Popen(["true"])
        proc.wait()
        with self.assertRaises(ProcessLookupError):
            run.process_clock(proc.pid)


class Failures(unittest.TestCase):
    """El hijo simulado ocupa el lugar del primer Nexo dentro de un directorio efímero."""

    def attempt(self, *, marks=design.MARKS, answer="16 1234 2880 4150453 4150453 0 0",
                code=0, delay=0, memory=run.memory, diagnostic="", timeout=2):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            fake = root / "nexo"
            fake.write_text(f"""#!{sys.executable}
import sys, time
for mark in {marks!r}:
    print(mark, flush=True)
    assert input() == 'GO'
    time.sleep({delay})
print({answer!r})
sys.exit({code})
""")
            fake.chmod(0o700)
            out = root / "series"
            with (patch.object(run, "machine", return_value={}),
                  patch.object(design, "check_machine"), patch.object(run, "memory", memory),
                  patch.object(run, "LIMIT_NS", timeout * 10**9),
                  self.assertRaises(Exception)):
                run.execute(root, out, min(os.sched_getaffinity(0)), 0)
            status = json.loads((out / "status.json").read_text())
            self.assertEqual(status["state"], "incompleto")
            self.assertEqual(status["completed"], 0)
            self.assertEqual((out / "records.jsonl").read_bytes(), b"")
            self.assertEqual(status["attempt"]["job"], "6,1,2,1,1")
            self.assertIn(diagnostic, status["reason"])
            return status["attempt"]

    def test_signal(self):
        row = self.attempt(marks="ABW", diagnostic="Se esperaba P")
        self.assertEqual(list(row["signals"]), ["A", "B"])

    def test_timeout(self):
        row = self.attempt(marks="A", delay=2, timeout=0.25, diagnostic="Timeout")
        self.assertEqual(row["exit"], -9)

    def test_exit(self):
        self.assertEqual(self.attempt(code=2, diagnostic="Salida 2")["exit"], 2)

    def test_memory(self):
        def absent(pid):
            raise OSError("sin smaps_rollup")
        row = self.attempt(memory=absent, diagnostic="sin smaps_rollup")
        self.assertIn("cpu_in_ns", row["signals"]["B"])

    def test_sum_capacity_and_dumps(self):
        for answer in ("16 1234 2881 4150453 4150453 0 0", "16 1234 2880 4150453 4150454 0 0"):
            row = self.attempt(answer=answer, diagnostic="Suma, ciclos")
            self.assertEqual(row["stdout"], answer + "\n")
        self.attempt(diagnostic="src.bin")


def consumers(folder, cpu, coordinator):
    """Prueba con el trabajo de TestJob, fuera de los seis identificadores medidos."""
    env = run.machine(folder, cpu, coordinator)
    design.check_machine(env)
    job = Job(6, 3, 0, 1, 1)
    matrix = design.correction()
    for engine in ENGINES:
        route = Route(job, engine)
        control = matrix[route.key]
        argv = ["taskset", "-c", str(cpu),
                *route.command(Path(".."), "correccion", 2, cycle(job))]
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            cwd = Path(temp)
            bad = subprocess.run(argv, cwd=cwd, input=b"NO\n", capture_output=True, timeout=10)
            design.require(bad.stdout == b"A\n" and bad.returncode != 0, "Aceptó un acuse inválido")
            row = {"argv": argv, "round": 0, "index": 0}
            run.measure(row, cwd, run.now() + design.LIMIT_NS)
            run.dumps(row, cwd, job)
            row["expected"] = {k: int(control[k]) for k in design.EXPECTED[2:]}
            row["expected"].update(cycles=2, sum=2 * cycle(job),
                                   dumps=[control["src_sha256"], control["dst_sha256"]])
            design.validate(row, {"argv": argv}, 0)
            print(engine, "acuse inválido rechazado y trabajo 6,3,0,1,1 comprobado")


if __name__ == "__main__":
    if len(sys.argv) == 4:
        consumers(Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3]))
    else:
        unittest.main()
