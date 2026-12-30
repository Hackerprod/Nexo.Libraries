"""Controles con filas sintéticas. No generan tiempos del producto."""
from copy import deepcopy
import csv
from base64 import b64decode
from unittest.mock import patch
import registro_tramo
import json
from subprocess import CompletedProcess

from ascendencia import CICLO, CORTE, rechazo_original
from banco import esperado
from cadena import NOMBRES, cierre, decisión, revisar_ventana
from comun import exige, nuevo, sha
from cronometro import COLUMNAS, leer_filas
import interrupcion
from obligaciones import listas
from registro_tramo import (Captura, bytes_hijo, cotejar, guardar, leer_intento, leer_lineas,
                             validar_pausa)
from secuencia import Ventana, avanzar, clave, confirmar, iniciar, procesar, revisar_eventos


def simular(plan,cl,modo="normal",instante=100):
    filas,brutos = [],[]
    def ficticio(c,meta):
        ns = meta["repeticiones"]*1_000_000
        if modo == "dispersión" and meta["fase"] == "serie" and meta["ronda"]%2:
            ns *= 2
        if modo == "corto" and meta["fase"] == "serie":
            ns = 70_000_000
        if modo in ("X","Y") and meta["fase"] == "crecimiento" and meta["lado"] == modo:
            ns //= 1+meta["posición"]
        suma = esperado(c,meta["repeticiones"])
        fila = dict(**meta, UTC="2026-12-30T00:00:00.000+00:00", ns=ns, control=suma,
                    estado=0,rss=1024, usuario=100, sistema=1, menores=2, mayores=0,
                    voluntarios=3,involuntarios=4)
        filas.append(fila)
        out = f"{ns} {suma}\n".encode()
        err = b"rss=1024\nusuario=100 sistema=1 menores=2 mayores=0 voluntarios=3 involuntarios=4\n"
        brutos.append(bytes_hijo(c,meta,0,out,err))
        return fila
    procesar(plan,cl,ficticio)
    def evento(fin):
        error = fin and modo in ("X","Y")
        ticks = dict(user=100+80*fin,nice=0,system=0,idle=0,iowait=0,irq=0,softirq=0,
                     steal=20*fin,guest=42,guest_nice=7)
        return dict(clave=cl, momento="error" if error else ("fin" if fin else "inicio"),
                    motivo=str(("crecimiento",modo,[1.,1.,1.])) if error else None,
                    reloj_ns=instante+fin, CPU_efectiva=cl["CPU"], afinidad=[cl["CPU"]],
                    UTC="2026-12-30T00:00:00.000+00:00", carga=[1,2,3], ticks=ticks,
                    todas={str(cl["CPU"]):ticks}, cola=dict(procs_running=1,procs_blocked=0),
                    schedstat_controlador=[0,0,0],
                    **{"cpu.max":"400000 100000","cpu.stat":"nr_throttled 0","cpu.pressure":None})
    return filas,brutos,[evento(0),evento(1)]


def tramo_sintético(path,plan,estado,anterior,modo):
    """Reserva de un intento. Escribir y reconstruir con el mismo lector que las series."""
    cl = clave(plan,estado)
    foto = deepcopy(estado)
    limite = "2026-12-30T00:00:01+00:00"
    entorno = dict(afinidad=CICLO, entorno={k:v for k,v in plan["entorno"].items() if k!="afinidad"})
    inicio = dict(clave=cl, acta="prueba", anterior=anterior, plan=interrupcion.PLAN, hasta=limite,
                  inicio="2026-12-30T00:00:00+00:00", entorno=entorno)
    primero = guardar(path/"inicio.json",inicio)
    intento = nuevo(path/"001")
    filas,brutos,eventos = simular(plan,cl,modo)
    with (intento/"muestras.csv").open("x",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=COLUMNAS,lineterminator="\n")
        writer.writeheader()
        writer.writerows(filas)
    for fichero,datos in (("crudos",brutos),("condiciones",eventos)):
        (intento/(fichero+".jsonl")).write_text("".join(json.dumps(x)+"\n" for x in datos))
    resumen = leer_intento(plan,cl,filas,brutos,eventos)
    transición = decisión(estado,plan,cl,resumen,Ventana())
    archivos = {k:sha(intento/k) for k in NOMBRES}
    acta = dict(anterior=primero, acta="prueba", clave=cl, plan=interrupcion.PLAN, archivos=archivos,
                decisión=transición,informe=resumen,cierre=limite)
    sello = guardar(intento/"sello.json",acta)
    final = guardar(path/"cierre.json",cierre(plan,estado,limite,"reserva",sello))
    exige(revisar_ventana(path,plan,foto,"prueba",anterior) == final and estado == foto,
          "no se reconstruyó la parada")
    return final


