"""Diagnósticos de memoria en copias del C. Nunca se usan para el cronometraje."""
import re
from pathlib import Path

from banco import PAR, argumentos, comprobar, esperado
from comun import AQUI, GNU, LIBS, exige, guardar, huella, leer, nuevo, sha


def instrumentar(codigo, principal=False):
    cuenta = {"Review":"review", "Divide":"divide", "AtBoundary":"boundary",
              "Transform":"transform", "Apply":"apply", "Difference":"diff",
              "Zero":"zero", "Lu":"lu", "LuFactor_Solve":"solve"}
    marcas = []
    def llamada(m):
        declaracion, retorno, nombre = m[0], m["ret"], m["name"]
        if nombre not in cuenta or (nombre == "Difference" and retorno != "nx_t_Binary"):
            return declaracion
        marcas.append(nombre)
        return declaracion + " ++m_" + cuenta[nombre] + ";\n"
    pattern = r"^static (?:inline )?(?P<ret>\w+) f\d+_(?P<name>\w+)\([^;\n]*\)\{\n"
    codigo = re.sub(pattern, llamada, codigo, flags=re.M)
    if "Review" in marcas:
        # Contar la tabla triangular y las capacidades de sus listas antes de liberarla.
        review = re.search(r"^static nx_t_Decisions f\d+_Review\([^;\n]*\)\{\n(.*?)^\}", codigo, re.M|re.S)
        exige(review is not None, "Review")
        tabla, = re.findall(r"nx_t_List_Integer (l\d+);", review[1])
        punto, = re.findall(r"nx_drop_\d+\(&"+tabla+r"\);", review[1])
        texto = r'''{
            unsigned long long vivos=0, espacio=0;
            for (long j=0; j<tabla.n; j++) {
                vivos+=tabla.p[j].f1.n;
                espacio+=tabla.p[j].f1.c;
            }
            fprintf(stderr,"triangular n=%lld c=%lld entero=%zu digitos=%llu capacidad=%llu palabra=%zu\n",
                    (long long)tabla.n,(long long)tabla.c,sizeof(nx_t_Integer),vivos,espacio,sizeof(nx_u64));
        }
        '''.replace("tabla",tabla)
        codigo = codigo[:review.start()] + review[0].replace(punto,texto+punto) + codigo[review.end():]
    relojes = re.findall(r"^ l\d+=nx_time_ticks\(\);", codigo, re.M)
    exige(len(relojes) == (6 if principal else 2), relojes)
    it = iter(range(len(relojes)))
    def limite(match):
        i = next(it)
        if (principal and i == 0) or (not principal and i == 1):
            return match[0] + " m_end();"
        return " m_begin(); " + match[0]
    codigo = re.sub(r"^ l\d+=nx_time_ticks\(\);", limite, codigo, flags=re.M)
    ref = "static inline int64_t nx_time_ticks(void) { return nx_clock(); }"
    exige(codigo.count(ref) == 1, "definición del reloj")
    return codigo.replace(ref,ref+"\n"+(AQUI/"sonda.c").read_text()), marcas, relojes


def indicadores(asm, su):
    resultado = {}
    for nombre, cuerpo in re.findall(r"^\w+ <(f\d+_\w+[^>]*)>:\n(.*?)(?=\n\n)",asm,re.S|re.M):
        if ".cold" in nombre or not re.search(
            r"_(Main|Apply|Difference|Review|Lu|LuFactor_Solve|Qr|AtBoundary|RowsProduct|Gemm|Transform|Direct|Axpy)(?:\.|$)",
            nombre):
            continue
        instruccion = re.search(r"sub +rsp,0x([0-9a-f]+)",cuerpo)
        split = cuerpo.split("<clock_gettime@plt>")
        bucle = split[1] if len(split) == 3 else cuerpo
        lineas = [x.split("\t") for x in su.splitlines() if x.split("\t")[0].endswith(
                  ":" + re.sub(r"\.\d+$", "", nombre))]
        resultado[nombre] = dict(movs=bucle.count("rep movs"), stos=bucle.count("rep stos"),
            sub_rsp=int(instruccion[1],16) if instruccion else None, intervalo=len(split) == 3,
            tramas=[[int(t),tipo] for _,t,tipo in lineas])
    return resultado


def desensamblar(env, exe, etiqueta, out, su=""):
    asm = env.orden("objdump","-d","-Mintel","--no-show-raw-insn",exe,
                    fichero=etiqueta+".asm").read_text()
    size = env.orden("size","-A",exe).read_text().splitlines()
    secciones = {s.split()[0]:int(s.split()[1]) for s in size if s.startswith(".")}
    return dict(binario=sha(exe), secciones=secciones, etiquetas=indicadores(asm,su),
                vmulpd_ymm=len(re.findall(r"vmulpd +ymm",asm)), vaddpd_ymm=len(re.findall(r"vaddpd +ymm",asm)))


