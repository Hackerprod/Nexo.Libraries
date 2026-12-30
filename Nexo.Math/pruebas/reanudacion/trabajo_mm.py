"""Contar el trabajo de MM128 fuera de las series. No usar sus tiempos."""
import difflib
import re
import subprocess

from ascendencia import AQUI, MATRIZ
from banco import argumentos, comprobar, esperado
from comun import GNU, LIBS, ahora, exige, leer, nuevo, sha
from registro_tramo import guardar

CONTROLES = {176:13894567573799829504, 352:13899071173427200000}
SITIOS = {
    "X": {"reloj":"d930", "paridad":"d9a9", "op6":"d9d1", "Gemm":"dfb9",
          "contiguas":"7a73", "producto":"7dd6", "suma":"7dda", "escritura":"7dde",
          "carga":"e0b5", "consumo":"e253", "acumulación":"e300", "repetición":"ddf5",
          "Report":"de1d", "fin":"7f56"},
    "Y": {"reloj":"df77", "paridad":"dfda", "op6":"e002", "Gemm":"e768",
          "contiguas":"8253", "producto":"85b6", "suma":"85ba", "escritura":"85be",
          "carga":"e9dc", "consumo":"e96f", "acumulación":"e99b", "repetición":"e427",
          "Report":"e455", "fin":"8846"},
}


def parche(texto):
    def insertar(ref, fragmento):
        nonlocal texto
        exige(texto.count(ref) == 1, ref)
        texto = texto.replace(ref, ref+"\n"+fragmento)
    insertar("static inline int64_t nx_time_ticks(void) { return nx_clock(); }",
             (AQUI/"mm128.c").read_text())
    insertar(" l87=l84%INT64_C(2);", " m_banco(l87,l84);")
    def firma(nombre):
        filas = re.findall(r"^static \w+ f\d+_"+nombre+r"\([^;\n]*\)\{$",texto,re.M)
        exige(len(filas) == 1, nombre)
        return filas[0]
    insertar(firma("Gemm"),""" if(l3!=1. || l4!=0. || l1->f5!=1 || l0->f0!=128 || l0->f1!=128 ||
    l1->f0!=128 || l1->f1!=128 || l2->f0!=128 || l2->f1!=128) abort();
 m_b[m_j].productos++;""")
    # Entrada en la ruta contigua y escrituras de las dos ramas interiores.
    insertar(firma("RowsProduct")," m_b[m_j].filas++;")
    insertar(" zp1[l35]=l39;", " m_b[m_j].rapidas++;")
    insertar("l2.p[l35]=l39;", " m_b[m_j].lentas++;")
    insertar(" l2=l2+l14;", " m_componente(l4,l8);")
    insertar(" l81=l81+l105;", " m_b[m_j].consumos++;")
    linea, = re.findall(r"^ l111=f\d+_Report\(l82,l81,l110\);$",texto,re.M)
    insertar(linea, " m_resumen();")
    return texto


def flujo(texto, asm, lado):
    trozos = {}
    for nombre in ("Products","Gemm","RowsProduct","Matrix","Report"):
        partes = re.findall(r"^static (?:inline )?\w+ f\d+_"+nombre+r"\([^;\n]*\)\{\n.*?^\}",
                            texto,re.M|re.S)
        exige(len(partes) == 1, nombre)
        trozos[nombre] = partes[0]
    marcas = {
        "Products": ["l82=nx_time_ticks();","l87=l84%INT64_C(2);","l100=l101==INT64_C(6);",
                     "_Gemm(&l30.p[l87],&l43.p[l87],&l80,(1e0),(0e0));",
                     "_Matrix(&l80,l104);","l81=l81+l105;","_Report(l82,l81,l110);"],
        "Gemm": ["l40=l41==INT64_C(1);","l42=l3==(1e0);","l43=l4==(0e0);","_RowsProduct("],
        "RowsProduct":["l38=l26*l37;","l39=l39+l38;","zp1[l35]=l39;",
                       "l38=l26*l37;","l39=l39+l38;","l2.p[l35]=l39;"],
        "Matrix":["_Matrix_Rows(","_Matrix_Cols(","_Matrix_Get(","_Take(","l2=l2+l14;"],
        "Report":["l3=nx_time_ticks();","nx_sub_I64(l3,l0,&l4)"],
    }
    for funcion, refs in marcas.items():
        pos = 0
        for ref in refs:
            pos = trozos[funcion].index(ref,pos) + len(ref)
    secciones = []
    for nombre in ("Products","Gemm","Report"):
        seccion, = re.findall(r"^\w+ <f\d+_"+nombre+r"(?![^>]*\.cold)[^>]*>:\n.*?(?=\n\n)",asm,re.M|re.S)
        secciones.append(seccion)
    prueba = "\n\n".join(secciones) + "\n"
    comprobar_asm(prueba,lado)
    return prueba, marcas


def comprobar_asm(prueba,lado):
    patrones = ("clock_gettime","and .*0x1","cmp .*0x6","_Gemm","cmp .*0x1",
                "mulpd","addpd","movups","movsd","addsd","addsd","jne","_Report","clock_gettime")
    for addr,patron in zip(SITIOS[lado].values(),patrones,strict=True):
        exige(re.search(r"^ +"+addr+r":.*"+patron, prueba,re.M), (lado,addr,patron))


