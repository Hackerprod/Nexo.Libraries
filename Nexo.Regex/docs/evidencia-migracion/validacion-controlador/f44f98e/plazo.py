"""Trabajador simulado que se queda sin terminar la línea de calibración.

El vigilante externo impide que la prueba se bloquee si no vence el plazo del
controlador. La prueba usa exclusivamente dos procesos Python de prueba.
"""
import contextlib
import io
import json
from pathlib import Path
import signal
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path("bench/migration").resolve()))
import block_log
import block_run
import pairs

WORKER = """
import sys
print("READY",flush=True)
for line in sys.stdin:
    if int(line) == 0:
        break
    sys.stdout.write("140000000 1")
    sys.stdout.flush()
print("RSS_KiB 1000", file=sys.stderr)
"""


class Job:
    def args(self):
        return []


class Watchdog(Exception):
    pass


def expire(number, frame):
    raise Watchdog("La línea sigue incompleta después de 94 s")


def main():
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    spec = dict(group="nexo", case="dummy", n=10, sides=["old","new"], fresh=True, rss=False)
    item = dict(index=0, kind="time", sizes=[1]*10, capacity=1, spec=spec)
    jobs = {"dummy":Job()}
    schedule = dict(items=[item], slots=[dict(slot=0, start=0, stop=1)])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/"old/Nexo.Regex").mkdir(parents=True)
        (path/"identity.json").write_text("{}\n")
        block_log.initialize(path)
        backend = block_run.Backend(path,jobs,3)
        old = signal.signal(signal.SIGALRM, expire)
        signal.alarm(94)
        start = time.monotonic()
        try:
            with patch.object(pairs, "command", return_value=[sys.executable,"-u","-c",WORKER]):
                with contextlib.redirect_stdout(io.StringIO()):
                    block_run.segment(path,schedule,backend)
        except BaseException as error:
            exception = type(error).__name__
        else:
            exception = None
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM,old)
        elapsed = time.monotonic()-start
        traces = []
        status = block_log.read(path,schedule,3,jobs,traces.append)
        assert status["cursor"] == 0 and status["failures"] == 1
        trace = traces[0].row
        faults = [event for event in trace["events"] if "fault" in event]
        assert faults
        print(json.dumps(dict(response_limit=90,external_limit=94,elapsed_seconds=round(elapsed,2),
                              exception=exception,response_fault=faults[0]["fault"],
                              stage=faults[0]["stage"],progress=status["cursor"],
                              failures=status["failures"],workers_open=len(backend.workers),
                              saved_partial="140000000 1" in json.dumps(trace))))
        assert faults[0]["fault"] == "TimeoutError", "El plazo de 90 s no se aplicó a la línea completa"


if __name__ == "__main__":
    main()
