#!/usr/bin/env python3
"""Compara QR con pivoteo y una carga, y contrasta la optimización de los reflectores."""
import argparse
import csv
import os
from pathlib import Path
import platform
import shutil
import statistics as stats
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from medir import (Campaign, CPP_FLAGS, LIBRARY, LIBS, NEXO, NEXO_REV, RUST, THREADS,
                   check, digest, external, hash_tree, invoke, preflight, save, serial_sum, unchanged,
                   version)
from ejecutar import confirm
from auditar import check_inputs, control, read, rows, series, sha, tools
from datos import Case, EPS, SEED
import numpy as np
import scipy
import scipy.linalg as la

AUX = ["Nexo", "Ampliada", "SinVectorizar"]
ALL = LIBS + AUX[1:]
FILES = ("nexo/qr.n", "qr/qr.cpp", "qr/qr.rs", "qr/comparar.py", "rust/Cargo.toml", "rss.c",
         "medir.py", "datos.py", "ejecutar.py", "auditar.py", "../pruebas/distribucion.py",
         "../pruebas/corpus/main.n", "../pruebas/verificar.py", "../pruebas/qr.py", "../pruebas/fronteras.py",
         "../pruebas/colas.py")


class Square(Case):
    def args(self, path, reps):
        return list(map(str, [path, self.m, reps]))


CASES = [Square(f"QR-{n}", 31+i, 21, n, n, 1) for i, n in enumerate((16, 48, 96))]


def locked(directory):
    return tomllib.loads((directory/"nexo.lock").read_text())["package"][0]["checksum"]


def build(root, cpu):
    check((np.__version__, scipy.__version__) == ("2.3.5","1.17.0"), "versiones de Python")
    check(version("nexo") == "nexo 0.9.0", "versión de Nexo")
    include = Path(os.environ.get("EIGEN_INCLUDE_DIR", "/usr/include/eigen3")).resolve()
    check((include/"Eigen/Core").is_file(), "indica EIGEN_INCLUDE_DIR")
    commands = []

    def call(cwd, *cmd, output=None):
        args = list(map(str,cmd))
        printed = " ".join(args).replace(str(root),"$OUT").replace(str(include),"$EIGEN_INCLUDE_DIR")
        work = ("$OUT/"+str(cwd.relative_to(root))) if cwd.is_relative_to(root) else str(cwd.relative_to(LIBRARY))
        commands.append([work,printed])
        if output:
            (root/output).write_bytes(subprocess.check_output(args,cwd=cwd))
        else:
            subprocess.run(args,cwd=cwd,check=True)

    call(NEXO,"nexo","check","qr.n","--costs",output="costes.txt")
    call(NEXO,"nexo","build","--no-hot","qr.n","--emit-c","-o",root/"nexo.c")
    call(NEXO,"nexo","build","--no-hot","qr.n","--cc","gcc","-o",root/"Nexo")
    call(HERE,"g++",*CPP_FLAGS,"-I",include,"qr.cpp","-o",root/"Eigen")
    call(HERE.parent,"gcc","-O2","rss.c","-o",root/"rss")
    rust = root/"rust"
    (rust/"src").mkdir(parents=True)
    for name in ("Cargo.toml","Cargo.lock"):
        shutil.copy2(RUST/name,rust/name)
    shutil.copy2(HERE/"qr.rs",rust/"src/main.rs")
    os.environ["CARGO_TARGET_DIR"] = str(root/"cargo")
    call(rust,"cargo","build","--release","--locked")
    shutil.copy2(root/"cargo/release/comparador",root/"nalgebra")

    # Solo cambia la elección entre el reflector directo y el ampliado.
    precise = root/"control/Nexo.Math"
    shutil.copytree(LIBRARY,precise,ignore=shutil.ignore_patterns("__pycache__"))
    factor = precise/"dense/factor.n"
    text = factor.read_text()
    guard = "    if Direct(a, head, k, edit y) {\n        return;\n    }\n"
    check(text.count(guard) == 1, "cambió el selector del reflector")
    factor.write_text(text.replace(guard,""))
    for project in ("ejemplos","pruebas/contratos","pruebas/corpus","benchmarks/nexo"):
        call(precise,"nexo","lock",project)
    preflight(precise)
    variant = precise/"benchmarks/nexo"
    call(variant,"nexo","build","--no-hot","qr.n","--cc","gcc","-o",root/"Ampliada")
    call(variant,"nexo","build","--no-hot","qr.n","--emit-c","-o",root/"ampliada.c")

    source = (root/"nexo.c").read_text()
    directive = '#pragma GCC optimize("tree-vectorize","vect-cost-model=dynamic")'
    check(source.count(directive) == 1, "directiva del C emitido")
    (root/"control.c").write_text(source.replace(directive,""))
    call(root,"gcc","-std=gnu11","-w","-fno-strict-aliasing","-ffp-contract=off","-O3","-DNDEBUG",
         "-fno-tree-vectorize","control.c","-pthread","-lm","-ldl","-o","SinVectorizar")
    for package, program in ((LIBRARY,"Nexo"),(precise,"Ampliada")):
        call(package/"pruebas/corpus","nexo","build","--no-hot","--cc","gcc",
             "-o",root/("oráculo-"+program))
    info = Path("/proc/cpuinfo").read_text().splitlines()
    meta = dict(cpu=next(s.split(":",1)[1].strip() for s in info if s.startswith("model name")),
                núcleo=cpu, afinidad=sorted(os.sched_getaffinity(0)),
                sistema=platform.freedesktop_os_release()["PRETTY_NAME"], kernel=platform.release(),
                arquitectura=platform.machine(), hilos=THREADS, compilación=commands,
                gcc=version("gcc"), gxx=version("g++"), rust=version("rustc"), cargo=version("cargo"),
                python=platform.python_version(), scipy=scipy.__version__, numpy=np.__version__,
                nexo=version("nexo"), revisión_Nexo_requerida=NEXO_REV,
                nexo_sha256=sha(Path(shutil.which("nexo"))),
                compiladores_sha256={p:sha(Path(shutil.which(p))) for p in ("gcc","g++","rustc","cargo")},
                C_sha256={name:sha(root/name) for name in ("nexo.c","ampliada.c","control.c")},
                nexomath_lock=locked(NEXO), ampliada_lock=locked(variant), selector_retirado=guard,
                factor_ampliado_sha256=sha(factor), eigen="3.4.0", eigen_headers=hash_tree(include/"Eigen"),
                nalgebra="0.34.1", cargo_lock=sha(rust/"Cargo.lock"),
                ejecutables={name:sha(root/name) for name in ALL+["oráculo-Nexo","oráculo-Ampliada"]},
                fuentes={name:sha(HERE.parent/name) for name in FILES})
    meta["herramientas_Rust"] = tools(meta)
    save(root/"entorno.json",meta)
    return meta


