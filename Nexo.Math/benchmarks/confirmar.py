#!/usr/bin/env python3
"""Campañas independientes de mayor duración para los casos que siguen inconclusos."""
from __future__ import annotations

import argparse
import statistics
import os
from pathlib import Path
import shutil
import sys

from auditar import (check_inputs, control, diagnostic, lu_pivots, read, rows, series, sha,
                     tools, variants)
from diagnostico import diagnostics
from ejecutar import confirm, launch
from informe import number
from medir import (Campaign, HERE, LIBS, MINIMUM_MS, RETRY_MS, cases, check, external, preflight,
                   save, stats, unchanged)

sys.path.insert(0, str(HERE/"qr"))
import comparar as qr

PHASES = (("inicial", 1.), ("confirmación", 3.5), ("ampliación", 7.),
          ("confirmación-larga", 14.), ("ampliación-larga", 28.))


def path_for(root, name):
    return root if name == "inicial" else root/name


def read_history(root, catalog):
    # Una fase puede medir solo lo que todas las anteriores dejaron pendiente.
    pending = set(catalog)
    selected, stages, processors = {}, [], []
    for name, factor in PHASES:
        folder = path_for(root, name)
        if not folder.exists():
            break
        initial = name == "inicial"
        setup = read(folder/("entorno.json" if initial else "condiciones.json"))
        cpu = setup["núcleo"]
        check(cpu not in processors, "CPU repetida")
        if not initial or "objetivo_inicial_ms" in setup:
            check(setup["objetivo_inicial_ms"] == factor*MINIMUM_MS and
                  setup["objetivo_tras_ruido_ms"] == factor*RETRY_MS, "duraciones")
        data = read(folder/"resumen.json")
        check(set(data) == pending and pending, "casos sin medir o repetidos")
        if not initial:
            check(setup["casos"] == list(data), "casos de la campaña")
        for case, attempts in data.items():
            check(attempts[-1]["estado"] in ("verificado", "inconcluso"), "serie incompleta")
            selected[case] = dict(campaña=name, núcleo=cpu, **attempts[-1])
            if attempts[-1]["estado"] == "verificado":
                pending.remove(case)
        processors.append(cpu)
        stages.append((name, cpu, folder, data))
    check(all(not (root/name).exists() for name, _ in PHASES[len(stages):]), "fase intermedia ausente")
    return stages, selected


def verify_history(root, catalog, valid, stages, selected):
    accepted, counts, attempts = set(), {}, {k:[] for k in catalog}
    for name, cpu, folder, data in stages:
        counts[name] = series(folder, catalog, valid, selected, name, cpu, accepted)
        raw = rows(folder)
        for case, trials in data.items():
            attempts[case].append([trial["estado"] for trial in trials])
            for i, trial in enumerate(trials,1):
                sample = [dict(programa=r["programa"], ns=int(r["ns"]), RSS_KiB=int(r["RSS_KiB"]))
                          for r in raw if r["caso"] == case and int(r["intento"]) == i and r["fase"] == "serie"]
                check(stats(sample, catalog[case], trial["repeticiones"]) == trial["datos"],
                      f"estadísticos de {case} en {name}")
    check(set(selected) == set(catalog) == set(valid), "casos pendientes de validación")
    check(accepted == {name for name, trial in selected.items() if trial["estado"] == "verificado"},
          "selección incoherente")
    return counts, attempts


def provenance(supplement):
    files = ["confirmar.py", "auditar.py", "ejecutar.py", "medir.py", "informe.py", "diagnostico.py"]
    if supplement:
        files.append("qr/comparar.py")
    return {path:sha(HERE/path) for path in files}


