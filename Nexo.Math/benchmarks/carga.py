"""Resume las condiciones de las dos campañas a partir de sus registros de carga."""
from collections import defaultdict
import csv
from datetime import datetime
import json
from pathlib import Path
from statistics import median


def read(file):
    return json.loads(file.read_bytes())


def count(record, name):
    data = dict(line.split() for line in record["cpu.stat"].splitlines())
    return int(data[name])


def measure(name, folder, phase):
    summary = read(folder/"resumen.json")
    meta = read(folder/("entorno.json" if phase == "inicial" else "condiciones.json"))
    cpu = meta["núcleo"]
    attempts = [record for trials in summary.values() for record in trials]
    start = attempts[0]["inicio"]["hora_UTC"]
    stop = attempts[-1]["fin"]["hora_UTC"]
    load = [r[key]["carga"][0] for r in attempts for key in ("inicio", "fin")]
    quotas = {r[key]["cpu.max"] for r in attempts for key in ("inicio", "fin")}
    if len(quotas) != 1:
        raise RuntimeError("Cambió la cuota de CPU")
    successes = sum(r["estado"] == "verificado" for r in attempts)
    short = sum(r["estado"] == "recalibrar" for r in attempts)
    noisy = sum(r["estado"] in ("repetir por dispersión", "inconcluso") for r in attempts)
    if successes + short + noisy != len(attempts):
        raise RuntimeError("Intentos sin clasificar")
    ticks_total, steal, throttled = 0, 0, 0
    previous = start
    for trial in attempts:
        a, b = trial["inicio"], trial["fin"]
        if not previous <= a["hora_UTC"] <= b["hora_UTC"]:
            raise RuntimeError("Registros de carga fuera de orden")
        previous = b["hora_UTC"]
        throttled += count(b, "nr_throttled") - count(a, "nr_throttled")
        for field, end in b["ticks_CPU"].items():
            ticks = end - a["ticks_CPU"][field]
            if field not in ("guest", "guest_nice"):
                ticks_total += ticks
            if field == "steal":
                steal += ticks
    return dict(ensayo=name, campaña=phase, CPU=cpu, inicio=start, fin=stop, cuota=quotas.pop(),
                casos=len(summary), aceptados=successes, cortos=short, dispersos=noisy,
                carga=[min(load), max(load)], steal=steal/ticks_total, períodos_limitados=throttled)


def collect(main, qr):
    windows = []
    for name, root in (("Principal", main), ("QR", qr)):
        if not (root/"resumen.json").is_file():
            raise FileNotFoundError(root/"resumen.json")
        for phase in ("inicial", "confirmación", "ampliación", "confirmación-larga", "ampliación-larga"):
            folder = root if phase == "inicial" else root/phase
            if (folder/"resumen.json").exists():
                windows.append(measure(name, folder, phase))
    for i, x in enumerate(windows):
        for y in windows[:i]:
            if x["CPU"] != y["CPU"] or x["ensayo"] == y["ensayo"]:
                continue
            left = max(datetime.fromisoformat(w["inicio"]) for w in (x, y))
            right = min(datetime.fromisoformat(w["fin"]) for w in (x, y))
            if left <= right:
                raise RuntimeError("Intervalos de las dos campañas sobre la misma CPU")
    return windows


def diagnostics(folder):
    groups = defaultdict(list)
    with (folder/"diagnóstico/muestras.csv").open() as f:
        for row in csv.DictReader(f):
            if int(row["ronda"]) > 0:
                key = (row["caso"],row["programa"],row.get("variante"))
                groups[key].append(int(row["ns"])/int(row["repeticiones"]))
    deviations = {}
    for key, times in groups.items():
        if len(times) != 7:
            raise RuntimeError("Diagnóstico incompleto")
        center = median(times)
        label = " · ".join(part for part in key if part)
        deviations[label] = median(abs(t-center) for t in times)/center
    return dict(máximo=max(deviations.values()), mayores_del_5_por_ciento=sum(
        d > .05 for d in deviations.values()), grupos=len(groups), MAD_rel=deviations)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    main, qr = root/"resultados", root/"qr/resultados"
    table = dict(campañas=collect(main,qr), diagnósticos_cortos=dict(
        Principal=diagnostics(main), QR=diagnostics(qr)))
    print(json.dumps(table, indent=2, ensure_ascii=False))
