"""Trabajo independiente de un hilo. Solo la acción real importa este módulo."""
import os
from pathlib import Path
import time

from comun import ahora, exige
from criterios import CPU, DURACIÓN, LOTE, MÁSCARA, MÓDULO, evaluar
from entorno_sonda import contexto
from registro_tramo import linea


def captura(flujo,reserva,inicio,lote,previo):
    # Conservar incluso el prefijo de una captura cuya lectura no pueda completarse.
    dato = dict(**lote,UTC=ahora(),reserva=reserva,inicio=inicio,previo=previo)
    try:
        líneas = Path("/proc/stat").read_bytes().decode("ascii").splitlines(keepends=True)
        cpu, = [s for s in líneas if s.split(maxsplit=1)[:1]==["cpu3"]]
        dato["cpu3"] = cpu
        for k in ("cpu.max","cpu.stat"):
            dato[k] = (Path("/sys/fs/cgroup")/k).read_bytes().decode("ascii")
        dato.update(contexto(lote["reloj_ns"],dato["UTC"]))
    except BaseException as error:
        linea(flujo,dict(dato,fallo_de_lectura=type(error).__name__))
        raise
    linea(flujo,dato)
    return dato


def frontera(lote):
    n,s,t = lote["n"],lote["suma"],lote["reloj_ns"]
    límite = t+DURACIÓN
    while True:
        anterior = dict(n=n,suma=s,reloj_ns=t)
        for i in range(n+1,n+LOTE+1):
            s += i
        s %= MÓDULO
        n += LOTE
        t = time.monotonic_ns()
        if t>=límite:
            return dict(n=n,suma=s,reloj_ns=t),anterior


def sondear(flujo,identidad,reserva,inicio):
    exige(sorted(os.sched_getaffinity(0))==MÁSCARA,"afinidad inicial")
    try:
        os.sched_setaffinity(0,{CPU})
        capturas = []
        lote = dict(n=0,suma=0,reloj_ns=time.monotonic_ns())
        anterior = None
        while True:
            bruto = captura(flujo,reserva,inicio,lote,anterior)
            capturas.append(bruto)
            decisión = evaluar(capturas,identidad,reserva,inicio,parcial=True)
            if decisión["estado"]!="continuar":
                return decisión
            lote,anterior = frontera(lote)
    finally:
        os.sched_setaffinity(0,set(MÁSCARA))
        exige(sorted(os.sched_getaffinity(0))==MÁSCARA,"no se restauró la afinidad")
