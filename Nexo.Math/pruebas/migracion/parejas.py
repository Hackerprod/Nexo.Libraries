"""Diseño y estadísticos de cada serie nueva, sin unir intentos ni condiciones."""
from __future__ import annotations
from collections import Counter
from math import comb, sqrt
from statistics import median
import os
import platform
import subprocess
from pathlib import Path

from comun import (COMPILADOR, HILOS, exige, guardar, huella, interior, leer, nuevo, sha)
from banco import comprobar


def percentil(valores, p=.90):
    serie = sorted(valores)
    posicion = (len(serie)-1)*p
    i = int(posicion)
    return serie[i] + (serie[min(i+1,len(serie)-1)]-serie[i])*(posicion-i)


def resumen(grupo, operaciones, c):
    tiempos = [x["ns"] for x in grupo]
    rss = [x["rss"] for x in grupo]
    med = median(tiempos)
    mad = median(abs(x-med) for x in tiempos)
    op = med / operaciones
    cpu = [x["usuario"]+x["sistema"] for x in grupo]
    resultado = dict(mediana_ns=med, MAD_ns=mad, MAD_rel=mad/med, p90_ns=percentil(tiempos),
                     mínimo_ns=min(tiempos), ns_op=op, p90_ns_op=percentil(tiempos)/operaciones,
                     CPU_µs_proceso=median(cpu), RSS_KiB=median(rss), p90_KiB=percentil(rss),
                     máximo_KiB=max(rss))
    if c["op"] in (6,7):
        resultado["GFLOP_s"] = 2*c["m"]*c["k"]*c["n"]/op
    if c["op"] == 9:
        resultado["ns_solución"] = op/16
    return resultado


