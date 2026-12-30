"""Transiciones deterministas entre intentos, pausas, ventanas y selecciones."""
from datetime import datetime, timezone
from math import isfinite
import re
from statistics import median

from ascendencia import CICLO
from banco import esperado
from comun import exige
from cronometro import COLUMNAS, intento
from parejas import revisar_plan

CAMPOS = ("user","nice","system","idle","iowait","irq","softirq","steal")


def confirmar(plan, principal, elegidos, cpu, nombres):
    """Comparar también los planes. Una CPU principal queda excluida de las cuatro etapas."""
    revisar_plan(plan)
    i = CICLO.index(cpu)
    resto = CICLO[i+1:]+CICLO[:i]
    exige(cpu not in plan["CPU"], "confirmación en CPU de la principal")
    exige(plan["CPU"] == resto and plan["bloques"] == 24, "ciclo de confirmación")
    exige(plan["nombre"] == "confirmación-"+str(cpu) and list(plan["pares"]) == nombres,
          "cobertura de confirmación")
    exige(nombres == [n for n in principal["pares"] if n in nombres], "orden de confirmación")
    for n in nombres:
        exige(elegidos[n]["CPU"] == cpu and plan["pares"][n] == principal["pares"][n],
              "otra principal o carga")
    for k in ("controlador","programas","fuentes","escalas","objetivos_ms","mínimo_ms","MAD_rel"):
        exige(plan[k] == principal[k], "cambio de identidad en confirmación")


def iniciar(plan, autor="C"):
    previo = plan["nombre"] == "compilador" and autor == "C"
    anteriores = {}
    if previo:
        for i,nombre in enumerate(list(plan["pares"])[:8]):
            anteriores[nombre] = dict(etapa=0,CPU=3,intento=2 if i < 7 else 1,
                                      resultado="inconcluso" if i < 7 else "crecimiento fallido")
    return dict(autor=autor, serie=plan["nombre"], etapa=0, índice=8 if previo else 0,
                intento=1, objetivo_ns=190e6, dispersos=0, elegidos={}, estado="pendiente",
                cierres_por_presión=0,últimos=anteriores)


def clave(plan, estado):
    if estado["estado"] != "pendiente":
        return None
    campos = ("autor","serie","etapa","intento","objetivo_ns","dispersos")
    return dict(**{k:estado[k] for k in campos}, CPU=plan["CPU"][estado["etapa"]],
                caso=list(plan["pares"])[estado["índice"]])


def objetivo(cl, caso, lado, n, fase, ronda, pos):
    return dict(caso=cl["caso"], etapa=cl["etapa"], CPU=cl["CPU"], intento=cl["intento"],
                fase=fase, ronda=ronda, posición=pos, lado=lado, repeticiones=n,
                operaciones=caso["lote"]*n, binario=caso["SHA_binario"], entrada=caso.get("SHA_entrada",""))


def validar_fila(fila, meta, caso):
    exige(fila is not None, "par incompleto")
    fecha_utc(fila.get("UTC"),"fila")
    exige(set(fila)==set(COLUMNAS), "columnas de muestra distintas")
    exige(all(type(fila[k]) is int for k in ("ns","control","estado","rss",*COLUMNAS[-6:])),
          "medida no entera")
    for k in ("entrada","binario"):
        exige(fila[k] == meta[k], "entrada ajena" if k == "entrada" else "binario ajeno")
    exige(all(fila[k] == v for k,v in meta.items()), "orden o lote alterado")
    exige(fila["estado"] == 0 and fila["ns"] > 0 and fila["rss"] > 0, "proceso o tiempo inválido")
    n = meta["repeticiones"]
    exige(fila["control"] == esperado(caso,n), "suma errónea")
    exige(n%2 == 0 and n > 0 and all(fila[k] >= 0 for k in COLUMNAS[-6:]), "recursos inválidos")


def secundarios(filas, razones):
    def cpu(f):
        return f["usuario"]+f["sistema"]
    info = {}
    for lado in "XY":
        grupo = [f for f in filas if f["lado"] == lado]
        crece = [f for f in grupo if f["fase"] == "crecimiento"]
        serie = [f for f in grupo if f["fase"] == "serie"]
        cocientes = [(cpu(b)/cpu(a) if cpu(a) else None) for a,b in zip(crece[::2],crece[1::2],strict=True)]
        lista = [cpu(f)/f["operaciones"] for f in serie]
        bloques = [median(lista[i:i+2]) for i in range(0,len(lista),2)]
        central = median(bloques) if bloques else None
        info[lado] = dict(crecimiento=cocientes, CPU_us_op=lista, bloques_us_op=bloques,
                          mediana=central, MAD=median(abs(x-central) for x in bloques) if bloques else None,
                          recursos={k:sum(f[k] for f in grupo) for k in COLUMNAS[-6:]})
    if razones:
        media = sum(razones)/len(razones)
        den = sum((x-media)**2 for x in razones)
        r1 = sum((a-media)*(b-media) for a,b in zip(razones,razones[1:]))/den if den else None
        info["autocorrelación_retardo_1"] = r1
    return info


