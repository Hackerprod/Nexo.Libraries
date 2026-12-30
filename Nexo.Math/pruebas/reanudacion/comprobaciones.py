"""Controles con filas sintéticas. No generan tiempos del producto."""
from copy import deepcopy
import csv
from base64 import b64decode
from unittest.mock import patch
import registro_tramo
import json
from subprocess import CompletedProcess

from ascendencia import CICLO, CORTE, identidades, rechazo_original
from banco import esperado
from cadena import NOMBRES, cierre, decisión, motivo_fin, revisar_ventana
from comun import exige, leer, nuevo, sha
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
        brutos.append(bytes_hijo(c,meta,0,out,err,"2026-12-30T00:00:00.001+00:00"))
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
                    todas={str(c):dict(ticks) for c in plan["CPU"]}, cola=dict(procs_running=1,procs_blocked=0),
                    schedstat_controlador=[0,0,0],
                    **{"cpu.max":"400000 100000","cpu.stat":"nr_throttled 0","cpu.pressure":None})
    return filas,brutos,[evento(0),evento(1)]


def tramo_sintético(path,plan,estado,anterior,modo,alterar=None):
    """Reserva de un intento. Escribir y reconstruir con el mismo lector que las series."""
    cl = clave(plan,estado)
    foto = deepcopy(estado)
    limite = "2026-12-30T00:00:01+00:00"
    entorno = dict(afinidad=CICLO.copy(), identidades=deepcopy(identidades(plan)),
                   entorno={k:v for k,v in plan["entorno"].items() if k!="afinidad"})
    inicio = dict(clave=cl, acta="prueba", anterior=anterior, plan=interrupcion.PLAN, hasta=limite,
                  inicio="2026-12-30T00:00:00+00:00", entorno=entorno)
    filas,brutos,eventos = simular(plan,cl,modo)
    resumen = leer_intento(plan,cl,filas,brutos,eventos)
    if alterar:
        alterar("ventana",inicio,filas,brutos,eventos)
    primero = guardar(path/"inicio.json",inicio)
    intento = nuevo(path/"001")
    with (intento/"muestras.csv").open("x",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=COLUMNAS,lineterminator="\n")
        writer.writeheader()
        writer.writerows(filas)
    for fichero,datos in (("crudos",brutos),("condiciones",eventos)):
        (intento/(fichero+".jsonl")).write_text("".join(json.dumps(x)+"\n" for x in datos))
    transición = decisión(estado,plan,cl,resumen,Ventana())
    archivos = {k:sha(intento/k) for k in sorted(NOMBRES)}
    acta = dict(anterior=primero, acta="prueba", clave=cl, plan=interrupcion.PLAN, archivos=archivos,
                decisión=transición,informe=resumen,cierre=limite)
    if alterar:
        alterar("sello",acta,None,None,None)
    sello = guardar(intento/"sello.json",acta)
    fin = cierre(plan,estado,limite,"reserva",sello)
    if alterar:
        alterar("cierre",fin,None,None,None)
    final = guardar(path/"cierre.json",fin)
    exige(revisar_ventana(path,plan,foto,"prueba",anterior) == final and estado == foto,
          "no se reconstruyó la parada")
    return final


