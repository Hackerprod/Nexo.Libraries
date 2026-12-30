"""Lectura sin sondas ni ejecución de programas de Math."""
from cadena import auditar, ficheros
from comun import exige, interior, leer, sha
from criterios import (ACTA, CIERRE, CLAVE, MÁSCARA, evaluar, iguales, validar_contexto, vigente)
from entorno_sonda import MEDIR, orden_ejecutada, punto_de_partida, validar_reserva
from registro_tramo import leer_lineas
from secuencia import fecha_utc

BÁSICOS = {"inicio.json","capturas.jsonl","sello.json","salida.txt","error.txt"}


def comprobar_inicio(datos,manifiesto,reserva,número,anterior,previo_ns):
    exige(datos["reserva"]==reserva and datos["anterior"]==anterior and datos["cierre_0001"]==CIERRE,
          "enlace de oportunidad distinto")
    exige(type(datos["número"]) is int and datos["número"]==número and
          datos["orden"]==orden_ejecutada(reserva,anterior,número),
          "orden de oportunidad distinta")
    exige(datos["entorno"]==manifiesto["entorno"],"entorno sin acreditar")
    t = validar_contexto(datos,manifiesto["identidad"],MÁSCARA)
    exige(datos["reloj_ns"]>previo_ns,"retroceso entre oportunidades")
    agenda = manifiesto["aperturas"][número-1]
    exige(fecha_utc(agenda["desde"],"apertura")<=t<fecha_utc(agenda["hasta"],"límite"),
          "fuera de la franja de apertura")


def revisar_sello(path,manifiesto,reserva,número,anterior,previo_ns):
    """Verificar el control íntegro también antes de consumirlo."""
    inicio = leer(interior(path,"inicio.json"))
    comprobar_inicio(inicio,manifiesto,reserva,número,anterior,previo_ns)
    h = sha(path/"inicio.json")
    registros = interior(path,"capturas.jsonl")
    bruto = leer_lineas(registros)
    sello = leer(interior(path,"sello.json"))
    exige(sello["reserva"]==reserva and sello["inicio"]==h and sello["capturas"]==sha(registros),
          "capturas o inicio alterados")
    identidad = manifiesto["identidad"]
    validar_contexto(sello,identidad,MÁSCARA)
    diagnóstico = evaluar(bruto,identidad,reserva,h)
    exige(inicio["reloj_ns"]<=bruto[0]["reloj_ns"] and bruto[-1]["reloj_ns"]<=sello["reloj_ns"],
          "cronología del control")
    exige(iguales(sello["diagnóstico"],diagnóstico),"decisión distinta del control")
    return diagnóstico,bruto[-1]["reloj_ns"],sello["reloj_ns"]


def validar_consumo(registro,identidad,reserva,sello,última,verificado):
    validar_contexto(registro,identidad,MÁSCARA)
    exige(registro["reserva"]==reserva and registro["sello"]==sello and
          iguales(registro["orden"],MEDIR),"consumo de otro control")
    exige(registro["reloj_ns"]>=verificado,"consumo anterior al sello")
    en_plazo = vigente(última,registro["reloj_ns"])
    acción = "medir" if en_plazo else "caducada"
    exige(registro["acción"]==acción,"lanzamiento caducado o descartado indebidamente")
    exige(registro["punto"]=="entrada en medir" or
          (not en_plazo and registro["punto"]=="antes de llamar"), "falta entrada efectiva en medir")
    return acción


def texto_control(sello,estado):
    return f"Control {sello} {estado}\n"


def resultado_tramo(banco,consumo):
    """La prueba de entrada se coteja con la cadena real, sin consultar el signo."""
    tramo = interior(banco,"tramos/0002")
    firma = sha(interior(tramo,"cierre.json"))
    exige(sha(interior(banco,"tramos/0001/cierre.json"))==CIERRE,"otro cierre 0001")
    _,estado,n = auditar(banco,ACTA,firma)
    inicio = leer(tramo/"inicio.json")
    exige(n==2 and inicio["anterior"]==CIERRE and iguales(inicio["clave"],CLAVE)
          and inicio["hasta"] is None,"inicio de Math distinto")
    eventos = leer_lineas(tramo/"001/condiciones.jsonl")
    exige(eventos[0]["reloj_ns"]>=consumo["reloj_ns"],"medición previa al consumo")
    último_ns = eventos[-1]["reloj_ns"]
    líneas = []
    for intento in sorted(p for p in tramo.iterdir() if p.is_dir()):
        s = leer(intento/"sello.json")
        último_ns = leer_lineas(intento/"condiciones.jsonl")[-1]["reloj_ns"]
        pausa = tramo/("pausa-"+intento.name+".json")
        if pausa.exists():
            último_ns = leer(pausa)["fin_ns"]
        c = s["clave"]
        partes = (s["cierre"],c["CPU"],c["caso"],c["intento"],s["informe"]["resultado"]["estado"],
                  s["decisión"]["acción"] or "",sha(intento/"sello.json"))
        líneas.append(" ".join(map(str,partes))+"\n")
    fin = leer(tramo/"cierre.json")
    líneas.append(f'Ventana 2 {fin["motivo"]} {firma}\n')
    dato = dict(inicio=sha(tramo/"inicio.json"),cierre=firma,estado=estado["estado"],fin_ns=último_ns)
    return dato,"".join(líneas)