def ensayar(temp,raiz,plan):
    rechazos = {}
    def rechazar(caso,mensaje,función,*args):
        try:
            función(*args)
        except RuntimeError as e:
            exige(str(e)==mensaje,(caso,str(e),mensaje))
            rechazos[caso] = mensaje
        else:
            raise AssertionError("mutación aceptada " + caso)

    estado = iniciar(plan)
    cl = clave(plan,estado)
    filas,brutos,eventos = simular(plan,cl)
    referencia = leer_intento(plan,cl,filas,brutos,eventos)
    for campo,motivo in (("entrada","entrada ajena"),("control","suma errónea"),("binario","binario ajeno")):
        mal = deepcopy(filas)
        mal[-1][campo] = mal[-1][campo]^1 if campo == "control" else "f"*64
        rechazar(campo,motivo,leer_intento,plan,cl,mal,brutos,eventos)
    rechazar("par","par incompleto",leer_intento,plan,cl,filas[:-1],brutos[:-1],eventos)
    rechazar("evento","evento sobrante o ausente",leer_intento,plan,cl,filas,brutos,eventos+[eventos[-1]])
    rechazar("pausa","pausa dentro de un intento",leer_intento,plan,cl,filas,brutos,
             [eventos[0],dict(momento="pausa"),eventos[1]])
    rechazar("etapa","salto de etapa o de intento",avanzar,plan,deepcopy(estado),dict(cl,etapa=1),referencia)
    tardía = deepcopy(estado)
    tardía["elegidos"][cl["caso"]] = cl
    rechazar("selección","selección tardía",avanzar,plan,tardía,cl,referencia)
    for lado in "XY":
        f,b,e = simular(plan,cl,lado)
        mal = leer_intento(plan,cl,f,b,e)
        exige(mal["resultado"]["lado"] == lado and not any(w["fase"]=="serie" for w in f),
              "se rellenó una serie fallida")
        if lado == "X":
            exige(not any(w["fase"]=="crecimiento" and w["lado"]=="Y" for w in f),"Y inventado")
        rechazar("crecimiento "+lado,"crecimiento inválido aceptado",cotejar,mal,referencia)
        rechazar("sobrante "+lado,"filas o salidas sobrantes",leer_intento,plan,cl,f+[f[-1]],b+[b[-1]],e)
        rechazar("evento "+lado,"evento sobrante o ausente",leer_intento,plan,cl,f,b,e+[e[-1]])
    f,e = leer_filas(CORTE/"registros"),leer_lineas(CORTE/"registros/condiciones.jsonl")
    rechazar("histórico datos","filas históricas sobrantes",rechazo_original,plan,f+[f[-1]],e)
    rechazar("histórico evento","eventos históricos sobrantes",rechazo_original,plan,f,e+[e[-1]])
    nombre = cl["caso"]
    for i,cpu in enumerate(CICLO):
        resto = CICLO[i+1:]+CICLO[:i]
        adicional = dict(plan,CPU=resto,nombre="confirmación-"+str(cpu),bloques=24,
                         pares={nombre:plan["pares"][nombre]})
        elegidos = {nombre:dict(CPU=cpu)}
        confirmar(adicional,plan,elegidos,cpu,[nombre])
        for j in range(4):
            mala = resto.copy()
            mala[j] = cpu
            rechazar(f"CPU {cpu} en etapa {j}","confirmación en CPU de la principal",
                     confirmar,dict(adicional,CPU=mala),plan,elegidos,cpu,[nombre])

    # Simular solo el proceso y los contadores. Usar ficheros reales, sincronización,
    # conversión, registro de errores y relectura idénticos a los del banco.
    def simular_procesos(path,salidas):
        pasos = iter(eventos)
        def estado_ficticio(clave,momento,motivo=None):
            return dict(next(pasos),clave=clave,momento=momento,motivo=motivo)
        def proceso(cmd,**kw):
            out,err = next(salidas)
            return CompletedProcess(cmd,0,out,err)
        def capturar(raíz,flujo):
            return Captura(raíz,flujo,proceso)
        with patch.object(registro_tramo,"Captura",capturar), \
             patch.object(registro_tramo,"condiciones",estado_ficticio):
            return registro_tramo.registrar(raiz,path,plan,cl)
    correctas = ((b64decode(x["stdout"]),b64decode(x["stderr"])) for x in brutos)
    exige(simular_procesos(nuevo(temp/"válidas"),correctas)==referencia,"registro no reproducible")
    for etiqueta,out,clase in (("conversión",b"ns? 12\n","ValueError"),
                               ("codificación",b"\xff 12\n","UnicodeDecodeError")):
        path = nuevo(temp/etiqueta)
        err = b"rss=123\n"
        fallo = simular_procesos(path,iter([(out,err)]))["resultado"]
        exige(fallo["estado"]=="error de integridad" and fallo["clase"]==clase and
              (etiqueta!="conversión" or "ns?" in fallo["motivo"]), "conversión sin diagnosticar")
        registro, = leer_lineas(path/"crudos.jsonl")
        exige(registro==bytes_hijo(plan["pares"][nombre]["X"],brutos[0]["objetivo"],
                                   0,out,err,registro["UTC"]), "pérdida de salida no numérica")
        with (path/"muestras.csv").open(newline="") as archivo:
            parcial, = csv.DictReader(archivo)
        inicio,fin = leer_lineas(path/"condiciones.jsonl")
        exige(inicio["momento"]=="inicio" and fin["momento"]=="error" and
              fin["motivo"]==fallo["motivo"] and parcial["ns"]==parcial["control"]=="" and
              parcial["estado"]=="0", "error de conversión sin preservar")
        rechazos[etiqueta] = dict(**fallo,salida=registro,parcial=parcial)

    v = Ventana()
    acciones = [v.siguiente(estado,cl,referencia) for _ in range(4)]
    exige(acciones == [None,"pausa",None,"presión"], "presión 20 %")
    otra = deepcopy(eventos)
    otra[1]["cpu.stat"] = "nr_throttled 1"
    aviso = dict(referencia,presión=revisar_eventos(cl,otra,referencia))
    exige(Ventana().siguiente(estado,cl,aviso) == "pausa", "cuota omitida")
    validar_pausa(dict(anterior="1",inicio_ns=1,fin_ns=60_000_000_001),"1")
    rechazar("pausa corta","pausa alterada",validar_pausa,dict(anterior="1",inicio_ns=1,fin_ns=100),"1")
    sim = iniciar(plan)
    cierre(plan,sim,"a","presión","a")
    cierre(plan,sim,"b","presión","b")
    exige(sim["estado"] == "presión persistente", "cierre por presión")
    continuo = iniciar(plan)
    detenido = iniciar(plan)
    anterior = "inicio"
    checkpoints = []
    for i,modo in enumerate(("dispersión","corto","normal"),1):
        c = clave(plan,continuo)
        res = leer_intento(plan,c,*simular(plan,c,modo))
        avanzar(plan,continuo,c,res)
        anterior = tramo_sintético(nuevo(temp/str(i)),plan,detenido,anterior,modo)
        exige(detenido==continuo,"la pausa cambió la selección")
        checkpoints.append(clave(plan,detenido))
    exige([x["dispersos"] for x in checkpoints]==[1,1,0] and checkpoints[0]["objetivo_ns"]==320e6
          and checkpoints[1]["intento"]==3,"contador de dispersión o calibración")
    tope = iniciar(plan)
    for j in range(5):
        c = clave(plan,tope)
        exige(c["intento"] == j+1 and c["caso"] == nombre,"se perdió un intento")
        avanzar(plan,tope,c,leer_intento(plan,c,*simular(plan,c,"corto")))
    exige(clave(plan,tope)["caso"] != nombre and clave(plan,tope)["intento"]==1,
          "sexto intento")
    cobertura = iniciar(plan)
    orden = []
    while clave(plan,cobertura):
        c = clave(plan,cobertura)
        orden.append((c["caso"],c["CPU"]))
        avanzar(plan,cobertura,c,referencia)
    casos = list(plan["pares"])
    exige(orden == [(k,3) for k in casos[8:]]+[(k,2) for k in casos[:8]],"secuencia del plan")
    decisiones = {n:dict(uso="perjuicio" if i%2 else "descriptivo",confirmar=bool(i%2),
                          motivo="ejemplo sintético") for i,n in enumerate(casos)}
    grupos = listas(plan,cobertura,decisiones)
    tamaños = {k:len(v["pares"]) for k,v in grupos.items()}
    exige(tamaños == {"revisión":18,"confirmación-3":14,"confirmación-2":4} and
          grupos["revisión"]["bloques"] == 12, "cobertura de D")
    mal = deepcopy(decisiones)
    del mal[casos[-1]]
    rechazar("caso sin decisión","faltan decisiones o cambió el orden",listas,plan,cobertura,mal)
    mal = deepcopy(decisiones)
    mal[casos[1]]["confirmar"] = False
    rechazar("efecto sin confirmar","confirmación incompatible "+casos[1],listas,plan,cobertura,mal)
    return dict(datos="sintéticos", rechazos=rechazos, secuencia_presión=acciones, paradas=checkpoints,
                selección=continuo["elegidos"], orden_de_prueba=orden, ejemplo_de_grupos_D=tamaños)
