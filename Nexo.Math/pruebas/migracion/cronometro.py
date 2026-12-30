"""Ejecución pareada y reproducción determinista de órdenes, controles y selección."""
import csv
import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import time

from banco import argumentos, esperado
from comun import ahora, exige, guardar, interior, leer, nuevo, sha
from parejas import estadisticos, herramientas, revisar_plan

COLUMNAS = ("caso", "etapa", "CPU", "intento", "fase", "ronda", "posición", "lado", "repeticiones",
            "operaciones", "binario", "entrada", "UTC", "ns", "control", "estado", "rss", "usuario",
            "sistema", "menores", "mayores", "voluntarios", "involuntarios")
TEXTO = {"caso","fase","lado","binario","entrada","UTC"}


def carga(cpu):
    campos = ("user","nice","system","idle","iowait","irq","softirq","steal","guest","guest_nice")
    proc = Path("/proc/stat").read_text().splitlines()
    linea, = [s for s in proc if s.startswith(f"cpu{cpu} ")]
    estado = dict(UTC=ahora(), reloj_ns=time.monotonic_ns(), carga=os.getloadavg(),
                  afinidad=sorted(os.sched_getaffinity(0)), ticks=dict(zip(campos,map(int,linea.split()[1:]))))
    # PSI depende de la configuración del núcleo. Si no se publica, conservar la ausencia
    # y los contadores observables de presión, tanto de la cola como del grupo de control.
    estado["cpu.pressure"] = None
    for archivo in (Path("/sys/fs/cgroup/cpu.pressure"),Path("/proc/pressure/cpu")):
        if archivo.is_file():
            estado["cpu.pressure"] = dict(origen=str(archivo), datos=archivo.read_text().strip())
            break
    estado["cola"] = {k:int(v) for k,v in (s.split() for s in proc if s.startswith("procs_"))}
    estado["schedstat_controlador"] = list(map(int,Path("/proc/self/schedstat").read_text().split()))
    for nombre in ("cpu.max","cpu.stat"):
        archivo = Path("/sys/fs/cgroup") / nombre
        exige(archivo.exists(), nombre)
        estado[nombre] = archivo.read_text().strip()
    return estado