def measure(root, cpus, supplement, resume):
    catalog = {c.name:c for c in (qr.CASES if supplement else cases())}
    if not resume:
        if supplement:
            qr.run(root, cpus, True, False)
            initial = Campaign(root, cpus[0], read(root/"entradas.json"), read(root/"validación.json"))
            try:
                for c in catalog.values():
                    initial.case(c)
            finally:
                initial.log.close()
        else:
            launch(root,cpus[0])
    meta = read(root/"entorno.json")
    check_inputs(meta)
    tools(meta)
    manifest = read(root/"entradas.json")
    valid = read(root/"validación.json")
    for program, expected in meta["ejecutables"].items():
        check(sha(root/program) == expected, program)
    files = meta["C_sha256"] if supplement else {"nexo.c":meta["C_sha256"]}
    check(all(sha(root/k)==v for k,v in files.items()), "C distinto")
    stages, selected = read_history(root, catalog)
    check(cpus[:len(stages)] == [stage[1] for stage in stages], "orden de las CPU ya empleadas")
    verify_history(root, catalog, valid, stages, selected)
    plan = root/"continuación.json"
    if plan.exists():
        before = read(plan)
        check(before["fuentes"] == provenance(supplement), "cambio del controlador")
    else:
        before = dict(fuentes=provenance(supplement), reanudada=resume,
                      entorno=sha(root/"entorno.json"), entradas=sha(root/"entradas.json"),
                      validación=sha(root/"validación.json"))
    if resume:
        check(len(cpus)>len(stages), "faltan nuevas condiciones de medición")
        check(read(root/"selección.json") == selected, "corte anterior no verificable")
        check(any(x["estado"] == "inconcluso" for x in selected.values()), "no hay pendientes")
        cut = f"corte-{len(stages)}.json"
        check(not (root/cut).exists(), "corte ya guardado")
        shutil.copyfile(root/"selección.json", root/cut)
        before.setdefault("cortes",{})[cut] = sha(root/cut)
    save(plan, before)
    for i in range(len(stages), len(cpus)):
        pending = [c for key,c in catalog.items() if selected[key]["estado"] != "verificado"]
        if not pending:
            break
        name, factor = PHASES[i]
        cpu = cpus[i]
        print(name, cpu, [c.name for c in pending], flush=True)
        trial = confirm(root,cpu,manifest,valid,pending,name,factor)
        for key, attempts in trial.items():
            selected[key] = dict(campaña=name,núcleo=cpu,**attempts[-1])
        save(root/"selección.json",selected)
    save(root/"selección.json",selected)
    check(all(x["estado"] == "verificado" for x in selected.values()), "quedan casos inconclusos")
    if supplement:
        qr.auxiliary(root,selected,manifest,valid)
    else:
        diagnostics(root,cpus[0],selected,manifest,valid)
    export(root, supplement)


def export(root, supplement):
    report = root/"resultados"
    report.mkdir()
    files = ["entorno.json","entradas.json","validación.json","continuación.json","selección.json",
             "costes.txt","diagnóstico/muestras.csv","diagnóstico/resumen.json"]
    files += list(read(root/"continuación.json").get("cortes",{}))
    files += ["regresiones.json"] if supplement else ["disposición.json","controles.txt",
              "diagnóstico/compilación.json","diagnóstico/bucles.txt"]
    for name,_ in PHASES:
        source = path_for(root,name)
        if source.exists():
            files += [str((source/file).relative_to(root)) for file in ("resumen.json","muestras.csv")]
            if source != root:
                files.append(name+"/condiciones.json")
    for name in files:
        target = report/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text((root/name).read_text().rstrip()+"\n")
    audit(report, supplement, root)


def audit_qr(report, catalog, valid, selected):
    raw = rows(report/"diagnóstico")
    summary = read(report/"diagnóstico/resumen.json")
    check(len(raw) == 27*len(catalog) and set(summary)==set(catalog), "controles de QR")
    sums = {}
    for key, item in selected.items():
        sample = [r for r in raw if r["caso"]==key]
        check(len(sample)==27, "registros de QR")
        for i, record in enumerate(sample):
            index = i//3-1
            check(record["programa"]==qr.AUX[(index+i%3)%3] and int(record["ronda"])==index
                  and int(record["núcleo"])==item["núcleo"], "turnos de diagnóstico")
            control(record, valid, sums)
        for name in qr.AUX:
            times = [r for r in sample if r["programa"]==name and int(r["ronda"])>0]
            check(len({r["repeticiones"] for r in times})==1, "repeticiones de QR")
            median = statistics.median(int(r["ns"])/int(r["repeticiones"]) for r in times)
            check(summary[key][name]==median, "mediana de diagnóstico de QR")
    regression = read(report/"regresiones.json")
    check(all(x["estado"]=="verificado" for x in regression["salidas"].values()), "exactitud de QR")
    return len(raw), regression["casos"]


