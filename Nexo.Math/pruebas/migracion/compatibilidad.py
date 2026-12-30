"""Contrato público, consumidores, coste y controles de signo de la comparación inicial."""
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import sys

from comun import CLIENTES, PAQUETE, exige, guardar, inventario, leer, nuevo, sha, total

API_SHA = "98570e6a4bd6f01a6ebb5ed612f42cd5d90be7ff8b139f2340a2b173da907b8c"
ALIAS_SHA = "8ed8994cc0bec93f055129e831d7036618684aa0f3b0b9bf576caab002e29dbc"
COSTES_SHA = "f27cbce9e3563ad060c8998b8f59ee71ca69ef1c02b74aebf93a1e945b450598"


def bloqueos(env):
    root = env.proyecto
    cambios = {
        "fuente": None,
        "versión": ('version = "0.1.0"', 'version = "0.1.1"'),
        "ruta": ('path = ".."', 'path = "../otra"'),
        "huella": (PAQUETE, "sha256:" + "0" * 64),
        "tabla": ("[[package]]", "[package]"),
        "extra": ("format = 1", "format = 1\nextra = 5"),
    }
    resultados = {}
    for clave, cambio in cambios.items():
        copia = nuevo(env.etapa / ("control-" + clave)) / "Nexo.Math"
        shutil.copytree(root, copia)
        if cambio is None:
            archivo = copia / "valores.n"
            archivo.write_text(archivo.read_text() + "\n// Control externo.\n")
        else:
            archivo = copia / "ejemplos/nexo.lock"
            data = archivo.read_text()
            exige(data.count(cambio[0]) == 1, clave)
            archivo.write_text(data.replace(*cambio))
        antes = inventario(copia)
        tolerado = clave in ("tabla", "extra") and env.rol != "destino"
        codigo = 0 if tolerado else 1
        out = env.orden("nexo", "lock", "ejemplos", "--check", codigo=codigo, cwd=copia)
        texto = out.read_text() + (env.etapa / f"{env.n:03d}.err").read_text()
        if clave in ("tabla", "extra") and not tolerado:
            exige("NX-E0002" in texto, texto)
        exige(antes == inventario(copia), "reparación silenciosa " + clave)
        resultados[clave] = dict(estado=codigo, mensaje=env.limpiar(texto), antes_y_después=total(antes))
    return resultados


def signo(env):
    doc = (env.proyecto / "docs/validacion-propuesta.md").read_text()
    marca = chr(96) * 3
    fuentes = [code for code in re.findall(marca + r"nexo\n(.*?)" + marca, doc, re.S)
               if "let absoluto" in code]
    previos = ["0\n1\n0\n2251799813685248\n0\n", "5000000000000001.0\n3\n0\n0\n"]
    copia = env.etapa / "signo/Nexo.Math"
    shutil.copytree(env.proyecto, copia)
    directorio = copia / "ejemplos"
    informe = {}
    for idx, (codigo, previas) in enumerate(zip(fuentes, previos, strict=True)):
        nombre = f"control{idx}.n"
        (directorio / nombre).write_text(codigo)
        informe[nombre] = caso = dict(sha256=sha(directorio / nombre), ejecuciones=[])
        for modo in ("intérprete", "normal", "debug"):
            if modo == "intérprete":
                cmd = ["nexo", "run", "--no-hot", nombre]
            else:
                exe = env.etapa / f"control{idx}-{modo}"
                opciones = ["--debug"] if modo == "debug" else []
                env.orden("nexo", "build", "--no-hot", "--cc", "gcc", *opciones, nombre, "-o", exe,
                          cwd=directorio)
                caso[modo] = sha(exe)
                cmd = [exe]
            for args in ([], ["abs"]):
                esperado = 2**63 if args and env.rol == "base" else 0
                datos = env.orden(*cmd, *args, cwd=directorio).read_text()
                exige(datos == previas + str(esperado) + "\n", (nombre, modo, args, datos))
                caso["ejecuciones"].append(dict(modo=modo, argumentos=args, salida=datos))
    return informe


