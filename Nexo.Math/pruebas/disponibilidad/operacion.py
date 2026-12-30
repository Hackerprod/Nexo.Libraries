"""Única operación autorizable que puede ejecutar la sonda y a continuación el banco."""
from contextlib import redirect_stderr, redirect_stdout
import sys
import time

from cadena import medir
from comun import ahora, exige, interior, inventario, nuevo, sha
from criterios import ACTA, CIERRE, iguales, vigente
from entorno_sonda import (MEDIR, PUBLICACIÓN, comprobar_extremos, contexto, directorios, orden_ejecutada,
                           instrumental, separar)
from expediente import (código, comprobar_inicio, estado_registro, exigir_oportunidad, leer_control,
                        resultado_tramo, revisar_sello, texto_control, validar_consumo)
from registro_tramo import directorio, escritor, guardar, sincronizar


class Caducada(Exception):
    pass


def entregar(path,identidad,reserva,sello,última,t,función,args,marca=contexto,reloj=time.monotonic_ns):
    """Un único recibo duradero. Marcar la entrada de CPython antes de la primera línea."""
    recibo = None
    def consumir(ns,punto):
        nonlocal recibo
        acción = "medir" if vigente(última,ns) else "caducada"
        recibo = dict(**marca(ns),reserva=reserva,sello=sello,orden=MEDIR,acción=acción,punto=punto)
        guardar(path/"consumo.json",recibo)
        validar_consumo(recibo,identidad,reserva,sello,última,t)
        if acción=="caducada":
            raise Caducada()

    def entrada(frame,evento,arg):
        if evento=="call" and frame.f_code is función.__code__:
            ns = reloj()
            sys.setprofile(None)
            consumir(ns,"entrada en medir")

    exige(sys.getprofile() is None and sys.gettrace() is None,"instrumentación ajena")
    try:
        antes = reloj()
        if not vigente(última,antes):
            consumir(antes,"antes de llamar")
        sys.setprofile(entrada)
        try:
            resultado = función(*args)
        finally:
            sys.setprofile(None)
        exige(recibo is not None and recibo["acción"]=="medir","falta recibo de entrada")
        return recibo,resultado
    except Caducada:
        exige(recibo is not None and recibo["acción"]=="caducada","caducidad sin recibo")
        return recibo,None


class Duplicar:
    """La salida de los sellos se conserva y también se anuncia al operador."""
    def __init__(self,terminal,archivo):
        self.terminal,self.archivo = terminal,archivo

    def write(self,texto):
        n = self.archivo.write(texto)
        self.terminal.write(texto)
        return n

    def flush(self):
        self.archivo.flush()
        self.terminal.flush()


def ejecutar(path,banco,original,m,reserva,número,anterior,previo_ns,inicio):
    from sonda import sondear
    h = guardar(path/"inicio.json",inicio)
    with (path/"capturas.jsonl").open("x") as flujo:
        directorio(path)
        resultado = sondear(flujo,m["identidad"],reserva,h)
        sincronizar(flujo)
    datos = dict(**contexto(),reserva=reserva,inicio=h,capturas=sha(path/"capturas.jsonl"),
                 diagnóstico=resultado)
    sello = guardar(path/"sello.json",datos)
    exige(sha(path/"sello.json")==sello,"sello de sonda distinto")
    control,última,t = revisar_sello(path,m,reserva,número,anterior,previo_ns)
    exige(iguales(control,resultado),"sonda no reproducible")
    acción = control["estado"]
    tramo = None
    with (path/"salida.txt").open("x",encoding="utf-8") as out, (path/"error.txt").open("x",encoding="utf-8") as err:
        directorio(path)
        with redirect_stdout(Duplicar(sys.stdout,out)), redirect_stderr(Duplicar(sys.stderr,err)):
            print(texto_control(sello,acción),end="",flush=True)
            if acción=="disponible":
                args = (banco,original,ACTA,CIERRE,None)
                consumo,fin = entregar(path,m["identidad"],reserva,sello,última,t,medir,args)
                acción = consumo["acción"]
                if acción=="medir":
                    tramo,_ = resultado_tramo(banco,consumo)
                    exige(fin[0]["estado"]==tramo["estado"] and fin[1]==tramo["cierre"],
                          "tramo no reproducible")
        sincronizar(out)
        sincronizar(err)
    cerrar = dict(**contexto(),reserva=reserva,anterior=anterior,cierre_0001=CIERRE,sello=sello,
                  archivos=inventario(path),acción=acción,tramo=tramo,estado=código(tramo))
    último = guardar(path/"cierre.json",cerrar)
    leer_control(path,m,reserva,número,anterior,previo_ns,banco)
    return último


def usar(registro,banco,original,reserva,último,número):
    separar(registro,banco,original)
    certificado = instrumental()
    exige(sha(PUBLICACIÓN/"reserva.json")==reserva,"reserva no publicada")
    with escritor(registro), escritor(banco):
        m,estado = estado_registro(registro,reserva,último,certificado,banco)
        exigir_oportunidad(estado,número)
        exige(directorios(registro,banco,original)==m["directorios"],"otro registro, banco u original")
        # Comprobación de entorno, CLI, entradas y estado de 0001 antes de fijar CPU 3.
        entorno = comprobar_extremos(banco,original,True)
        inicio = dict(**contexto(),reserva=reserva,anterior=último,número=número,cierre_0001=CIERRE,
                      orden=orden_ejecutada(reserva,último,número),entorno=entorno)
        comprobar_inicio(inicio,m,reserva,número,último,estado["previo_ns"])
        path = nuevo(interior(registro,f"controles/{número:04d}"))
        directorio(path.parent)
        try:
            final = ejecutar(path,banco,original,m,reserva,número,último,estado["previo_ns"],inicio)
            _,nuevo_estado = estado_registro(registro,reserva,final,certificado,banco)
            return nuevo_estado
        except BaseException as error:
            # Un fallo de ejecución o de integridad nunca se presenta como baja disponibilidad.
            detalle = str(error)
            for d,nombre in ((registro,"$REGISTRO"),(banco,"$BANCO"),(original,"$ORIGINAL")):
                detalle = detalle.replace(str(d),nombre)
            datos = dict(UTC=ahora(),reloj_ns=time.monotonic_ns(),estado=1,clase=type(error).__name__,
                         motivo=detalle,archivos=inventario(path),reserva=reserva,número=número,
                         anterior=último,cierre_0001=CIERRE)
            firma = guardar(path/"fallo.json",datos)
            print("Error de integridad",firma,file=sys.stderr,flush=True)
            raise
