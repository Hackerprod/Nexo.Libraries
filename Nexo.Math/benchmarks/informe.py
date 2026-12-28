"""Audita muestras y genera el informe portable de una campaña validada."""
from __future__ import annotations

import csv
from pathlib import Path
import json
import math
import statistics as stat
import struct

from medir import LIBS, cases, check, digest, external, invoke, save, serial_sum, stats
from datos import Case, verify
import numpy as np


def read(path):
    return json.loads(path.read_text())


def layout(root, cpu):
    # El producto por I expone en orden lógico cada elemento de dos matrices no simétricas.
    c = Case("disposición", 14, 6, 2, 3, 3)
    external(root)
    external(root/c.filename)
    external(root/"disposición.json")
    banks = [{"A": np.array([[1.,2.,3.],[4.,5.,6.]]) * sign, "B": np.eye(3)} for sign in (1.,-1.)]
    expected = np.array([b["A"] for b in banks])
    blob = b"".join(a.astype("<f8").tobytes() for b in banks for a in b.values())
    (root / c.filename).write_bytes(blob)
    sha = digest(blob)
    checked = {}
    for lib in LIBS:
        output, _ = invoke(root,cpu,c,lib,0,{c.name:{"sha256":sha}})
        checked[lib] = verify(c,banks,expected,output)
    save(root / "disposición.json", dict(sha256=sha, esperados=expected.tolist(), resultados=checked))


def audit(root, out, selected):
    external(out/"auditoría.json")
    validation = read(root / "validación.json")
    campaigns = [("inicial",root)]
    for label in ("confirmación", "ampliación"):
        if (root / label).exists():
            campaigns.append((label,root/label))
    record_count, attempts = 0, {}
    accepted = set()
    for label, folder in campaigns:
        history = read(folder / "resumen.json")
        rows = list(csv.DictReader((folder / "muestras.csv").open()))
        record_count += len(rows)
        check(set(r["caso"] for r in rows) == set(history), "series ausentes")
        # Verifica el orden rotativo y todos los controles, incluidas calibraciones y repeticiones.
        controls = {}
        for row in rows:
            name, lib = row["caso"], row["programa"]
            for key in ("ns", "control", "ronda", "intento", "repeticiones", "RSS_KiB"):
                row[key] = int(row[key])
            reps = row["repeticiones"]
            key = (name,lib,reps)
            if key not in controls:
                pair = validation[name][lib]["sumas"]
                value = serial_sum(pair[i%2] for i in range(reps))
                controls[key] = struct.unpack("<Q",struct.pack("<d",value))[0]
            check(row["control"] == controls[key], f"suma no reproducible {name} {lib}")
        for c in cases():
            if c.name not in history:
                continue
            entries = history[c.name]
            attempts.setdefault(c.name, []).append([entry["estado"] for entry in entries])
            for index, entry in enumerate(entries, start=1):
                actual = [r for r in rows if r["caso"] == c.name and r["intento"] == index and r["fase"] == "serie"]
                check(len(actual) == 45, f"muestras incompletas de {c.name}")
                for r in range(15):
                    order = LIBS[r%3:]+LIBS[:r%3]
                    check([s["programa"] for s in actual[3*r:3*r+3]] == order, "orden de medición")
                measured = stats(actual,c,entry["repeticiones"])
                check(measured == entry["datos"], f"estadística no reproducible {c.name}")
                if entry["estado"] == "verificado":
                    check(index == len(entries) and c.name not in accepted, "selección ambigua")
                    check(selected[c.name]["campaña"] == label and selected[c.name]["datos"] == measured, "selección")
                    check(all(measured[lib]["MAD_rel"] <= .05 and measured[lib]["min_ns"] >= 1e8 for lib in LIBS),
                          f"dispersión o duración inválida {c.name}")
                    accepted.add(c.name)
    check(accepted == {c.name for c in cases()}, "faltan series")
    save(out / "auditoría.json", dict(estado="verificado", registros=record_count,
          casos=len(accepted), muestras_seleccionadas=len(accepted)*45, intentos=attempts))
    return attempts, record_count


def number(value, digits=2):
    return f"{value:.{digits}f}".replace(".",",")


