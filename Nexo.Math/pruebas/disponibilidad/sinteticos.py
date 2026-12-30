"""Pruebas con relojes, contadores, procesos y reservas ficticios. No importar la sonda."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import sys
from unittest.mock import patch

from comun import exige, leer, nuevo, sha
from criterios import (CAMPOS, CIERRE, CUOTA, LOTE, MÁSCARA, NS, PLAZO, evaluar, iguales)
from entorno_sonda import entorno_publicado, huellas, orden_ejecutada, validar_agenda, validar_reserva
from expediente import (comprobar_inicio, estado_registro, exigir_oportunidad, leer_control,
                        texto_control, validar_consumo)
from operacion import entregar
from registro_tramo import escritor, guardar, linea

IDENTIDAD = dict(arranque="1"*64,máquina="2"*64,grupo="3"*64,ejecutable="4"*64,
                 versión="CPython 3.12.14",CLK_TCK=100)
RESERVA,INICIO,CERTIFICADO = "5"*64,"6"*64,"7"*64
T0 = 1_000_000*NS
FECHA = datetime(2030,1,1,tzinfo=timezone.utc)


def instante(t):
    return (FECHA+timedelta(seconds=(t-T0)/NS)).isoformat()


def contexto(t,cpu=False):
    return dict(UTC=instante(t),reloj_ns=t,identidad=IDENTIDAD.copy(),hilos=1,
                afinidad=[3] if cpu else MÁSCARA.copy(),CPU_efectiva=3 if cpu else 4)


def ticks(user=2401,steal=599,**otros):
    return dict(user=user,steal=steal,**otros)


def lote(n,t):
    # Cálculo independiente por mitades, válido para todos los n pares del ensayo.
    return dict(n=n,suma=((n//2)*(n+1))&0xffffffffffffffff,reloj_ns=t)


def simular(*deltas,tiempos=None,reserva=RESERVA,inicio=INICIO,t=T0,n_paso=LOTE*2):
    acumulado = {k:1000 for k in CAMPOS}
    salida = []
    for i,d in enumerate(({},*deltas)):
        n = i*n_paso
        if i:
            dt = tiempos[i-1] if tiempos else 30*NS
            previo_ns = t+min(dt,30*NS)-2*NS//1000
            t += dt
        anterior = lote(n-LOTE,previo_ns) if i else None
        for k,v in d.items():
            acumulado[k] += v
        datos = "cpu3 "+" ".join(map(str,acumulado.values()))+"\n"
        grupo = (f"usage_usec {i*2000000}\nuser_usec {i*1900000}\nsystem_usec {i*100000}\n"
                 f"nr_periods {10+i}\nnr_throttled 6\nthrottled_usec 27\n")
        salida.append(dict(**contexto(t,True),n=n,suma=lote(n,t)["suma"],previo=anterior,
                           cpu3=datos,reserva=reserva,inicio=inicio,
                           **{"cpu.max":CUOTA+"\n","cpu.stat":grupo}))
    return salida


def dictamen(capturas):
    return evaluar(capturas,IDENTIDAD,RESERVA,INICIO)


def límites(rechazar):
    casos = {}
    def probar(nombre,esperado,*deltas,**opciones):
        res = dictamen(simular(*deltas,**opciones))
        exige(res["estado"]==("disponible" if not esperado else "sin disponibilidad") and
              res["intervalos"][-1]["fallos"]==esperado,"umbral incorrecto "+nombre)
        casos[nombre] = dict(estado=res["estado"],intervalos=[
            dict(T=v["T"],sustraídos=v["CPU"]["steal"],fallos=v["fallos"]) for v in res["intervalos"]])

    pasa = ticks()
    falla = ticks(2400,600)
    probar("599 en ambos",[],pasa,pasa)
    probar("600 en el primero",["steal"],falla)
    probar("600 en el segundo",["steal"],pasa,falla)
    probar("sin promediar",["steal"],ticks(3000,0),ticks(2300,700))
    probar("huéspedes fuera de T",[],ticks(guest=100,guest_nice=41),pasa)
    probar("75 % y 1 %",[],ticks(2250,0,idle=10,iowait=20,system=720),
           ticks(2000,0,nice=250,system=750))
    probar("menos de 75 %",["usuario"],ticks(2249,0,system=751))
    probar("más de 1 %",["reposo"],pasa,ticks(2969,0,idle=1,iowait=30))
    probar("límite inferior excluido",["total"],ticks(2850,0))
    probar("límite superior excluido",["total"],pasa,ticks(3150,0))
    probar("interior de ±5 %",[],ticks(2851,0),ticks(3149,0))
    probar("31 segundos",[],pasa,ticks(3100,0),tiempos=(30*NS,31*NS))
    probar("más de 31 segundos",["duración"],ticks(3100,0),tiempos=(31*NS+1,))
    probar("suma modular",[],pasa,pasa,n_paso=2**34)
    for campo,antes,después in (("nr_throttled",6,7),("throttled_usec",27,28)):
        for i in (1,2):
            registros = simular(*([pasa]*i))
            r = registros[-1]
            r["cpu.stat"] = r["cpu.stat"].replace(f"{campo} {antes}",f"{campo} {después}")
            v = dictamen(registros)
            exige(v["estado"]=="sin disponibilidad" and v["intervalos"][-1]["fallos"]==[campo],
                  "límite de grupo ignorado")
            casos[campo+" en "+str(i)] = dict(estado=v["estado"],fallos=v["intervalos"][-1]["fallos"])

    rechazar("600 y 599","continuación tras rechazo",dictamen,simular(falla,pasa))
    rechazar("captura final","sonda incompleta",dictamen,simular(pasa))
    rechazar("demasiadas","número de capturas",dictamen,simular(pasa,pasa,pasa))
    rechazar("duración corta","primera frontera de 30 s no acreditada",dictamen,
             simular(pasa,tiempos=(30*NS-1,)))
    alteraciones = (
        ("CPU","afinidad o CPU efectiva incorrecta",lambda v:v.update(CPU_efectiva=2)),
        ("máscara","afinidad o CPU efectiva incorrecta",lambda v:v.update(afinidad=[2,3])),
        ("hilos","número de hilos",lambda v:v.update(hilos=2)),
        ("cuota","cuota distinta",lambda v:v.update({"cpu.max":"399999 100000\n"})),
        ("contadores","CPU ajena o incompleta",lambda v:v.update(cpu3="cpu3 1 2 3\n")),
        ("línea ajena","CPU ajena o incompleta",lambda v:v.update(cpu3=v["cpu3"].replace("cpu3","cpu4"))),
        ("grupo incompleto","faltan contadores del grupo",lambda v:v.update({"cpu.stat":"nr_periods 4\n"})),
        ("UTC","UTC inválida en control",lambda v:v.pop("UTC")),
        ("reserva ajena","captura de otra oportunidad",lambda v:v.update(reserva="0"*64)),
        ("inicio ajeno","captura de otra oportunidad",lambda v:v.update(inicio="0"*64)),
        ("suma","suma de control incorrecta",lambda v:v.update(suma=v["suma"]+1)),
        ("lote","lote o reloj inválido",lambda v:v.update(n=v["n"]+1)),
        ("lote anterior","lote anterior omitido",lambda v:v.pop("previo")),
        ("suma previa","suma de control incorrecta",lambda v:v["previo"].update(suma=3)),
        ("reloj previo","primera frontera de 30 s no acreditada",
         lambda v:v["previo"].update(reloj_ns=v["reloj_ns"])),
        ("frontera saltada","avance de lotes incorrecto",
         lambda v:v["previo"].update(lote(v["n"]-2*LOTE,v["previo"]["reloj_ns"]))),
    )
    for i in (1,2):
        for nombre,motivo,cambio in alteraciones:
            c = simular(pasa,pasa)
            cambio(c[i])
            rechazar(nombre+" "+str(i),motivo,dictamen,c)
    for campo in IDENTIDAD:
        c = simular(pasa,pasa)
        c[1]["identidad"][campo] = "ajeno"
        rechazar("identidad "+campo,"cambio de máquina, arranque, grupo o intérprete",dictamen,c)
    rechazar("retroceso CPU","retroceso de contador",dictamen,simular(ticks(idle=-1)))
    c = simular(pasa)
    c[1]["cpu.stat"] = c[1]["cpu.stat"].replace("nr_periods 11","nr_periods 7")
    rechazar("retroceso grupo","retroceso de contador",dictamen,c)
    return casos


def agenda():
    return dict(UTC=instante(T0-NS),instrumental=CERTIFICADO,revisión_D="8"*40,
                aperturas=[dict(desde=instante(T0+i*3600*NS),hasta=instante(T0+(i*3600+300)*NS))
                           for i in (0,1)],identidad=IDENTIDAD.copy(),fijo=huellas(),entorno=entorno_publicado(),
                directorios=dict(registro="a"*64,banco="b"*64,original="c"*64))


def consumo(temp,rechazar):
    veces = []
    def simulado():
        exige(sys.getprofile() is None,"perfilador activo en el cuerpo")
        veces.append(1)
        return "lanzado"
    casos = {}
    for caso,instantes,acción in (
        ("vigente",(T0+1,T0+PLAZO-1),"medir"),
        ("límite",(T0+PLAZO,),"caducada"),
        ("caducado",(T0+PLAZO+1,),"caducada"),
        ("cambio al entrar",(T0+PLAZO-1,T0+PLAZO),"caducada"),
    ):
        base = nuevo(temp/caso)
        reloj = iter(instantes)
        antes = len(veces)
        recibo,salida = entregar(base,IDENTIDAD,RESERVA,INICIO,T0,T0,simulado,(),
                                contexto,lambda:next(reloj))
        exige(iguales(recibo,leer(base/"consumo.json")) and recibo["acción"]==acción and
              (salida=="lanzado")==bool(acción=="medir") and
              len(veces)-antes==int(acción=="medir"),"consumo incorrecto")
        casos[caso] = dict(acción=acción,entradas=len(veces)-antes,delta_ns=recibo["reloj_ns"]-T0)
    íntegro = leer(temp/"vigente/consumo.json")
    tarde = dict(íntegro,reloj_ns=T0+PLAZO)
    rechazar("recibo vencido","lanzamiento caducado o descartado indebidamente",validar_consumo,
             tarde,IDENTIDAD,RESERVA,INICIO,T0,T0)
    rechazar("recibo de otro control","consumo de otro control",validar_consumo,
             íntegro,IDENTIDAD,RESERVA,"0"*64,T0,T0)
    rechazar("sin entrada","falta entrada efectiva en medir",validar_consumo,
             dict(íntegro,punto="antes de llamar"),IDENTIDAD,RESERVA,INICIO,T0,T0)
    try:
        entregar(temp/"vigente",IDENTIDAD,RESERVA,INICIO,T0,T0,simulado,(),contexto,lambda:T0+2)
    except FileExistsError:
        exige(len(veces)==1 and leer(temp/"vigente/consumo.json")==íntegro,"reutilización de recibo")
    else:
        raise AssertionError("doble entrega")
    return casos


def inicio(m,reserva,n,anterior):
    t = T0+(n-1)*3600*NS
    return dict(**contexto(t),reserva=reserva,anterior=anterior,número=n,cierre_0001=CIERRE,
                orden=orden_ejecutada(reserva,anterior,n),entorno=m["entorno"])


def oportunidad(path,m,reserva,n,anterior,acción,defecto=None):
    """Sellar la opción simulada, incluida cualquier alteración de contenido."""
    registro = inicio(m,reserva,n,anterior)
    t = registro["reloj_ns"]
    h = guardar(path/"inicio.json",registro)
    deltas = (ticks(2400,600),) if acción=="sin disponibilidad" else (ticks(),ticks())
    capturas = simular(*deltas,reserva=reserva,inicio=h,t=t+NS)
    decisión = evaluar(capturas,IDENTIDAD,reserva,h)
    if defecto=="cambio de arranque":
        capturas[-1]["identidad"]["arranque"] = "0"*64
    if defecto=="suma":
        capturas[-1]["suma"] += 1
    if defecto=="omisión":
        capturas.pop(1)
    if defecto=="reutilización":
        capturas[-1]["inicio"] = "0"*64
    if defecto=="decisión":
        decisión["estado"] = "sin disponibilidad"
    with (path/"capturas.jsonl").open("x") as flujo:
        for c in capturas:
            linea(flujo,c)
    última = capturas[-1]["reloj_ns"]
    t = última+NS
    sello = guardar(path/"sello.json",dict(**contexto(t),reserva=reserva,inicio=h,
                    capturas=sha(path/"capturas.jsonl"),diagnóstico=decisión))
    if acción=="caducada":
        t = última+PLAZO
        guardar(path/"consumo.json",dict(**contexto(t),reserva=reserva,sello=sello,
                orden=m["fijo"]["medir"],acción=acción,punto="antes de llamar"))
    salida = texto_control(sello,decisión["estado"])
    if defecto=="salida":
        salida += "otra decisión\n"
    (path/"salida.txt").write_text(salida)
    (path/"error.txt").write_text("")
    firmas = {p.name:sha(p) for p in sorted(path.iterdir())}
    cierre = dict(**contexto(t+NS),reserva=reserva,anterior=anterior,cierre_0001=CIERRE,
                  sello=sello,archivos=firmas,acción=acción,tramo=None,estado=2)
    if defecto=="cierre":
        cierre["acción"] = "medir"
    return guardar(path/"cierre.json",cierre)


def cadenas(temp,rechazar):
    m = agenda()
    registro = nuevo(temp/"registro")
    carpeta = nuevo(registro/"controles")
    reserva = guardar(registro/"reserva.json",m)
    # Estas cadenas no usan artefactos ni ejecutables del banco.
    with patch("expediente.punto_de_partida",return_value=None):
        _,estado = estado_registro(registro,reserva,reserva,CERTIFICADO,None)
        exigir_oportunidad(estado,1)
        rechazar("salto inicial","salto o reutilización de oportunidad",exigir_oportunidad,estado,2)
        primero = oportunidad(nuevo(carpeta/"0001"),m,reserva,1,reserva,"caducada")
        _,estado = estado_registro(registro,reserva,primero,CERTIFICADO,None)
        exigir_oportunidad(estado,2)
        rechazar("repetir primera","salto o reutilización de oportunidad",exigir_oportunidad,estado,1)
        rechazar("último falso","último cierre sin acreditar",estado_registro,registro,reserva,
                 "0"*64,CERTIFICADO,None)
        segundo = oportunidad(nuevo(carpeta/"0002"),m,reserva,2,primero,"sin disponibilidad")
        _,estado = estado_registro(registro,reserva,segundo,CERTIFICADO,None)
        exige(estado["bloqueo"] and estado["siguiente"] is None,"bloqueo tras dos oportunidades")
        rechazar("tercera","oportunidades agotadas",exigir_oportunidad,estado,3)
        rechazar("tras medir","control ya consumido",exigir_oportunidad,
                 dict(estado,acción="medir"),2)
        nuevo(carpeta/"0003")
        rechazar("tercer directorio","oportunidades agotadas",estado_registro,registro,reserva,segundo,
                 CERTIFICADO,None)

    mutaciones = {
        "cambio de arranque":"cambio de máquina, arranque, grupo o intérprete",
        "suma":"suma de control incorrecta",
        "omisión":"primera frontera de 30 s no acreditada",
        "reutilización":"captura de otra oportunidad",
        "decisión":"decisión distinta del control",
        "salida":"salidas distintas",
        "cierre":"cierre contradictorio",
    }
    for nombre,motivo in mutaciones.items():
        d = nuevo(temp/nombre)
        oportunidad(d,m,reserva,1,reserva,"caducada",nombre)
        rechazar("cadena "+nombre,motivo,leer_control,d,m,reserva,1,reserva,-1,None)
    abierto = nuevo(temp/"abierto")
    guardar(abierto/"inicio.json",inicio(m,reserva,1,reserva))
    rechazar("sin cierre","oportunidad sin cierre",leer_control,abierto,m,reserva,1,reserva,-1,None)
    guardar(abierto/"fallo.json",dict(estado=1))
    rechazar("fallo sin revisar","fallo de integridad preservado",leer_control,abierto,m,reserva,1,reserva,-1,None)
    rechazar("entorno alterado","entorno distinto del tramo 0001",validar_reserva,
             dict(m,entorno="0"*64),CERTIFICADO)
    rango = deepcopy(m)
    rango["aperturas"].reverse()
    rechazar("orden de agenda","reservas simultáneas, anteriores o sin separación",validar_agenda,rango)
    tres = deepcopy(m)
    tres["aperturas"].append(tres["aperturas"][1])
    rechazar("tercera franja","máximo de dos oportunidades",validar_agenda,tres)
    fuera = dict(inicio(m,reserva,1,reserva),UTC=m["aperturas"][0]["hasta"])
    rechazar("franja terminada","fuera de la franja de apertura",comprobar_inicio,
             fuera,m,reserva,1,reserva,-1)
    with escritor(registro):
        try:
            with escritor(registro):
                raise AssertionError("segundo escritor")
        except BlockingIOError:
            pass
    return dict(caducidad=primero,presión=segundo,bloqueo=estado["bloqueo"],escritor="exclusivo")


def probar(temp):
    rechazos = {}
    def rechazar(nombre,motivo,función,*args):
        try:
            función(*args)
        except RuntimeError as e:
            exige(str(e)==motivo,(nombre,motivo,str(e)))
            exige(nombre not in rechazos,"control repetido")
            rechazos[nombre] = motivo
        else:
            raise AssertionError("se admitió "+nombre)
    margen = límites(rechazar)
    entrega = consumo(nuevo(temp/"consumo"),rechazar)
    sellos = cadenas(nuevo(temp/"cadenas"),rechazar)
    from transicion_simulada import ensayar_entrega
    transición = ensayar_entrega(nuevo(temp/"transición"),rechazar)
    return dict(origen="datos y procesos simulados",límites=margen,rechazos=rechazos,
                consumo=entrega,cierres=sellos,entrega=transición)
