"""Pruebas del plazo completo y de los límites internos con procesos y relojes de prueba."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import signal
import sys
import tempfile
import time
from unittest.mock import patch

import block_log
import block_run
from block_trace import Replay
import pairs


START = """
import sys, time
for part in ("R", "EA", "D", "Y\\n"):
    sys.stdout.write(part)
    sys.stdout.flush()
    time.sleep(31)
"""

EOF = """
import os, signal, sys
sys.stderr.write("diagnóstico sin cerrar")
sys.stderr.flush()
sys.stdout.write("REA")
sys.stdout.flush()
os.close(1)
signal.pause()
"""

NORMAL = """
import sys, time
print("REA", end="", flush=True)
time.sleep(.002)
print("DY", flush=True)
for line in sys.stdin:
    count = int(line)
    if not count:
        break
    time.sleep(.101)
    print(100000000, end=" ", flush=True)
    time.sleep(.002)
    print(count, 3, 5, flush=True)
print("RSS_KiB 1024", file=sys.stderr)
"""


class Job:
    def args(self):
        return []

    def check(self, values, count):
        assert values == [count, 3, 5]


class Watchdog(Exception):
    pass


def expire(_signum, _frame):
    raise Watchdog("El vigilante externo tuvo que interrumpir la prueba")


def stalled(root, mode):
    path = root / mode
    (path / "old/Nexo.Regex").mkdir(parents=True)
    (path / "identity.json").write_text("{}\n")
    jobs = {"dummy": Job()}
    spec = dict(group="nexo", case="dummy", n=10, sides=["old", "new"], fresh=True, rss=False)
    item = dict(index=0, kind="time", sizes=[1]*10, capacity=1, spec=spec)
    schedule = dict(items=[item], slots=[dict(slot=0, start=0, stop=1)])
    block_log.initialize(path)
    backend = block_run.Backend(path, jobs, 4)
    script, error, fragment = (START, TimeoutError, "READ") if mode == "ready" else (EOF, EOFError, "REA")
    previous = signal.signal(signal.SIGALRM, expire)
    signal.alarm(96 if mode == "ready" else 8)
    start = time.monotonic()
    try:
        with (patch.object(pairs, "command", return_value=[sys.executable, "-u", "-c", script]),
              redirect_stdout(io.StringIO())):
            block_run.segment(path, schedule, backend)
    except error:
        pass
    else:
        raise AssertionError("Se aceptó una línea sin terminar")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
    elapsed = time.monotonic()-start
    records = []
    state = block_log.read(path, schedule, 4, jobs, records.append)
    assert state["cursor"] == 0 and state["failures"] == 1 and not backend.workers
    (e,) = records[0].row["events"]
    assert e["fault"] == error.__name__ and e["op"] == "open" and e["stage"] == "calibration"
    assert e["partial"] == fragment and e["exit"] is not None
    if mode == "ready":
        assert 90 <= elapsed < 96 and e["timeout"] == "line" and e["line_ns"] >= 90_000_000_000
    else:
        assert elapsed < 8 and "diagnóstico sin cerrar" in e["diagnostic"]
    outcome = dict(stage=e["stage"], op=e["op"], fragment=fragment, exception=e["fault"],
                   elapsed_s=round(elapsed, 3), failures=state["failures"], cursor=state["cursor"],
                   live=len(backend.workers))
    if mode == "eof":
        with (patch.object(pairs, "command", return_value=[sys.executable, "-u", "-c", NORMAL]),
              redirect_stdout(io.StringIO())):
            block_run.segment(path, schedule, backend)
        replayed = []
        after = block_log.read(path, schedule, 4, jobs, replayed.append)
        assert after["cursor"] == after["failures"] == 1 and len(replayed) == 2
        assert replayed[0].row == records[0].row and len(replayed[1].samples) == 10
        assert all("line_ns" in x for x in replayed[1].row["events"] if x["op"] != "close")
        assert not backend.workers
        outcome.update(resumed=after["cursor"], prior_failure_preserved=True)
    return outcome


def inject(value, stage, ns):
    if stage == "arena":
        value.update(ns=ns, mib_s=value["input_bytes"]*value["runs"]/(ns*1e-9*2**20))
        value["mib_s_13"] = 13*value["mib_s"]
    else:
        value[1] = ns


def limits(root):
    from itertools import count
    import check_blocks as probes

    class Clocked(probes.Fake):
        injected = False

        def call(self, event, spec, count):
            result = super().call(event, spec, count)
            if not self.injected and event["stage"] == stage and event["op"] in ("program", "response"):
                inject(result, stage, limit+extra)
                self.injected = True
            return result

    checked = []
    for stage in ("calibration", "warmup", "sample", "memory", "arena"):
        limit = 300_000_000_000 if stage == "arena" else 90_000_000_000
        kind = stage if stage in ("memory", "arena") else "time"
        for extra in (0, 1):
            path = root / f"{stage}-{extra}"
            schedule = probes.setup(path, [probes.item(0, 1, 10, kind)])
            backend = Clocked(path)
            ticks = count(1, 400_000_000_000)
            with (patch.object(time, "time_ns", side_effect=ticks),
                  patch.object(time, "monotonic_ns", side_effect=ticks)):
                try:
                    probes.run(path, schedule, backend)
                except TimeoutError:
                    assert extra == 1
                else:
                    assert extra == 0
            assert backend.injected and not backend.live
            state, (trace,) = probes.read(path, schedule, backend)
            assert state["cursor"] == 1-extra and state["failures"] == extra
            if extra:
                bad = next(e for e in trace.row["events"] if "fault" in e)
                assert bad["timeout"] == "internal" and bad["limit_ns"] == limit and bad["stage"] == stage
                continue
            changed = deepcopy(trace.row)
            target = next(e for e in changed["events"] if e["stage"] == stage and e["op"] in ("response", "program"))
            assert target["mono_end_ns"]-target["mono_start_ns"] > limit+1
            inject(target["value"], stage, limit+1)
            try:
                Replay(changed, backend.jobs).verify()
            except AssertionError:
                pass
            else:
                raise AssertionError(f"Replay admitió {stage} sobre el tope")
        checked.append(stage)
    return dict(stages=checked, at_limit=len(checked), rejected_live=len(checked), rejected_replay=len(checked))


def split_lines():
    """Conservar un plazo único y distinguir el último byte en el límite y un ns después."""
    from types import SimpleNamespace
    for extra in (0, 1):
        worker = block_run.Worker.__new__(block_run.Worker)
        worker.proc = SimpleNamespace(stdout=SimpleNamespace(fileno=lambda: 42))
        worker.root = Path("dummy")
        worker.abort = lambda e: e.update(exit=-9)
        waits = []
        def ready(fds, writes, errors, timeout):
            waits.append(timeout)
            return (fds, writes, errors)
        boundary = 90_000_000_000+extra
        ticks = [0, 0, 30_000_000_000, 30_000_000_000, 60_000_000_000, 60_000_000_000, boundary, boundary]
        event = {}
        with (patch.object(time, "monotonic_ns", side_effect=ticks),
              patch.object(block_run.select, "select", side_effect=ready),
              patch.object(block_run.os, "read", side_effect=[b"R", b"EA", b"DY\n"])):
            try:
                line = worker.receive(event)
            except TimeoutError:
                assert extra == 1 and event["timeout"] == "line" and event["partial"] == "READY\n"
            else:
                assert extra == 0 and line == "READY"
        assert waits == [90, 60, 30] and event["line_ns"] == boundary
    return waits


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    parser = argparse.ArgumentParser()
    parser.add_argument("--ready", action="store_true", help="espera real de 90 s al inicio")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        if options.ready:
            result = dict(ready=stalled(root, "ready"))
        else:
            result = dict(delays=split_lines(), limits=limits(root), eof=stalled(root, "eof"))
    print(json.dumps(result, ensure_ascii=False))
