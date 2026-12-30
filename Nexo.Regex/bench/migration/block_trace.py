"""Lectura independiente del orden, procesos, intentos, respuestas y controles de D."""
from collections import Counter
from fractions import Fraction
import math

import pairs
import storage
import tables


def sides(item):
    return item["spec"].get("sides", ["old", "new"])


def identity(uid, counter):
    return f"{uid}/{counter}"


def check_windows(events, row):
    clock = row["start_ns"]
    live = {}
    counter = monotonic = 0
    for e in events:
        assert clock <= e["start_ns"] <= e["end_ns"] <= row["end_ns"]
        assert monotonic <= e["mono_start_ns"] <= e["mono_end_ns"]
        clock, monotonic = e["end_ns"], e["mono_end_ns"]
        assert e["cpu"] == row["cpu"] and e["side"] in sides(row["item"])
        if e["op"] in ("open", "program"):
            assert e["id"] == identity(row["uid"], counter)
            counter += 1
        if "fault" in e:
            assert row["status"] == "failed" and e["fault"]
            if "timeout" in e:
                assert e["fault"] == "TimeoutError"
                if e["timeout"] == "line":
                    assert e["op"] in ("open", "response") and isinstance(e["partial"], str)
                    assert e["limit_ns"] == 90_000_000_000 and "exit" in e
                else:
                    assert e["timeout"] == "internal"
                    if e["op"] == "response":
                        assert e["value"][1] > e["limit_ns"] == 90_000_000_000
                    else:
                        assert e["op"] == "program" and e["stage"] == "arena"
                        assert e["value"]["ns"] > e["limit_ns"] == 300_000_000_000
            continue
        if "line_ns" in e:
            assert e["op"] in ("open", "response")
            assert 0 <= e["line_ns"] <= 90_000_000_000 and e["line_ns"] <= monotonic-e["mono_start_ns"]
        if e.get("aborted"):
            assert row["status"] == "failed" and e["op"] == "close"
        assert type(e["pid"]) is int and e["pid"] > 0
        metadata = (e["pid"], e["side"], e["epoch"], e["block"])
        if e["op"] in ("open", "program"):
            assert e["pid"] not in {v[0] for v in live.values()}
            live[e["id"]] = metadata
        else:
            assert live[e["id"]] == metadata
        if e["op"] in ("close", "program"):
            del live[e["id"]]
        if e["op"] == "response":
            ns = e["value"][1]
            assert 0 < ns <= 90_000_000_000 and ns <= monotonic-e["mono_start_ns"]
            assert e.get("requested", e["value"][0]) == e["value"][0]
        elif e["stage"] == "arena":
            ns = e["value"]["ns"]
            assert type(ns) is int and 0 < ns <= 300_000_000_000 and ns <= monotonic-e["mono_start_ns"]
    if row["status"] == "ok":
        assert not live


class FailedAttempt(Exception):
    """Se comprobó la traza de un intento hasta el fallo registrado."""