def medir(destino, caso, esperado_fila):
    carpeta = destino / caso["rol"]
    exige(sha(carpeta/caso["binario"]) == caso["SHA_binario"], "ejecutable ajeno")
    exige(sha(carpeta/caso["rss"]) == caso["SHA_rss"], "intermediario distinto")
    args = argumentos(carpeta,caso,esperado_fila["repeticiones"])
    marca = ahora()
    p = subprocess.run([carpeta/caso["rss"],*args],capture_output=True,text=True)
    resultado = dict(esperado_fila, UTC=marca, estado=p.returncode)
    lineas = p.stdout.split()
    if p.returncode or len(lineas) != 2:
        resultado.update(ns=0,control=0,rss=0,usuario=0,sistema=0,menores=0,mayores=0,voluntarios=0,
                         involuntarios=0)
        return resultado, p.stdout+"\n"+p.stderr
    resultado.update(ns=int(lineas[0]),control=int(lineas[1]))
    resultado.update({k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",p.stderr)})
    return resultado, ""


def par(n):
    return max(2,n+n%2)


def intento(tomar, c, meta, bloques, dispersos, factor):
    for j in range(1,3):
        base = [tomar(p,2,"calentamiento",j,i)["ns"]/2 for i,p in enumerate("XY")]
    piloto = par(int(20e6 / min(base)))
    costes = [tomar(p,piloto,"calibración",1,i)["ns"]/piloto for i,p in enumerate("XY")]
    reps = par(int(meta / min(costes)) + 1)
    crece = {}
    for lado in "XY":
        ratios = []
        for j in range(1,4):
            uno = tomar(lado,reps,"crecimiento",j,0)["ns"]
            dos = tomar(lado,2*reps,"crecimiento",j,1)["ns"]
            ratios.append(dos/uno)
            if j == 1 and 1.5 <= ratios[0] <= 2.7:
                break
        exige(1.35 <= median(ratios) <= 2.8, ("crecimiento",lado,ratios))
        crece[lado] = ratios
    filas = []
    for j in range(bloques):
        for i,lado in enumerate("YXXY" if j%2 else "XYYX"):
            filas.append(tomar(lado,reps,"serie",j+1,i))
    datos = estadisticos(filas,c,reps,bloques)
    corto = min(a["ns"] for a in filas)
    mad = max(d["MAD_rel"] for d in datos["datos"].values())
    if corto < 100e6:
        estado = "recalibrar"
        siguiente = max(meta*1.25,135e6*meta/corto)
    elif mad > .05:
        dispersos += 1
        estado = "repetir por dispersión" if dispersos == 1 else "inconcluso"
        siguiente = max(factor*320e6,meta*1.25)
    else:
        estado = "verificado"
        siguiente = meta
    res = dict(estado=estado, objetivo_ns=meta, repeticiones=reps, operaciones=reps*c["lote"],
               crecimiento=crece, **datos)
    return res,siguiente,dispersos


def campaña(plan, recibir, condiciones, directo=False):
    historial = {}
    aceptadas = {}
    registros = 0
    for fase,(cpu,factor) in enumerate(zip(plan["CPU"],plan["escalas"])):
        if len(aceptadas) == len(plan["pares"]):
            break
        if directo:
            os.sched_setaffinity(0,{cpu})
        for nombre,pareja in plan["pares"].items():
            if nombre in aceptadas:
                continue
            meta,ruido = factor*190e6,0
            for i in range(1,6):
                clave = dict(caso=nombre, etapa=fase, CPU=cpu, intento=i)
                condiciones(clave,"inicio")

                def tomar(lado,n,etapa,ronda,j):
                    nonlocal registros
                    c = pareja[lado]
                    objetivo = dict(clave, fase=etapa, ronda=ronda, posición=j, lado=lado, repeticiones=n,
                                    operaciones=c["lote"]*n, binario=c["SHA_binario"], entrada=c.get("SHA_entrada",""))
                    dato = recibir(c,objetivo)
                    exige(dato is not None, "par incompleto")
                    exige(all(dato[k] == v for k,v in objetivo.items()), ("orden o huella incorrecta",objetivo,dato))
                    exige(dato["estado"] == 0 and dato["ns"] > 0 and dato["rss"] > 0, ("invocación fallida",dato))
                    exige(dato["control"] == esperado(c,n), ("suma errónea",nombre,n))
                    exige(n%2 == 0 and all(dato[k]>=0 for k in COLUMNAS[-6:]), "procesos")
                    registros += 1
                    return dato

                res,meta,ruido = intento(tomar,pareja["X"],meta,plan["bloques"],ruido,factor)
                condiciones(clave,"fin")
                fila = dict(clave,**res)
                historial.setdefault(nombre,[]).append(fila)
                if directo:
                    print(ahora(),cpu,nombre,i,res["estado"],f'Y/X={res["central"]:.4f}',
                          *(f'{a:.4f}' for a in res["intervalo"]),
                          *(f'{a["MAD_rel"]:.2%}' for a in res["datos"].values()), flush=True)
                if res["estado"] == "verificado":
                    aceptadas[nombre] = len(historial[nombre])-1
                    break
                if res["estado"] == "inconcluso":
                    break
    pendientes = sorted(set(plan["pares"]) - set(aceptadas))
    return dict(estado="inconcluso" if pendientes else "verificado", pendientes=pendientes,
                registros=registros, elegidos=aceptadas, historial=historial)


def ejecutar(destino,etiqueta,huella_plan):
    carpeta = interior(destino,"series/"+etiqueta)
    ruta = interior(carpeta,"plan.json")
    exige(huella_plan and sha(ruta) == huella_plan, "plan ajeno")
    plan = leer(ruta)
    revisar_plan(plan,destino)
    # La compilación puede estar confinada a un conjunto menor de núcleos.
    # El plan determina la CPU de cada serie y cada hijo hereda esa única CPU.
    actual, previsto = herramientas(), dict(plan["entorno"])
    actual.pop("afinidad")
    previsto.pop("afinidad")
    exige(previsto == actual, "entorno diferente")
    for programa,identidad in plan["controlador"].items():
        exige(sha(Path(__file__).with_name(programa)) == identidad, programa)
    anterior = os.sched_getaffinity(0)
    exige(set(plan["CPU"]) <= anterior, "afinidad")
    out = nuevo(interior(carpeta,"registros"))
    try:
        with (out/"muestras.csv").open("x",newline="") as csvfile, (out/"condiciones.jsonl").open("x") as log:
            writer = csv.DictWriter(csvfile,fieldnames=COLUMNAS,lineterminator="\n")
            writer.writeheader()
            def registrar(caso,objetivo):
                dato,error = medir(destino,caso,objetivo)
                writer.writerow(dato)
                csvfile.flush()
                if error:
                    (out/"fallo.txt").write_text(error)
                return dato

            def condiciones(clave,momento):
                estado = carga(clave["CPU"])
                exige(estado["afinidad"] == [clave["CPU"]], "cambió afinidad")
                print(json.dumps(dict(**clave,momento=momento,**estado),ensure_ascii=False),file=log,flush=True)
            resumen = campaña(plan,registrar,condiciones,True)
    finally:
        os.sched_setaffinity(0,anterior)
    guardar(out/"resumen.json",resumen)
    auditoría = auditar(carpeta,pruebas=True)
    guardar(out/"auditoría.json",auditoría)
    exige(resumen["estado"] == "verificado", resumen["pendientes"])


def leer_filas(out):
    with (out/"muestras.csv").open(newline="") as flujo:
        parser = csv.DictReader(flujo)
        exige(parser.fieldnames == list(COLUMNAS), "columnas")
        return [{k:(v if k in TEXTO else int(v)) for k,v in fila.items()} for fila in parser]


def reconstruir(plan,filas,eventos):
    siguientes = iter(filas)
    estados = iter(eventos)
    ultimo = -1
    def comprobar(clave,momento):
        nonlocal ultimo
        valor = next(estados,None)
        exige(valor and all(valor[k] == v for k,v in clave.items()) and valor["momento"] == momento,
              "condición ausente")
        exige(valor["afinidad"] == [valor["CPU"]] and valor["reloj_ns"] > ultimo and
              all(k in valor for k in ("ticks","carga","cpu.stat","cpu.pressure","cpu.max")), "estado incompleto")
        exige({"procs_running","procs_blocked"} <= set(valor["cola"]) and
              len(valor["schedstat_controlador"]) == 3, "cola de procesos incompleta")
        ultimo = valor["reloj_ns"]
    res = campaña(plan,lambda c,objetivo: next(siguientes,None),comprobar)
    exige(next(siguientes,None) is None and next(estados,None) is None, "filas sobrantes")
    return res


def auditar(carpeta,pruebas=False):
    if (carpeta.parent.parent / "inventario.json").exists():
        from lectura import verificar
        verificar(carpeta.parent.parent)
    out = carpeta/"registros"
    plan = leer(carpeta/"plan.json")
    revisar_plan(plan)
    filas = leer_filas(out)
    eventos = [json.loads(x) for x in (out/"condiciones.jsonl").read_text().splitlines()]
    resumen = reconstruir(plan,filas,eventos)
    exige(resumen == leer(out/"resumen.json"), "no se reproduce el resumen")
    rechazos = {}
    for clase,campo in (("par incompleto",None), ("entrada alterada","entrada"),
                        ("control erróneo","control"), ("ejecutable ajeno","binario")):
        i = next(i for i,x in enumerate(filas) if x["fase"] == "serie")
        invalida = filas.copy()
        if campo is None:
            del invalida[i]
        else:
            invalida[i] = dict(invalida[i])
            invalida[i][campo] = (invalida[i][campo]^1 if campo == "control" else "0"*64)
        try:
            reconstruir(plan,invalida,eventos)
        except RuntimeError as e:
            rechazos[clase] = str(e.args[0][0]) if isinstance(e.args[0],tuple) else str(e)
        else:
            raise AssertionError("falló el control negativo " + clase)
    res = dict(estado=resumen["estado"], casos=len(plan["pares"]), filas=len(filas),
               elegidos=len(resumen["elegidos"])*4*plan["bloques"], rechazos=rechazos,
               plan=sha(carpeta/"plan.json"),
               huellas={k:sha(out/k) for k in ("resumen.json","condiciones.jsonl","muestras.csv")})
    if not pruebas:
        exige(res == leer(out/"auditoría.json"), "corte distinto")
    return res
