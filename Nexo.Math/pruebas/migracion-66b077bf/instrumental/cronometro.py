"""Ejecuta un único caso ya calibrado mediante el medidor wait4."""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path


def medir(wait4: Path, programa: Path, argumentos: list[str], esperado: str) -> dict:
    """Captura una ejecución. La calibración y el orden los fija el plan de la serie."""
    inicio = time.monotonic_ns()
    proceso = subprocess.run(
        [str(wait4), str(programa), *map(str, argumentos)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    termina = time.monotonic_ns()
    valores = {k: int(v) for k, v in re.findall(rb"([a-z_]+)=(\d+)", proceso.stderr)}
    salida = proceso.stdout.decode("ascii", errors="strict")
    words = salida.split()
    return {
        "estado": proceso.returncode,
        "duracion_externa_ns": termina - inicio,
        "rss": valores.get(b"rss", 0),
        "usuario": valores.get(b"user", 0),
        "sistema": valores.get(b"system", 0),
        "control": int(words[1]) if len(words) == 2 and words[1].isdigit() else None,
        "control_esperado": esperado,
        "salida_sha256": __import__("hashlib").sha256(proceso.stdout).hexdigest(),
        "stderr_sha256": __import__("hashlib").sha256(proceso.stderr).hexdigest(),
        "stderr": proceso.stderr.decode("utf-8", errors="replace"),
    }
