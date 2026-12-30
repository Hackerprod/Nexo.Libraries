"""Identidades y agenda inmutables. El registro fechado se publica después de la revisión."""
import ctypes
import os
from pathlib import Path
import platform
import re
import sys
import time

from ascendencia import externo_seguro, recuperar
from cadena import auditar
from comun import ahora, exige, interior, leer, sha
from criterios import (ACTA, CIERRE, CLAVE, MÁSCARA, PLAN, POLÍTICA, digest, es_sha, iguales,
                       validar_identidad)
from registro_tramo import directorio, escritor, guardar
from secuencia import clave, fecha_utc

CÓDIGO = Path(__file__).resolve().parent
FUENTE = CÓDIGO.parents[1]
PUBLICACIÓN = FUENTE/"pruebas/resultados/disponibilidad"
APÉNDICE = "656b49791500194b38ec0d5e518d59500de1de3ce68c31131596338aa4a4432c"
REVISIONES = {
    "tramo":"62a9da25a473f341188d95df69f4dd434cbedee4",
    "propuesta":"eeefc74489cc7bdcfe2ddba724cb02fb335eae77",
    "validación":"2b4373ea2858b8b972394ccaf94f7d0e1ed589b2",
}
MEDIR = dict(función="cadena.medir", destino="$BANCO", raiz="$ORIGINAL", acta=ACTA,
             último=CIERRE, hasta=None)
ORDEN = ["python","-B","pruebas/disponibilidad/disponibilidad.py","$REGISTRO","usar",
         "--banco","$BANCO","--original","$ORIGINAL","--reserva","$RESERVA",
         "--último","$ULTIMO","--número","$N"]


def orden_ejecutada(reserva,último,número):
    valores = {"$RESERVA":reserva,"$ULTIMO":último,"$N":str(número)}
    return [valores.get(x,x) for x in ORDEN]


def huellas():
    fuentes = {p.name:sha(p) for p in sorted(CÓDIGO.iterdir()) if p.suffix==".py"}
    normas = {p:sha(FUENTE/"docs"/p) for p in ("propuesta-disponibilidad-migracion.md",
                                              "validacion-propuesta-disponibilidad-migracion.md")}
    exige(normas["propuesta-disponibilidad-migracion.md"]==APÉNDICE,"cambio de apéndice")
    return dict(código=fuentes,normas=normas,revisiones=REVISIONES,plan=PLAN,
                enmienda=ACTA,cierre=CIERRE,siguiente=CLAVE,política=POLÍTICA,
                orden=ORDEN,medir=MEDIR)


def instrumental():
    f = PUBLICACIÓN/"instrumental.json"
    exige(iguales(leer(f),dict(**huellas(),controles=sha(PUBLICACIÓN/"controles.json"))),
          "instrumental o controles distintos de los publicados")
    return sha(f)


def identidad():
    exige(sys.implementation.name=="cpython" and sys.version_info[:2]==(3,12),"requiere CPython 3.12")
    grupo = Path("/sys/fs/cgroup").stat()
    equipo = Path("/etc/machine-id")
    # No publicar los identificadores sin tratar. Su anclaje empieza en la reserva.
    máquina = dict(nombre=platform.node(),arquitectura=platform.machine(),
                   id=sha(equipo) if equipo.is_file() else None)
    datos = dict(arranque=sha(Path("/proc/sys/kernel/random/boot_id")),
                 máquina=digest(máquina),
                 grupo=digest([sha(Path("/proc/self/cgroup")),grupo.st_dev,grupo.st_ino]),
                 ejecutable=sha(Path(sys.executable).resolve()),
                 versión="CPython "+platform.python_version(),CLK_TCK=os.sysconf("SC_CLK_TCK"))
    validar_identidad(datos)
    return datos


def contexto(reloj_ns=None,utc=None):
    if reloj_ns is None:
        reloj_ns = time.monotonic_ns()
    return dict(UTC=utc or ahora(),reloj_ns=reloj_ns,identidad=identidad(),
                CPU_efectiva=ctypes.CDLL(None).sched_getcpu(),
                hilos=len(list(Path("/proc/self/task").iterdir())),afinidad=sorted(os.sched_getaffinity(0)))


def ruta(d):
    stat = d.stat()
    return digest([d.as_posix(),stat.st_dev,stat.st_ino])


def separar(*directorios):
    for i,x in enumerate(directorios):
        exige(externo_seguro(x)==x,"directorio no normalizado")
        for y in directorios[:i]:
            exige(not x.is_relative_to(y) and not y.is_relative_to(x),"separar directorios")


def punto_de_partida(banco):
    plan,estado,n = auditar(banco,ACTA,CIERRE)
    exige(n==1 and estado["cierres_por_presión"]==1 and not estado["elegidos"]
          and iguales(clave(plan,estado),CLAVE),"no es la continuación de 0001")
    return plan


def comprobar_extremos(banco,original,formal):
    plan = punto_de_partida(banco)
    real = recuperar(original,plan,3 if formal else None)
    if formal:
        exige(real["afinidad"]==MÁSCARA,"se requieren las cinco CPU al inicio")
    return digest(dict(entorno=real["entorno"],identidades=real["identidades"]))


def validar_agenda(datos):
    franjas = datos["aperturas"]
    exige(isinstance(franjas,list) and 1<=len(franjas)<=2,"máximo de dos oportunidades")
    anterior = fecha_utc(datos["UTC"],"publicación de agenda")
    for item in franjas:
        exige(set(item)=={"desde","hasta"},"franja incompleta")
        inicio,fin = (fecha_utc(item[k],"agenda") for k in ("desde","hasta"))
        exige(anterior<inicio<fin,"reservas simultáneas, anteriores o sin separación")
        anterior = fin


def entorno_publicado():
    datos = leer(PUBLICACIÓN.parent/"reanudacion/tramos/0001/inicio.json")["entorno"]
    return digest(dict(entorno=datos["entorno"],identidades=datos["identidades"]))


def validar_reserva(datos,certificado):
    exige(datos.get("instrumental")==certificado and es_sha(certificado),"instrumental no acreditado")
    exige(re.fullmatch("[a-f0-9]{40}",datos["revisión_D"]) and int(datos["revisión_D"],16)>0,
          "falta revisión independiente")
    exige(iguales(datos["fijo"],huellas()),"plan o código de reserva distinto")
    validar_identidad(datos["identidad"])
    exige(set(datos["directorios"])=={"registro","banco","original"} and
          all(es_sha(s) for s in datos["directorios"].values()) and es_sha(datos["entorno"]),
          "faltan huellas de entorno o directorios")
    exige(datos["entorno"]==entorno_publicado(),"entorno distinto del tramo 0001")
    validar_agenda(datos)


def directorios(registro,banco,original):
    return dict(registro=ruta(registro),banco=ruta(banco),original=ruta(original))


def reservar(registro,banco,original,aperturas,revisión):
    separar(registro,banco,original)
    certificado = instrumental()
    entorno = comprobar_extremos(banco,original,False)
    datos = dict(UTC=ahora(),aperturas=aperturas,revisión_D=revisión,identidad=identidad(),
                 fijo=huellas(),entorno=entorno,instrumental=certificado)
    exige(datos["entorno"]==entorno_publicado(),"entorno distinto del tramo 0001")
    validar_agenda(datos)
    registro.mkdir(parents=True,exist_ok=False)
    directorio(registro.parent)
    with escritor(registro):
        datos["directorios"] = directorios(registro,banco,original)
        validar_reserva(datos,certificado)
        interior(registro,"controles").mkdir()
        return guardar(registro/"reserva.json",datos)
