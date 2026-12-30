"""Aislar en receive el coste del envío, falso aviso de lectura y último byte."""
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path("bench/migration").resolve()))
import block_run


def test(extra):
    ns = 10**9
    stamp = 0
    waits = []
    chunks = iter([(11, None), (17, b"100000000 "), (29, b"153 7 9"), (26, b"\n")])

    class Sender(StringIO):
        def flush(self):
            nonlocal stamp
            stamp += 7*ns

    def ready(fds, writers, errors, seconds):
        assert fds == [31] and not writers and not errors
        waits.append(seconds)
        return fds, [], []

    def read(fd, length):
        nonlocal stamp
        delay, chunk = next(chunks)
        stamp += delay*ns
        if chunk is None:
            raise BlockingIOError
        if chunk == b"\n":
            stamp += extra
        return chunk

    worker = block_run.Worker.__new__(block_run.Worker)
    worker.proc = SimpleNamespace(stdin=Sender(), stdout=SimpleNamespace(fileno=lambda: 31))
    worker.root = Path("test")
    worker.abort = lambda row: row.update(exit=-9)
    event = {}
    with (patch.object(block_run.time, "monotonic_ns", side_effect=lambda: stamp),
          patch.object(block_run.select, "select", side_effect=ready),
          patch.object(block_run.os, "read", side_effect=read)):
        try:
            line = worker.receive(event, 153)
        except TimeoutError:
            assert extra == 1 and event["limit_ns"] == 90*ns
            assert event["partial"] == "100000000 153 7 9\n" and event["exit"] == -9
            outcome = "rejected"
        else:
            assert extra in (-1, 0) and line == "100000000 153 7 9"
            outcome = "accepted"
    assert worker.proc.stdin.getvalue() == "153\n" and event["requested"] == 153
    assert waits == [83, 72, 55, 26] and event["line_ns"] == 90*ns + extra
    return dict(waits_seconds=waits, line_ns=event["line_ns"], result=outcome)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    print(json.dumps([test(delta) for delta in (-1, 0, 1)], indent=2))
