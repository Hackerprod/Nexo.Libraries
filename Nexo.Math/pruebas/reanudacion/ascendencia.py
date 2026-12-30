"""Identidad de la continuación y reproducción estricta de la interrupción."""
import json
import os
from pathlib import Path
from unittest.mock import patch

from comun import (COMPILADOR, HILOS, INVENTARIO, comprobar_locks, exige, externo, identidad,
                   interior, inventario, leer, sha)
from cronometro import leer_filas, reconstruir
from parejas import herramientas, revisar_plan
import interrupcion

AQUI = Path(__file__).resolve().parent
DATOS = AQUI.parent / "resultados"
BANCO = DATOS / "migracion"
CORTE = DATOS / "interrupcion-migracion"
RUTA_PLAN = BANCO / "series/compilador/plan.json"
REVISIONES = {
    "banco": "3ac7537a116d929ac55fd82b6638d75e4e65d4ed",
    "interrupción": "e66ce620690933de26cf6b4b7f13a56986e20192",
    "apéndice": "1ebc0ea44a982ec8a4f7f1ddef1ea0c96cd14e3e",
    "validación": "e3afe2e54de481ab964a2168534f1dd75c620187",
}
CICLO = [3, 2, 1, 4, 0]
MATRIZ = "MM-128x128x128-reuso"
INVENTARIO_PREVIO = "b06c1c6080fb8ee5542aeef4d7cad524f3aec7f251b35e9b794365c52d8de954"


def externo_seguro(path):
    absoluta = Path(os.path.abspath(path))
    resuelta = externo(absoluta)
    exige(absoluta == resuelta, "el destino debe quedar fuera del repositorio y sin enlaces")
    return resuelta


class Consumidos:
    def __init__(self, datos):
        self.datos = datos
        self.n = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self.n == len(self.datos):
            raise StopIteration
        self.n += 1
        return self.datos[self.n-1]


def rechazo_original(plan, filas, eventos):
    f = Consumidos(filas)
    e = Consumidos(eventos)
    razones = [1.2274039579938505, 1.8604595009304505, 1.1403560324257087]
    try:
        reconstruir(plan, f, e)
    except RuntimeError as exc:
        if exc.args != (("crecimiento", "Y", razones),):
            raise
    else:
        raise AssertionError("la interrupción no se reprodujo")
    exige(f.n == len(filas) == 846, "filas históricas sobrantes")
    exige(e.n == len(eventos) == 29, "eventos históricos sobrantes")
    exige(eventos[-1]["momento"] == "inicio" and eventos[-1]["caso"] == MATRIZ, "último evento")
    return razones


def origen():
    """Sin hijos ni escrituras, también al abrir y cerrar una ventana."""
    exige(sha(BANCO/"inventario.json") == INVENTARIO_PREVIO, "inventario previo modificado")
    exige(sha(RUTA_PLAN) == interrupcion.PLAN, "plan modificado")
    for s in (CORTE/"corte-banco.sha256").read_text().splitlines():
        sello, ruta = s.split("  ", 1)
        exige(sha(interior(AQUI.parents[1], ruta)) == sello, "banco distinto " + ruta)
    res = interrupcion.verificar()
    exige((res["estado"], res["aceptados"], res["filas"], res["eventos"]) ==
          ("interrumpido", 0, 846, 29), "corte no reproducido")
    plan = leer(RUTA_PLAN)
    exige(len(plan["pares"]) == 36 and plan["CPU"] == CICLO and plan["bloques"] == 12, "plan de C")
    filas = leer_filas(CORTE/"registros")
    eventos = [json.loads(linea) for linea in
               (CORTE/"registros/condiciones.jsonl").read_text().splitlines()]
    rechazo_original(plan, filas, eventos)
    return plan, dict(revisiones=REVISIONES, plan=interrupcion.PLAN,
                      inventario=INVENTARIO_PREVIO, fuentes=INVENTARIO,
                      corte=inventario(CORTE), lector=sha(AQUI.parent/"interrupcion.py"),
                      original=res, primeras=list(plan["pares"])[:8])


