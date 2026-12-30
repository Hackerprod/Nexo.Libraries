"""Controles de D no cubiertos por una sola invocación del corpus principal."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, islice
import math
import random
import re
import shutil
import sys

from comun import exige, guardar, huella, leer, numero, palabra, sha
from verificaciones import rutas

M, N, S, E = sys.float_info.max, sys.float_info.min, math.ulp(0.), math.ulp(1.)
Q = math.ulp(M)
LIMITE = F(M) + F(Q)/2
# Las tres primeras filas y la cuarta reproducen los esperados independientes de D.
HUELLAS = {
    "determinantes": (1152, "5e8c74b6866dbbf088a43acda2f876e70ef84b92be1f2b9f1849c977e05f06e9",
                       "9194d59d76145e6d1329b02ffcab829ecae350cb77de7c2541ee9f4a131186fa"),
    "normas": (3000, "924c6810a89567a03a196f517a05a1ecec37c8bf049589fd84d02ee889fe53db",
               "c41d23543c0d2b1bf16dfc43304b2318372201b4b0422fad7be63ba830336f9e"),
    "ajustes": (1050, "8f4b53387d5eb8e181549cdc14c1333319ffd5c3242b40773224d92cc15fdea8",
                "857600a1de4aabfa23efa7f5d4ebd8cdb19c5d999f5dd2de86122b43b57f9601"),
    "direcciones": (3726, "eb6219c64702006dd206ded373c6874d40529a36a6a42b0052a8f93d817bb023",
                    "69ee48c520f834155ecda8a83020485b4d6b4e8d944a8cd4cf0774582b2389f0"),
}


def adicionales(env):
    rutas(env.proyecto)
    import numpy as np
    import bloques
    import colas
    import fronteras
    import qr
    import verificar as v
    import familias
    control = leer(env.proyecto / "pruebas/resultados/revision-d5-d6.json")["controles"]
    out, corpus = env.etapa, env.proyecto / "pruebas/corpus"
    informe = {}
    principal = list(v.corpus())

    def aplicar(nombre, lista, tres=False, esperado=None, cotejar=True):
        entrada = out / (nombre + ".bin")
        entrada.write_bytes(b"".join(c.pack() for c in lista))
        if esperado:
            exige((len(lista),sha(entrada)) == esperado[:2], (nombre, len(lista), sha(entrada)))
        informe[nombre] = item = dict(casos=len(lista), entrada=sha(entrada), salidas={})
        for modo in (["normal", "debug", "intérprete"] if tres else ["normal", "debug"]):
            cmd = ["nexo", "run", "--no-hot", "."] if modo == "intérprete" else [env.trabajo / "principal" / modo]
            file = env.orden(*cmd, entrada, cwd=corpus, fichero=f"{nombre}-{modo}.txt")
            digest = item["salidas"][modo] = sha(file)
            if esperado:
                exige(digest == esperado[2], (nombre, modo, digest))
            if modo == "normal":
                normal = file
            elif nombre != "IEEE":
                exige(digest == item["salidas"]["normal"], (nombre, modo))
        if cotejar:
            item["peores"] = v.compare(lista, normal).worst
        return normal

    # D1 a D3, el mismo consumidor de 13 líneas en tres modos.
    ejemplo = out / "directos/Nexo.Math"
    shutil.copytree(env.proyecto, ejemplo)
    marcas = chr(96) * 3
    doc = (ejemplo / "docs/validacion-implementacion.md").read_text()
    codigo, = re.findall(marcas + r"nexo\n(.*?)" + marcas, doc, re.S)
    programa = ejemplo / "ejemplos/revision.n"
    programa.write_text(codigo)
    salidas = {}
    for modo, extra in (("intérprete", []), ("normal", []), ("debug", ["--debug"])):
        if modo == "intérprete":
            cmd = ["nexo", "run", "--no-hot", programa.name]
        else:
            exe = out / ("revision-" + modo)
            env.orden("nexo", "build", "--no-hot", "--cc", "gcc", *extra, programa.name, "-o", exe,
                      cwd=programa.parent)
            cmd = [exe]
        salidas[modo] = sha(env.orden(*cmd, cwd=programa.parent))
    exige(salidas == control["regresiones"], "D1 a D3")
    informe["regresiones"] = salidas
    for nombre in ("d4", "d5"):
        base = control[nombre]
        lista = [principal[x["id"]] for x in base["casos"]]
        aplicar(nombre, lista, True, (len(lista), base["entrada"], base["salidas"]["normal"]))
        exige(informe[nombre]["salidas"] == base["salidas"], nombre)
    for nombre, lote in (("colas", colas.review), ("adversos", colas.mixed)):
        base = control[nombre]
        aplicar(nombre, list(lote(v.Case, qr.record)), False,
                (base["casos"], base["entrada"], base["salidas_normal_y_debug"]))
    for nombre, lote in (("familias", familias.matrices), ("proyecciones", familias.proyecciones)):
        base = control[nombre]
        # Estos dos oráculos se conservan por la huella de la secuencia completa ya validada.
        aplicar(nombre, list(lote()), False,
                (base["casos"], base["entrada"], base["salidas_normal_y_debug"]), False)

    # Bisección con presupuesto uno. Ambos extremos deben seguir siendo los originales.
    positivos = [0.,S,2*S,3*S,4*S,N-S,N,N+S,N+3*S,2*N-S,2*N,2*N+2*S,1.,1e16,
                 M/2-Q/2,M/2,M/2+Q/2,M-2*Q,M-Q,M]
    casos, palabras = [], []
    for a,b in combinations(sorted(set(positivos + [-x for x in positivos])),2):
        if a < 0 < b:
            center, scale, offset = 0.,1.,0.
        elif max(abs(a),abs(b)) <= M/2 and b-a <= M/2:
            center, scale, offset = 2*a,2.,-S
        else:
            center, scale, offset = a,1.,-S
        exige(a*scale-center+offset < 0 < b*scale-center+offset < math.inf, "intervalo")
        casos.append(v.Case(12,1,1,0,([a,b,M,center,scale,offset],)))
        palabras.extend([palabra(float((F(a)+F(b))/2)), palabra(a), palabra(b), 0])
    archivo = aplicar("semisumas", casos, True, cotejar=False)
    exige(len(casos) == 741 and list(map(int,archivo.read_text().split())) == palabras and
          sha(archivo) == "058a3309f04285c7c1c2805ef2ee79c18e138ca69c3918171e508d72e6d3bfef", "semisumas")

    rng = random.Random(334171)
    dominio = [0.,-0.,1.,-1.,2.,-2.,M/2,M,-M,S,-S,N,-N,2.**-538,2.**-537,2.**53,
               math.nan,math.inf,-math.inf]
    casos, palabras = [], []

    def producto(x,y):
        suma = 0.
        for a,b in zip(x,y,strict=True):
            suma += a*b
        return None if math.isnan(suma) else palabra(suma)

    for _ in range(120):
        m,n,k = [rng.randint(1,8) for _ in range(3)]
        a = [rng.choice(dominio) for _ in range(m*k)]
        b = [rng.choice(dominio) for _ in range(k*n)]
        p = [[producto(a[i*k:(i+1)*k], b[j::n]) for j in range(n)] for i in range(m)]
        palabras.extend([x for row in p for x in row] + [p[i][j] for j in range(n) for i in range(m)] +
                        [row[0] for row in p])
        casos.append(v.Case(8,m,n,k,(a,b)))
    aplicar("IEEE", casos, True, cotejar=False)
    exige(len(palabras) == 5630, "palabras IEEE")
    informe["IEEE"]["diferencias_NaN"] = {}
    for modo in informe["IEEE"]["salidas"]:
        valores = list(map(int,(out / f"IEEE-{modo}.txt").read_text().split()))
        if modo == "normal":
            primera = valores
        indices = []
        for i,(valor,target) in enumerate(zip(valores,palabras,strict=True)):
            exige(math.isnan(numero(valor)) if target is None else valor == target, ("IEEE", modo, i))
            if primera[i] != valor:
                indices.append(i)
        informe["IEEE"]["diferencias_NaN"][modo] = indices

    rng = random.Random(10249)
    angulos = [M,S,N,math.pi,2*math.pi]
    angulos += [math.ldexp(rng.uniform(-1,1),e) for e in range(-1074,1025) for _ in range(5)]
    casos = [v.Case(15,3,3,0,([1.,0.,0.,0.,1.,0.,x],)) for x in angulos]
    archivo = aplicar("giros", casos, cotejar=False)
    datos = np.array(archivo.read_text().split(), dtype="<u8").view("<f8").reshape((10500,12))
    espera = np.array([[0.,math.cos(a),math.sin(a)] for a in angulos])
    error = np.max(abs(datos[:,:3]-espera),axis=1)
    exige(np.all(datos[:,0] == 0.) and np.max(error) <= 64*E, "giros")
    informe["giros"].update(máximo=float(np.max(error)), índice=int(np.argmax(error)))

    for nombre, lista in familias.limites():
        aplicar(nombre, lista, esperado=HUELLAS[nombre])
    lista, clases = familias.direcciones()
    aplicar("direcciones", lista, esperado=HUELLAS["direcciones"])
    informe["direcciones"].update(clases)

    # Sensibilidad a errores concretos de signo, pivote, rango, clase y carga del error.
    lote = ([next(c for c in principal if c.op == op) for op in (18,19,20)] +
            principal[1777:1783] + [principal[1867]] + list(islice(bloques.cases(),7)))
    normal = aplicar("sensibilidad", lote, esperado=(
        17, "07ed9072bbcccbf027eb65d3a167af7581ed65517fdf1fe726bf81bb650a2727",
        "8385c00c7b5685a0c658e24ebaa6290587d9fd248c927a152183ae848ee9e658"))
    r = v.Reader(normal)
    rechazos = []
    for i, caso in enumerate(lote):
        p = r.position
        v.check_case(v.Verdict(), caso, r)
        cambios = {1: [(p, ["0"])], 3: [(p, ["1"]), (p+1, ["1"]), (p+1, ["1","0"]),
                  (p+3, ["9221120237041090561"])], 9: [(p+12, ["0"]), (p+12, ["9223372036854775810"]),
                  (r.position-1, ["Error.OutOfRange"])]}.get(i, ())
        for pos, valores in cambios:
            lineas = list(r.stream)
            antes = lineas[pos:pos+len(valores)]
            exige(antes != valores, "mutación ineficaz")
            lineas[pos:pos+len(valores)] = valores
            path = out / "fallo.txt"
            path.write_text("\n".join(lineas)+"\n")
            try:
                v.compare(lote,path)
            except AssertionError as e:
                rechazos.append(dict(caso=i, posición=pos-p, antes=antes, después=valores,
                                     error=str(e.__cause__)))
            else:
                raise AssertionError("mutación aceptada")
    exige(len(rechazos) == 8, "sensibilidad")
    informe["sensibilidad"]["rechazos"] = rechazos
    guardar(out / "controles.json", informe)
