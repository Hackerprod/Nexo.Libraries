#!/usr/bin/env python3
"""Reproducir la comparación en un destino externo. No se mide salvo con la acción medir."""
from argparse import ArgumentParser
from pathlib import Path
from comun import (COMPILADOR, Entorno, ajustar, exige, externo, extraer, guardar, interior,
                   leer, nuevo)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino",type=Path)
    parser.add_argument("acción",nargs="?",default="comprobar",choices=(
        "extraer","compatibilidad","verificación","controles","banco","memoria","comprobar",
        "plan","medir","auditar","exportar"))
    parser.add_argument("--fuente",type=Path,help="Nexo.Math en el repositorio de origen")
    parser.add_argument("--rol",choices=tuple(COMPILADOR))
    parser.add_argument("--serie",default="compilador")
    parser.add_argument("--cpu",type=int,nargs="+",default=[3,2,1,4,0])
    parser.add_argument("--casos",nargs="+",help="subconjunto para la confirmación")
    parser.add_argument("--huella",help="SHA-256 del plan publicado antes de medir")
    args = parser.parse_args()
    ajustar()
    destino = externo(args.destino, args.fuente)
    exige(args.serie and args.serie not in (".","..") and "/" not in args.serie, "nombre de serie")
    accion = args.acción
    if accion == "extraer":
        exige(args.fuente is not None, "indica --fuente")
        destino.mkdir(parents=True,exist_ok=True)
        exige(not any(destino.iterdir()), "destino inicial ocupado")
        for rol in (*COMPILADOR,"historico"):
            extraer(destino,rol,args.fuente.resolve())
    elif accion in ("compatibilidad","verificación","controles","banco","memoria"):
        from compatibilidad import verificar
        from verificaciones import reproducir
        from controles import adicionales
        from banco import preparar
        from memoria import ejecutar
        exige(args.rol is not None and (args.rol != "intermedio" or accion == "compatibilidad"), "rol")
        env = Entorno(destino,args.rol,accion)
        {"compatibilidad":verificar,"verificación":reproducir,"controles":adicionales,
         "banco":preparar,"memoria":ejecutar}[accion](env)
        env.cerrar()
    elif accion == "comprobar":
        from evidencia import contrastar
        print(contrastar(destino))
    elif accion == "plan":
        from parejas import crear
        from evidencia import contrastar
        contrastar(destino)
        exige((args.serie == "compilador") == (args.casos is None),"la primera serie exige todos los casos")
        crear(destino,args.serie,("base","destino"),args.cpu,24 if args.casos else 12,args.casos)
    elif accion == "medir":
        from cronometro import ejecutar
        ejecutar(destino,args.serie,args.huella)
    elif accion == "auditar":
        from cronometro import auditar
        print(auditar(interior(destino,"series/"+args.serie)))
    else:
        from evidencia import exportar
        exportar(destino)


if __name__ == "__main__":
    main()
