"""Medir al consumidor tras exec del lanzador, separado de los datos y del generador."""
import json
import os
import subprocess


def execute(root, directory, args, err, observe=None):
    read, write = os.pipe()
    with os.fdopen(read, "rb") as stats:
        try:
            proc = subprocess.Popen([root / "launch", str(write), *args], cwd=directory, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=err, pass_fds=(write,))
        finally:
            os.close(write)
        with proc:
            pid = int(stats.readline())
            lines, snapshots = [], []
            for raw in proc.stdout:
                line = raw.decode().strip()
                if observe and line.startswith("P "):
                    if line != f"P {len(snapshots)}":
                        raise ValueError(f"Señal fuera de orden {line}")
                    if os.sched_getaffinity(pid) != os.sched_getaffinity(0):
                        raise ValueError(f"Cambió la afinidad de {pid}")
                    snapshots.append(observe(pid))
                    proc.stdin.write(b"ok\n")
                    proc.stdin.flush()
                else:
                    lines.append(line)
            if proc.wait():
                raise ValueError(f"Error del lanzador {proc.returncode}")
            child, status, wall, cpu, peak = map(int, stats.readline().split())
            if child != pid or stats.read() or os.waitstatus_to_exitcode(status):
                raise ValueError(f"Error del consumidor {pid}, pid recogido {child}, estado {status}, {lines[-2:]}")
    return lines, dict(pid=pid, status=status, wall=wall, cpu=cpu, peak=peak,
                       affinity=sorted(os.sched_getaffinity(0)), snapshots=snapshots)


def control(root):
    """Comprobar que la reserva residente de Python no reaparece en el pico del hijo."""
    results = []
    for size in (0, 64 << 20):
        pages = bytearray(size)
        for i in range(0, size, os.sysconf("SC_PAGE_SIZE")):
            pages[i] = 1
        direct = subprocess.Popen(["/bin/true"], cwd=root)
        _, status, usage = os.wait4(direct.pid, 0)
        direct.returncode = os.waitstatus_to_exitcode(status)
        if direct.returncode:
            raise ValueError("Falló /bin/true sin lanzador")
        out, sample = execute(root, root, ["/bin/true"], None)
        if out or len(pages) != size or size and pages[0] != 1:
            raise ValueError("Control de pico incorrecto")
        results.append(dict(size=size, direct=usage.ru_maxrss, isolated=sample["peak"], process=sample))
    low, high = results
    jump = high["direct"] - low["direct"]
    floor = [entry["isolated"] for entry in results]
    record = dict(samples=results, direct_increase=jump, floor=floor)
    (root / "control.json").write_text(json.dumps(record, indent=1))
    print(f"Control /bin/true directo {low['direct']} y {high['direct']} KiB, lanzador {floor} KiB")
    if max(floor) >= 65536 or abs(floor[1] - floor[0]) >= jump:
        raise ValueError("Picos pendientes, la reserva del controlador afecta a wait4")