def procesar(plan, cl, obtener):
    """Usar directamente la regla de calibración y selección publicada."""
    par = plan["pares"][cl["caso"]]
    filas = []
    def tomar(lado,n,fase,ronda,j):
        caso = par[lado]
        meta = objetivo(cl,caso,lado,n,fase,ronda,j)
        fila = obtener(caso,meta)
        validar_fila(fila,meta,caso)
        filas.append(fila)
        return fila
    try:
        res, siguiente, ruido = intento(tomar,par["X"],cl["objetivo_ns"],plan["bloques"],
                                        cl["dispersos"],plan["escalas"][cl["etapa"]])
    except RuntimeError as error:
        # Solo se reconoce la excepción exacta del control de crecimiento publicado.
        if len(error.args) != 1 or not isinstance(error.args[0],tuple):
            raise
        datos = error.args[0]
        if len(datos) != 3 or datos[0] != "crecimiento" or datos[1] not in ("X","Y"):
            raise
        ultimas = filas[-6:]
        if len(ultimas) != 6 or not all(x["fase"]=="crecimiento" and x["lado"]==datos[1] for x in ultimas):
            raise
        razones = [ultimas[j+1]["ns"]/ultimas[j]["ns"] for j in (0,2,4)]
        if datos[2] != razones or 1.35 <= median(razones) <= 2.8 or 1.5 <= razones[0] <= 2.7:
            raise
        res = dict(estado="crecimiento fallido", lado=datos[1], razones=razones,
                   motivo=str(error), repeticiones=ultimas[0]["repeticiones"])
        siguiente, ruido = None, cl["dispersos"]
    return dict(resultado=res, registros=len(filas), próximo_objetivo=siguiente, excesos=ruido,
                secundarios=secundarios(filas,res.get("bloques")))


def fecha_utc(texto,tipo):
    # Las dos marcas del hijo proceden de lecturas distintas. No exigir igualdad.
    try:
        valor = datetime.fromisoformat(texto)
    except (ValueError,TypeError):
        valor = None
    exige(valor is not None and valor.tzinfo == timezone.utc and
          re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:[.][0-9]{1,6})?(?:Z|[+]00:00)",texto),
          "UTC inválida en " + tipo)
    return valor


def natural(x):
    return type(x) is int and x >= 0


def positivo(x):
    return isinstance(x,str) and x.isascii() and x.isdigit() and int(x)>0


def contadores(e):
    dato = e.get("cpu.stat")
    exige(isinstance(dato,str), "estado del grupo ausente")
    resultado = {}
    for linea in dato.splitlines():
        partes = linea.split()
        exige(len(partes)==2 and partes[1].isascii() and partes[1].isdigit() and
              partes[0] not in resultado, "contador del grupo inválido")
        resultado[partes[0]] = int(partes[1])
    exige("nr_throttled" in resultado, "contador de limitación ausente")
    return resultado


def revisar_evento(cl,e,cpus):
    fecha_utc(e.get("UTC"),"evento")
    exige(e.get("clave") == cl and e.get("afinidad") == [cl["CPU"]] and
          natural(e["afinidad"][0]) and natural(e.get("CPU_efectiva")) and
          e["CPU_efectiva"] == cl["CPU"], "afinidad o clave distinta")
    exige(natural(e.get("reloj_ns")), "reloj monotónico inválido")
    carga = e.get("carga")
    exige(isinstance(carga,(list,tuple)) and len(carga)==3 and
          all(natural(v) or type(v) is float and isfinite(v) and v>=0 for v in carga),
          "carga inválida")
    todas = e.get("todas")
    exige(isinstance(todas,dict) and {str(c) for c in cpus} <= set(todas), "faltan CPU del plan")
    for lectura in todas.values():
        exige(isinstance(lectura,dict) and set(CAMPOS) <= set(lectura) and
              all(natural(v) for v in lectura.values()), "contadores de CPU inválidos")
    cola = e.get("cola")
    espera = e.get("schedstat_controlador")
    exige(e.get("ticks") == todas[str(cl["CPU"])] and isinstance(cola,dict) and
          all(natural(cola.get(k)) for k in ("procs_running","procs_blocked")) and
          isinstance(espera,list) and len(espera)==3 and all(natural(v) for v in espera),
          "contadores incompletos")
    psi = e.get("cpu.pressure")
    exige("cpu.pressure" in e and (psi is None or isinstance(psi,dict) and
          all(isinstance(psi.get(k),str) and psi[k].strip() for k in ("origen","datos"))),
          "PSI ausente sin indicar o inválida")
    cuota = e.get("cpu.max")
    partes = cuota.split() if isinstance(cuota,str) else []
    exige(len(partes)==2 and (partes[0]=="max" or positivo(partes[0])) and positivo(partes[1]),
          "cuota inválida")
    return contadores(e)


