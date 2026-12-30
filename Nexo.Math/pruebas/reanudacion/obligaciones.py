"""Una revisión de D por caso. Reservar 24 bloques para las confirmaciones."""
import json

from ascendencia import CICLO
from comun import exige, huella
from parejas import revisar_plan
from secuencia import confirmar
import interrupcion

USOS = ("descriptivo","mejora","perjuicio","ausencia de retraso","investigación decisiva")
CRITERIO = ("Confirmar en otra CPU todo efecto usado para decidir. Investigar degradaciones, "
            "orden, deriva, cocientes mayores de dos, memoria y discrepancias. La revisión de "
            "12 bloques se limita a resultados descriptivos sin conclusión decisiva.")


def validar_decisiones(plan,decisiones):
    exige(list(decisiones) == list(plan["pares"]), "faltan decisiones o cambió el orden")
    for nombre,d in decisiones.items():
        exige(set(d) == {"uso","confirmar","motivo"} and d["uso"] in USOS and
              isinstance(d["motivo"],str) and d["motivo"].strip(), "decisión incompleta " + nombre)
        exige(d["confirmar"] is (d["uso"] != "descriptivo"), "confirmación incompatible " + nombre)


def listas(plan,estado,decisiones):
    elegidos = estado["elegidos"]
    exige(estado["estado"] == "verificado" and
          set(elegidos) == set(plan["pares"]), "principal incompleta")
    validar_decisiones(plan,decisiones)
    grupos = {}
    ordinarios = {n:p for n,p in plan["pares"].items() if not decisiones[n]["confirmar"]}
    if ordinarios:
        normal = dict(plan,nombre="revisión",bloques=12,CPU=CICLO,pares=ordinarios)
        revisar_plan(normal)
        grupos["revisión"] = normal
    for i,cpu in enumerate(CICLO):
        nombres = [n for n in plan["pares"] if elegidos[n]["CPU"] == cpu and decisiones[n]["confirmar"]]
        if not nombres:
            continue
        nuevo = dict(plan, nombre="confirmación-"+str(cpu), bloques=24, CPU=CICLO[i+1:]+CICLO[:i],
                     pares={n:plan["pares"][n] for n in nombres})
        confirmar(nuevo,plan,elegidos,cpu,nombres)
        grupos[nuevo["nombre"]] = nuevo
    todos = [n for p in grupos.values() for n in p["pares"]]
    exige(len(todos) == len(set(todos)) == 36 and set(todos)==set(plan["pares"]),
          "revisión de D incompleta")
    return grupos


def sello(plan):
    return huella((json.dumps(plan,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode())


def matriz(plan,estado,decisiones=None):
    adicionales = listas(plan,estado,decisiones) if decisiones is not None else {}
    resultado = {}
    for orden,(nombre,par) in enumerate(plan["pares"].items(),1):
        cerrada = estado["elegidos"].get(nombre)
        cpu = cerrada["CPU"] if cerrada else None
        d = decisiones[nombre] if decisiones is not None else None
        sub = None
        if d:
            grupo = "confirmación-"+str(cpu) if d["confirmar"] else "revisión"
            sub = adicionales[grupo]
        resultado[nombre] = dict(
            identidad={k:{campo:v.get("SHA_"+campo) for campo in ("binario","C","rss","entrada")}
                       for k,v in par.items()},
            C=dict(función="principal", orden=orden, plan=interrupcion.PLAN, bloques=12, pares=24,
                   secuencia=CICLO, selección=cerrada, CPU=cpu,
                   último=estado["últimos"].get(nombre,dict(resultado="sin ejecutar"))),
            D=dict(revisión="obligatoria", función="revisión y confirmación" if d and d["confirmar"]
                   else "revisión", criterio=CRITERIO, decisión=d, resultado="sin ejecutar",
                   bloques=sub["bloques"] if sub else None, pares=2*sub["bloques"] if sub else None,
                   CPU=sub["CPU"] if sub else None, plan=sello(sub) if sub else None),
            antes_de_D="confirmación propia de C si fundamenta una decisión anticipada")
    return resultado
