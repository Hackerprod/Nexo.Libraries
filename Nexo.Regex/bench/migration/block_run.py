"""Ejecución serial de un tramo. No se calculan decisiones estadísticas en la ventana."""
from contextlib import contextmanager
import math
import os
import signal
import subprocess
import time

from block_log import Log
from block_trace import identity, sides
from inventory import arena_source
import pairs
import run
import storage
import tables

NAMES = ["old", "new"]


class Backend:
    def __init__(self, root, jobs, cpu):
        self.jobs = jobs
        self.root = root
        self.cpu = cpu
        self.cwd = root / "old/Nexo.Regex"
        self.workers = {}
        self.cancel = None

    def call(self, e, spec, count):
        side, op = e["side"], e["op"]
        if op == "program":
            return self.program(e, spec)
        if op == "open":
            args = pairs.command(self.root, NAMES, self.cpu, spec, side)
            worker = pairs.Worker(self.jobs[spec["case"]], args, self.cwd)
            e["pid"] = worker.proc.pid
            self.workers[side] = worker
            return "READY"
        worker = self.workers[side]
        e["pid"] = worker.proc.pid
        if op == "close":
            worker.close()
            del self.workers[side]
            return [worker.rss, worker.proc.returncode]
        assert op == "response"
        print(count, file=worker.proc.stdin, flush=True)
        received = worker.receive()
        try:
            return [count, *map(int, received.split())]
        except ValueError:
            e["invalid"] = received.replace(str(self.root), "$ROOT")
            raise

    def program(self, e, spec):
        s = e["side"]
        if e["stage"] == "storage":
            kind, n, mode = spec["case"]
            work = self.root / s
            args = ["taskset", "-c", str(self.cpu), work / "bin/measure",
                    work / "storage/plain", kind, str(n), mode]
            timeout = 90
        else:
            case = spec["case"].split(".")[1]
            base = self.root / "observed"
            for ext in (".log", ".tpl", ".out"):
                base.with_suffix(ext).unlink(missing_ok=True)
            args = pairs.command(self.root, NAMES, self.cpu, spec, s) + ["run", case, base]
            timeout = 300
        proc = subprocess.Popen(args, cwd=self.cwd, text=True, start_new_session=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        e["pid"] = proc.pid
        try:
            out, err = proc.communicate(timeout=timeout)
        except BaseException:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
            out, err = proc.communicate()
            e["exit"] = proc.returncode
            e["partial"] = [x.replace(str(self.root), "$ROOT") for x in (out, err)]
            raise
        try:
            assert proc.returncode == 0 and err.startswith("RSS_KiB ")
            rss = int(err.split()[1])
            assert rss > 0
            if e["stage"] == "storage":
                assert out == f"valores {storage.expected(kind, n, mode)}\n"
                return [rss, int(out.split()[1]), proc.returncode]
            data = arena_source(self.root / "data", "run")
            result = run.check(out, "run", case, base, data)
            return dict(result, rss_kib=rss, status=proc.returncode)
        except BaseException:
            e["exit"] = proc.returncode
            e["partial"] = [x.replace(str(self.root), "$ROOT") for x in (out, err)]
            raise


class Series:
    def __init__(self, backend, log, item):
        self.backend = backend
        self.log = log
        self.item = item
        self.spec = item["spec"]
        self.index = item["index"]
        self.sides = sides(item)
        self.counts = dict.fromkeys(self.sides, 1)
        self.ids = {}
        self.created = 0
        self.row = log.series(item, backend.cpu)

    def invoke(self, op, stage, b, j, side):
        if op != "close" and self.backend.cancel:
            raise KeyboardInterrupt(self.backend.cancel)
        if op in ("open", "program"):
            uid = identity(self.row["uid"], self.created)
            self.created += 1
        else:
            uid = self.ids[side]
        e = dict(op=op, stage=stage, epoch=self.epoch, block=b, round=j, side=side, id=uid,
                 cpu=self.backend.cpu, start_ns=time.time_ns(), mono_start_ns=time.monotonic_ns())
        try:
            v = e["value"] = self.backend.call(e, self.spec, self.counts[side])
            if op == "open":
                self.ids[side] = uid
                assert v == "READY"
            elif op == "response":
                tables.check_batch(self.backend.jobs[self.spec["case"]], v, self.counts[side])
            elif op == "close":
                del self.ids[side]
                assert v[0] > 0 and v[1] == 0
            elif stage == "storage":
                assert v[0] > 0 and v[1] == storage.expected(*self.spec["case"]) and v[2] == 0
            else:
                assert v["status"] == 0
                tables.check_arena(v, "run", self.spec["case"].split(".")[1], True)
            return v
        except BaseException as exc:
            e["fault"] = type(exc).__name__
            raise
        finally:
            e["mono_end_ns"] = time.monotonic_ns()
            e["end_ns"] = time.time_ns()
            self.log.event(self.row, e)

    @contextmanager
    def workers(self, order, stage, b):
        try:
            for side in order:
                self.invoke("open", stage, b, -1, side)
            yield
        finally:
            first_error = None
            for side in list(self.ids):
                try:
                    self.invoke("close", stage, b, -1, side)
                except BaseException as exc:
                    first_error = first_error or exc
            if first_error:
                raise first_error

    def calibrate(self):
        with self.workers(self.sides, "calibration", -1):
            pending = set(self.sides)
            j = 0
            while pending:
                for s in pairs.order(self.sides, self.index, j):
                    if s in pending:
                        count, ns, *_ = self.invoke("response", "calibration", -1, j, s)
                        self.counts[s] = pairs.count_after(count, ns)
                        if ns >= 10_000_000:
                            pending.remove(s)
                j += 1
        return "calibrated"

    def attempt(self):
        a = 0
        for b, length in enumerate(self.item["sizes"]):
            start = self.index + self.epoch + a
            with self.workers(pairs.order(self.sides, start, 0), "timing", b):
                for j in range(2+length):
                    stage = "warmup" if j < 2 else "sample"
                    sample = {s: self.invoke("response", stage, b, j, s)
                              for s in pairs.order(self.sides, start, j)}
                    short = [s for s in self.sides if sample[s][1] < pairs.FLOOR]
                    if short:
                        for s in short:
                            count, ns = sample[s][:2]
                            self.counts[s] = max(count+1, math.ceil(count*pairs.TARGET/ns))
                        return "short"
            a += length
        assert a == self.spec["n"]
        return "ok"

    def standalone(self):
        kind = self.item["kind"]
        for k in range(self.spec["n"]):
            for s in pairs.order(self.sides, self.index, k):
                if kind == "memory":
                    with self.workers([s], kind, k):
                        self.invoke("response", kind, k, 0, s)
                else:
                    self.invoke("program", "arena" if kind == "time" else kind, k, 0, s)
        return "ok"

    def phase(self, epoch, fn):
        self.epoch = epoch
        self.log.begin(self.row, epoch)
        try:
            status = fn()
        except BaseException:
            self.log.end(self.row, "failed")
            raise
        self.log.end(self.row, status)
        return status

    def execute(self):
        try:
            if self.item["kind"] in ("storage", "memory") or self.spec["case"].startswith("arena."):
                self.phase(0, self.standalone)
            else:
                self.phase(-1, self.calibrate)
                for e in range(9):
                    if self.phase(e, self.attempt) == "ok":
                        break
                else:
                    raise RuntimeError("Nueve intentos cortos en la serie")
        except BaseException as exc:
            self.log.save(self.row, self.backend.root, exc)
            raise
        self.log.save(self.row, self.backend.root, None)


def segment(folder, schedule, backend, stop=None):
    log = Log(folder)
    cursor = log.head["cursor"]
    slot = next(s for s in schedule["slots"] if s["start"] <= cursor < s["stop"])
    log.start(slot)
    try:
        for i in range(cursor, slot["stop"]):
            if backend.cancel or (folder / "STOP").exists() or (stop and stop(i)):
                break
            item = schedule["items"][i]
            print(f"{i+1}/{len(schedule['items'])} {item['kind']} {item['index']} {item['spec']['case']}",
                  flush=True)
            Series(backend, log, item).execute()
    except BaseException:
        log.finish("failed")
        raise
    reason = "ok" if log.head["cursor"] == slot["stop"] else "stop"
    log.finish(reason)
    return reason