def banks(c):
    rng = np.random.Generator(np.random.PCG64(SEED+c.id))
    for _ in range(2):
        a = rng.integers(-1024,1025,size=(c.m,c.m))/1024
        a += np.diag(1.+np.sum(abs(a),axis=1))
        x = rng.integers(-1024,1025,size=c.m)/1024
        # Tanto la matriz como la solución y la carga son diádicas exactas.
        b = a @ x
        yield a,b,x


def prepare(root):
    manifest = {}
    for c in CASES:
        blob = b"".join(v.astype("<f8").tobytes() for a,b,_ in banks(c) for v in (a,b))
        path = root/c.filename
        path.write_bytes(blob)
        manifest[c.name] = dict(archivo=c.filename, id=c.id, semilla=SEED+c.id, sha256=digest(blob),
                                orden=c.m, bancos=2, disposición="A por filas seguida de b, F64 little endian")
    save(root/"entradas.json",manifest)
    return manifest


def validate(root, cpu, manifest):
    result = {}
    for c in CASES:
        expected = list(banks(c))
        cond = max(float(np.linalg.cond(a)) for a,b,x in expected)
        limit = 128*c.m*EPS
        check(cond <= 1000, "condición")
        for a,b,x in expected:
            check(not np.array_equal(a,a.T), "disposición")
            check(np.max(abs(la.solve(a,b)-x)) <= limit*cond, "solución analítica contra SciPy")
        result[c.name] = {}
        for program in ALL:
            raw,_ = invoke(root,cpu,c,program,0,manifest)
            values = np.array(raw.split(),dtype="<u8").view("<f8").reshape((2,c.m))
            errors = []
            residuals = []
            for y,(a,b,x) in zip(values,expected):
                errors.append(float(np.linalg.norm(x-y,ord=np.inf)/np.linalg.norm(x,ord=np.inf)))
                size = np.linalg.norm(a,np.inf)*np.linalg.norm(y,np.inf)+np.linalg.norm(b,np.inf)
                residuals.append(float(np.linalg.norm(a@y-b,np.inf)/size))
            check(max(errors) <= limit*cond and max(residuals) <= limit, f"exactitud {c.name} {program}")
            result[c.name][program] = dict(sha256=digest(raw), sumas=[serial_sum(y) for y in values],
                                           condición=cond, error=max(errors), residuo=max(residuals))
    save(root/"validación.json",result)
    return result