def audit(report, supplement, raw=None):
    catalog = {c.name:c for c in (qr.CASES if supplement else cases())}
    meta = read(report/"entorno.json")
    check_inputs(meta)
    valid = read(report/"validación.json")
    plan = read(report/"continuación.json")
    check(plan["fuentes"]==provenance(supplement), "fuentes del controlador")
    for name in ("entradas","entorno","validación"):
        check(sha(report/(name+".json"))==plan[name], "datos anteriores cambiados")
    stages, selected = read_history(report, catalog)
    check(read(report/"selección.json")==selected, "selección no reproducible")
    check(all(item["estado"]=="verificado" for item in selected.values()), "series inconclusas")
    for cut, expected in plan.get("cortes",{}).items():
        saved = {}
        for name, cpu, _, data in stages[:int(cut[6:-5])]:
            for case,trials in data.items():
                saved[case] = dict(campaña=name,núcleo=cpu,**trials[-1])
        check(sha(report/cut)==expected and read(report/cut)==saved, "corte distinto")
    counts, attempts = verify_history(report, catalog, valid, stages, selected)
    audit_file = report/"auditoría.json"
    if supplement:
        pairs, numerics = audit_qr(report,catalog,valid,selected)
        result = dict(estado="verificado",registros=counts, seleccionados=len(catalog)*45,
                      auxiliares=pairs, casos_numéricos=numerics)
    else:
        expected = read(report/"diagnóstico/resumen.json")
        needed = {key for key,item in selected.items() if any(item["datos"]["Nexo/"+k]>2 for k in LIBS[1:])}
        check(set(expected)==needed, "diagnóstico incompleto")
        extra = report/"contraste.json"
        if raw:
            validation = variants(raw, report, expected, catalog)
            rust, pivots = tools(meta), lu_pivots(raw,report,catalog)
        else:
            prior = read(extra)
            validation = prior["variantes"]
            rust, pivots = prior["herramientas_Rust"], prior["exponentes_LU"]
        pairs = diagnostic(report, valid, validation, expected)
        detail = dict(estado="verificado", registros=counts, registros_diagnóstico=pairs,
                      auditor_sha256=sha(Path(__file__)), herramientas_Rust=rust,
                      exponentes_LU=pivots, variantes=validation)
        result = dict(estado="verificado", registros=sum(counts.values()), casos=len(catalog),
                      muestras_seleccionadas=45*len(catalog), intentos=attempts)
        markdown = document(meta,catalog,selected,counts,attempts,expected)
        if raw:
            save(extra,detail)
            (report/"informe.md").write_text(markdown)
        else:
            check(read(extra)==detail, "contraste distinto")
            check((report/"informe.md").read_text()==markdown, "informe distinto")
    if raw:
        save(audit_file,result)
    else:
        check(read(audit_file)==result, "auditoría distinta")
    print(f"{sum(counts.values())} registros y {pairs} controles de diagnóstico verificados")


def row(*values):
    return "| "+" | ".join(map(str,values))+" |"


