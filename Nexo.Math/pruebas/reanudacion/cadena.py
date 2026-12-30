"""Cierre duradero, por intento y ventana. La revisión no necesita los ejecutables."""
import copy
from datetime import datetime, timezone
import os
from ascendencia import CICLO, controladores, origen, recuperar
from comun import ahora, exige, interior, inventario, leer, nuevo, sha
from cronometro import leer_filas
from registro_tramo import (cotejar, directorio, guardar, leer_intento, leer_lineas, pausar,
                            registrar, validar_pausa)
from secuencia import Ventana, avanzar, cerrar, clave, iniciar
import interrupcion
import trabajo_mm
from obligaciones import matriz

NOMBRES = {"muestras.csv","crudos.jsonl","condiciones.jsonl"}
POLÍTICA = dict(umbral_steal=.20, consecutivos=2, pausa_s=60, máximo_pausas=1, máximo_cierres=2,
                causa_adicional="aumento de nr_throttled", máximo_intentos=5, bloques_principales=12,
                confirmación_bloques=24, excluir_toda_CPU_principal=True, ciclo=CICLO)


def ficheros(path,nombres):
    entradas = list(path.iterdir())
    exige(not any(f.is_symlink() for f in entradas), "enlace en el expediente")
    exige({x.name for x in entradas} == set(nombres), "archivo ausente o sobrante en " + path.name)


def previo(raiz,sello):
    plan,ascendencia = origen()
    carpeta = interior(raiz,"acta")
    exige(sha(carpeta/"acta.json") == sello, "acta distinta")
    meta = leer(carpeta/"acta.json")
    archivos = inventario(carpeta)
    del archivos["acta.json"]
    exige(meta["archivos"] == archivos and meta["controladores"] == controladores(), "artefacto distinto")
    exige(meta["ascendencia"] == ascendencia and meta["política"] == POLÍTICA, "ascendencia distinta")
    exige(meta["siguiente"] == clave(plan,iniciar(plan)), "primera clave no autorizada")
    exige(meta["trabajo"] == "verificado" and meta["autor"] == "C", "sin diagnóstico")
    trabajo_mm.auditar(carpeta/"MM128",plan)
    exige(leer(carpeta/"obligaciones.json") == matriz(plan,iniciar(plan)), "obligaciones distintas")
    return plan


def siguiente_accion(estado,plan,cl,resultado,ventana):
    if resultado["resultado"]["estado"] == "error de integridad":
        estado.update(estado="error de integridad",fallo=cl)
        return "integridad"
    avanzar(plan,estado,cl,resultado)
    return ventana.siguiente(estado,cl,resultado)


def decisión(estado,plan,cl,resultado,ventana):
    acción = siguiente_accion(estado,plan,cl,resultado,ventana)
    return dict(acción=acción, siguiente=clave(plan,estado), elegidos=copy.deepcopy(estado["elegidos"]),
                estado=estado["estado"], altos=ventana.altos, pausa=ventana.pausa)


def motivo_fin(estado,cl,acción,plazo,hora):
    if acción in ("error","integridad","presión"):
        return acción
    if estado["estado"] != "pendiente" or estado["etapa"] != cl["etapa"]:
        return "etapa"
    if plazo and datetime.fromisoformat(hora) >= datetime.fromisoformat(plazo):
        return "reserva"
    return None


def saldo(plan,estado):
    return [n for n in plan["pares"] if n not in estado["elegidos"]]


def cierre(plan,estado,fin,motivo,anterior):
    próxima = clave(plan,estado)
    cerrar(estado,motivo)
    return dict(fin=fin, motivo=motivo, anterior=anterior, balance=copy.deepcopy(estado),
                siguiente=próxima, pendientes=saldo(plan,estado))