def controladores():
    return {p.name:sha(p) for p in sorted(AQUI.iterdir()) if p.suffix in (".py",".c")}


def recuperar(raiz, plan, cpu=None):
    """La preparación puede tener una afinidad menor que la reserva formal."""
    exige(sha(interior(raiz,"series/compilador/plan.json")) == interrupcion.PLAN, "otro plan externo")
    for nombre, sello in (("muestras.csv",interrupcion.MUESTRAS),
                          ("condiciones.jsonl",interrupcion.EVENTOS)):
        exige(sha(interior(raiz,"series/compilador/registros/"+nombre)) == sello, "histórico externo")
    exige(all(os.environ.get(k) == v for k,v in HILOS.items()), "hilos")
    actual = herramientas()
    requerido = dict(plan["entorno"])
    requerido.pop("afinidad")
    disponibles = actual.pop("afinidad")
    exige(actual == requerido, "entorno distinto")
    if cpu is not None:
        exige(set(plan["CPU"]) <= set(disponibles) and cpu in disponibles, "afinidad disponible")
    referencias = identidades(plan)
    ids = {}
    for rol in COMPILADOR:
        sufijo = rol.upper()
        ruta = Path(os.environ["MATH_CLI_"+sufijo]).resolve()
        referencia = Path(os.environ["MATH_REF_"+sufijo]).resolve()
        exige(ruta.name == "nexo" and sha(ruta) == COMPILADOR[rol][1], "CLI " + rol)
        with patch.dict(os.environ, PATH=str(ruta.parent)+os.pathsep+os.environ["PATH"],
                        NEXO_REF=str(referencia)):
            ids[rol] = identidad(rol)
        raiz_rol = interior(raiz,rol)
        proyecto = interior(raiz_rol, "fuentes/Nexo.Math")
        exige(inventario(proyecto) == leer(BANCO/"fuentes.json")["archivos"], "fuentes " + rol)
        comprobar_locks(proyecto)
        if rol != "intermedio":
            registro = plan["fuentes"][rol]
            exige(sha(interior(raiz_rol,"registros/banco/banco.json")) == registro["catálogo"],
                  "catálogo " + rol)
        exige(ids[rol] == referencias[rol], "identidad del compilador cambió " + rol)
    revisar_plan(plan, raiz)
    for lados in plan["pares"].values():
        for caso in lados.values():
            for nombre in ("binario","C","rss","entrada"):
                if nombre in caso:
                    interior(raiz/caso["rol"], caso[nombre])
    datos = dict(afinidad=disponibles, entorno=actual, identidades=ids)
    verificar_entorno(plan,datos,cpu is not None)
    return datos


def identidades(plan):
    """Referencias completas ya cubiertas por las huellas del banco y del plan."""
    referencias = {
        r:plan["fuentes"][r]["inicio"]["compilador"] for r in ("base","destino")
    }
    referencias["intermedio"] = leer(BANCO/"intermedio/compatibilidad/inicio.json")["compilador"]
    for rol,(revision,sello) in COMPILADOR.items():
        ref = referencias[rol]
        exige((ref["revisión"],ref["sha256"]) == (revision,sello), "referencia de CLI " + rol)
    return referencias


def verificar_entorno(plan,datos,formal):
    exige(isinstance(datos,dict) and datos.get("identidades") == identidades(plan),
          "identidades de compiladores distintas")
    afinidad = datos.get("afinidad")
    exige(isinstance(afinidad,list) and afinidad and all(type(x) is int and x>=0 for x in afinidad)
          and len(afinidad) == len(set(afinidad))
          and (not formal or set(plan["CPU"]) <= set(afinidad)), "afinidad disponible")
    exige(datos.get("entorno") == {k:v for k,v in plan["entorno"].items() if k!="afinidad"},
          "entorno distinto")
