#!/usr/bin/env python3
"""Continuación de la comparación de compiladores. Solo medir crea series del banco."""
from argparse import ArgumentParser
import json
from pathlib import Path
import shutil
import sys

PRUEBAS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PRUEBAS/"migracion"),str(PRUEBAS)]

from ascendencia import BANCO, controladores, externo_seguro, origen, recuperar
from cadena import ACTA_ORIGINAL, POLÍTICA, PUBLICACIONES, auditar, medir, previo, revisar_acta, saldo
from comun import ajustar, ahora, exige, interior, inventario, leer, nuevo
from comprobaciones import ensayar
from evidencia import contrastar
from obligaciones import listas, matriz
from registro_tramo import directorio, escritor, guardar
from secuencia import clave, iniciar
import trabajo_mm


def preparar(destino,raiz):
    plan,ascendencia = origen()
    nuevo(destino)
    with escritor(destino):
        anterior = recuperar(raiz,plan)
        contraste = json.loads(json.dumps(contrastar(raiz),ensure_ascii=False))
        exige(contraste == leer(BANCO/"comparación.json"), "controles diferentes")
        carpeta = nuevo(destino/"acta")
        temp = nuevo(destino/"temporales")
        nuevo(destino/"tramos")
        guardar(carpeta/"controles.json",ensayar(nuevo(temp/"pruebas"),raiz,plan))
        trabajo_mm.preparar(raiz,nuevo(carpeta/"MM128"),nuevo(temp/"MM128"),plan)
        exige(recuperar(raiz,plan) == anterior and origen() == (plan,ascendencia), "cambió la preparación")
        inicial = iniciar(plan)
        guardar(carpeta/"obligaciones.json",matriz(plan,inicial))
        permiso = Path("/proc/sys/kernel/perf_event_paranoid")
        perf = dict(herramienta=shutil.which("perf") is not None,
                    política=permiso.read_text().strip() if permiso.is_file() else None,
                    habilitado_ns=None,activo_ns=None,instrucciones=None)
        acta = dict(UTC=ahora(), autor="C", ascendencia=ascendencia, política=POLÍTICA, perf=perf,
                    entorno=anterior, trabajo="verificado", siguiente=clave(plan,inicial),
                    controladores=controladores(), archivos=inventario(carpeta))
        sello = guardar(carpeta/"acta.json",acta)
        directorio(destino)
        exige(previo(destino,sello) == plan, "acta no reproducible")
    print("Acta de trabajo",sello,flush=True)


def enmendar(destino,raiz):
    """Acreditar el nuevo controlador sin volver a ejecutar los productos de MM128."""
    plan,ascendencia = origen()
    anterior = BANCO.parent/"reanudacion/acta"
    revisar_acta(anterior,plan,ascendencia,ACTA_ORIGINAL,True)
    nuevo(destino)
    with escritor(destino):
        entorno = recuperar(raiz,plan)
        shutil.copytree(anterior,destino/"acta")
        carpeta = nuevo(destino/"enmienda")
        nuevo(destino/"tramos")
        temp = nuevo(destino/"temporales")
        controles = guardar(carpeta/"controles.json",ensayar(temp,raiz,plan))
        exige(recuperar(raiz,plan) == entorno and origen() == (plan,ascendencia), "cambió la preparación")
        datos = dict(UTC=ahora(), autor="C", anterior=ACTA_ORIGINAL, publicaciones=PUBLICACIONES,
                     plan=ascendencia["plan"], entorno=entorno, siguiente=clave(plan,iniciar(plan)),
                     controladores=controladores(), controles=controles)
        sello = guardar(carpeta/"enmienda.json",datos)
        directorio(destino)
        exige(previo(destino,sello) == plan, "enmienda no reproducible")
    print("Enmienda del controlador",sello,flush=True)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("destino",type=Path)
    p.add_argument("acción",choices=("origen","preparar","enmendar","comprobar","medir","auditar","matriz","planes"),
                   default="origen",nargs="?")
    p.add_argument("--original",type=Path,help="árbol externo extraído con migrar.py")
    p.add_argument("--acta",help="huella del acta publicada")
    p.add_argument("--último",help="huella del cierre anterior, inicialmente la del acta")
    p.add_argument("--hasta",help="fin de reserva ISO 8601 con zona, solo entre intentos")
    p.add_argument("--decisiones",type=Path,help="inclusión razonada de cada caso antes de D")
    args = p.parse_args()
    ajustar()
    destino = externo_seguro(args.destino)
    if args.acción == "origen":
        plan,datos = origen()
        print(json.dumps(dict(rechazo=datos["original"],siguiente=clave(plan,iniciar(plan))),
                         ensure_ascii=False,indent=2))
        return 0
    if args.acción in ("preparar","enmendar","medir"):
        exige(args.original is not None, "falta --original")
        raiz = externo_seguro(args.original)
        exige(not destino.is_relative_to(raiz) and not raiz.is_relative_to(destino), "separar directorios")
    if args.acción in ("preparar","enmendar"):
        acción = preparar if args.acción == "preparar" else enmendar
        acción(destino,raiz)
        return 0
    exige(args.acta, "falta --acta")
    if args.acción == "comprobar":
        previo(destino,args.acta)
        print("Acta verificada")
        return 0
    exige(args.último, "falta --último")
    if args.acción == "medir":
        with escritor(destino):
            estado,último = medir(destino,raiz,args.acta,args.último,args.hasta)
        plan,_ = origen()
    else:
        plan,estado,_ = auditar(destino,args.acta,args.último)
        último = args.último
        if args.acción == "matriz":
            print(json.dumps(matriz(plan,estado),ensure_ascii=False,indent=2))
        if args.acción == "planes":
            exige(args.decisiones is not None, "falta --decisiones")
            propuesta = leer(externo_seguro(args.decisiones))
            exige(propuesta["cierre"] == último, "decisiones de otra principal")
            decisiones = propuesta["casos"]
            grupos = listas(plan,estado,decisiones)
            with escritor(destino):
                carpeta = nuevo(interior(destino,"planes-D"))
                print("decisiones",guardar(carpeta/"decisiones.json",propuesta))
                for nombre,subplan in grupos.items():
                    print(nombre,guardar(carpeta/(nombre+".json"),subplan))
                print("matriz",guardar(carpeta/"obligaciones.json",matriz(plan,estado,decisiones)))
    if args.acción != "matriz":
        print(json.dumps(dict(estado=estado["estado"],último=último,siguiente=clave(plan,estado),
                              elegidos=len(estado["elegidos"]),pendientes=saldo(plan,estado)),
                         ensure_ascii=False,indent=2))
    if estado["estado"] in ("error de integridad","requiere diagnóstico"):
        return 1
    # El cierre de la principal no constituye por sí solo un dictamen favorable de migración.
    return 0 if estado["estado"] == "verificado" else 2


if __name__ == "__main__":
    sys.exit(main())