def comprobar_cadenas(temp,plan,rechazar):
    """Cada defecto se introduce antes de sellar. Verificar incluso los enlaces del rechazo."""
    ident = "identidades de compiladores distintas"
    cambios = (
        ("CLI destino",ident,lambda i,f,b,e:i["entorno"]["identidades"]["destino"].update(sha256="0"*64)),
        ("CLI base",ident,lambda i,f,b,e:i["entorno"]["identidades"]["base"].update(servicio="1"*64)),
        ("CLI intermedia",ident,lambda i,f,b,e:i["entorno"]["identidades"]["intermedio"].pop("versión")),
        ("sin identidades",ident,lambda i,f,b,e:i["entorno"].pop("identidades")),
        ("afinidad inicial","afinidad disponible",lambda i,f,b,e:i["entorno"]["afinidad"].remove(0)),
        ("UTC de inicio","UTC inválida en inicio de ventana",lambda i,f,b,e:i.update(inicio=None)),
        ("reserva sin zona","límite de reserva inválido",lambda i,f,b,e:i.update(hasta="2026-12-30T01:00:00")),
        ("UTC vacía","UTC inválida en fila",lambda i,f,b,e:f[0].update(UTC="")),
        ("UTC calendario","UTC inválida en fila",lambda i,f,b,e:f[0].update(UTC="2026-02-29T00:00:00Z")),
        ("UTC local","UTC inválida en fila",lambda i,f,b,e:f[-1].update(UTC="2026-12-30T00:00:00+01:00")),
        ("sin UTC cruda","UTC inválida en registro crudo",lambda i,f,b,e:b[0].pop("UTC")),
        ("UTC sin zona","UTC inválida en registro crudo",lambda i,f,b,e:b[-1].update(UTC="2026-12-30T01:00:00")),
        ("UTC nula","UTC inválida en evento",lambda i,f,b,e:e[0].update(UTC=None)),
        ("UTC fin","UTC inválida en evento",lambda i,f,b,e:e[1].pop("UTC")),
        ("carga nula","carga inválida",lambda i,f,b,e:e[0].update(carga=None)),
        ("carga incompleta","carga inválida",lambda i,f,b,e:e[1].update(carga=[1,2])),
        ("carga negativa","carga inválida",lambda i,f,b,e:e[0].update(carga=[1,-2,3])),
        ("carga booleana","carga inválida",lambda i,f,b,e:e[1].update(carga=[1,2,False])),
        ("CPU ausente","faltan CPU del plan",lambda i,f,b,e:[x["todas"].pop("0") for x in e]),
        ("CPU al cierre","faltan CPU del plan",lambda i,f,b,e:e[1]["todas"].pop("1")),
        ("contador nulo","contadores de CPU inválidos",lambda i,f,b,e:e[1]["todas"]["2"].update(user=None)),
        ("cola","contadores incompletos",lambda i,f,b,e:e[1]["cola"].update(procs_running=-1)),
        ("espera","contadores incompletos",lambda i,f,b,e:e[0].update(schedstat_controlador=[1,2,"3"])),
        ("PSI sin indicar","PSI ausente sin indicar o inválida",lambda i,f,b,e:e[1].pop("cpu.pressure")),
        ("cuota","cuota inválida",lambda i,f,b,e:e[0].update({"cpu.max":""})),
        ("limitación ausente","contador de limitación ausente",
         lambda i,f,b,e:e[0].update({"cpu.stat":"usage_usec 1"})),
        ("recurso negativo","recursos inválidos",lambda i,f,b,e:f[0].update(menores=-1)),
        ("RSS nulo","proceso o tiempo inválido",lambda i,f,b,e:f[-1].update(rss=0)),
        ("cierre contradictorio","cierre incorrecto",lambda i,f,b,e:e[1].update(momento="error")),
        ("reloj invertido","retroceso de reloj o cambio de cuota",lambda i,f,b,e:e[1].update(reloj_ns=80)),
    )
    otros = (
        ("UTC de sello","UTC inválida en cierre de intento","sello",lambda a:a.update(cierre="")),
        ("UTC de cierre","UTC inválida en cierre de ventana","cierre",lambda a:a.update(fin=None)),
        ("cierre falso","cierre no reproducible","cierre",lambda a:a.update(motivo="etapa")),
        ("error sellado","error de integridad, registro preservado y continuación bloqueada","sello",
         lambda a:a["informe"]["resultado"].update(estado="error de integridad")),
    )
    pruebas = [("control",None,None,None)]
    pruebas.extend((nombre,motivo,"ventana",función) for nombre,motivo,función in cambios)
    pruebas.extend(otros)
    cierres = {}
    for j,(nombre,motivo,fase,función) in enumerate(pruebas):
        path = nuevo(temp/f"{j:03d}")
        def alterar(etapa,objeto,filas,brutos,eventos):
            if etapa == fase:
                if etapa=="ventana":
                    función(objeto,filas,brutos,eventos)
                else:
                    función(objeto)
        inicial = iniciar(plan)
        if motivo:
            rechazar(nombre,motivo,tramo_sintético,path,plan,inicial,"inicio","normal",alterar)
        else:
            tramo_sintético(path,plan,inicial,"inicio","normal")
            exige(len(inicial["elegidos"])==1,"ventana de control no seleccionada")
        intento = path/"001"
        sello = leer(intento/"sello.json")
        exige(sello["archivos"]=={k:sha(intento/k) for k in sorted(NOMBRES)}
              and sello["anterior"]==sha(path/"inicio.json")
              and leer(path/"cierre.json")["anterior"]==sha(intento/"sello.json"),
              "la mutación alteró un sello")
        cierres[nombre] = dict(sha256=sha(path/"cierre.json"),enlaces="verificados",
                               lectura=motivo or "selección admitida")
    return cierres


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
            estado,out,err = next(salidas)
            return CompletedProcess(cmd,estado,out,err)
        def capturar(raíz,flujo):
            return Captura(raíz,flujo,proceso)
        with patch.object(registro_tramo,"Captura",capturar), \
             patch.object(registro_tramo,"condiciones",estado_ficticio):
            return registro_tramo.registrar(raiz,path,plan,cl)

    correctas = [(0,b64decode(x["stdout"]),b64decode(x["stderr"])) for x in brutos]
    exige(simular_procesos(nuevo(temp/"válidas"),iter(correctas))==referencia,"registro no reproducible")
    _,normal,recursos = correctas[0]
    valores = {k:str(filas[0][k]) for k in ("ns","control","rss",*COLUMNAS[-6:])}
    pruebas = (
        ("conversión",0,b"ns? 12\n",b"rss=123\n","ValueError","ns?",dict(control="12",rss="123")),
        ("codificación",0,b"\xff 12\n",b"rss=123\n","UnicodeDecodeError","0xff",dict(control="12",rss="123")),
        ("vacía",0,b"",recursos,"RuntimeError","formato de salida",dict(valores,ns="",control="")),
        ("campo extra",0,normal,recursos+b"extra=1\n","RuntimeError","columnas",valores),
        ("proceso",17,normal,recursos,"RuntimeError","estado del hijo",valores),
        ("sin datos",-9,b"",b"","RuntimeError","estado del hijo",{}),
        ("identidad",0,normal,recursos+b"CPU=77 estado=95\n","RuntimeError","orden o lote",valores),
        ("estado fingido",17,b"",recursos+b"estado=0 UTC=1\n","RuntimeError","estado del hijo",
         dict(valores,ns="",control="")),
        ("RSS ambiguo",0,normal,recursos+b"rss=2026\n","RuntimeError","recursos crudos",dict(valores,rss="")),
        ("recursos ausentes",0,normal,b"","RuntimeError","columnas",
         dict(ns=valores["ns"],control=valores["control"])),
        ("suma inexacta",0,normal.split()[0]+b" 33\n",recursos,"RuntimeError","suma errónea",
         dict(valores,control="33")),
    )
    for etiqueta,código,out,err,clase,motivo,conocidos in pruebas:
        path = nuevo(temp/etiqueta)
        informe = simular_procesos(path,iter([(código,out,err)]))
        fallo = informe["resultado"]
        exige(fallo["estado"]=="error de integridad" and fallo["clase"]==clase and
              motivo in fallo["motivo"], (etiqueta,fallo,"error sin diagnosticar"))
        registro, = leer_lineas(path/"crudos.jsonl")
        meta = brutos[0]["objetivo"]
        exige(registro==bytes_hijo(plan["pares"][nombre]["X"],meta,código,out,err,registro["UTC"]),
              "pérdida de salida del proceso")
        with (path/"muestras.csv").open(newline="") as archivo:
            parcial, = csv.DictReader(archivo)
        inicio,fin = leer_lineas(path/"condiciones.jsonl")
        esperado_csv = {k:"" for k in COLUMNAS}
        esperado_csv.update({k:str(v) for k,v in meta.items()},**conocidos,UTC=registro["UTC"],estado=str(código))
        exige(inicio["momento"]=="inicio" and fin["momento"]=="error" and
              fin["motivo"]==fallo["motivo"] and fin["clase"]==clase and parcial==esperado_csv,
              (etiqueta,"error de registro",parcial,esperado_csv))
        bloqueado = iniciar(plan)
        transición = decisión(bloqueado,plan,cl,informe,Ventana())
        causa = motivo_fin(bloqueado,cl,transición["acción"],None,fin["UTC"])
        final = cierre(plan,bloqueado,fin["UTC"],causa,"prueba")
        exige(causa=="integridad" and final["siguiente"] is None and not bloqueado["elegidos"]
              and bloqueado["estado"]=="error de integridad", "se continuó tras un error")
        rechazos[etiqueta] = dict(**fallo,salida=registro,parcial=parcial,cierre=causa)

    # Una avería en medio del intento preserva todo el prefijo y una sola fila parcial.
    prefijo = nuevo(temp/"prefijo")
    datos = [*correctas[:6],(19,b"",recursos)]
    resultado = simular_procesos(prefijo,iter(datos))
    with (prefijo/"muestras.csv").open(newline="") as archivo:
        guardadas = list(csv.DictReader(archivo))
    exige(len(guardadas) == len(leer_lineas(prefijo/"crudos.jsonl")) == len(datos)
          and all(guardadas[i]["ns"]==str(filas[i]["ns"]) for i in range(6))
          and guardadas[6]["ns"]=="" and guardadas[6]["estado"]=="19"
          and resultado["resultado"]["estado"]=="error de integridad", "prefijo perdido")
    rechazos["proceso en crecimiento"] = dict(filas=len(datos),**resultado["resultado"])

    cadenas = comprobar_cadenas(nuevo(temp/"cadenas"),plan,rechazar)
    # Los datos opcionales o no estimables se conservan sin imputar ceros.
    limitados = deepcopy(eventos)
    limitados[1]["todas"]["0"] = dict(limitados[0]["todas"]["0"])
    limitados[1]["todas"]["2"]["user"] = 1
    limitados[0]["cpu.stat"] = "nr_throttled 1"
    lectura = revisar_eventos(cl,limitados,referencia)
    exige(all(lectura["CPU"][k]["steal"] is None and lectura["CPU"][k]["motivo"]
              for k in ("0","2")) and lectura["limitación"] is None and lectura["motivo"],
          "intervalo incalculable")
    v = Ventana()
    acciones = [v.siguiente(estado,cl,referencia) for _ in range(4)]
    exige(acciones == [None,"pausa",None,"presión"], "presión 20 %")
    otra = deepcopy(eventos)
    otra[1]["cpu.stat"] = "nr_throttled 1"
    aviso = dict(referencia,presión=revisar_eventos(cl,otra,referencia))
    exige(Ventana().siguiente(estado,cl,aviso) == "pausa", "cuota omitida")
    pausa = dict(anterior="1",inicio_ns=1,fin_ns=60_000_000_001,
                 inicio="2026-12-30T00:00:00Z",fin="2026-12-30T00:01:00Z")
    validar_pausa(pausa,"1")
    rechazar("UTC pausa","UTC inválida en fin de pausa",validar_pausa,dict(pausa,fin=None),"1")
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
    return dict(datos="sintéticos", rechazos=rechazos, cadenas=cadenas, limitaciones=lectura,
                secuencia_presión=acciones, paradas=checkpoints,
                selección=continuo["elegidos"], orden_de_prueba=orden, ejemplo_de_grupos_D=tamaños)
