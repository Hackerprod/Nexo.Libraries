"""Comparar los dos extremos y exportar evidencia sin el runtime, binarios o rutas locales."""
import json
from pathlib import Path
import shutil
import subprocess
from compatibilidad import contrastar as contratos
from comun import AQUI, COMPILADOR, exige, guardar, huella, interior, inventario, leer, nuevo, sha, total


def pila(root, compilaciones):
    # La opción -fstack-usage produce un .su en una recompilación separada.
    # Contrastar los bytes de .text con el ejecutable realmente medido.
    def seccion(path):
        texto = subprocess.check_output(["objcopy","-O","binary","--only-section=.text",path,"/dev/stdout"])
        exige(texto, "sección de código vacía")
        return huella(texto)

    originales = {"principal":"trabajo/banco/Nexo","auxiliar":"registros/banco/auxiliar",
                  "pares":"registros/banco/pares","qr":"trabajo/qr/Nexo",
                  "ampliada":"trabajo/qr/Ampliada","sin-vectorizar":"trabajo/qr/SinVectorizar",
                  "pair":"registros/banco/pair"}
    controles = {}
    for grupo, archivo in originales.items():
        exe = root/archivo
        info = compilaciones[grupo]
        folder = root/"registros/memoria"/grupo
        su, = folder.glob("*.su")
        exige((sha(exe),sha(folder/"pila"),sha(su)) == (info["binario"],info["pila"],info["su"]),
              "compilación de pila cambiada " + grupo)
        controles[grupo] = dict(original=seccion(exe), pila=seccion(folder/"pila"))
        exige(controles[grupo]["original"] == controles[grupo]["pila"], "código distinto " + grupo)
    return controles


def contrastar(destino):
    fuentes = [leer(destino/rol/"fuentes.json") for rol in COMPILADOR]
    exige(fuentes[0] == fuentes[1] == fuentes[2], "fuentes diferentes")
    for rol in COMPILADOR:
        root = destino/rol
        exige(inventario(root/"fuentes/Nexo.Math") == fuentes[0]["archivos"], "fuentes alteradas "+rol)
        for nombre in (("compatibilidad",) if rol == "intermedio" else
                       ("compatibilidad","verificación","controles","banco","memoria")):
            carpeta = root/"registros"/nombre
            antes,despues = [leer(carpeta/p) for p in ("inicio.json","fin.json")]
            exige(antes["fuentes"] == despues["fuentes"] == fuentes[0]["sha256"], nombre)
            exige((antes["compilador"]["revisión"],antes["compilador"]["sha256"]) == COMPILADOR[rol], rol)
            ordenes = carpeta/"órdenes.jsonl"
            exige(despues["sha256"] == sha(ordenes), "órdenes de "+nombre)
            lista = [json.loads(x) for x in ordenes.read_text().splitlines()]
            exige(len(lista) == despues["órdenes"], nombre)
            for item in lista:
                exige(sha(carpeta/item["stdout"]) == item["salida"] and
                      sha(carpeta/item["stderr"]) == item["error"], item)
    def ambos(path):
        return [leer(destino/rol/"registros"/path) for rol in ("base","destino")]
    cambios = contratos(destino)
    originales,nuevos = ambos("verificación/verificación.json")
    x,y = originales["archivos"], nuevos["archivos"]
    exige(set(x) == set(y), "inventario de ejecuciones")
    diferentes = {k:[x[k],y[k]] for k in x if x[k] != y[k]}
    for key in diferentes:
        exige(not key.endswith((".bin",".txt")) and
              (not key.endswith(".json") or key.endswith(("identidad-qr.json","compilación.json"))), key)
    for nombre in ("verificación/selector.json","verificación/variantes.json"):
        a,b = ambos(nombre)
        exige(a == b, nombre)
    a,b = ambos("controles/controles.json")
    desviaciones = {k:[a[k],b[k]] for k in a if a[k] != b[k]}
    exige(set(desviaciones) <= {"IEEE"}, "desacuerdo de oráculos")
    x,y = ambos("memoria/memoria.json")
    exige(x["controles"].keys() == y["controles"].keys(), "memoria")
    reservas = {}
    for nombre,c in x["controles"].items():
        d = y["controles"][nombre]
        exige(c["controles"] == d["controles"], "control distinto "+nombre)
        antes,despues = c["intervalo"],d["intervalo"]
        exige(despues["reservas"] <= antes["reservas"], "reservas nuevas "+nombre)
        reservas[nombre] = [antes["reservas"],despues["reservas"]]
    tramas = {rol:pila(destino/rol,registro["compilaciones"])
              for rol,registro in (("base",x),("destino",y))}
    return dict(estado="verificado", inventario=fuentes[0]["sha256"], contratos=cambios, código=tramas,
                archivos_distintos=diferentes, controles_distintos=desviaciones, reservas=reservas)


def exportar(destino):
    from cronometro import auditar
    out = nuevo(interior(destino,"entrega"))
    guardar(out/"comparación.json",contrastar(destino))
    guardar(out/"fuentes.json",leer(destino/"base/fuentes.json"))
    guardar(out/"histórico.json",leer(destino/"historico/fuentes.json"))

    def copiar(src,dst):
        exige(src.is_file() and not src.is_symlink(), "archivo no disponible")
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)

    for rol in COMPILADOR:
        root = destino/rol
        for etapa in (("compatibilidad",) if rol == "intermedio" else
                      ("compatibilidad","verificación","controles","banco","memoria")):
            path = root/"registros"/etapa
            target = out/rol/etapa
            for src in sorted(path.glob("*")):
                if not src.is_file() or src.suffix not in (".json",".jsonl"):
                    continue
                copiar(src,target/src.name)
        if rol == "intermedio":
            continue
        for carpeta,nombres in {
            "banco": ("entorno.json","validación.json","entradas.json","disposición.json",
                      "diagnóstico/compilación.json","diagnóstico/bucles.txt"),
            "qr": ("entorno.json","validación.json","entradas.json","regresiones.json",
                   "bloques.json","identidad-qr.json"),
            "principal": ("exactitud.json",),
            "ampliado": ("exactitud.json",),
            "destinos": ("destinos.json",),
            "distribución": ("distribución.json",),
        }.items():
            for nombre in nombres:
                copiar(root/"trabajo"/carpeta/nombre,out/rol/"resultados"/carpeta/nombre)
    copiar(destino/"base/trabajo/reproducción.json",out/"base/resultados/reproducción.json")
    for serie in sorted((destino/"series").iterdir()):
        exige(serie.is_dir() and not serie.is_symlink(), "serie no válida")
        auditar(serie)
        for nombre in ("plan.json","registros/condiciones.jsonl","registros/muestras.csv",
                       "registros/resumen.json","registros/auditoría.json"):
            copiar(serie/nombre,out/"series"/serie.name/nombre)
        auditar(out/"series"/serie.name)
    # Los archivos idénticos se referencian por huella, conservando sus rutas en el inventario.
    archivos = inventario(out)
    conservados = {}
    for ruta,checksum in archivos.items():
        if ruta.startswith("series/") or ruta.endswith("/órdenes.jsonl"):
            continue
        if checksum in conservados:
            (out/ruta).unlink()
        else:
            conservados[checksum] = ruta
    guardar(out/"inventario.json", dict(archivos=archivos, referencias=conservados))
    print("expediente",sha(out/"inventario.json"),flush=True)
