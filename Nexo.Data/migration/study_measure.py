"""Atribución local antes de combinar cambios. Para las dos matrices completas véase matrix.py."""
import argparse
import csv
from functools import cache
import io
import os
from pathlib import Path

from common import (BASE, DEST, HERE, INPUT, ROOT, SEED, WORK, compiler, digest, files, fingerprint, git,
                    parse, read, require, same_record, save, scrub, setup, utc)
from corpus import audit
from matrix import EMPTY, THREADS, host, inventory, space, telemetry
from study_build import CASES, JOBS, OUT
from verify_results import compare_control, launch_row
import run

# No se combinan cambios en esta serie. La segunda matriz compara la selección completa.
CELLS = [
    ("direct", "C1", 1), ("direct", "C2", 1),
    ("writer", "C3", 1), ("sortby", "C3", 1),
    ("merge", "C2", 4), ("cli", "C2", 4),
    ("clock", "C2", 1), ("clock", "C2", 4),
    ("select", "short", 1), ("select", "long", 1),
    ("encode", "short", 1), ("encode", "long", 1),
    ("lookup", "narrow", 1), ("lookup", "wide", 1),
    ("layout", "aos", 1), ("layout", "soa", 1),
    ("compact", "23", 1), ("compact", "24", 1),
]
MICRO = {"layout", "lookup", "select", "encode"}
LAYOUT_ROWS = 65536
TARGET = LAYOUT_ROWS + sum(i % 101 - 50 for i in range(LAYOUT_ROWS))
DATA = JOBS / "fixtures"
LIMIT_NS = 100_000_000
CALIBRATION_NS = 220_000_000
BENCH = ["adapt.py", "fixtures.py", "launch.py", "run.py", "verify_results.py"]


def key(cell):
    return "-".join(map(str, cell))