def validar_salida(salida, rp, caso, instrumentado):
    palabras = salida.stdout.split()
    exige(salida.returncode == 0 and len(palabras) == 2 and int(palabras[0]) > 0 and
          int(palabras[1]) == CONTROLES[rp] == esperado(caso,rp), "control MM128")
    if not instrumentado:
        exige(not salida.stderr, "original con diagnóstico inesperado")
        return []
    desglose = []
    for i,linea in enumerate(salida.stderr.splitlines()):
        banco,productos,filas,rapidas,lentas,leidas,consumos = map(int,linea.split())
        exige(banco == i and productos == filas == consumos == rp//2, "productos por banco")
        exige(rapidas+lentas == productos*128**3 and leidas == productos*128**2, "trabajo por banco")
        desglose.append(dict(banco=i, productos=productos, invocaciones_RowsProduct=filas,
                             actualizaciones_rápidas=rapidas, actualizaciones_lentas=lentas,
                             componentes=leidas, sumas_de_matriz=consumos))
    exige(len(desglose) == 2, "bancos")
    return desglose


def preparar(raiz, destino, trabajo, plan):
    resultados = {}
    for lado,caso in plan["pares"][MATRIZ].items():
        carpeta = nuevo(destino/lado)
        temp = nuevo(trabajo/lado)
        base = raiz/caso["rol"]
        comprobar(base,caso)
        original = base/caso["binario"]
        texto = (base/caso["C"]).read_text()
        sonda = parche(texto)
        (temp/"contar.c").write_text(sonda)
        delta = difflib.unified_diff(texto.splitlines(),sonda.splitlines(),
                                     fromfile="original.c",tofile="contar.c",n=0,lineterm="")
        (carpeta/"cambios.patch").write_text("\n".join(delta)+"\n")
        def ejecutar(etiqueta, args):
            inicio = ahora()
            res = subprocess.run(args, cwd=temp, capture_output=True)
            f,g = carpeta/(etiqueta+".out"), carpeta/(etiqueta+".err")
            f.write_bytes(res.stdout)
            g.write_bytes(res.stderr)
            record = dict(UTC=inicio, programa=etiqueta,
                          argv=[str(a).replace(str(raiz),"$ORIGINAL").replace(str(temp),"$TMP") for a in args],
                          estado=res.returncode, stdout=sha(f), stderr=sha(g))
            guardar(carpeta/(etiqueta+"-orden.json"),record)
            exige(res.returncode == 0, record)
            return res
        asm = ejecutar("desensamblado",["objdump","-d","-Mintel","--no-show-raw-insn",original])
        secciones, secuencia = flujo(texto,asm.stdout.decode(),lado)
        (carpeta/"flujo.txt").write_text(secciones)
        # La salida completa de objdump queda en el temporal. Publicar las tres funciones y la huella.
        (carpeta/"desensamblado.out").rename(temp/"desensamblado.out")
        ejecutar("gcc",[*GNU,"contar.c",*LIBS,"-o","contar"])
        validaciones = {}
        for n in CONTROLES:
            for tarea,exe in (("original",original),("instrumentado",temp/"contar")):
                comprobar(base,caso)
                p = ejecutar(f"{tarea}-{n}",argumentos(base,caso,n,exe))
                bancos = validar_salida(p,n,caso,tarea=="instrumentado")
                if bancos:
                    validaciones[str(n)] = dict(bancos=bancos, control=CONTROLES[n],
                                                  actualizaciones=n*128**3, componentes=n*128**2)
        resultados[lado] = dict(binario=sha(original), C=sha(base/caso["C"]),
                                 entrada=caso["SHA_entrada"], direcciones=SITIOS[lado], patrones=secuencia,
                                 sonda=sha(temp/"contar.c"), ejecutable_sonda=sha(temp/"contar"),
                                 comprobaciones=validaciones)
    guardar(destino/"trabajo.json",resultados)


def auditar(destino,plan):
    """Recalcular las cuatro cargas y verificar cada salida sin ejecutar procesos."""
    datos = leer(destino/"trabajo.json")
    exige(set(datos) == {"X","Y"}, "falta un extremo")
    for lado,caso in plan["pares"][MATRIZ].items():
        folder = destino/lado
        item = datos[lado]
        for campo in ("binario","C","entrada"):
            exige(item[campo] == caso["SHA_"+campo],"otra identidad de MM128")
        exige(item["direcciones"] == SITIOS[lado], "direccionamiento")
        comprobar_asm((folder/"flujo.txt").read_text(),lado)
        for n,referencia in CONTROLES.items():
            for prueba in ("original","instrumentado"):
                etiqueta = f"{prueba}-{n}"
                orden = leer(folder/(etiqueta+"-orden.json"))
                args = orden["argv"]
                prefijo = "$ORIGINAL/"+caso["rol"]+"/"
                ejecutable = prefijo+caso["binario"] if prueba=="original" else "$TMP/contar"
                exige(args == [ejecutable,prefijo+caso["entrada"],*map(str,caso["args"]),str(n)],
                      "orden de la sonda")
                out,err = folder/(etiqueta+".out"),folder/(etiqueta+".err")
                exige(orden["stdout"] == sha(out) and orden["stderr"] == sha(err),"salida de la sonda")
                p = subprocess.CompletedProcess(args,orden["estado"],out.read_bytes(),err.read_bytes())
                bancos = validar_salida(p,n,caso,prueba=="instrumentado")
                if bancos:
                    exige(item["comprobaciones"][str(n)] == dict(
                        bancos=bancos,control=referencia,actualizaciones=n*128**3,componentes=n*128**2),
                        "trabajo no acreditado")