def regressions(root):
    import qr
    import verificar
    corpus = list(qr.cases(verificar.Case)) + list(qr.sample(verificar.Case))
    source = root/"regresiones.bin"
    source.write_bytes(b"".join(c.pack() for c in corpus))
    result = dict(casos=len(corpus), entrada=sha(source), salidas={})
    for program in ("Nexo","Ampliada"):
        path = root/(program+".txt")
        with path.open("wb") as stream:
            subprocess.run([root/("oráculo-"+program),source],stdout=stream,check=True)
        verdict = verificar.compare(corpus,path)
        result["salidas"][program] = dict(estado="verificado",sha256=sha(path),peores=verdict.worst)
    save(root/"regresiones.json",result)
    return result


def auxiliary(root, selected, manifest, valid):
    folder = root/"diagnóstico"
    folder.mkdir()
    final = {}
    with (folder/"muestras.csv").open("w",newline="") as stream:
        writer = csv.writer(stream,lineterminator="\n")
        writer.writerow(["caso","núcleo","programa","ronda","repeticiones","ns","control","RSS_KiB"])
        for c in CASES:
            cpu = selected[c.name]["núcleo"]
            counts = {p:2 for p in AUX}
            data = {p:[] for p in AUX}
            for i in range(-1,8):
                order = AUX[i%3:]+AUX[:i%3]
                for program in order:
                    reps = counts[program]
                    raw,rss = invoke(root,cpu,c,program,reps,manifest)
                    elapsed,total = map(int,raw.split())
                    sums = valid[c.name][program]["sumas"]
                    expected = serial_sum(sums[j%2] for j in range(reps))
                    check(total == int(np.float64(expected).view(np.uint64)), "control de QR")
                    writer.writerow([c.name,cpu,program,i,reps,elapsed,total,rss])
                    if i == -1:
                        counts[program] = max(2, 2*round(100e6/elapsed))
                    if i > 0:
                        data[program].append(elapsed/reps)
            final[c.name] = {p:stats.median(data[p]) for p in AUX}
            print("diagnóstico",c.name,final[c.name],flush=True)
    save(folder/"resumen.json",final)


def audit(folder):
    selected = read(folder/"selección.json")
    valid = read(folder/"validación.json")
    meta = read(folder/"entorno.json")
    check_inputs(meta)
    accepted = set()
    counts = {}
    catalog = {c.name:c for c in CASES}
    for label in ("inicial","confirmación","ampliación"):
        stage = folder if label == "inicial" else folder/label
        if not stage.exists():
            continue
        cpu = meta["núcleo"] if label == "inicial" else read(stage/"condiciones.json")["núcleo"]
        counts[label] = series(stage,catalog,valid,selected,label,cpu,accepted)
    check(accepted == set(catalog), "faltan series válidas")
    aux = rows(folder/"diagnóstico")
    check(len(aux) == 27*len(CASES), "registros auxiliares")
    summary = read(folder/"diagnóstico/resumen.json")
    sums = {}
    for c in CASES:
        item = selected[c.name]
        times = item["datos"]
        stage = folder if item["campaña"] == "inicial" else folder/item["campaña"]
        records = [r for r in rows(stage) if r["caso"] == c.name and r["fase"] == "serie"
                   and int(r["intento"]) == len(read(stage/"resumen.json")[c.name])]
        for program in LIBS:
            group = [r for r in records if r["programa"] == program]
            nanos = [int(r["ns"]) for r in group]
            check(times[program]["ns_op"] == stats.median(nanos)/item["repeticiones"]
                  and times[program]["p90_ns"] == float(np.percentile(nanos,90))
                  and times[program]["RSS_KiB"] == max(int(r["RSS_KiB"]) for r in group),
                  "tiempo y RSS de QR")
            if program != "Nexo":
                check(times["Nexo/"+program] == times["Nexo"]["mediana_ns"]/times[program]["mediana_ns"],
                      "cociente de QR")
        pairs = [r for r in aux if r["caso"] == c.name]
        for j,row in enumerate(pairs):
            i = j//3-1
            check(int(row["núcleo"]) == item["núcleo"] and int(row["ronda"]) == i
                  and row["programa"] == AUX[(i+j%3)%3], "rotación auxiliar")
            control(row,valid,sums)
        for program in AUX:
            group = [r for r in pairs if r["programa"] == program and int(r["ronda"]) > 0]
            check(len(group) == 7 and len({r["repeticiones"] for r in group}) == 1, "pares de control")
            median = stats.median(int(r["ns"])/int(r["repeticiones"]) for r in group)
            check(summary[c.name][program] == median, "mediana de control")
    regress = read(folder/"regresiones.json")
    check(all(s["estado"] == "verificado" for s in regress["salidas"].values()), "regresiones")
    return dict(estado="verificado",registros=counts,seleccionados=45*len(CASES),
                auxiliares=len(aux),casos_numéricos=regress["casos"])