def contratos(root, lista):
    grupos = Counter(f["name"] for f in lista if "no_alloc" in f["promises"])
    exige(len(lista) == 253 and len(grupos) == 105 and sum(grupos.values()) == 111, grupos)
    exige({n for n, k in grupos.items() if k != 1} == {f"fixed.Mat{i}.Mul" for i in (2, 3, 4)},
          "sobrecargas")
    datos = []
    for f in lista:
        if "no_alloc" not in f["promises"]:
            continue
        exige(f["allocates"] == "never" and f["certainty"] == "verified" and
              f["max_allocations"] == 0 and not f["allocations"] and
              set(f["promises"]) <= set(f["keeps"]), f)
        linea = f["line"]
        source = (root / f["file"]).read_text().splitlines()
        clave = dict(nombre=f["name"], archivo=f["file"], línea=linea,
                     declaración=source[linea - 1].strip(), promesas=f["promises"])
        if grupos[f["name"]] > 1:
            cabecera = source[linea-3:linea-1]
            impl = re.fullmatch(r"impl Mul<(\w+)> for (Mat\d) \{", cabecera[0])
            salida = re.fullmatch(r"    type Output = (\w+);", cabecera[1])
            exige(impl and salida and "fixed." + impl[2] + ".Mul" == f["name"] and
                  f"b: view {impl[1]}) -> {salida[1]} " in clave["declaración"], clave)
            clave.update(argumento=impl[1], Output=salida[1])
        datos.append(clave)
    exige(len({(x["nombre"], x.get("argumento")) for x in datos}) == 111, "declaración repetida")
    return datos


def pruebas(env, archivo, cantidad):
    salida = env.orden("nexo", *archivo).read_text()
    lista = []
    for line in salida.splitlines():
        if line.endswith((".n", ".md")):
            ruta = line
        if line.startswith("  bien   "):
            lista.append([ruta, line[9:]])
    exige(len(lista) == cantidad, (archivo, len(lista)))
    return lista