def compilar(env, grupo, codigo, exe):
    out = nuevo(env.etapa / grupo)
    fuente = codigo.read_text()
    texto, marcas, relojes = instrumentar(fuente,grupo=="principal")
    (out / "auditar.c").write_text(texto)
    (out / "normal.c").write_text(fuente)
    extra = ["-fno-tree-vectorize"] if grupo == "sin-vectorizar" else []
    for nombre, flag, ruta in (("auditar","-DNX_AUDIT","auditar.c"),
                               ("pila","-fstack-usage","normal.c")):
        env.orden(*GNU,*extra,flag,ruta,*LIBS,"-o",nombre,cwd=out)
    pila, = out.glob("*.su")
    info = desensamblar(env, exe, grupo, out, pila.read_text())
    info.update(C=sha(codigo), C_auditor=sha(out/"auditar.c"), llamadas=marcas, relojes=relojes,
                pila=sha(out/"pila"), NX_AUDIT=sha(out/"auditar"), su=sha(pila))
    if grupo in ("pair","qr"):
        patron = "Empty" if grupo == "pair" else "Zero"
        funcion = re.search(r"^static inline \w+ f\d+_"+patron+r"\(void\)\{\n(.*?)^\}",fuente,re.M|re.S)
        exige(funcion is not None, patron)
        info["asignación"] = re.findall(r"(?:l\d+\.f\d+|l\d+)=l\d+;",funcion[1])
    return info


def observar(env, nombre, grupo, caso=None):
    carpeta = env.etapa / grupo
    controles = {}
    for exe in ("auditar","pila"):
        if caso:
            cmd = argumentos(env.raiz,caso,2,carpeta/exe)
            valor = esperado(caso,2)
        else:
            cmd,valor = [carpeta/exe], PAR
        out = env.orden(*cmd, fichero=nombre+"-"+exe+".txt")
        valor_real = int(out.read_text().split()[1])
        exige(valor_real == valor, (nombre,exe,valor_real,valor))
        controles[exe] = valor_real
        if exe == "auditar":
            log = (env.etapa / f"{env.n:03d}.err").read_text()
            res = dict(triangular=[])
            for line in log.splitlines():
                titulo = line.split()[0]
                campos = {k:int(x) for k,x in re.findall(r"(\w+)=(\d+)",line)}
                if titulo == "triangular":
                    campos["bytes"] = campos["c"]*campos["entero"] + campos["capacidad"]*campos["palabra"]
                    res[titulo].append(campos)
                else:
                    exige(titulo in ("antes","despues","intervalo"), line)
                    res[titulo] = campos
            for momento in ("antes","despues"):
                exige({"RssAnon","RssFile","Rss"} <= set(res[momento]), res[momento])
            exige("intervalo" in res, log)
    res.update(controles=controles)
    eventos = res["intervalo"]
    if caso is None or caso["op"] in (1,2,3,4,5,6,11,31,32,40):
        exige(eventos["reservas"] == 0, (nombre,eventos))
    elif caso["op"] == 9:
        exige(eventos["reservas"] == 32 and eventos["Solve"] == 32, (nombre,eventos))
    elif nombre.startswith("Bareiss"):
        n = caso["m"]
        exige(eventos["Review"] == 2 and eventos["Divide"] > 0 and len(res["triangular"]) == 2 and
              all(x["n"] == n*(n+1)//2 for x in res["triangular"]), (nombre,eventos))
    elif caso["op"] == 21:
        exige(eventos["reservas"] == 16 and eventos["Review"] == 0, (nombre,eventos))
    elif caso["op"] == 33:
        exige(eventos["AtBoundary"] == 2, (nombre,eventos))
    return res


def ejecutar(env):
    banco = env.raiz / "registros/banco"
    cat = leer(banco / "banco.json")
    info = {}
    resultados = {}
    grupos = {"principal":"V3-dot", "auxiliar":"LogSumExp", "pares":"Pares", "qr":"QR-16",
              "ampliada":"QR-16-Ampliada", "sin-vectorizar":"QR-16-SinVectorizar"}
    for grupo, nombre in grupos.items():
        caso = cat[nombre]
        info[grupo] = compilar(env,grupo,env.raiz/caso["C"],env.raiz/caso["binario"])
    info["pair"] = compilar(env,"pair",banco/"pair.c",banco/"pair")
    resultados["pair"] = observar(env,"pair","pair")
    for nombre, caso in cat.items():
        comprobar(env.raiz, caso)
        if caso["op"] == 41:
            info[nombre] = desensamblar(env,env.raiz/caso["binario"],nombre,env.etapa)
            continue
        grupo, = [k for k,v in grupos.items() if cat[v]["binario"] == caso["binario"]]
        resultados[nombre] = observar(env,nombre,grupo,caso)
    if env.rol == "destino":
        for sufijo in ("base", "v3"):
            nombre = "original-" + sufijo
            info[nombre] = desensamblar(env,banco/nombre,nombre,env.etapa)
            tiene_ymm = min(info[nombre]["vmulpd_ymm"],info[nombre]["vaddpd_ymm"]) > 0
            exige(tiene_ymm == (sufijo == "v3"), (nombre, tiene_ymm))
    guardar(env.etapa / "memoria.json", dict(compilaciones=info, controles=resultados))
