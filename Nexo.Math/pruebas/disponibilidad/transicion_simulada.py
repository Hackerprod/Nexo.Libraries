"""Ensayar la entrega y el bloqueo por presión persistente sobre una copia externa."""
import csv
import json
import shutil

from cadena import NOMBRES, cierre, decisión
from comprobaciones import simular as intento_simulado
from comun import exige, inventario, leer, nuevo, sha
from criterios import ACTA, CIERRE, CLAVE, NS, PLAN
from cronometro import COLUMNAS
from entorno_sonda import PUBLICACIÓN, punto_de_partida
from expediente import estado_registro, exigir_oportunidad, texto_control
from operacion import entregar
from registro_tramo import guardar, leer_intento, linea
from secuencia import Ventana, clave
from sinteticos import (CERTIFICADO, IDENTIDAD, T0, agenda, contexto, dictamen, inicio, instante,
                        simular, ticks)


def tramo_ficticio(banco,t):
    """Escribir cuatro intentos sintéticos. Nunca llamar al medidor."""
    plan = punto_de_partida(banco)
    previo = banco/"tramos/0001"
    estado = leer(previo/"cierre.json")["balance"]
    tramo = nuevo(banco/"tramos/0002")
    entorno = leer(previo/"inicio.json")["entorno"]
    datos = dict(inicio=instante(t),anterior=CIERRE,acta=ACTA,plan=PLAN,clave=CLAVE,
                 entorno=entorno,hasta=None)
    anterior = guardar(tramo/"inicio.json",datos)
    ventana = Ventana()
    salida = []
    for i in range(1,5):
        cl = clave(plan,estado)
        exige(cl is not None and cl["CPU"]==3,"la transición perdió la clave")
        intento = nuevo(tramo/f"{i:03d}")
        t += NS
        filas,crudos,eventos = intento_simulado(plan,cl,instante=t)
        for k,v in enumerate(eventos):
            v.update(UTC=instante(t+k*15*NS),reloj_ns=t+k*15*NS)
        for j,(fila,bruto) in enumerate(zip(filas,crudos,strict=True)):
            fecha = instante(t+(j+1)*200_000_000)
            fila["UTC"] = bruto["UTC"] = fecha
        with (intento/"muestras.csv").open("x",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=COLUMNAS,lineterminator="\n")
            writer.writeheader()
            writer.writerows(filas)
        for nombre,lista in (("crudos",crudos),("condiciones",eventos)):
            with (intento/(nombre+".jsonl")).open("x") as f:
                for elemento in lista:
                    print(json.dumps(elemento,ensure_ascii=False,allow_nan=False),file=f)
        res = leer_intento(plan,cl,filas,crudos,eventos)
        cambio = decisión(estado,plan,cl,res,ventana)
        acción = cambio["acción"]
        exige(acción==[None,"pausa",None,"presión"][i-1],"cambio de pausa o presión")
        t += 16*NS
        archivos = {n:sha(intento/n) for n in sorted(NOMBRES)}
        dato = dict(anterior=anterior,acta=ACTA,plan=PLAN,cierre=instante(t),
                    archivos=archivos,clave=cl,informe=res,decisión=cambio)
        anterior = guardar(intento/"sello.json",dato)
        salida.append(f'{instante(t)} 3 {cl["caso"]} 1 verificado {acción or ""} {anterior}\n')
        if acción=="pausa":
            marca = dict(anterior=anterior,inicio=instante(t),fin=instante(t+60*NS),
                         inicio_ns=t,fin_ns=t+60*NS)
            anterior = guardar(tramo/f"pausa-{i:03d}.json",marca)
            t += 60*NS
    sello = guardar(tramo/"cierre.json",cierre(plan,estado,instante(t),"presión",anterior))
    exige(clave(plan,estado) is None and estado["cierres_por_presión"]==2
          and len(estado["elegidos"])==4,"reapertura o pérdida de selecciones")
    salida.append(f"Ventana 2 presión {sello}\n")
    dato = dict(inicio=sha(tramo/"inicio.json"),cierre=sello,estado="presión persistente",fin_ns=t-NS)
    return dato,"".join(salida),t


def ensayar_entrega(temp,rechazar):
    origen = PUBLICACIÓN.parent/"reanudacion"
    banco = nuevo(temp/"banco")
    for nombre in ("acta","enmienda","tramos/0001"):
        shutil.copytree(origen/nombre,banco/nombre)
    m = agenda()
    registro = nuevo(temp/"registro")
    reserva = guardar(registro/"reserva.json",m)
    carpeta = nuevo(registro/"controles")
    path = nuevo(carpeta/"0001")
    h = guardar(path/"inicio.json",inicio(m,reserva,1,reserva))
    t = T0+NS
    capturas = simular(ticks(),ticks(),reserva=reserva,inicio=h,t=t)
    with (path/"capturas.jsonl").open("x") as f:
        for c in capturas:
            linea(f,c)
    última = capturas[-1]["reloj_ns"]
    t = última+NS
    diagnóstico = dictamen(simular(ticks(),ticks()))
    sello = guardar(path/"sello.json",dict(**contexto(t),reserva=reserva,inicio=h,
                    capturas=sha(path/"capturas.jsonl"),diagnóstico=diagnóstico))
    reloj = iter((t+NS,t+2*NS))
    _,(dato,salida,t) = entregar(path,IDENTIDAD,reserva,sello,última,t,tramo_ficticio,
                                (banco,t+2*NS),contexto,lambda:next(reloj))
    (path/"salida.txt").write_text(texto_control(sello,"disponible")+salida)
    (path/"error.txt").write_text("")
    cierre_final = dict(**contexto(t+NS),reserva=reserva,anterior=reserva,cierre_0001=CIERRE,
                        sello=sello,archivos=inventario(path),acción="medir",tramo=dato,estado=2)
    final = guardar(path/"cierre.json",cierre_final)
    _,estado = estado_registro(registro,reserva,final,CERTIFICADO,banco)
    exige(estado["siguiente"] is None and estado["tramo"]==dato,"entrega no reproducible")
    rechazar("otro control tras entrega","control ya consumido",exigir_oportunidad,estado,2)
    return dict(control=final,resultado=dato["estado"],selecciones_ficticias=4,
                clave_ejecutable=None,origen="copia con datos simulados")
