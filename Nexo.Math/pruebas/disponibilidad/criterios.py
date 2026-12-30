"""Reglas de la reserva y de la sonda. Sin consultas de presión ni llamadas al banco."""
import json
import re

from comun import exige, huella
from secuencia import fecha_utc, natural

CPU = 3
MÁSCARA = list(range(5))
LOTE = 4096
MÓDULO = 1 << 64
NS = 10**9
DURACIÓN = 30*NS
PLAZO = 120*NS
CUOTA = "400000 100000"
CAMPOS = ("user","nice","system","idle","iowait","irq","softirq","steal","guest","guest_nice")
GRUPO = ("usage_usec","user_usec","system_usec","nr_periods","nr_throttled","throttled_usec")
CIERRE = "7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa"
ACTA = "10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6"
PLAN = "f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa"
CLAVE = dict(autor="C",serie="compilador",etapa=0,CPU=CPU,caso="MM-256x256x256-nueva",
             intento=1,objetivo_ns=190e6,dispersos=0)
POLÍTICA = dict(CPU=CPU, lote=LOTE, módulo=MÓDULO, intervalos=2, mínimo_ns=DURACIÓN,
                máximo_ns=31*NS, plazo_exclusivo_ns=PLAZO, máximo_oportunidades=2, cuota=CUOTA,
                total="20*abs(T*10^9-dt_ns*CLK_TCK) < dt_ns*CLK_TCK", robo="5*steal < T",
                usuario="4*(user+nice) >= 3*T", reposo="100*(idle+iowait) <= T",
                limitación="nr_throttled y throttled_usec sin incremento")


def codificar(dato):
    return json.dumps(dato,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"))


def iguales(x,y):
    # En particular, no equiparar True con 1 ni aceptar contadores de coma flotante.
    return codificar(x)==codificar(y)


def digest(dato):
    return huella(codificar(dato).encode())


def es_sha(s):
    return isinstance(s,str) and bool(re.fullmatch("[a-f0-9]{64}",s))


def entero(s):
    exige(s.isascii() and s.isdigit(),"contador no entero")
    return int(s)


def cpu3(línea):
    exige(isinstance(línea,str) and línea.endswith("\n") and línea.count("\n")==1,
          "línea de CPU incompleta")
    campos = línea.split()
    exige(len(campos)==1+len(CAMPOS) and campos[0]=="cpu3","CPU ajena o incompleta")
    return dict(zip(CAMPOS,map(entero,campos[1:]),strict=True))


def cpu_stat(texto):
    exige(isinstance(texto,str) and texto.endswith("\n"),"cpu.stat incompleto")
    contadores = {}
    for línea in texto.splitlines():
        par = línea.split()
        exige(len(par)==2 and par[0] not in contadores,"cpu.stat ambiguo")
        contadores[par[0]] = entero(par[1])
    exige(set(GRUPO) <= contadores.keys(),"faltan contadores del grupo")
    return contadores


def validar_identidad(d):
    campos = {"arranque","máquina","grupo","ejecutable"}
    exige(isinstance(d,dict) and set(d)==campos|{"versión","CLK_TCK"} and
          all(es_sha(d[c]) for c in campos), "identidad incompleta")
    exige(natural(d["CLK_TCK"]) and d["CLK_TCK"]>0 and isinstance(d["versión"],str)
          and d["versión"].startswith("CPython 3.12."),"entorno de la sonda")


def validar_contexto(c,identidad,afinidad):
    exige(iguales(c.get("identidad"),identidad),"cambio de máquina, arranque, grupo o intérprete")
    exige(iguales(c.get("afinidad"),afinidad) and natural(c.get("CPU_efectiva")) and
          c["CPU_efectiva"] in afinidad,"afinidad o CPU efectiva incorrecta")
    exige(natural(c.get("hilos")) and c["hilos"]==1,"número de hilos")
    exige(natural(c.get("reloj_ns")),"reloj inválido")
    return fecha_utc(c.get("UTC"),"control")


def validar_lote(c):
    exige(all(natural(c.get(k)) for k in ("n","suma","reloj_ns")) and c["n"]%LOTE==0,
          "lote o reloj inválido")
    n = c["n"]
    exige(c["suma"]==(n*(n+1)//2)%MÓDULO,"suma de control incorrecta")


def validar_captura(c,identidad,reserva,inicio):
    validar_contexto(c,identidad,[CPU])
    exige(c.get("reserva")==reserva and c.get("inicio")==inicio, "captura de otra oportunidad")
    exige(c.get("cpu.max")==CUOTA+"\n","cuota distinta")
    exige("previo" in c, "lote anterior omitido")
    validar_lote(c)
    return cpu3(c.get("cpu3")), cpu_stat(c.get("cpu.stat"))


def incremento(a,b):
    exige(a.keys()==b.keys(),"cambio de contadores")
    delta = {k:b[k]-a[k] for k in a}
    exige(min(delta.values())>=0,"retroceso de contador")
    return delta


def intervalo(a,b,lectura_a,lectura_b,hz):
    p = b["previo"]
    exige(isinstance(p,dict) and set(p)=={"reloj_ns","n","suma"},"lote anterior omitido")
    validar_lote(p)
    exige(a["n"]<=p["n"]==b["n"]-LOTE,"avance de lotes incorrecto")
    t0,t1 = a["reloj_ns"],b["reloj_ns"]
    if p["n"]==a["n"]:
        exige(p["reloj_ns"]==t0, "primera referencia de tiempo distinta")
    exige(t0 <= p["reloj_ns"] < t0+DURACIÓN <= t1, "primera frontera de 30 s no acreditada")
    dt = t1-t0
    d = incremento(lectura_a[0],lectura_b[0])
    grupo = incremento(lectura_a[1],lectura_b[1])
    t = sum(d[k] for k in CAMPOS[:8])
    esperado = dt*hz
    pruebas = {
        "duración": dt<=31*NS,
        "total": t>0 and 20*abs(t*NS-esperado)<esperado,
        "usuario": 4*(d["user"]+d["nice"])>=3*t,
        "reposo": 100*(d["idle"]+d["iowait"])<=t,
        "steal": 5*d["steal"]<t,
        "nr_throttled": grupo["nr_throttled"]==0,
        "throttled_usec": grupo["throttled_usec"]==0,
    }
    return dict(duración_ns=dt,T=t,CPU=d,grupo=grupo,pruebas=pruebas,
                fallos=[k for k,v in pruebas.items() if not v])


def evaluar(capturas,identidad,reserva,inicio,parcial=False):
    """El escritor también consulta el prefijo para parar al primer incumplimiento."""
    validar_identidad(identidad)
    exige(1<=len(capturas)<=3,"número de capturas")
    lecturas = []
    intervalos = []
    for i,c in enumerate(capturas):
        exige(not intervalos or not intervalos[-1]["fallos"],"continuación tras rechazo")
        lecturas.append(validar_captura(c,identidad,reserva,inicio))
        if i==0:
            exige(c["n"]==0 and c["previo"] is None,"origen de suma incorrecto")
        else:
            intervalos.append(intervalo(capturas[i-1],c,lecturas[i-1],lecturas[i],identidad["CLK_TCK"]))
    if intervalos and intervalos[-1]["fallos"]:
        estado = "sin disponibilidad"
    elif len(intervalos)==2:
        estado = "disponible"
    else:
        exige(parcial,"sonda incompleta")
        estado = "continuar"
    return dict(estado=estado,intervalos=intervalos)


def vigente(última,ahora):
    exige(natural(ahora) and ahora>=última,"retroceso antes de medir")
    return ahora-última<PLAZO
