"""Comprobar el expediente publicado con las referencias entre archivos idénticos."""
from pathlib import Path
import json
from comun import (AQUI, ARBOL, COMPILADOR, INICIAL, INVENTARIO, PAQUETE, exige, interior,
                   inventario, leer, sha, total)


def controlador(etapa, inicio):
    # El inventario inicial incluye también los módulos de otras fases, aún en preparación.
    # Vincular cada fase con los controladores exactos que realizan esas comprobaciones.
    dependencias = {
        "compatibilidad": ("compatibilidad.py",),
        "verificación": ("verificaciones.py",),
        "controles": ("controles.py","familias.py","verificaciones.py"),
        "banco": ("banco.py","verificaciones.py","auxiliar.n.txt"),
        "memoria": ("memoria.py","banco.py","sonda.c"),
    }
    for nombre in ("migrar.py","comun.py",*dependencias[etapa]):
        exige(sha(AQUI/nombre) == inicio["programa"][nombre], "controlador distinto " + nombre)


def verificar(raiz):
    invent = leer(interior(raiz, "inventario.json"))
    lista = invent["archivos"]
    restantes = inventario(raiz)
    del restantes["inventario.json"]
    exige(all(lista.get(k) == v for k,v in restantes.items()), "huella del expediente")

    def ruta(nombre):
        sello = lista[nombre]
        archivo = nombre if nombre in restantes else invent["referencias"][sello]
        exige(restantes[archivo] == sello, "referencia distinta " + nombre)
        return interior(raiz,archivo)

    for key in lista:
        ruta(key)
    fuente = leer(ruta("fuentes.json"))
    exige(fuente["revisión"] == INICIAL and fuente["árbol"] == ARBOL and
          total(fuente["archivos"]) == fuente["sha256"] == INVENTARIO, "identidad del producto")
    marca = leer(ruta("comparación.json"))
    exige(marca["estado"] == "verificado" and marca["inventario"] == INVENTARIO, "comparación")
    for rol, (revision,cli) in COMPILADOR.items():
        etapas = (["compatibilidad"] if rol == "intermedio" else
                  ["compatibilidad","verificación","controles","banco","memoria"])
        for etapa in etapas:
            carpeta = rol + "/" + etapa + "/"
            ini = leer(ruta(carpeta + "inicio.json"))
            fin = leer(ruta(carpeta + "fin.json"))
            controlador(etapa, ini)
            exige(ini["compilador"]["revisión"] == revision and ini["compilador"]["sha256"] == cli,
                  "compilador distinto " + rol)
            exige(ini["fuentes"] == fin["fuentes"] == INVENTARIO, "fuentes modificadas")
            ordenes = ruta(carpeta + "órdenes.jsonl")
            lineas = [json.loads(line) for line in ordenes.read_text().splitlines()]
            exige(sha(ordenes) == fin["sha256"] and len(lineas) == fin["órdenes"], "órdenes")
            for orden in lineas:
                archivo = carpeta + orden["stdout"]
                if archivo in lista:
                    exige(lista[archivo] == orden["salida"], "salida de " + archivo)
        if rol == "intermedio":
            continue
        informes = leer(ruta(rol + "/verificación/verificación.json"))
        for grupo in ("banco","qr"):
            registro = informes["informes"][grupo]
            path = ruta(f"{rol}/resultados/{grupo}/entorno.json")
            meta = leer(path)
            exige(registro["revisión_real"] == revision and registro["cli"] == meta["nexo_sha256"] == cli
                  and registro["SHA256"] == sha(path) and meta["nexomath_lock"] == PAQUETE, grupo)
        for key,digest in informes["archivos"].items():
            fichero = f"{rol}/resultados/{key}"
            if fichero in lista:
                exige(lista[fichero] == digest, "salida " + key)
    for archivo in lista:
        if not (archivo.startswith("series/") and archivo.endswith("/plan.json")):
            continue
        plan = leer(ruta(archivo))
        for nombre in plan["controlador"]:
            exige(sha(AQUI / nombre) == plan["controlador"][nombre], "controlador distinto " + nombre)
        for rol, referencia in plan["fuentes"].items():
            exige(lista[rol+"/banco/banco.json"] == referencia["catálogo"], "catálogo")
            banco = leer(ruta(rol+"/banco/banco.json"))
            for caso,ids in plan["pares"].items():
                for lado,dato in ids.items():
                    if rol == dato["rol"]:
                        nombre = ("Axpy-base" if lado == "X" else "Axpy-v3") if caso == "Axpy" else caso
                        exige(dict(banco[nombre],rol=rol) == dato, "entrada fuera de catálogo "+caso)
    return len(lista)
