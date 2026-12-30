"""Casos límite del instrumento. Usa solo observaciones sintéticas y procesos simulados."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import confirm
import design
import journal
import power
import tables


def example(pairs):
    key = dict(group="control", case="known")
    rounds = [{"b": b, "a": a} if i % 2 else {"a": a, "b": b} for i, (a, b) in enumerate(pairs)]
    return tables.comparison(key, "time", rounds, "a", "b", True)


def edges():
    # El valor exacto de B/A se redondea por debajo del umbral con dos divisiones binarias.
    pair = (Fraction(134217728, 1280), Fraction(176160768, 1600))
    assert float(pair[1])/float(pair[0]) < 1.05
    stat = example([pair]*10)
    assert json.loads(stat["exact"])["median"] == "21/20" and "threshold" in design.reasons(stat)
    # Una distancia de una unidad de numerador sigue siendo significativa para la puerta.
    for delta in (-1, 0, 1):
        stat = example([(20*10**18, 21*10**18+delta)]*10)
        assert ("threshold" in design.reasons(stat)) == (delta == 0)
    signs = power.shifts([1/1.05, 1.05]*5, "exclusion")
    independent, blocks = power.curves(signs, 20)
    assert blocks[20] == (0., 0., 1., 1.) and power.upper_bound_size(signs) is None
    assert round(independent[20][0], 6) == .020695 and round(independent[20][2], 6) == .979305
    assert power.four_rounds(signs, 20) == blocks[20]
    dependence = example([(100, 99)]*5 + [(100, 101)]*5)
    flags = power.shifts(json.loads(dependence["ratios"]), "null")
    assert power.curves(flags, 10)[1][10][1] == .07168


class Job:
    def check(self, received, n):
        assert received == [n, 1, 2]


class Fake:
    def __init__(self, job, side, cwd):
        self.error = ""
        self.rss = 512

    def batch(self):
        Fake.step += 1
        short = Fake.step == 25 or (Fake.fail and Fake.step > 2)
        return (80_000_000 if short else 140_000_000, self.count, 1, 2)

    def close(self):
        pass


def attempts():
    for fresh in (False, True):
        spec = dict(sides=["a", "b"], fresh=fresh, rss=False, n=20)
        for index in (0, 1):
            Fake.step, Fake.fail = 0, False
            answer = confirm.independent(Job(), None, spec, index, lambda side: side)
            total = Counter()
            tables.check_operations(dict(answer, spec=spec, index=index), Job(), total)
            assert total["invalid_attempts"] == 1 and total["valid_samples"] == 40
        Fake.step, Fake.fail = 0, True
        answer = dict(spec=spec, index=0, start_ns=1)
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            try:
                confirm.independent(Job(), None, spec, 0, lambda side: side, answer)
            except RuntimeError as exc:
                journal.failure(folder, folder, answer, exc)
            else:
                raise AssertionError("Se aceptaron lotes cortos")
            assert len(journal.failures(folder, [spec])[0]["attempts"]) == 9
            path = folder / "error-1.json"
            path.write_text("{}")
            try:
                journal.failures(folder, [spec])
            except AssertionError:
                pass
            else:
                raise AssertionError("Se aceptó un fallo alterado")


def sample():
    dependence = example([(100, 99)]*5 + [(100, 101)]*5)
    rows = design.allocate([dependence])
    assert len(rows) == 4 and dependence["planned"] >= 20 and dependence["fresh"]
    assert "null2" in design.reasons(dependence)
    ambiguous = example([(21, 20), (20, 21)]*5)
    rows = design.allocate([ambiguous])
    assert "exclusion-unidentified" in ambiguous["unresolved"] and ambiguous["planned"] >= 20
    assert next(r for r in rows if r["scenario"] == "exclusion")["mc2_directed_p"] == 0
    stable = example([(100, 99), (100, 101)]*5)
    design.allocate([stable])
    assert stable["planned"] == 10 and not design.reasons(stable)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--simulate", action="store_true")
    args = p.parse_args()
    edges()
    with patch.object(confirm, "Worker", Fake):
        attempts()
    if args.simulate:
        sample()
    print("Umbral exacto, empates, dependencia y conservación de intentos comprobados")