def report(root, out):
    # El directorio de campaña también recibe la prueba de disposición.
    # Comprobar los destinos antes de crear directorios o escribir por un enlace.
    external(root)
    external(out)
    files = ["entradas.json","entorno.json","controles.txt","costes.txt","validación.json",
             "disposición.json","resumen.json","muestras.csv","selección.json"]
    for label in ("confirmación", "ampliación"):
        if (root / label).exists():
            files += [label+"/"+name for name in ("muestras.csv","resumen.json","condiciones.json")]
    extra = (root / "diagnóstico").exists()
    if extra:
        files += ["diagnóstico/"+name for name in ("resumen.json","muestras.csv","compilación.json","bucles.txt")]
    for name in [*files,"auditoría.json","informe.md"]:
        external(out/name)
    selected = read(root/"selección.json")
    environment = read(root/"entorno.json")
    if not (root/"disposición.json").exists():
        layout(root,environment["núcleo"])
    out.mkdir(parents=True,exist_ok=True)
    attempts, count = audit(root,out,selected)
    diagnostic = read(root/"diagnóstico/resumen.json") if extra else {}
    needed = {c.name for c in cases() if any(selected[c.name]["datos"]["Nexo/"+lib] > 2 for lib in LIBS[1:])}
    check(needed == set(diagnostic), "cobertura de diagnóstico incompleta")
    for fname in files:
        path = out/fname
        path.parent.mkdir(exist_ok=True,parents=True)
        # Normaliza solo los finales de línea de los CSV.
        path.write_text((root/fname).read_text())

    lines = ["# Nexo.Math 0.1.0 · medición de CPU", "",
             f"Paquete `nexomath` fijado por [el entorno](entorno.json) con SHA-256 `{environment['nexomath_lock']}`.", "",
             f"Se verificaron {len(selected)} casos en {environment['cpu']}. La [auditoría](auditoría.json) "
             f"recalculó los estadísticos y las sumas de control de los {count} registros, incluidos "
             "calentamientos, calibraciones, comprobaciones de crecimiento y repeticiones.", "",
             "Cada fila usa una serie completa de 15 rondas. El denominador de los cocientes es el tiempo "
             "del comparador. Un valor mayor que 1 indica que Nexo empleó más tiempo. Las cifras de una "
             "campaña de confirmación se identifican por el núcleo y nunca se mezclan con la serie inicial.", "",
             "## Medianas por operación", "",
             "Los tiempos se indican en ns. En V3 y M4 la operación es un par. En IA incluye las 256 filas. "
             "En LU-16 corresponde al lote de 16 vectores independientes. Las demás filas miden una llamada "
             "o el recorrido de factorización y solución indicado.", "",
             "| Caso | Núcleo | Operaciones por muestra | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra | Control |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in cases():
        entry = selected[c.name]
        data = entry["datos"]
        control = {8:"LU",9:"16",10:"SPD",11:"fila"}.get(c.op,"—")
        row = [c.name,str(entry["núcleo"]), str(entry["operaciones"]), *(number(data[lib]["ns_op"]) for lib in LIBS),
               *(number(data["Nexo/"+lib],3) for lib in LIBS[1:]),control]
        lines.append("| "+" | ".join(row)+" |")
    lines += ["", "En los cocientes de sistemas se mide la llamada pública completa, con estas garantías y costes.", "",
              "| Control | Nexo.Math | Eigen 3.4.0 | nalgebra 0.34.1 |",
              "|---|---|---|---|",
              "| LU | Forma cuadrada, finitud, umbral de pivote, copia interna y producto escalado de la diagonal de U. | PartialPivLU propietario. Presupone invertibilidad. | Copia con clone y LU parcial. Comprueba Option al resolver. |",
              "| SPD | Ambos triángulos, simetría exacta, positividad y copia interna. | LLT inferior propietario con info(). | Copia con clone, triángulo inferior y Cholesky::new con Option. |",
              "| 16 | Factor prestado, longitud y finitud de cada vector y control de los cocientes. | Factor prestado, solve materializado en un VectorXd por carga. | Factor prestado, LU::solve con Option y DVector por carga. |",
              "| fila | Forma y finitud, máximo, exponenciales, suma de Neumaier y normalización. | Mismos controles, expresión por fila y suma de Neumaier. | Mismos controles y suma de Neumaier por fila. |",
              "", "En LU y SPD se incluyen reservas y copia del factor, una resolución y liberación. En las tres "
              "modalidades de sistemas se incluye crear, consumir y liberar cada vector solución, las copias de "
              "los segundos miembros propias de la API y las validaciones correspondientes. Nexo controla la finitud "
              "y los cocientes en cada sustitución. Los factores de LU-16 se preparan fuera del intervalo.", "",
              "## Trabajo por lote y producto", "",
              "| Caso | Unidad | Nexo | Eigen | nalgebra |","|---|---|---:|---:|---:|"]
    for c in cases():
        if c.op not in (6,7,9):
            continue
        key = "ns_resolución" if c.op == 9 else "GFLOP_s"
        unit = "ns por resolución" if c.op == 9 else "GFLOP/s"
        line = [c.name,unit,*(number(selected[c.name]["datos"][lib][key]) for lib in LIBS)]
        lines.append("| "+" | ".join(line)+" |")
    lines += ["","Para MM se cuentan 2mkn operaciones de punto flotante por producto.", "",
              "## Dispersión y memoria del proceso", "",
              "Cada celda contiene MAD en porcentaje de la mediana, p90 en ns por operación y RSS máximo en KiB. "
              "El RSS incluye carga de datos y ejecución. Las garantías del núcleo se revisan por separado "
              "en [costes](costes.txt). [Selección](selección.json) contiene también la MAD y el p90 en ns por muestra.", "",
              "| Caso | Nexo | Eigen | nalgebra |", "|---|---:|---:|---:|"]
    for c in cases():
        entry = selected[c.name]
        row = [c.name]
        for lib in LIBS:
            data = entry["datos"][lib]
            row.append(f"{number(100*data['MAD_rel'])} % · {number(data['p90_ns']/entry['operaciones'])} · {data['RSS_KiB']}")
        lines.append("| "+" | ".join(row)+" |")
    lines += ["","## Series repetidas", "",
              "Se conservaron las muestras lentas. El estado «recalibrar» indica que hubo al menos una muestra "
              "inferior a 100 ms. «Repetir por dispersión» indica una MAD relativa superior al 5 %. Si se repitió "
              "la dispersión, esa serie quedó inconclusa. Cada campaña posterior usa otro núcleo con una "
              "duración objetivo inicial 3,5 o 7 veces mayor. Solo se repiten los casos pendientes.", "",
              "| Caso | Serie inicial | Confirmación | Ampliación |","|---|---|---|---|"]
    for name, series in attempts.items():
        if len(series) == 1 and len(series[0]) == 1:
            continue
        second = " → ".join(series[1]) if len(series)>1 else "—"
        third = " → ".join(series[2]) if len(series)>2 else "—"
        lines.append(f"| {name} | {' → '.join(series[0])} | {second} | {third} |")
    lines += ["","## Ensayo dirigido de vectorización","",
              f"En {len(diagnostic)} casos el cociente excedió 2 frente a algún comparador. Cada cifra siguiente "
              "es el tiempo de la variante de control dividido por el de su binario original, en pares alternados. "
              "Se verifican todas las salidas de las variantes. Son mediciones auxiliares con siete repeticiones "
              "tras el calentamiento. No sustituyen las rondas de la tabla principal.", "",
              "| Caso | Nexo sin vectorización de GCC | Eigen sin SIMD ni vectorización de GCC | nalgebra con ruta base y sin autovectorización |",
              "|---|---:|---:|---:|"]
    for name, result in diagnostic.items():
        lines.append("| "+" | ".join([name, *(number(result[lib]["control_sobre_normal"]) for lib in LIBS)])+" |")
    lines += ["", "Los cambios de tiempo miden el efecto conjunto de cada variante dentro de su propio programa. "
              "No separan el coste de la disposición, el bloqueo por teselas, las comprobaciones y las copias entre "
              "bibliotecas. El [registro de compilación](diagnóstico/compilación.json) identifica el C emitido, "
              "los bucles y las opciones de control. Los recuentos estáticos de índices incluyen las rutas de "
              "respaldo y no representan comprobaciones por operación.", ""]
    (out/"informe.md").write_text("\n".join(lines))


if __name__ == "__main__":
    import sys
    root = Path(sys.argv[1]).resolve()
    report(root,root / "resultados")
