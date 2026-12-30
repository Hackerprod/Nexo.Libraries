"""Catálogo reproducible. No se conservan tiempos de las comprobaciones funcionales."""
from __future__ import annotations
import functools
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess

from comun import AQUI, exige, guardar, huella, leer, nuevo, numero, palabra, sha
from verificaciones import rutas

PAR = 5018156471


@functools.lru_cache(maxsize=4096)
def control(tipo, sumas, repeticiones):
    if tipo == "pair":
        return PAR * repeticiones
    if tipo == "Axpy":
        q,r = divmod(1024*repeticiones,7)
        return palabra(1024.*(21*q + r*(r-1)//2))
    total = 0.
    for j in range(repeticiones):
        total += sumas[j%2]
    return palabra(total)


def esperado(caso, reps):
    return control(caso.get("control"), tuple(caso["sumas"]), reps)


def argumentos(raiz, caso, reps, exe=None):
    exe = exe or raiz / caso["binario"]
    valores = []
    if "entrada" in caso:
        dato = raiz / caso["entrada"]
        exige(sha(dato) == caso["SHA_entrada"], "entrada modificada " + caso["entrada"])
        valores.append(dato)
    return [exe, *valores, *map(str, caso["args"]), str(reps)]


def comprobar(raiz, caso):
    for clave in ("binario", "C", "entrada", "rss"):
        if clave in caso:
            archivo = raiz / caso[clave]
            exige(archivo.resolve().is_relative_to(raiz) and sha(archivo) == caso["SHA_"+clave],
                  "huella inválida " + clave)


def compilar(env, archivo, cwd, nombre, opciones=()):
    out = env.etapa
    env.orden("nexo", "check", archivo, "--costs", "--json", cwd=cwd, fichero=nombre + "-costes.json")
    for flag, ext in ((["--emit-c"], ".c"), (["--cc","gcc"], "")):
        # --cpu se aplica en la compilación GNU, la CLI lo rechaza con --emit-c.
        cpu = opciones if not ext else ()
        env.orden("nexo", "build", "--no-hot", *flag, *cpu, archivo, "-o", out/(nombre+ext), cwd=cwd)
    return out / nombre


def rss(env):
    # Misma espera y misma fuente de ru_maxrss, con los demás contadores del mismo wait4.
    origen = env.proyecto / "benchmarks/rss.c"
    dato = origen.read_text()
    buscar = '    return WEXITSTATUS(status);'
    extra = r'''    fprintf(stderr, "usuario=%ld sistema=%ld menores=%ld mayores=%ld voluntarios=%ld involuntarios=%ld\n",
            1000000L*usage.ru_utime.tv_sec + usage.ru_utime.tv_usec,
            1000000L*usage.ru_stime.tv_sec + usage.ru_stime.tv_usec,
            usage.ru_minflt, usage.ru_majflt, usage.ru_nvcsw, usage.ru_nivcsw);
'''
    exige(dato.count(buscar) == 1, "wait4")
    (env.etapa / "rss.c").write_text(dato.replace(buscar, extra+buscar))
    env.orden("gcc", "-O2", "rss.c", "-o", "rss", cwd=env.etapa)
    return env.etapa / "rss"


def preparar(env):
    rutas(env.proyecto)
    import numpy as np
    from scipy.special import logsumexp
    import bloques
    import datos
    import fronteras
    import verificar
    import comparar
    fuente, trabajo, out = env.proyecto, env.trabajo, env.etapa
    cat = {}
    medidor = rss(env)

    def agregar(nombre, exe, c, args, op, m, k, n, lote, datos=None, sumas=(), metodo=None):
        caso = dict(op=op, m=m, k=k, n=n, lote=lote, args=args, sumas=sumas, control=metodo)
        for key, ruta in (("binario",exe), ("C",c), ("entrada",datos), ("rss",medidor)):
            if ruta is not None:
                caso[key] = ruta.relative_to(env.raiz).as_posix()
                caso["SHA_"+key] = sha(ruta)
        comprobar(env.raiz, caso)
        if datos is not None:
            raw = env.orden(*argumentos(env.raiz, caso, 0))
            componentes = np.array(raw.read_text().splitlines(), dtype="<u8")
            exige(len(componentes) % 2 == 0 and np.all(np.isfinite(componentes.view("<f8"))), nombre)
            caso["componentes"] = huella(componentes.tobytes())
            caso["cantidad"] = len(componentes)
            valores = componentes.view("<f8").reshape((2,-1))
            if op == 9:
                parcial = [sumar(sumar(fila) for fila in b.reshape(16,-1)) for b in valores]
            else:
                parcial = [sumar(b) for b in valores]
            if sumas:
                exige(list(map(palabra,parcial)) == list(map(palabra,sumas)), "sumas de "+nombre)
            caso["sumas"] = parcial
        else:
            valores = None
        # Se prueba el mismo proceso intermediario de la campaña sin usar el tiempo resultante.
        salida = env.orden(medidor, *argumentos(env.raiz,caso,2))
        exige(int(salida.read_text().split()[1]) == esperado(caso,2), nombre)
        exige(nombre not in cat, "caso duplicado")
        cat[nombre] = caso
        return valores

    sumar = datos.serial_sum
    for carpeta, casos in (("banco",datos.cases()),("qr",comparar.CASES)):
        folder = trabajo / carpeta
        manifiesto = leer(folder / "entradas.json")
        val = leer(folder / "validación.json")
        for caso in casos:
            path = folder / caso.filename
            exige(sha(path) == manifiesto[caso.name]["sha256"], caso.name)
            for exe in (("Nexo",) if carpeta == "banco" else tuple(comparar.AUX)):
                nombre = caso.name if exe == "Nexo" else caso.name+"-"+exe
                codigo = {"Nexo":"nexo.c", "Ampliada":"ampliada.c", "SinVectorizar":"control.c"}[exe]
                info = val[caso.name][exe]
                res = agregar(nombre, folder/exe, folder/codigo,
                              list(map(int,caso.args(path,0)[1:-1])), caso.op, caso.m, caso.k, caso.n,
                              caso.batch, path, info["sumas"])
                if carpeta == "banco":
                    exige(cat[nombre]["componentes"] == info["sha256"], nombre)
                else:
                    crudo = "".join(f"{w}\n" for w in res.view("<u8").flat)
                    exige(huella(crudo.encode()) == info["sha256"], nombre)

    # Dos empates exactos por orden. Corresponden a las potencias 0 y 800 del bloque tardío.
    lote = list(bloques.cases())
    for n in (16,32):
        elegidos = [(i,c) for i,c in enumerate(lote)
                    if c.m == c.n == n and c.expected["familia"] == "empate tardío"]
        pares = [elegidos[4], elegidos[7]]
        path = out / f"empate-{n}.bin"
        path.write_bytes(b"".join(x.astype("<f8").tobytes() for i,c in pares for x in c.inputs))
        nombre = f"Bareiss-{n}"
        res = agregar(nombre, trabajo/"qr/Nexo", trabajo/"qr/nexo.c", [n], 21, n, n, 1, 1, path)
        detalles = []
        for j,(i,c) in enumerate(pares):
            a,b = c.inputs
            meta = c.expected
            correcto = np.array([numero(w) for w in meta["solución"]])
            condicion = float(np.linalg.cond(a))
            error = float(np.max(abs(res[j]-correcto)))
            den = np.linalg.norm(a,np.inf)*np.linalg.norm(res[j],np.inf)+np.linalg.norm(b,np.inf)
            residuo = float(np.linalg.norm(a@res[j]-b,np.inf)/den)
            tol = 128*n*datos.EPS
            exige(meta["rango"] == n and meta["ajuste"] == "Fit" and condicion <= 1000 and
                  error <= tol*condicion and residuo <= tol, nombre)
            detalles.append(dict(índice=i, permutación=meta["orden"], condición=condicion,
                                  solución=meta["solución"], error=error, residuo=residuo))
        cat[nombre]["bloques"] = detalles

    # Consumidor idéntico en las dos copias. No modifica la biblioteca ni el bloqueo.
    copia = out / "cliente/Nexo.Math"
    shutil.copytree(fuente,copia)
    directorio = copia / "benchmarks/nexo"
    shutil.copyfile(AQUI / "auxiliar.n.txt", directorio / "auxiliar.n")
    aux = compilar(env, "auxiliar.n", directorio, "auxiliar")
    path = trabajo / "banco/entrada-13.bin"
    filas = np.fromfile(path,dtype="<f8").reshape((2,256,128))
    for nombre,op in (("Suma",1),("LogSumExp",2)):
        res = agregar(nombre, aux, out/"auxiliar.c", [op,256,128], 30+op,256,128,1,256,path)
        esperado_f = np.sum(filas,axis=2) if op == 1 else logsumexp(filas,axis=2)
        error = float(np.max(abs(res-esperado_f)))
        exige(error <= (0 if op == 1 else 64*datos.EPS*np.max(abs(esperado_f))), nombre)
        cat[nombre]["error"] = error
    determinantes = [c for c in fronteras.cases(verificar.Case) if c.op == 19 and c.n == 16]
    # Extremo inferior de un subnormal y vecino normal. Sin sumar magnitudes que desborden.
    d2 = [determinantes[5], determinantes[17]]
    esperado_d = [int(c.expected["determinante"]) for c in d2]
    path = out / "determinante.bin"
    path.write_bytes(b"".join(c.inputs[0].astype("<f8").tobytes() for c in d2))
    res = agregar("Determinante",aux,out/"auxiliar.c",[3,16,16],33,16,16,16,1,path)
    exige([palabra(x) for x in res.flat] == esperado_d, "D2")
    cat["Determinante"]["determinantes"] = esperado_d

    # El caso mínimo conserva su carga original. Para calibrar solo se añade un bucle externo.
    original = "benchmarks/qr/copias/pair.n"
    par = compilar(env,original,fuente,"pair")
    exige(int(env.orden(par).read_text().split()[1]) == PAR, "control #49")
    inicio = "use std.cli;\nuse std.parse;\nuse std.test;\n"
    toma = "let count = test.Value(parse.I64(test.Value(cli.Require(0))));"
    codigo = (fuente / original).read_text()
    codigo = codigo.replace("let start = time.Ticks();",toma+"\n    let start = time.Ticks();\n    for cycle in 0..<count {")
    codigo = codigo.replace("    let elapsed", "    }\n    let elapsed")
    (out / "pares.n").write_text(inicio + codigo)
    pares = compilar(env,"pares.n",out,"pares")
    agregar("Pares",pares,out/"pares.c",[],40,1,1,1,10**6,metodo="pair")

    if env.rol == "destino":
        flags = next(line for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("flags"))
        exige({"avx2","fma","bmi1","bmi2","movbe","f16c","avx"} <= set(flags.split()), "ISA v3")
        folder = fuente / "benchmarks/isa"
        codigo = (folder / "base.n").read_text().replace("let start",toma+"\n    let start")
        codigo = codigo.replace("0..<1000000", "0..<count * 1024").replace("{total}", "{math.Bits(total)}")
        (out / "axpy.n").write_text(inicio + "use std.math;\n" + codigo)
        for sufijo,extra in (("base",[]),("v3",["--cpu","x86-64-v3"])):
            base = compilar(env,"base.n",folder,"original-"+sufijo,extra)
            valor = float(env.orden(base).read_text().split()[1])
            q,r = divmod(10**6,7)
            exige(valor == 1024.*(21*q+r*(r-1)//2), "Axpy original")
            nombre = "Axpy-"+sufijo
            exe = compilar(env,"axpy.n",out,nombre,extra)
            agregar(nombre,exe,out/(nombre+".c"),[],41,1,1,1,1024,metodo="Axpy")
        exige(sha(out/"Axpy-base.c") == sha(out/"Axpy-v3.c") and
              sha(out/"original-base.c") == sha(out/"original-v3.c"), "C diferente en prueba ISA")
    guardar(out/"banco.json",cat)
