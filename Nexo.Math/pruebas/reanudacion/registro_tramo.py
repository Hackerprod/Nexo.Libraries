"""Registro por intento y auditoría sin procesos del banco."""
from base64 import b64decode, b64encode
from contextlib import contextmanager
import csv
import ctypes
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import time
from unittest.mock import patch

from banco import comprobar
from comun import ahora, exige, sha
import cronometro as reloj
from secuencia import fecha_utc, natural, procesar, revisar_evento, revisar_eventos, validar_fila


def sincronizar(f):
    f.flush()
    os.fsync(f.fileno())


def directorio(path):
    fd = os.open(path,os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def guardar(path, dato):
    with path.open("x",encoding="utf-8") as f:
        json.dump(dato,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")
        sincronizar(f)
    directorio(path.parent)
    return sha(path)


@contextmanager
def escritor(raiz):
    fd = os.open(raiz,os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def linea(f,dato):
    print(json.dumps(dato,ensure_ascii=False,allow_nan=False),file=f)
    sincronizar(f)


def leer_lineas(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def condiciones(cl,momento,motivo=None):
    cpu = cl["CPU"]
    estado = reloj.carga(cpu)
    todas = {}
    for s in Path("/proc/stat").read_text().splitlines():
        if re.match(r"^cpu\d+ ",s):
            nombre,*valores = s.split()
            todas[nombre[3:]] = dict(zip(estado["ticks"],map(int,valores),strict=True))
    # En la CPU de la serie se conserva la lectura exacta del banco.
    todas[str(cpu)] = estado["ticks"]
    efectiva = ctypes.CDLL(None).sched_getcpu()
    return dict(clave=cl, momento=momento, motivo=motivo, CPU_efectiva=efectiva, todas=todas, **estado)


def argv(caso,meta):
    sufijo = [caso["entrada"]] if "entrada" in caso else []
    return [caso["rol"]+"/"+s for s in (caso["rss"],caso["binario"],*sufijo)] + [
        *map(str,caso["args"]),str(meta["repeticiones"])]


def bytes_hijo(caso,meta,estado,salida,error,instante=None):
    return dict(objetivo=meta, orden=argv(caso,meta), estado=estado, UTC=instante,
                stdout=b64encode(salida).decode(), stderr=b64encode(error).decode())


class Captura:
    """Entregar el resultado a medir solo cuando ambos flujos estén a salvo."""
    def __init__(self,raiz,crudo,ejecutar=subprocess.run):
        self.raiz,self.crudo,self.ejecutar = raiz,crudo,ejecutar

    def invocar(self,caso,meta):
        self.bruto = None
        self.caso,self.meta = caso,meta
        comprobar(self.raiz/caso["rol"],caso)
        # El único cambio para medir es el receptor de subprocess.run en su módulo.
        with patch.object(reloj,"subprocess",self):
            fila,error = reloj.medir(self.raiz,caso,meta)
        return fila,error

    def run(self,cmd,*,capture_output,text):
        exige(capture_output and text, "interfaz de captura")
        orden = [p.relative_to(self.raiz).as_posix() if isinstance(p,Path) else p for p in cmd]
        exige(orden == argv(self.caso,self.meta), "orden de ejecución distinta")
        instante = ahora()
        origen = self.ejecutar(cmd,capture_output=True)
        self.bruto = bytes_hijo(self.caso,self.meta,origen.returncode,origen.stdout,origen.stderr,instante)
        linea(self.crudo,self.bruto)
        return subprocess.CompletedProcess(cmd,origen.returncode,origen.stdout.decode(),origen.stderr.decode())


def validar_bytes(bruto,caso,meta,fila):
    fecha_utc(bruto.get("UTC"),"registro crudo")
    exige(bruto["orden"] == argv(caso,meta) and bruto["objetivo"] == meta,"orden cruda")
    exige(type(bruto["estado"]) is int and bruto["estado"] == fila["estado"] == 0, "estado del hijo")
    out = b64decode(bruto["stdout"],validate=True)
    err = b64decode(bruto["stderr"],validate=True)
    exige(out.split() == [str(fila["ns"]).encode(), str(fila["control"]).encode()],
          "salida cruda distinta")
    campos = ("rss", *reloj.COLUMNAS[-6:])
    esperado = " ".join(f"{k}={fila[k]}" for k in campos).encode().split()
    exige(err.split() == esperado, "recursos crudos distintos")


def leer_intento(plan,cl,filas,brutos,eventos):
    """Requerir consumo completo incluso cuando intento falla antes de la serie."""
    n = 0
    def obtener(caso,meta):
        nonlocal n
        exige(n < len(filas) and n < len(brutos), "par incompleto")
        fila = filas[n]
        validar_fila(fila,meta,caso)
        validar_bytes(brutos[n],caso,meta,fila)
        n += 1
        return fila
    exige(all(e["momento"] not in ("pausa","fin de pausa") for e in eventos),
          "pausa dentro de un intento")
    res = procesar(plan,cl,obtener)
    exige(n == len(filas) == len(brutos), "filas o salidas sobrantes")
    res["presión"] = revisar_eventos(cl,eventos,res,plan["CPU"])
    return res


def cotejar(res,registro):
    if res["resultado"]["estado"] == "crecimiento fallido":
        exige(registro["resultado"]["estado"] == "crecimiento fallido", "crecimiento inválido aceptado")
    exige(res == registro, "resumen alterado")


def parcial(bruto,meta):
    """Solo se usa para archivar un rechazo. Nunca admite una medida como válida."""
    fila = dict(meta, UTC=bruto["UTC"], estado=bruto["estado"])
    def conservar(k,v):
        if v.isdigit():
            try:
                fila[k] = int(v)
            except ValueError:
                # El entero excedió el límite de conversión. Queda en el flujo crudo.
                pass
    datos = b64decode(bruto["stdout"],validate=True).split()
    if len(datos) == 2:
        for k,v in zip(("ns","control"),datos):
            conservar(k,v)
    tokens = b64decode(bruto["stderr"],validate=True).split()
    for k in ("rss", *reloj.COLUMNAS[-6:]):
        nombre = k.encode()+b"="
        campos = [t[len(nombre):] for t in tokens if t.startswith(nombre)]
        if len(campos) == 1:
            conservar(k,campos[0])
    return fila


def registrar(raiz,path,plan,cl):
    """Un único inicio y fin o error. Ante un fallo de escritura no hay cierre válido."""
    with (path/"condiciones.jsonl").open("x") as eventos, (path/"crudos.jsonl").open("x") as crudo, \
         (path/"muestras.csv").open("x",newline="") as csvfile:
        writer = csv.DictWriter(csvfile,fieldnames=reloj.COLUMNAS,lineterminator="\n")
        writer.writeheader()
        sincronizar(csvfile)
        directorio(path)
        cap = Captura(raiz,crudo)
        def obtener(caso,meta):
            try:
                fila,error = cap.invocar(caso,meta)
                # El medidor histórico puede devolver ceros de relleno o campos inesperados.
                # No enviar nada al CSV hasta verificar identidad, estado, esquema y bytes.
                exige(cap.bruto["estado"] == 0, "estado del hijo")
                exige(not error, "formato de salida del hijo")
                validar_fila(fila,meta,caso)
                validar_bytes(cap.bruto,caso,meta,fila)
            except BaseException:
                if cap.bruto is not None:
                    writer.writerow(parcial(cap.bruto,meta))
                    sincronizar(csvfile)
                raise
            writer.writerow(fila)
            sincronizar(csvfile)
            return fila
        fin = None
        try:
            entrada = condiciones(cl,"inicio")
            linea(eventos,entrada)
            revisar_evento(cl,entrada,plan["CPU"])
            res = procesar(plan,cl,obtener)
            fallo = res["resultado"]["estado"] == "crecimiento fallido"
            fin = condiciones(cl,"error" if fallo else "fin",res["resultado"].get("motivo"))
            res["presión"] = revisar_eventos(cl,[entrada,fin],res,plan["CPU"])
        except BaseException as e:
            def detalle(error):
                return str(error).replace(str(raiz),"$ORIGINAL").replace(str(path),"$INTENTO")
            msg = detalle(e)
            if fin is None:
                try:
                    fin = condiciones(cl,"error",msg)
                except Exception as adicional:
                    # Sin inventar contadores cuando el sistema impide la lectura.
                    fin = dict(clave=cl, UTC=ahora(), fallo_de_lectura=detalle(adicional))
            linea(eventos,dict(fin,momento="error",motivo=msg,clase=type(e).__name__))
            return dict(resultado=dict(estado="error de integridad", clase=type(e).__name__, motivo=msg))
        linea(eventos,fin)
    real = leer_intento(plan,cl,reloj.leer_filas(path),leer_lineas(path/"crudos.jsonl"),
                        leer_lineas(path/"condiciones.jsonl"))
    cotejar(real,res)
    return real


def validar_pausa(pausa,anterior):
    exige(pausa["anterior"] == anterior and natural(pausa.get("inicio_ns")) and
          natural(pausa.get("fin_ns")) and pausa["fin_ns"]-pausa["inicio_ns"] >= 60_000_000_000,
          "pausa alterada")
    fecha_utc(pausa.get("inicio"),"inicio de pausa")
    fecha_utc(pausa.get("fin"),"fin de pausa")


def pausar(path,anterior):
    inicio = dict(anterior=anterior,inicio=ahora(),inicio_ns=time.monotonic_ns())
    time.sleep(60)
    acta = dict(**inicio,fin=ahora(),fin_ns=time.monotonic_ns())
    validar_pausa(acta,anterior)
    return guardar(path,acta)