def revisar_ventana(path,plan,estado,acta,anterior):
    inicio = leer(interior(path,"inicio.json"))
    exige(inicio["anterior"] == anterior and inicio["acta"] == acta and
          inicio["plan"] == interrupcion.PLAN, "ascendencia de ventana")
    exige(inicio["clave"] == clave(plan,estado) and estado["estado"] == "pendiente", "reinicio inválido")
    exige(inicio["entorno"]["entorno"] == {k:v for k,v in plan["entorno"].items() if k!="afinidad"}
          and set(plan["CPU"]) <= set(inicio["entorno"]["afinidad"]), "entorno de ventana")
    anterior = sha(path/"inicio.json")
    ventana = Ventana()
    nombres = ["inicio.json","cierre.json"]
    exige((path/"cierre.json").is_file(), "ventana sin cierre")
    fin = leer(interior(path,"cierre.json"))
    i = 0
    previo_ns = -1
    while True:
        i += 1
        nombre = f"{i:03d}"
        intento = interior(path,nombre)
        nombres.append(nombre)
        exige((intento/"sello.json").is_file(), "intento sin cierre")
        ficheros(intento,NOMBRES | {"sello.json"})
        sello = leer(intento/"sello.json")
        cl = clave(plan,estado)
        exige(cl == sello["clave"], "salto de etapa o de intento")
        exige(sello["acta"] == acta and sello["anterior"] == anterior and
              sello["plan"] == inicio["plan"], "ascendencia del intento")
        exige(sello["archivos"] == {k:sha(intento/k) for k in NOMBRES}, "registro alterado")
        eventos = leer_lineas(intento/"condiciones.jsonl")
        exige(eventos[0]["reloj_ns"] > previo_ns, "cronología de intentos")
        exige(sello["informe"]["resultado"]["estado"] != "error de integridad",
              "error de integridad, registro preservado y continuación bloqueada")
        res = leer_intento(plan,cl,leer_filas(intento),leer_lineas(intento/"crudos.jsonl"),eventos)
        cotejar(res,sello["informe"])
        decisión_real = decisión(estado,plan,cl,res,ventana)
        exige(decisión_real == sello["decisión"], "selección tardía o transición incorrecta")
        anterior = sha(intento/"sello.json")
        previo_ns = eventos[-1]["reloj_ns"]
        acción = decisión_real["acción"]
        if acción == "pausa":
            nombre_pausa = "pausa-"+nombre+".json"
            nombres.append(nombre_pausa)
            pausa = leer(interior(path,nombre_pausa))
            validar_pausa(pausa,anterior)
            exige(pausa["inicio_ns"] > previo_ns,"pausa dentro de un intento")
            previo_ns = pausa["fin_ns"]
            anterior = sha(path/nombre_pausa)
        hora = pausa["fin"] if acción == "pausa" else sello["cierre"]
        motivo = motivo_fin(estado,cl,acción,inicio["hasta"],hora)
        if motivo:
            break
    ficheros(path,nombres)
    exige(fin == cierre(plan,estado,hora,motivo,anterior), "cierre no reproducible")
    return sha(path/"cierre.json")


def auditar(raiz,acta,último):
    plan = previo(raiz,acta)
    estado = iniciar(plan)
    carpeta = interior(raiz,"tramos")
    nombres = sorted(p.name for p in carpeta.iterdir())
    anterior = acta
    for j,nombre in enumerate(nombres,1):
        exige(nombre == f"{j:04d}", "ventana omitida")
        anterior = revisar_ventana(interior(carpeta,nombre),plan,estado,acta,anterior)
    exige(último == anterior, "último cierre sin acreditar")
    return plan,estado,len(nombres)


def medir(destino,raiz,acta,último,hasta):
    plan,estado,n = auditar(destino,acta,último)
    inicial = clave(plan,estado)
    exige(inicial is not None,"no se autoriza otro intento")
    cpu = inicial["CPU"]
    entorno = recuperar(raiz,plan,cpu)
    if hasta:
        límite = datetime.fromisoformat(hasta)
        exige(límite.tzinfo and límite > datetime.now(timezone.utc), "reserva agotada")
    carpeta = nuevo(interior(destino,f"tramos/{n+1:04d}"))
    directorio(carpeta.parent)
    ventana = Ventana()
    entrada = dict(inicio=ahora(), anterior=último, acta=acta,
                   plan=leer(destino/"acta/acta.json")["ascendencia"]["plan"], clave=inicial,
                   entorno=entorno,hasta=hasta)
    anterior = guardar(carpeta/"inicio.json",entrada)
    afinidad = os.sched_getaffinity(0)
    i = 0
    try:
        os.sched_setaffinity(0,{cpu})
        while True:
            i += 1
            cl = clave(plan,estado)
            exige(cl["CPU"] == cpu, "cambio de CPU sin cerrar la etapa")
            intento = nuevo(carpeta/f"{i:03d}")
            directorio(carpeta)
            res = registrar(raiz,intento,plan,cl)
            cálculo = decisión(estado,plan,cl,res,ventana)
            archivos = {k:sha(intento/k) for k in sorted(NOMBRES)}
            hora = ahora()
            registro = dict(anterior=anterior, acta=acta, plan=entrada["plan"], cierre=hora,
                            archivos=archivos, clave=cl, informe=res, decisión=cálculo)
            anterior = guardar(intento/"sello.json",registro)
            acción = cálculo["acción"]
            print(hora,cl["CPU"],cl["caso"],cl["intento"],res["resultado"]["estado"],
                  acción or "",anterior,flush=True)
            if acción == "pausa":
                aviso = carpeta/f"pausa-{i:03d}.json"
                anterior = pausar(aviso,anterior)
                hora = leer(aviso)["fin"]
            motivo = motivo_fin(estado,cl,acción,hasta,hora)
            if motivo:
                break
    finally:
        os.sched_setaffinity(0,afinidad)
    último = guardar(carpeta/"cierre.json",cierre(plan,estado,hora,motivo,anterior))
    print("Ventana",n+1,motivo,último,flush=True)
    _,verificado,_ = auditar(destino,acta,último)
    exige(verificado == estado, "estado final distinto")
    return estado,último