def table(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode()


@cache
def fixtures(kind):
    """Las claves difieren en el byte final. Las comillas de cada clave se duplican al escribir."""
    length = "á" if kind == "short" else "á" * 96
    prefix = length + ',\n"'
    literal = prefix + "1"
    raw = table((prefix + str(i % 2), i) for i in range(8192))
    chosen = table((i,) for i in range(1,8192,2))
    return literal, {kind+".csv": raw, kind+".out": chosen}


def prepare():
    DATA.mkdir(exist_ok=True, parents=True)
    expected = {}
    for kind in ("short", "long"):
        _, content = fixtures(kind)
        for name, raw in content.items():
            path = DATA / name
            if not path.exists():
                path.write_bytes(raw)
            expected[name] = digest(raw)
    same_record(files(DATA, expected), expected, "CSV auxiliares")
    return expected


def tools():
    names = inventory()+["study_build.py", "study_guard.py", "guard.n.in", "study_measure.py", "study_verify.py"]
    names += ["studies/"+k+".diff" for k,v in CASES.items() if v]
    names += ["studies/"+k+".n.in" for k in ("compact","layout","operations","reserve")]
    return names


def identity():
    revision = os.environ["NEXO_DATA_STUDIES"]
    names = tools()
    scripts = files(HERE, names)
    same_record(scripts, {k:digest(git("show", f"{revision}:Nexo.Data/migration/{k}")) for k in names},
                "Herramientas de atribución")
    bench = files(ROOT/"bench",BENCH)
    same_record(bench, {k:digest(git("show", f"{BASE}:Nexo.Data/bench/{k}")) for k in BENCH},
                "Lanzador y dependencias")
    _, tool = compiler(DEST)
    for name in CASES:
        check = read(OUT / "checks" / (name+".json"))
        same_record(check["compiler"],tool,"Compilador")
        same_record(files(JOBS/name/"Nexo.Data", CASES[name]), check["after"], name)
        for exe in check["executables"].values():
            same_record(fingerprint([JOBS/name/exe["path"]]), {k:exe[k] for k in ("bytes","sha256")}, name)
    guard = ["base-guard.json","lookup-guard.json"]
    for name in ("base","lookup"):
        report = read(OUT/(name+"-guard.json"))
        same_record(report["executable"],fingerprint([JOBS/name/"guard/guard"]),"Prueba del plan")
        same_record(report["compiler"],tool,"Compilador del plan")
    data = "csv-"+str(SEED)
    info = audit(data)
    return dict(protocol=revision, scripts=scripts, bench=bench, compiler=tool, host=host(), large=info,
                fixtures=prepare(), guard=files(OUT,guard), checks=files(OUT / "checks", [k+".json" for k in CASES]))


def arguments(cell, side, count):
    tag, case, workers = cell
    project = "base" if side == "A" else tag
    if tag == "layout":
        return ("types","layout",["list" if side == "A" else case,str(count),str(LAYOUT_ROWS),str(TARGET)],
                [count,count*TARGET])
    if tag == "compact":
        return ("types","compact",["raw" if side == "A" else tag,case,"128"], [128,128*int(case)])
    if tag == "lookup":
        return project, "operations", [case,str(count)], [count,count*(10 if case == "narrow" else 1024)]
    if tag in ("select","encode"):
        literal, content = fixtures(case)
        src = "$WORK/studies/fixtures/"+case
        expected = src+(".out" if tag=="select" else ".csv")
        return project, "operations", [tag,str(count),src+".csv",expected,literal], [
            count,count*(4096 if tag=="select" else len(content[case+".csv"]))]
    return project, "bench", [case,f"$INPUT/csv-{SEED}/shards","$WORK/output",str(workers)], []


def command(cell, side, count, checks):
    if side == "control":
        return [EMPTY], []
    name, kind, args, expected = arguments(cell, side, count)
    path = checks[name]["executables"][kind]["path"]
    return ["$WORK/studies/"+name+"/"+path,*args], expected


def sample(cell, side, count, checks):
    tag, case, workers = cell
    commandline, expected = command(cell, side, count, checks)
    cmd = [arg.replace("$WORK/",str(WORK)+"/").replace("$INPUT/",str(INPUT)+"/") for arg in commandline]
    target = WORK / "output"
    target.unlink(missing_ok=True)
    binary = fingerprint([Path(cmd[0])])
    started = utc()
    row = run.launch(cmd, workers)
    launch_row(row, False, 0)
    require(not (WORK / "stdout.err").stat().st_size, "stderr inesperado")
    raw = (WORK / "stdout").read_bytes()
    if side == "control":
        require(not raw, "Salida de control")
    elif expected:
        values = list(map(int, raw.split()))
        same_record(values[:2],expected,"Comprobación del trabajo útil")
        row["result"] = values[:2]
        if tag == "compact":
            require(len(values)==2, values)
        else:
            require(len(values)==4 and 0<values[2]<=row["elapsed_ns"] and values[3]>0, values)
            row.update(ns=values[2], cpu_ticks=values[3])
    else:
        parsed = parse(raw)
        require(not set(parsed).intersection(row) and parsed["workers"]==workers and parsed["batch_rows"]==8192,
                parsed)
        row.update(parsed, output=run.same(target,INPUT/f"csv-{SEED}"/case))
        target.unlink()
    require(row["rss_kib"] < (1536 if case=="C3" else 256)*1024, "Límite de RSS")
    return dict(side=side, started=started, cmd=commandline, executable=binary, end=utc(), **row)


def calibrate(cell, checks, path, info):
    count = 1
    if cell[0] in MICRO:
        for _ in range(12):
            test = []
            for side in ("A","B"):
                row = sample(cell,side,count,checks)
                test.append(row["ns"])
                info["calibration"].append(row)
                save(path,info)
            shorter = min(test)
            if shorter >= CALIBRATION_NS:
                return count
            count = min(count*32, max(count*2,(count*CALIBRATION_NS + shorter-1)//shorter))
        raise RuntimeError(("No se alcanzó la duración",cell))
    return count


def conduct(cell, reverse, checks):
    folder = OUT / "series"
    attempts = sorted(folder.glob(key(cell)+".*.json"))
    for previous in attempts:
        old = read(previous)
        if old["state"] == "valid":
            print("Ya medida",key(cell),flush=True)
            return
        if old["state"] == "running":
            old.update(state="interrupted",error="Interrupción del lanzador")
            save(previous,old)
    tag, case, workers = cell
    for attempt in range(len(attempts)+1,4):
        path = folder / f"{key(cell)}.{attempt}.json"
        info = dict(state="running", variant=tag, case=case, workers=workers, attempt=attempt, reverse=reverse,
                    affinity=run.CPUS[:workers], threads={k:run.configured(workers)[k] for k in THREADS},
                    start=telemetry(), calibration=[], samples=[])
        save(path,info)
        try:
            count = info["count"] = calibrate(cell,checks,path,info)
            info["before"] = sample(cell,"control",count,checks)
            save(path,info)
            for turn in range(7):
                for side in ("AB" if bool(turn%2)!=reverse else "BA"):
                    row = sample(cell,side,count,checks)
                    info["samples"].append(dict(turn=turn,**row))
                    save(path,info)
                    if tag in MICRO:
                        require(row["ns"]>=LIMIT_NS, ("Lote demasiado corto",cell,row))
                print(key(cell),attempt,turn,utc(),flush=True)
            info["after"] = sample(cell,"control",count,checks)
            low, high = sorted(info[k]["rss_kib"] for k in ("before","after"))
            for row in info["samples"]:
                row["launch_dominated"] = row["rss_kib"]<=high+2048
            info.update(workspace_bytes=space(),end=telemetry())
            info["state"] = "valid" if low>0 and high<=24576 and high-low<=4096 else "unstable"
            if info["state"] == "valid":
                compare_control(info)
            save(path,info)
        except BaseException as error:
            info.update(state="interrupted",error=scrub(f"{type(error).__name__} {error}"[:1024]),end=telemetry())
            save(path,info)
            raise
        if info["state"] == "valid":
            return
    raise RuntimeError(("Controles inestables",cell))


def main():
    setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("--reverse",action="store_true")
    args = parser.parse_args()
    before = identity()
    require(len(run.CPUS)>=4,"Afinidad insuficiente")
    from study_verify import builds
    checks = builds(OUT,before)
    manifest = OUT / "manifest.json"
    if manifest.exists():
        same_record(read(manifest)["identity"],before,"Los ensayos se deben reanudar con los mismos insumos")
        require(read(manifest)["reverse"] == args.reverse,"No cambiar el orden")
    else:
        save(manifest,dict(start=telemetry(),identity=before,reverse=args.reverse,workspace_bytes=space()))
    for cell in CELLS:
        conduct(cell,args.reverse,checks)
    same_record(identity(),before,"Cambio durante las sondas")
    end = OUT / "end.json"
    if not end.exists():
        save(end,dict(end=telemetry(),identity=digest(manifest.read_bytes()),workspace_bytes=space()))


if __name__ == "__main__":
    main()