class Replay:
    def __init__(self, row, jobs):
        self.row = row
        self.item = row["item"]
        self.spec = self.item["spec"]
        self.sides = sides(self.item)
        self.jobs = jobs
        self.index = self.item["index"]
        self.counts = dict.fromkeys(self.sides, 1)
        self.opened = {}
        self.at = 0
        self.phase = 0
        self.summary = Counter()
        self.samples, self.rss, self.warm, self.peaks = [], [], [], []

    def begin(self, epoch):
        self.epoch = epoch
        part = self.row["attempts"][self.phase]
        assert part["epoch"] == epoch and part["start"] == self.at and not self.opened
        self.phase += 1

    def end(self, status):
        p = self.row["attempts"][self.phase-1]
        assert p["status"] == status and p["stop"] == self.at and not self.opened

    def interrupted(self):
        assert self.row["status"] == "failed" and self.row["attempts"][-1]["status"] == "failed"
        assert self.phase == len(self.row["attempts"])
        while self.at < len(self.row["events"]):
            event = self.row["events"][self.at]
            assert event["op"] == "close" and event["epoch"] == self.epoch
            assert event["side"] in self.opened
            uid, pid = self.opened.pop(event["side"])
            assert uid == event["id"] and event.get("pid", pid) == pid
            self.at += 1
        assert not self.opened
        raise FailedAttempt

    def take(self, op, stage, b, j, side):
        events = self.row["events"]
        if self.at == len(events) or (op != "close" and events[self.at]["op"] == "close"):
            assert self.row.get("exception") == "KeyboardInterrupt"
            self.interrupted()
        e = events[self.at]
        self.at += 1
        assert (e["op"], e["stage"], e["epoch"], e["block"], e["round"], e["side"]) == (
            op, stage, self.epoch, b, j, side)
        if "fault" in e:
            assert e["fault"] == self.row["exception"] or any("fault" in f for f in events[self.at:])
            if op == "close":
                self.opened.pop(side)
            self.interrupted()
        if op == "open":
            assert side not in self.opened and e["value"] == "READY"
            self.opened[side] = e["id"], e["pid"]
        elif op != "program":
            assert self.opened[side] == (e["id"], e["pid"])
        if op == "close":
            del self.opened[side]
            rss, status = e["value"]
            assert type(rss) is int and rss > 0 and status == 0
        return e["value"]

    def batch(self, stage, b, j, side):
        value = self.take("response", stage, b, j, side)
        tables.check_batch(self.jobs[self.spec["case"]], value, self.counts[side])
        self.summary[stage] += 1
        return value

    def order(self, epoch, round_number):
        return self.sides[::-1] if (self.index + epoch + round_number) % 2 else self.sides

    def calibration(self):
        self.begin(-1)
        for s in self.sides:
            self.take("open", "calibration", -1, -1, s)
        j, pending = 0, set(self.sides)
        while pending:
            for s in self.order(0, j):
                if s not in pending:
                    continue
                count, ns, *_ = self.batch("calibration", -1, j, s)
                if ns < 10_000_000:
                    self.counts[s] = min(count*100, max(count+1, math.ceil(count*15_000_000/ns)))
                else:
                    self.counts[s] = max(1, math.ceil(count*140_000_000/ns))
                    pending.remove(s)
            j += 1
        for s in self.sides:
            self.take("close", "calibration", -1, -1, s)
        self.end("calibrated")

    def timed(self):
        self.calibration()
        for epoch in range(9):
            self.begin(epoch)
            accepted, peaks, warm = [], [], []
            short = []
            for b, length in enumerate(self.item["sizes"]):
                a = len(accepted)
                sequence = self.order(epoch, a)
                for side in sequence:
                    self.take("open", "timing", b, -1, side)
                for j in range(length+2):
                    stage = "warmup" if j < 2 else "sample"
                    row = {s: self.batch(stage, b, j, s) for s in self.order(epoch, a+j)}
                    (warm if j < 2 else accepted).append(row)
                    short = [s for s in sequence if row[s][1] < 100_000_000]
                    if short:
                        for s in short:
                            self.counts[s] = max(self.counts[s]+1, math.ceil(row[s][0]*140_000_000/row[s][1]))
                        break
                peaks.append({s: self.take("close", "timing", b, -1, s)[0] for s in sequence})
                if short:
                    break
            self.end("short" if short else "ok")
            if short:
                self.summary.update(discarded_pairs=len(accepted), discarded_warmups=len(warm), discarded_attempts=1)
                continue
            assert len(accepted) == self.spec["n"] and len(warm) == 2*len(self.item["sizes"])
            self.samples, self.warm, self.peaks = accepted, warm, peaks
            return
        assert self.row["status"] == "failed" and self.row["exception"] == "RuntimeError"

    def standalone(self):
        self.begin(0)
        kind = self.item["kind"]
        for k in range(self.spec["n"]):
            times, memory = {}, {}
            for s in self.order(0, k):
                if kind == "memory":
                    self.take("open", kind, k, -1, s)
                    self.batch(kind, k, 0, s)
                    memory[s] = self.take("close", kind, k, -1, s)[0]
                elif kind == "storage":
                    rss, result, code = self.take("program", kind, k, 0, s)
                    assert type(rss) is int and rss > 0 and code == 0
                    assert result == storage.expected(*self.spec["case"])
                    memory[s] = rss
                else:
                    assert kind == "time" and self.spec["case"].startswith("arena.")
                    result = self.take("program", "arena", k, 0, s)
                    assert result["status"] == 0
                    tables.check_arena(result, "run", self.spec["case"].split(".")[1], True)
                    memory[s] = result["rss_kib"]
                    times[s] = result
            if times:
                self.samples.append(times)
            self.rss.append(memory)
        self.end("ok")

    def verify(self):
        row = self.row
        assert row["end_ns"] >= row["start_ns"] > 0 and row["status"] in ("ok", "failed")
        check_windows(row["events"], row)
        if row["status"] == "failed":
            assert row["exception"] and "error" in row
            # Reproducir también los intentos descartados y el prefijo anterior al fallo.
            attempts = row["attempts"]
            assert attempts and attempts[-1]["status"] in ("failed", "short")
            if attempts[-1]["status"] == "failed":
                assert attempts[-1]["stop"] == len(row["events"])
        try:
            if self.item["kind"] in ("memory", "storage") or self.spec["case"].startswith("arena."):
                self.standalone()
            else:
                self.timed()
        except FailedAttempt:
            assert row["status"] == "failed"
        assert self.at == len(row["events"]) and self.phase == len(row["attempts"])
        return self

    def times(self):
        if self.warm:
            return [{s: Fraction(v[1], v[0]) for s, v in r.items()} for r in self.samples]
        return [{s: Fraction(v["ns"], v["runs"]) for s, v in r.items()} for r in self.samples]