def revisar_eventos(cl, eventos, resultado, cpus=CICLO):
    exige(len(eventos) == 2, "evento sobrante o ausente")
    a,b = eventos
    error = resultado["resultado"]["estado"] == "crecimiento fallido"
    exige(a["momento"] == "inicio" and b["momento"] == ("error" if error else "fin"), "cierre incorrecto")
    exige(a.get("motivo") is None and (error or b.get("motivo") is None), "motivo de evento distinto")
    if error:
        exige(b["motivo"] == resultado["resultado"]["motivo"], "error de crecimiento distinto")
    ca,cb = (revisar_evento(cl,e,cpus) for e in eventos)
    exige(ca.keys() == cb.keys(), "cambio de contadores del grupo")
    exige(a["reloj_ns"] < b["reloj_ns"] and a["cpu.max"] == b["cpu.max"] and
          a["todas"].keys() == b["todas"].keys(), "retroceso de reloj o cambio de cuota")
    def fraccion(cpu):
        ticks = [e["todas"][cpu] for e in (a,b)]
        delta = {k:ticks[1][k]-ticks[0][k] for k in CAMPOS}
        total = sum(delta.values())
        if min(delta.values()) < 0 or total <= 0:
            return dict(steal=None, motivo="contador decreciente o intervalo nulo", delta=delta)
        return dict(steal=delta["steal"]/total, delta=delta)
    presión = {cpu:fraccion(cpu) for cpu in a["todas"]}
    cambios = {k:cb[k]-ca[k] for k in ca}
    dato = cambios["nr_throttled"]
    return dict(CPU=presión, grupo=cambios, segundos=(b["reloj_ns"]-a["reloj_ns"])/1e9,
                limitación=None if dato < 0 else dato>0,
                motivo="retroceso de nr_throttled" if dato < 0 else None)


def avanzar(plan, estado, cl, resumen):
    exige(cl == clave(plan,estado), "salto de etapa o de intento")
    res = resumen["resultado"]
    tipo = res["estado"]
    estado["últimos"][cl["caso"]] = dict(etapa=cl["etapa"],CPU=cl["CPU"],intento=cl["intento"],
                                        resultado=tipo)
    if tipo == "crecimiento fallido":
        estado["estado"] = "requiere diagnóstico"
        estado["fallo"] = cl
        return
    if tipo == "verificado":
        exige(cl["caso"] not in estado["elegidos"], "selección tardía")
        estado["elegidos"][cl["caso"]] = cl
    elif tipo in ("recalibrar","repetir por dispersión") and cl["intento"] < 5:
        estado.update(intento=cl["intento"]+1, objetivo_ns=resumen["próximo_objetivo"],
                      dispersos=resumen["excesos"])
        return
    else:
        exige(tipo in ("inconcluso","recalibrar","repetir por dispersión"), "estado de intento")
    avanzar_caso(plan,estado)


def avanzar_caso(plan,estado):
    nombres = list(plan["pares"])
    etapa, indice = estado["etapa"], estado["índice"]+1
    while etapa < len(plan["CPU"]):
        while indice < len(nombres) and nombres[indice] in estado["elegidos"]:
            indice += 1
        if indice < len(nombres):
            estado.update(índice=indice, etapa=etapa, intento=1, dispersos=0,
                          objetivo_ns=190e6*plan["escalas"][etapa])
            return
        etapa,indice = etapa+1,0
    estado["estado"] = "verificado" if len(estado["elegidos"]) == len(nombres) else "inconcluso"


class Ventana:
    def __init__(self):
        self.altos = 0
        self.pausa = False

    def siguiente(self,estado,cl,resumen):
        if estado["estado"] == "requiere diagnóstico":
            return "error"
        p = resumen["presión"]
        fracción = p["CPU"][str(cl["CPU"])]["steal"]
        self.altos = self.altos+1 if fracción is not None and fracción >= .20 else 0
        if self.altos >= 2 or p["limitación"]:
            self.altos = 0
            if self.pausa:
                return "presión"
            self.pausa = True
            return "pausa"
        return None


def cerrar(estado,motivo):
    if motivo == "presión":
        estado["cierres_por_presión"] += 1
        if estado["cierres_por_presión"] >= 2 and estado["estado"] == "pendiente":
            estado["estado"] = "presión persistente"
    else:
        estado["cierres_por_presión"] = 0