def código(tramo):
    if tramo is None:
        return 2
    if tramo["estado"] in ("error de integridad","requiere diagnóstico"):
        return 1
    return 0 if tramo["estado"]=="verificado" else 2


def leer_control(path,m,reserva,número,anterior,previo_ns,banco):
    exige(not (path/"fallo.json").exists(),"fallo de integridad preservado")
    exige((path/"cierre.json").is_file(),"oportunidad sin cierre")
    diagnóstico,última,t = revisar_sello(path,m,reserva,número,anterior,previo_ns)
    sello = sha(path/"sello.json")
    esperado = texto_control(sello,diagnóstico["estado"])
    acción = diagnóstico["estado"]
    archivos = BÁSICOS.copy()
    tramo = None
    if acción=="disponible":
        archivos.add("consumo.json")
        consumo = leer(interior(path,"consumo.json"))
        acción = validar_consumo(consumo,m["identidad"],reserva,sello,última,t)
        t = consumo["reloj_ns"]
        if acción=="medir":
            tramo,texto = resultado_tramo(banco,consumo)
            t = tramo["fin_ns"]
            esperado += texto
    ficheros(path,archivos|{"cierre.json"})
    cierre = leer(path/"cierre.json")
    validar_contexto(cierre,m["identidad"],MÁSCARA)
    exige(cierre["reloj_ns"]>=t,"cierre anterior a la decisión")
    exige(cierre["reserva"]==reserva and cierre["anterior"]==anterior and cierre["cierre_0001"]==CIERRE
          and cierre["sello"]==sello and cierre["archivos"]=={k:sha(path/k) for k in archivos},
          "huellas de cierre distintas")
    exige(iguales(cierre["tramo"],tramo) and cierre["acción"]==acción and
          type(cierre["estado"]) is int and cierre["estado"]==código(tramo),"cierre contradictorio")
    exige((path/"salida.txt").read_bytes()==esperado.encode() and (path/"error.txt").read_bytes()==b"",
          "salidas distintas")
    return cierre


def estado_registro(registro,reserva,último,certificado,banco):
    ficheros(registro,{"reserva.json","controles"})
    exige(sha(registro/"reserva.json")==reserva,"reserva distinta")
    m = leer(registro/"reserva.json")
    validar_reserva(m,certificado)
    carpeta = registro/"controles"
    nombres = sorted(p.name for p in carpeta.iterdir())
    exige(len(nombres)<=len(m["aperturas"]),"oportunidades agotadas")
    anterior,previo_ns,acción,tramo = reserva,-1,None,None
    for i,nombre in enumerate(nombres,1):
        exige(acción!="medir","reutilización de control o nueva sonda tras medir")
        exige(nombre==f"{i:04d}","salto de oportunidad")
        path = interior(carpeta,nombre)
        cierre = leer_control(path,m,reserva,i,anterior,previo_ns,banco)
        anterior,previo_ns = sha(path/"cierre.json"),cierre["reloj_ns"]
        acción,tramo = cierre["acción"],cierre["tramo"]
    exige(último==anterior,"último cierre sin acreditar")
    if acción!="medir":
        punto_de_partida(banco)
    siguiente = None
    if acción!="medir" and len(nombres)<len(m["aperturas"]):
        siguiente = len(nombres)+1
    return m,dict(último=anterior,previo_ns=previo_ns,acción=acción,tramo=tramo,siguiente=siguiente,
                  bloqueo=acción!="medir" and siguiente is None)


def exigir_oportunidad(estado,número):
    exige(estado["acción"]!="medir","control ya consumido")
    exige(not estado["bloqueo"],"oportunidades agotadas")
    exige(type(número) is int and estado["siguiente"]==número,"salto o reutilización de oportunidad")
