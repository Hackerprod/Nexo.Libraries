#!/usr/bin/env python3
"""Disponibilidad para continuar desde el cierre 0001 de Math."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
PRUEBAS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PRUEBAS/"reanudacion"),str(PRUEBAS/"migracion"),str(PRUEBAS)]
from ascendencia import externo_seguro
from comun import ajustar, exige, nuevo
from entorno_sonda import comprobar_extremos, huellas, instrumental, reservar, separar
from expediente import código, estado_registro
from registro_tramo import directorio, escritor, guardar


def principal():
    p = ArgumentParser(description=__doc__)
    p.add_argument("registro",type=Path)
    p.add_argument("acción",choices=("pruebas","comprobar","reservar","auditar","usar"),
                   nargs="?",default="auditar")
    p.add_argument("--banco",type=Path,help="continuación externa con acta, enmienda y tramos")
    p.add_argument("--original",type=Path,help="artefactos originales de la comparación")
    p.add_argument("--primera",nargs=2,metavar=("DESDE","HASTA"))
    p.add_argument("--segunda",nargs=2,metavar=("DESDE","HASTA"))
    p.add_argument("--revisión",help="revisión de la aprobación independiente")
    p.add_argument("--reserva",help="SHA-256 de la agenda publicada")
    p.add_argument("--último",help="SHA-256 del cierre previo o inicialmente de la reserva")
    p.add_argument("--número",type=int,choices=(1,2))
    args = p.parse_args()
    registro = externo_seguro(args.registro)
    banco = externo_seguro(args.banco) if args.banco else None
    original = externo_seguro(args.original) if args.original else None
    separar(*[x for x in (registro,banco,original) if x is not None])
    ajustar()
    if args.acción=="pruebas":
        from sinteticos import probar
        nuevo(registro)
        with escritor(registro):
            resultado = probar(nuevo(registro/"temporales"))
            controles = guardar(registro/"controles.json",resultado)
            firma = guardar(registro/"instrumental.json",dict(**huellas(),controles=controles))
            directorio(registro)
        print("Controles sintéticos",controles)
        print("Instrumental",firma)
        return 0

    exige(banco is not None,"falta --banco")
    if args.acción!="auditar":
        exige(original is not None,"falta --original")
    if args.acción=="comprobar":
        print("Instrumental",instrumental())
        print("Entorno de 0001",comprobar_extremos(banco,original,False))
        return 0
    if args.acción=="reservar":
        exige(args.primera and args.revisión,"faltan fechas o revisión")
        franjas = [dict(desde=v[0],hasta=v[1]) for v in (args.primera,args.segunda) if v]
        print("Reserva",reservar(registro,banco,original,franjas,args.revisión))
        return 0

    exige(args.reserva and args.último,"faltan huellas")
    if args.acción=="auditar":
        _,estado = estado_registro(registro,args.reserva,args.último,instrumental(),banco)
    else:
        exige(args.número is not None,"falta --número")
        from operacion import usar
        estado = usar(registro,banco,original,args.reserva,args.último,args.número)
    print(json.dumps(estado,ensure_ascii=False,indent=2))
    return código(estado["tramo"])


if __name__=="__main__":
    sys.exit(principal())