def document(meta,catalog,selected,counts,attempts,diagnostics):
    lines = ["# Nexo.Math 0.1.0 · medición de CPU", "",
             f"Paquete `nexomath` con huella `{meta['nexomath_lock']}`. CPU {meta['cpu']}. "
             "Se publican el [entorno](entorno.json), las [entradas](entradas.json), las "
             "[validaciones](validación.json) y la [identidad del controlador](continuación.json).", "",
             f"La [auditoría](auditoría.json) verificó {sum(counts.values())} registros y seleccionó "
             f"{45*len(catalog)} muestras de {len(catalog)} casos. Se conservan todas las fases. "
             "Cada caso usa 15 rondas de una sola campaña y un mismo núcleo.", "",
             "## Medianas por operación", "",
             "Los tiempos se expresan en ns. Los cocientes dividen el tiempo de Nexo por el del comparador. "
             "Un valor mayor que 1 indica más tiempo en Nexo. En V3 y M4 se procesa un par, en IA una matriz "
             "de 256 filas y en LU-16 un lote de 16 cargas. Los otros casos miden una llamada completa.", "",
             "| Caso | CPU | Operaciones por muestra | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra | Control |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for key,c in catalog.items():
        item = selected[key]
        x = item["datos"]
        label = {8:"LU",9:"16",10:"SPD",11:"fila"}.get(c.op,"—")
        lines.append(row(key,item["núcleo"],item["operaciones"],*(number(x[k]["ns_op"]) for k in LIBS),
                         *(number(x["Nexo/"+k],3) for k in LIBS[1:]), label))
    lines += ["","Las comparaciones de sistemas incluyen las validaciones, reservas y liberaciones de cada API. "
              "Se presta el factor en LU-16. En LU y SPD se incluyen la copia, la factorización y una resolución. "
              "Cada vector solución se materializa, consume y libera dentro del reloj. Las copias de las cargas "
              "propias de la API y los controles de cada sustitución también están dentro del intervalo.","",
              "| Control | Nexo.Math | Eigen 3.4.0 | nalgebra 0.34.1 |","|---|---|---|",
              "| LU | Forma cuadrada, finitud, umbral, copia y producto escalado de la diagonal de U. | PartialPivLU propietario, presupone invertibilidad. | clone, LU parcial y Option al resolver. |",
              "| 16 | Longitud y finitud de cada carga, validación de cocientes. | solve materializado en VectorXd por carga. | LU::solve con Option y DVector por carga. |",
              "| SPD | Simetría exacta de ambos triángulos, finitud, positividad y copia. | LLT inferior propietario con info(). | clone, triángulo inferior y Cholesky::new con Option. |",
              "| fila | Forma, finitud, máximo, exponenciales, suma de Neumaier y normalización. | Mismos controles y suma por fila. | Mismos controles y suma por fila. |",
              "","## Productos y resoluciones","",
              "Los productos MM cuentan 2mkn operaciones de punto flotante. LU-16 divide el tiempo del lote entre 16.","",
              "| Caso | Unidad | Nexo | Eigen | nalgebra |","|---|---|---:|---:|---:|"]
    for key,c in catalog.items():
        if c.op not in (6,7,9):
            continue
        prop,unit = ("ns_resolución","ns por resolución") if c.op==9 else ("GFLOP_s","GFLOP/s")
        lines.append(row(key,unit,*(number(selected[key]["datos"][k][prop]) for k in LIBS)))
    lines += ["","## Dispersión y memoria","",
              "Cada celda contiene la MAD relativa en porcentaje, p90 en ns por operación y RSS máximo en KiB. "
              "El proceso incluye carga de datos y ejecución. El [informe de costes](costes.txt) verifica "
              "las reservas de los núcleos por separado. La [selección](selección.json) guarda también la "
              "mediana, la MAD y el p90 en ns por muestra.","",
              "| Caso | Nexo | Eigen | nalgebra |","|---|---:|---:|---:|"]
    for key,item in selected.items():
        cells = []
        for k in LIBS:
            x = item["datos"][k]
            cells.append(f"{number(100*x['MAD_rel'],3)} % · {number(x['p90_ns']/item['operaciones'])} · {x['RSS_KiB']}")
        lines.append(row(key,*cells))
    lines += ["","## Historial por caso","",
              "Se recalibra si una muestra dura menos de 100 ms. Una MAD relativa superior al 5 % requiere repetir "
              "la serie completa. Un segundo exceso deja esa campaña inconclusa para el caso. Se conserva cada "
              "registro y el caso pasa a una CPU distinta con muestras más largas. Los enlaces llevan a los CSV.",""]
    cells = [f"[{name}]({'' if name=='inicial' else name+'/'}muestras.csv)" for name in counts]
    lines += [row("Caso",*cells),row(*(["---"]*(1+len(counts))))]
    for name, groups in attempts.items():
        cells = [" → ".join(values) for values in groups]
        lines.append(row(name,*cells,*(["—"]*(len(counts)-len(cells)))))
    lines += ["","## Control de vectorización","",
              f"Se diagnosticaron {len(diagnostics)} casos con al menos un cociente superior a 2. "
              "Se muestra el tiempo de la variante de control dividido por el de la original, con siete "
              "pares tras el calentamiento. Las [opciones](diagnóstico/compilación.json) identifican la "
              "compilación y el [contraste](contraste.json) verifica la equivalencia numérica. "
              "El cambio de tiempo mide el efecto conjunto de cada variante. No se separan las contribuciones "
              "de la disposición, copias, validaciones o bloqueo por teselas.","",
              "| Caso | Nexo sin vectorización | Eigen sin SIMD ni vectorización | nalgebra con ruta base sin autovectorización |",
              "|---|---:|---:|---:|"]
    for name,items in diagnostics.items():
        lines.append(row(name,*(number(items[k]["control_sobre_normal"],3) for k in LIBS)))
    return "\n".join(lines)+"\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destino",type=Path,nargs="?")
    p.add_argument("--cpu",type=int,nargs="+",help="una a cinco CPU en orden de campaña")
    p.add_argument("--qr",action="store_true",help="ensayo adicional de QR")
    p.add_argument("--reanudar",action="store_true",help="continuar desde una selección inconclusa")
    p.add_argument("--auditar",action="store_true",help="comprobar los registros exportados")
    a = p.parse_args()
    if a.destino:
        root = a.destino.resolve()
        external(root)
    elif a.auditar:
        root = qr.HERE if a.qr else HERE
    else:
        p.error("indica un directorio de salida externo")
    before = preflight()
    if a.auditar:
        audit(root/"resultados",a.qr)
    else:
        available = sorted(os.sched_getaffinity(0))
        default = available if a.qr else available[1:4]+available[:1]+available[4:]
        cpus = a.cpu or default[:len(PHASES)]
        check(len(set(cpus))==len(cpus)<=len(PHASES) and set(cpus)<=set(available),"afinidad")
        measure(root,cpus,a.qr,a.reanudar)
    unchanged(before)


if __name__=="__main__":
    main()
