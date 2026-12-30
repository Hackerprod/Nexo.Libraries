"""Lectura de la primera campaña interrumpida. No ejecuta comparadores ni escribe archivos."""
import json
from pathlib import Path
from statistics import median
import sys

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "migracion"))
from comun import exige, leer, sha
from cronometro import leer_filas, reconstruir
from parejas import estadisticos, revisar_plan
from lectura import verificar as verificar_expediente

PLAN = "f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa"
MUESTRAS = "8bfc9481c27a40f77055e6870553f05782bb1433c34fd0717b7188fd82949dfd"
EVENTOS = "388e5827cdd6cb8a0704aa79c370f3dbef3babb6ed6c368100367c00ea4b97fd"
CAMPOS = ("user","nice","system","idle","iowait","irq","softirq","steal")


def diferencias(x, y):
    return {k:y[k]-x[k] for k in x}


def actividad(d):
    ticks = sum(d[k] for k in CAMPOS)
    return dict(ticks=d, total=ticks, fracción_steal=d["steal"]/ticks,
                fracción_inactiva=d["idle"]/ticks)


def stat(estado):
    return {k:int(x) for k,x in (linea.split() for linea in estado["cpu.stat"].splitlines())}


def instantanea(path):
    hora, *lineas = path.read_text().splitlines()
    ticks = {linea.split()[0]:dict(zip(CAMPOS,map(int,linea.split()[1:]))) for linea in lineas}
    exige(len(ticks) == 5, "captura de CPU incompleta")
    return hora,ticks


def recursos(filas):
    return dict(hijos=len(filas), intervalo_Nexo_ns=sum(f["ns"] for f in filas),
                usuario_us=sum(f["usuario"] for f in filas), sistema_us=sum(f["sistema"] for f in filas),
                RSS_KiB_mínimo=min(f["rss"] for f in filas), RSS_KiB_mediana=median(f["rss"] for f in filas),
                RSS_KiB_máximo=max(f["rss"] for f in filas),
                faltas_mayores=sum(f["mayores"] for f in filas), faltas_menores=sum(f["menores"] for f in filas),
                cambios_voluntarios=sum(f["voluntarios"] for f in filas),
                cambios_involuntarios=sum(f["involuntarios"] for f in filas))


def calcular(datos):
    banco = datos / "migracion"
    corte = datos / "interrupcion-migracion"
    crudo = corte / "registros"
    ruta = banco / "series/compilador/plan.json"
    exige(sha(ruta) == PLAN and sha(crudo/"muestras.csv") == MUESTRAS and
          sha(crudo/"condiciones.jsonl") == EVENTOS, "huella de campaña")
    plan = leer(ruta)
    for programa, sello in plan["controlador"].items():
        exige(sha(AQUI/"migracion"/programa) == sello, "controlador " + programa)
    revisar_plan(plan)
    filas = leer_filas(crudo)
    eventos = [json.loads(x) for x in (crudo/"condiciones.jsonl").read_text().splitlines()]
    exige(len(filas) == 846 and len(eventos) == 29, "cierre")
    # La ejecución debe abortar por la misma puerta y con los tres cocientes originales.
    final = filas[-6:]
    exige(all(f["caso"] == "MM-128x128x128-reuso" and f["fase"] == "crecimiento"
              and f["lado"] == "Y" for f in final), "último bloque")
    razones = [final[j+1]["ns"]/final[j]["ns"] for j in (0,2,4)]
    try:
        reconstruir(plan,filas,eventos)
    except RuntimeError as error:
        if error.args != (("crecimiento","Y",razones),):
            raise
    else:
        raise AssertionError("se aceptó el crecimiento fallido")
    intentos = []
    for i in range(0,28,2):
        a,b = eventos[i:i+2]
        nombre = a["caso"]
        intento = a["intento"]
        grupo = [r for r in filas if r["caso"] == nombre and r["intento"] == intento]
        serie = [r for r in grupo if r["fase"] == "serie"]
        d = estadisticos(serie,plan["pares"][nombre]["X"],serie[0]["repeticiones"],12)["datos"]
        mad = {k:d[k]["MAD_rel"] for k in "XY"}
        exige(max(mad.values()) > .05 and min(f["ns"] for f in serie) >= 100_000_000,
              "distinto motivo de descarte")
        cpu = actividad(diferencias(a["ticks"],b["ticks"]))
        intentos.append(dict(caso=nombre, intento=intento, CPU=a["CPU"], MAD_rel=mad,
                             duración_ns=b["reloj_ns"]-a["reloj_ns"], ocupación=cpu,
                             grupo=diferencias(stat(a),stat(b)), recursos=recursos(grupo),
                             series={k:recursos([r for r in serie if r["lado"]==k]) for k in "XY"}))
    totales = {k:sum(r["ocupación"]["ticks"][k] for r in intentos) for k in CAMPOS}
    grupo = {k:sum(r["grupo"][k] for r in intentos) for k in intentos[0]["grupo"]}
    inicio,previa = instantanea(corte/"diagnostico/cpu-todos-primera.txt")
    fin,ultima = instantanea(corte/"diagnostico/cpu-todos-fin-1.txt")
    cierre = eventos[-1]
    exige(cierre["momento"] == "inicio" and cierre["caso"] == final[-1]["caso"], "interrupción")
    fallo = [r for r in filas if r["caso"] == cierre["caso"]]
    return dict(estado="interrumpido", aceptados=0, filas=len(filas), eventos=len(eventos),
                huellas=dict(plan=PLAN, muestras=MUESTRAS, condiciones=EVENTOS),
                recursos=recursos(filas), intentos_completos=intentos,
                acumulado=dict(intentos=len(intentos), segundos=sum(r["duración_ns"] for r in intentos)/1e9,
                               ocupación=actividad(totales), grupo=grupo,
                               recursos=recursos(filas[:-len(fallo)])),
                interrupción=dict(caso=cierre["caso"], CPU=cierre["CPU"], intento=cierre["intento"],
                                   lado="Y", fase="crecimiento", razones=razones, mediana=median(razones),
                                   recursos=recursos(fallo)),
                captura=dict(inicio=inicio, fin=fin,
                              núcleos={k:actividad(diferencias(previa[k],ultima[k])) for k in previa}))


def verificar():
    datos = AQUI/"resultados"
    verificar_expediente(datos / "migracion")
    actual = calcular(datos)
    exige(actual == leer(datos/"interrupcion-migracion/análisis.json"), "diagnóstico alterado")
    return {k:actual[k] for k in ("estado","aceptados","filas","eventos","interrupción")}
