"""Ejecución serial de un tramo. No se calculan decisiones estadísticas en la ventana."""
from contextlib import contextmanager
import math
import os
import select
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
RESPONSE_NS = 90_000_000_000
ARENA_NS = 300_000_000_000


def kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class Worker:
    """Un único plazo por línea. No mezclar el búfer de readline con lecturas del descriptor."""
    def __init__(self, job, args, cwd):
        self.root = cwd.parent.parent
        self.rss = 0
        self.aborted = False
        self.proc = subprocess.Popen([*args, *job.args()], cwd=cwd, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, errors="replace", start_new_session=True)
        os.set_blocking(self.proc.stdout.fileno(), False)

    def abort(self, event):
        self.aborted = True
        kill_group(self.proc)
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            event["cleanup_timeout"] = True
        event["exit"] = self.proc.returncode
        # Un escritor que conserve stderr abierto nunca debe bloquear la ruta de fallo.
        fd = self.proc.stderr.fileno()
        os.set_blocking(fd, False)
        try:
            message = os.read(fd, 65536)
        except BlockingIOError:
            message = b""
        if message:
            event["diagnostic"] = message.decode(errors="replace").replace(str(self.root), "$ROOT")
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            try:
                stream.close()
            except BrokenPipeError:
                pass

    def receive(self, event, count=None):
        fd = self.proc.stdout.fileno()
        pending = bytearray()
        started = time.monotonic_ns()
        deadline = started + RESPONSE_NS
        try:
            if count is not None:
                event["requested"] = count
                print(count, file=self.proc.stdin, flush=True)
            while True:
                left = deadline - time.monotonic_ns()
                if left <= 0 or not select.select([fd], [], [], left/1e9)[0]:
                    raise TimeoutError("Línea incompleta al agotarse el plazo")
                try:
                    chunk = os.read(fd, 4096)
                except BlockingIOError:
                    continue
                pending.extend(chunk)
                received = time.monotonic_ns()
                if received > deadline:
                    raise TimeoutError("Línea recibida fuera de plazo")
                if not chunk:
                    raise EOFError("Salida cerrada antes de completar la línea")
                if b"\n" in chunk:
                    if not chunk.endswith(b"\n") or chunk.count(b"\n") != 1:
                        raise ValueError("Más de una respuesta para la misma petición")
                    line = pending.decode("ascii").strip()
                    if count is None and line != "READY":
                        raise ValueError("El trabajador no emitió READY")
                    event["line_ns"] = received - started
                    return line
        except BaseException as exc:
            event["partial"] = pending.decode(errors="replace").replace(str(self.root), "$ROOT")
            if isinstance(exc, TimeoutError):
                event.update(timeout="line", limit_ns=RESPONSE_NS, line_ns=time.monotonic_ns()-started)
            self.abort(event)
            raise

    def close(self, event):
        if self.aborted:
            event["aborted"] = True
            return
        try:
            out, err = self.proc.communicate("0\n", timeout=5)
        except BaseException:
            self.abort(event)
            raise
        if out or not err.startswith("RSS_KiB "):
            event["diagnostic"] = [s.replace(str(self.root), "$ROOT") for s in (out, err)]
            raise ValueError("Respuesta de cierre inválida")
        self.rss = int(err.split()[1])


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
            worker = Worker(self.jobs[spec["case"]], args, self.cwd)
            e["pid"] = worker.proc.pid
            ready = worker.receive(e)
            self.workers[side] = worker
            return ready
        worker = self.workers[side]
        e["pid"] = worker.proc.pid
        if op == "close":
            try:
                worker.close(e)
            finally:
                del self.workers[side]
            return [worker.rss, worker.proc.returncode]
        assert op == "response"
        received = worker.receive(e, count)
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
            timeout = RESPONSE_NS // 1_000_000_000
        else:
            case = spec["case"].split(".")[1]
            base = self.root / "observed"
            for ext in (".log", ".tpl", ".out"):
                base.with_suffix(ext).unlink(missing_ok=True)
            args = pairs.command(self.root, NAMES, self.cpu, spec, s) + ["run", case, base]
            timeout = ARENA_NS // 1_000_000_000
        proc = subprocess.Popen(args, cwd=self.cwd, text=True, start_new_session=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        e["pid"] = proc.pid
        try:
            out, err = proc.communicate(timeout=timeout)
        except BaseException:
            kill_group(proc)
            try:
                out, err = proc.communicate(timeout=5)
            except subprocess.TimeoutExpired as cleanup:
                e["cleanup_timeout"] = True
                out, err = [(x or b"").decode(errors="replace") for x in (cleanup.output, cleanup.stderr)]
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
                if v[1] > RESPONSE_NS:
                    e.update(timeout="internal", limit_ns=RESPONSE_NS)
                    raise TimeoutError("Duración interna del lote superior al plazo")
            elif op == "close":
                del self.ids[side]
                assert e.get("aborted") or (v[0] > 0 and v[1] == 0)
            elif stage == "storage":
                assert v[0] > 0 and v[1] == storage.expected(*self.spec["case"]) and v[2] == 0
            else:
                assert v["status"] == 0 and type(v["ns"]) is int
                if v["ns"] > ARENA_NS:
                    e.update(timeout="internal", limit_ns=ARENA_NS)
                    raise TimeoutError("Duración interna de LangArena superior al plazo")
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
        completed = False
        try:
            for side in order:
                self.invoke("open", stage, b, -1, side)
            yield
            completed = True
        finally:
            first_error = None
            for side in list(self.ids):
                try:
                    self.invoke("close", stage, b, -1, side)
                except BaseException as exc:
                    first_error = first_error or exc
            if first_error and completed:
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