def package(root):
    report = root/"resultados"
    report.mkdir()
    files = ["entradas.json","entorno.json","resumen.json","selección.json","validación.json","costes.txt",
             "muestras.csv","diagnóstico/muestras.csv","diagnóstico/resumen.json","regresiones.json"]
    for label in ("confirmación","ampliación"):
        if (root/label).exists():
            files.extend(f"{label}/{f}" for f in ("resumen.json","condiciones.json","muestras.csv"))
    for name in files:
        file = report/name
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text((root/name).read_text().rstrip()+"\n")
    result = audit(report)
    save(report/"auditoría.json",result)
    print("Auditoría QR",result)


def run(root, cpus, only, compare):
    external(root)
    root.mkdir(exist_ok=True,parents=True)
    check(not any(root.iterdir()), "elige un directorio vacío")
    before = preflight()
    cpu = cpus[0]
    meta = build(root,cpu)
    manifest = prepare(root)
    valid = validate(root,cpu,manifest)
    regression = regressions(root)
    print(regression["casos"],"casos de QR por variante verificados",flush=True)
    if compare:
        ref = HERE/"resultados"
        old = read(ref/"entorno.json")
        for k in ("C_sha256","ejecutables","fuentes","nexomath_lock","ampliada_lock","factor_ampliado_sha256"):
            check(old[k] == meta[k], "cambió "+k)
        for name in ("validación","entradas","regresiones"):
            check(read(ref/(name+".json")) == read(root/(name+".json")), name)
        print("Coinciden fuentes, entradas, salidas, tres archivos C y siete ejecutables")
    if only:
        unchanged(before)
        return
    campaign = Campaign(root,cpu,manifest,valid)
    try:
        for c in CASES:
            campaign.case(c)
    finally:
        campaign.log.close()
    selected = {name:dict(campaña="inicial",núcleo=cpu,**group[-1]) for name,group in campaign.result.items()}
    for other,label,factor in zip(cpus[1:],("confirmación","ampliación"),(3.5,7.)):
        pending = [c for c in CASES if selected[c.name]["estado"] != "verificado"]
        if not pending:
            break
        repeated = confirm(root,other,manifest,valid,pending,label,factor)
        for name,group in repeated.items():
            selected[name] = dict(campaña=label,núcleo=other,**group[-1])
    save(root/"selección.json",selected)
    check(all(v["estado"] == "verificado" for v in selected.values()), "quedan series inconclusas")
    auxiliary(root,selected,manifest,valid)
    package(root)
    unchanged(before)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino",type=Path,nargs="?")
    parser.add_argument("--cpu",type=int,nargs="+",help="núcleos por orden de ensayo")
    parser.add_argument("--solo-validar",action="store_true")
    parser.add_argument("--contrastar",action="store_true",help="comparar las huellas con las entregadas")
    parser.add_argument("--auditar",action="store_true",help="recalcular controles y estadísticas del informe")
    args = parser.parse_args()
    if args.auditar:
        path = args.destino or HERE/"resultados"
        before = preflight()
        result = audit(path)
        check(read(path/"auditoría.json") == result, "auditoría distinta")
        unchanged(before)
        print(result)
    else:
        if not args.destino:
            parser.error("indica un directorio de trabajo externo")
        cpus = args.cpu or sorted(os.sched_getaffinity(0))[:3]
        check(len(set(cpus)) == len(cpus) <= 3 and set(cpus) <= os.sched_getaffinity(0), "afinidad")
        run(args.destino.resolve(),cpus,args.solo_validar,args.contrastar)