def estadisticos(filas, caso, reps, bloques):
    exige(len(filas) == 4*bloques, "par incompleto")
    operaciones = reps*caso["lote"]
    datos = {p:resumen([x for x in filas if x["lado"] == p],operaciones,caso) for p in "XY"}
    orden = {"XY":[], "YX":[]}
    razones, diferencia = [], []
    for b in range(bloques):
        cuatro = filas[4*b:4*b+4]
        sentido = "".join(x["lado"] for x in cuatro)
        exige(sentido == ("XYYX" if b%2 == 0 else "YXXY"), "orden distinto")
        pares = []
        delta = []
        for j in (0,2):
            a,z = cuatro[j:j+2]
            x,y = (a,z) if a["lado"] == "X" else (z,a)
            r = y["ns"]/x["ns"]
            pares.append(r)
            delta.append(y["rss"]-x["rss"])
            orden[a["lado"]+z["lado"]].append(r)
        razones.append(sqrt(pares[0]*pares[1]))
        diferencia.append(median(delta))
    # Mayor k para [k,n-k+1] con cobertura bilateral de al menos el 95 %.
    k = max(i for i in range(1,bloques//2 + 1)
            if 2*sum(comb(bloques,j) for j in range(i))/2**bloques <= .05)
    cobertura = 1 - 2*sum(comb(bloques,j) for j in range(k))/2**bloques
    valores = sorted(razones)
    posiciones = [k,bloques+1-k]
    intervalo = [valores[k-1],valores[-k]]
    return dict(datos=datos, razón_de_medianas=datos["Y"]["mediana_ns"]/datos["X"]["mediana_ns"],
                orden={k:median(v) for k,v in orden.items()}, bloques=razones,
                central=median(razones), intervalo=intervalo, posiciones=posiciones, cobertura=cobertura,
                menores=sum(x<1 for x in razones), iguales=razones.count(1.),
                mitades=[median(razones[:bloques//2]),median(razones[bloques//2:])],
                delta_RSS_KiB=diferencia, mediana_delta_KiB=median(diferencia))


def revisar_plan(plan, directorio=None):
    exige(plan["bloques"] in (12,24) and plan["pares"] and plan["escalas"] == [1.,3.5,7.,14.,28.],
          "plan de series")
    exige(plan["objetivos_ms"] == [190,320] and plan["mínimo_ms"] == 100 and plan["MAD_rel"] == .05,
          "reglas de duración o de dispersión")
    cpus = plan["CPU"]
    exige(1 <= len(cpus) == len(set(cpus)) <= len(plan["escalas"]), "CPU repetida o no indicada")
    for nombre, pareja in plan["pares"].items():
        x,y = pareja["X"], pareja["Y"]
        for key in ("op","m","k","n","lote","args","cantidad","SHA_entrada","control"):
            exige(x.get(key) == y.get(key), "cargas no equivalentes " + nombre)
        if plan["tipo"] == "compilador":
            exige(x.get("componentes") == y.get("componentes") and x["sumas"] == y["sumas"],
                  "variación por componentes " + nombre)
            exige((x["rol"],y["rol"]) == (("destino","destino") if nombre == "Axpy" else ("base","destino")),
                  "extremos " + nombre)
        for caso in (x,y):
            exige(caso["SHA_binario"] == plan["programas"][caso["rol"]][caso["binario"]], "ejecutable ajeno")
            exige(caso["SHA_C"] == plan["programas"][caso["rol"]][caso["C"]], "C distinto")
            exige(caso["SHA_rss"] == plan["programas"][caso["rol"]][caso["rss"]], "medidor distinto")
            if directorio:
                comprobar(directorio/caso["rol"], caso)


def herramientas():
    versiones = {p:subprocess.check_output([p,"--version"], text=True).splitlines()[0]
                 for p in ("gcc", "rustc", "cargo")}
    campos = Path("/proc/cpuinfo").read_text().split("\n\n")[0].splitlines()
    cpu = {k.strip():v.strip() for k,v in [s.split(":",1) for s in campos if ":" in s]}
    return dict(cpu=cpu["model name"], flags=cpu["flags"], kernel=platform.release(),
                arquitectura=platform.machine(), sistema=platform.freedesktop_os_release()["PRETTY_NAME"],
                python=platform.python_version(), versiones=versiones, hilos=HILOS,
                afinidad=sorted(os.sched_getaffinity(0)))


def crear(destino, etiqueta, roles, cpus, bloques, nombres=None, tipo="compilador"):
    cat = {}
    programas = {}
    fuentes = {}
    for rol in set(roles):
        carpeta = interior(destino, rol + "/registros/banco")
        cat[rol] = leer(carpeta / "banco.json")
        fuentes[rol] = dict(catálogo=sha(carpeta/"banco.json"), inicio=leer(carpeta/"inicio.json"),
                            cierre=leer(carpeta/"fin.json"))
        programas[rol] = {c[k]:c["SHA_"+k] for c in cat[rol].values() for k in ("binario","C","rss")}
    pares = {}
    x,y = roles
    for nombre in nombres or cat[x]:
        if nombre == "Axpy":
            izq,der = dict(cat[y]["Axpy-base"],rol=y), dict(cat[y]["Axpy-v3"],rol=y)
        else:
            izq,der = dict(cat[x][nombre],rol=x), dict(cat[y][nombre],rol=y)
        pares[nombre] = dict(X=izq,Y=der)
    if tipo == "compilador" and not nombres:
        pares["Axpy"] = dict(X=dict(cat[y]["Axpy-base"],rol=y),Y=dict(cat[y]["Axpy-v3"],rol=y))
        exige(len(pares) == 36, "casos incompletos")
        for rol in roles:
            actual = fuentes[rol]["inicio"]["compilador"]
            exige((actual["revisión"],actual["sha256"]) == COMPILADOR[rol], rol)
    plan = dict(nombre=etiqueta, tipo=tipo, bloques=bloques, CPU=cpus, escalas=[1.,3.5,7.,14.,28.],
                objetivos_ms=[190,320], mínimo_ms=100, MAD_rel=.05, fuentes=fuentes, programas=programas,
                pares=pares, entorno=herramientas(),
                controlador={p:sha(Path(__file__).with_name(p)) for p in
                             ("parejas.py","cronometro.py","banco.py","comun.py","lectura.py")})
    revisar_plan(plan, destino)
    folder = nuevo(interior(destino,"series/"+etiqueta))
    guardar(folder / "plan.json", plan)
    print("plan", etiqueta, sha(folder / "plan.json"), flush=True)
    return plan
