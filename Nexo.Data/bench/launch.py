"""Lanzador Linux ligero. Ejecutar con python3 -I -S. Solo él recoge al hijo medido."""
import errno
import json
import os
import select
import subprocess
import sys
import time
import tty


def launch(command, capture, timeout, terminal=False, fifo=None):
    master = slave = childfd = -1
    proc = None
    ready = done = None
    count = 0
    with open(capture, "wb") as stream, open(capture + ".err", "wb") as errors:
        try:
            if terminal:
                master, slave = os.openpty()
                tty.setraw(slave)
            started = time.monotonic_ns()
            proc = subprocess.Popen(command, stdout=slave if terminal else stream, stderr=errors)
            if terminal:
                os.close(slave)
                slave = -1
            deadline = started + int(timeout*1e9)
            childfd = os.pidfd_open(proc.pid)
            while terminal:
                left = (deadline - time.monotonic_ns()) / 1e9
                if left <= 0 or not select.select([master], [], [], left)[0]:
                    raise TimeoutError(command)
                try:
                    chunk = os.read(master, 65536)
                except OSError as e:
                    if e.errno != errno.EIO:
                        raise
                    chunk = b""
                stamp = time.monotonic_ns()
                if not chunk:
                    break
                before = count
                count += chunk.count(b"\n")
                stream.write(chunk)
                if not before and count:
                    ready = stamp
                    if fifo:
                        stream.flush()
                        with open(capture, "rb") as probe:
                            if probe.read(65536) != b'{"ready":true,"records":0,"json":0,"csv":0}\n':
                                raise ValueError("ready incorrecto o salida anticipada")
                        while True:
                            try:
                                fd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
                                break
                            except OSError as error:
                                if error.errno != errno.ENXIO or time.monotonic_ns() >= deadline:
                                    raise
                                time.sleep(0.001)
                        with os.fdopen(fd, "wb") as writer:
                            writer.write(b'{"qid":1,"op":"get","id":1}\n')
                if count == (2 if fifo else 1201):
                    done = stamp
            drained = time.monotonic_ns()
            left = (deadline - drained) / 1e9
            if left <= 0 or not select.select([childfd], [], [], left)[0]:
                raise TimeoutError(command)
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            stopped = time.monotonic_ns()
            return dict(status=proc.returncode, rss_kib=usage.ru_maxrss, elapsed_ns=stopped-started,
                        cpu_s=usage.ru_stime+usage.ru_utime, lines=count,
                        eof_ns=drained-started if terminal else None,
                        ready_ns=None if ready is None else ready-started,
                        answers_ns=None if done is None else done-ready)
        finally:
            for fd in (slave, master, childfd):
                if fd >= 0:
                    os.close(fd)
            if proc is not None and proc.returncode is None:
                try:
                    os.kill(proc.pid, 9)
                except ProcessLookupError:
                    pass
                _, status, _ = os.wait4(proc.pid, 0)
                proc.returncode = os.waitstatus_to_exitcode(status)


if __name__ == "__main__":
    path, mode, deadline, fifo, *cmd = sys.argv[1:]
    print(json.dumps(launch(cmd, path, float(deadline), mode == "tty", fifo or None)))
