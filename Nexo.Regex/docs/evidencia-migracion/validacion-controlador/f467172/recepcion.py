"""Recepción y conservación de intentos en el adaptador real con trabajadores de prueba."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import signal
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path("bench/migration").resolve()))
import block_log
import block_run
import block_trace
import pairs

PYTHON = r"""
import os, signal, sys, time
mode = sys.argv[1]
if mode == "bad-ready":
    print("READY?", flush=True)
    signal.pause()
print("R", end="", flush=True)
time.sleep(.003)
print("EADY", flush=True)
for line_number, line in enumerate(sys.stdin):
    count = int(line)
    if count == 0:
        break
    if mode == "double":
        os.write(1, b"140000000 1 7 9\n140000000 1 7 9\n")
        signal.pause()
    if mode == "invalid":
        os.write(1, b"\xff\n")
        signal.pause()
    if mode == "eof":
        os.write(2, b"open stderr")
        os.write(1, b"140")
        os.close(1)
        signal.pause()
    if mode == "hang" and line_number == 2:
        assert count == 2
        for fragment in (b"1000", b"00000 2", b" 7 9"):
            os.write(1, fragment)
            time.sleep(32)
        print(flush=True)
        continue
    ns = {"cal": 140000000, "short": 99999999}.get(mode, 100000000)
    time.sleep(ns * 1e-9 + .003)
    print(ns, count, end=" ", flush=True)
    time.sleep(.002)
    print("7 9", flush=True)
print("RSS_KiB 998", file=sys.stderr)
"""


class Job:
    def args(self):
        return []

    def check(self, control, count):
        assert control == [count, 7, 9]


class Guard(Exception):
    pass


def expire(signum, frame):
    raise Guard("El controlador sigue bloqueado")


def trial(path):
    (path / "old/Nexo.Regex").mkdir(parents=True)
    (path / "identity.json").write_text("{}\n")
    spec = dict(group="nexo", case="line", sides=["old", "new"], n=10, fresh=True, rss=False)
    entry = dict(index=0, kind="time", sizes=[1]*10, capacity=1, spec=spec)
    schedule = dict(items=[entry], slots=[dict(slot=0, start=0, stop=1)])
    jobs = {"line": Job()}
    block_log.initialize(path)
    errors = {"hang": TimeoutError, "bad-ready": ValueError, "eof": EOFError,
              "invalid": UnicodeDecodeError, "double": ValueError}
    prior = []
    results = []
    for mode in (*errors, "normal"):
        launches = 0
        def command(root, names, cpu, task, side):
            nonlocal launches
            launches += 1
            tag = "cal" if launches <= 2 else "normal"
            if mode == "hang":
                if launches == 3:
                    assert side == "old"
                    tag = "short"
                if launches == 6:
                    assert side == "old"
                    tag = mode
            elif mode != "normal" and launches == (2 if mode == "bad-ready" else 1):
                tag = mode
            return [sys.executable, "-u", "-c", PYTHON, tag]
        backend = block_run.Backend(path, jobs, 3)
        signal.alarm(96 if mode == "hang" else 20)
        try:
            with patch.object(pairs, "command", side_effect=command), redirect_stdout(StringIO()):
                block_run.segment(path, schedule, backend)
        except Exception as error:
            if type(error) is not errors.get(mode):
                raise
        else:
            assert mode == "normal"
        finally:
            signal.alarm(0)
        rows = []
        status = block_log.read(path, schedule, 3, jobs, rows.append)
        assert not backend.workers
        assert len(rows) == len(prior) + 1 and [r.row for r in rows[:-1]] == prior
        assert status["cursor"] == int(mode == "normal") and status["failures"] == len(rows)-status["cursor"]
        row = rows[-1].row
        assert len(status["windows"]) == len(rows)
        prior.append(row)
        result = dict(mode=mode, cursor=status["cursor"], failures=status["failures"], launches=launches,
                      phases=[a["status"] for a in row["attempts"]], workers_left=len(backend.workers))
        results.append(result)
        if mode == "normal":
            assert len(rows[-1].samples) == 10 and len(rows[-1].warm) == 20 and launches == 22
            result.update(samples=10, warmups=20)
            continue
        fault, = [e for e in row["events"] if "fault" in e]
        assert fault["fault"] == errors[mode].__name__ and fault["exit"] is not None
        result.update(exception=fault["fault"], op=fault["op"], stage=fault["stage"], partial=fault["partial"])
        if mode == "hang":
            assert result["phases"] == ["calibrated", "short", "failed"]
            assert fault["op"] == "response" and fault["requested"] == 2 and fault["stage"] == "sample"
            assert fault["timeout"] == "line" and fault["partial"] == "100000000 2 7 9"
            assert 90_000_000_000 <= fault["line_ns"] < 96_000_000_000
            assert any(e.get("aborted") and e["op"] == "close" for e in row["events"])
            assert len([e for e in row["events"] if e["stage"] == "sample" and "value" in e]) == 1
            result.update(elapsed_line_ns=fault["line_ns"], requested=fault["requested"])
        elif mode == "eof":
            assert "open stderr" in fault["diagnostic"] and fault["partial"] == "140"
        elif mode == "bad-ready":
            assert fault["op"] == "open" and fault["partial"] == "READY?\n"
    # Ensayar Replay sin pasar por las huellas del diario.
    rejected = []
    for field, value in (("requested", 0), ("line_ns", -1), ("line_ns", 90_000_000_001)):
        altered = deepcopy(prior[-1])
        event = next(e for e in altered["events"] if e["op"] == "response")
        event[field] = value
        try:
            block_trace.Replay(altered, jobs).verify()
        except AssertionError:
            rejected.append([field, value])
        else:
            raise AssertionError((field, value))
    # Deben rechazarse también dos pérdidas conjuntas en la copia de prueba.
    for file in [path / "failures.jsonl", *path.glob("error-*.json")]:
        file.unlink()
    try:
        block_log.read(path, schedule, 3, jobs)
    except (AssertionError, FileNotFoundError):
        pass
    else:
        raise AssertionError("Los cinco fracasos desaparecieron")
    return dict(trials=results, prior_failures_preserved=len(prior)-1,
                metadata_rejected=rejected, joint_loss_rejected=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    signal.signal(signal.SIGALRM, expire)
    with TemporaryDirectory() as root:
        print(json.dumps(trial(Path(root)), indent=2, ensure_ascii=False))