def verificar(env):
    root = env.proyecto
    sys.path.insert(0, str(root / "pruebas"))
    import comprobar
    referencia = leer(root / "pruebas/resultados/distribución.json")
    env.orden("nexo", "check")
    env.orden("nexo", "fmt", ".", "--check")
    suite = {k: pruebas(env, cmd, n) for k, cmd, n in (
        ("biblioteca", ["test", "nexomath.n"], 40),
        ("README", ["test", "--doc", "README.md"], 5),
        ("recursivas", ["test"], 54),
        ("documentales", ["test", "--doc"], 10),
    )}
    api = env.orden("nexo", "doc", "--json", fichero="api.json")
    alias = env.orden("nexo", "doc", "nm", "--json", cwd=root / "pruebas/contratos", fichero="alias.json")
    exige((sha(api), sha(alias)) == (API_SHA, ALIAS_SHA), "identidad de API")
    doc = leer(api)
    exige(doc == comprobar.normalized(leer(alias)) and len(doc["modules"]) == 6, "API de alias")
    items = [x for m in doc["modules"] for x in m["items"]]
    clases = Counter(x["kind"] for i in items for x in [i,*i.get("members",[])])
    exige(clases["struct"] == 14 and clases["impl"] == 27 and
          sum(y["kind"] == "variant" for x in items for y in x.get("members", ())) == 20, clases)
    exige(comprobar.surface(doc) == referencia["contratos"], "contratos públicos")
    salida = env.orden("nexo", "run", "--no-hot", cwd=root/"ejemplos")
    exige(salida.read_bytes() == b"Nexo.Math 0.1.0\n", "consumidor")
    negativos = {}
    for archivo, detalle in referencia["rechazos"].items():
        p = root / "pruebas/contratos"
        datos = env.orden("nexo", "check", archivo, "--json", cwd=p, codigo=1)
        exige(leer(datos) == [detalle["diagnóstico"]], archivo)
        negativos[archivo] = leer(datos)[0]
        env.orden("nexo", "run", "--no-hot", detalle["positivo"], cwd=p)
    env.orden("nexo", "run", "--no-hot", "main.n", cwd=p)
    informes = {}
    for ruta in (".", *CLIENTES, "benchmarks/nexo/qr.n"):
        path = root/ruta
        nombre = "raíz" if ruta == "." else path.stem
        directorio = path if path.is_dir() else path.parent
        consulta = [path.name] if path.is_file() else []
        if ruta in CLIENTES:
            env.orden("nexo", "check", cwd=directorio)
            env.orden("nexo", "fmt", ".", "--check", cwd=directorio)
        datos = {}
        for clave, flag in (("costes", "--costs"), ("confianza", "--trust")):
            out = env.orden("nexo", "check", *consulta, flag, "--json", cwd=directorio,
                            fichero=f"{nombre}-{clave}.json")
            parsed = leer(out)
            exige(not parsed["errors"], out)
            datos[clave] = sha(out)
            if clave == "confianza":
                exige(all(m["library"] and m["name"].startswith("std.") and not m["links"]
                          for m in parsed["modules"]), parsed["modules"])
                datos["servicios"] = [{k: f[k] for k in ("name", "symbol", "module", "promises",
                                         "effects", "used", "used_by")} for f in parsed["functions"]]
            elif ruta == ".":
                exige(sha(out) == COSTES_SHA, "costes")
                guardar(env.etapa / "sin-reserva.json", contratos(root, parsed["functions"]))
            elif nombre == "contratos":
                requeridos = {"Calcular", "Controles", "Escalares", "Transformar"}
                cumple = {f["name"] for f in parsed["functions"] if f["allocates"] == "never"
                          and f["certainty"] == "verified" and f["max_allocations"] == 0}
                exige(requeridos <= cumple, requeridos - cumple)
        informes[nombre] = datos
    guardar(env.etapa / "compatibilidad.json", dict(pruebas=suite, API=sha(api), alias=sha(alias),
            clases=clases, negativos=negativos, informes=informes, signo=signo(env), bloqueos=bloqueos(env)))


def contrastar(destino):
    etapas = {rol: destino / rol / "registros/compatibilidad" for rol in ("base", "intermedio", "destino")}
    data = {rol: leer(ruta / "compatibilidad.json") for rol, ruta in etapas.items()}
    base = data["base"]
    resultado = {}
    for rol in ("intermedio", "destino"):
        actual = data[rol]
        for k in ("pruebas", "API", "alias", "clases", "negativos"):
            exige(base[k] == actual[k], (rol, k))
        exige(sha(etapas["base"]/"sin-reserva.json") == sha(etapas[rol]/"sin-reserva.json"), rol)
        cambios = resultado[rol] = {}
        for nombre in base["informes"]:
            def funciones(r, seccion):
                return leer(etapas[r] / f"{nombre}-{seccion}.json")["functions"]
            perdidos = []
            for x, y in zip(funciones("base", "costes"), funciones(rol, "costes"), strict=True):
                if x != y:
                    exige("no_block" not in x["promises"], "promesa explícita")
                    x["keeps"].remove("no_block")
                    exige(x == y, (x, y))
                    perdidos.append([x["name"], x["file"], x["line"]])
            previstos = {"ejemplos": 1, "corpus": 19, "nexo": 9} if rol == "destino" else {}
            exige(len(perdidos) == previstos.get(nombre, 0), (rol, nombre, perdidos))
            def servicios(r):
                return {(f["name"], f["symbol"]) for f in funciones(r, "confianza")}
            altas = servicios(rol) - servicios("base")
            bajas = servicios("base") - servicios(rol)
            exige(not bajas and altas == {("std.math.Unsign", "float_unsign")}, (nombre, altas, bajas))
            cambios[nombre] = dict(inferencia_no_block_retirada=perdidos, servicios_añadidos=sorted(altas))
    return resultado
