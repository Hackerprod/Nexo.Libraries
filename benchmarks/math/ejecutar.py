#!/usr/bin/env python3
"""Una orden para el ensayo principal, una campaña independiente si hay ruido y diagnósticos."""
import argparse
import json
import os
from pathlib import Path

from medir import Campaign, LIBS, build, build_inputs, cases, check, digest, save, validate
from diagnostico import diagnostics
from informe import layout, report


def read(root, name):
    return json.loads((root / name).read_text())


def cpu_counters():
    fields = ("user","nice","system","idle","iowait","irq","softirq","steal","guest","guest_nice")
    return {row.split()[0]:dict(zip(fields, map(int,row.split()[1:])))
            for row in Path("/proc/stat").read_text().splitlines() if row.startswith("cpu")}


def launch(root, cpu):
    root.mkdir(parents=True, exist_ok=True)
    check(not any(root.iterdir()), "elige un directorio vacío")
    manifest = build_inputs(root)
    build(root, cpu)
    validation = validate(root, cpu, manifest)
    layout(root, cpu)
    campaign = Campaign(root, cpu, manifest, validation)
    try:
        for c in cases():
            campaign.case(c)
    finally:
        campaign.log.close()


class Confirmation(Campaign):
    # Nueva condición registrada. Muestras 3,5 veces más largas y afinidad cambiada.
    def calibrate(self, c, minimum):
        return super().calibrate(c, 3.5*minimum)


def confirm(root, cpu, manifest, valid, pending, name):
    folder = root / name
    folder.mkdir(exist_ok=False)
    for file in [*root.glob("entrada-*.bin"), root / "rss", *(root / lib for lib in LIBS)]:
        os.link(file, folder / file.name)
    trial = Confirmation(folder, cpu, manifest, valid)
    settings = dict(núcleo=cpu, objetivo_inicial_ms=490, objetivo_tras_ruido_ms=770,
                    inicio=cpu_counters(), casos=[c.name for c in pending])
    save(folder / "condiciones.json", settings)
    try:
        for c in pending:
            trial.case(c)
            settings[c.name] = cpu_counters()
            save(folder / "condiciones.json", settings)
    finally:
        trial.log.close()
    return trial.result


def finish(root, alternate):
    manifest = read(root, "entradas.json")
    meta = read(root,"entorno.json")
    valid = read(root, "validación.json")
    series = read(root, "resumen.json")
    primary = meta["núcleo"]
    for lib in LIBS:
        check(digest((root/lib).read_bytes()) == meta["ejecutables"][lib], "binario modificado")
    final = {}
    pending = []
    for c in cases():
        entry = series[c.name][-1]
        if entry["estado"] == "verificado":
            final[c.name] = dict(campaña="inicial", núcleo=primary, **entry)
        else:
            pending.append(c)
    if pending:
        check(alternate != primary, "la confirmación requiere otro núcleo")
        print("Confirmación independiente", alternate, [c.name for c in pending], flush=True)
        second = confirm(root, alternate, manifest, valid, pending, "confirmación")
        for c in pending:
            final[c.name] = dict(campaña="confirmación", núcleo=alternate, **second[c.name][-1])
    save(root/"selección.json", final)
    for c in cases():
        check(final[c.name]["estado"] == "verificado", f"caso inconcluso {c.name}")
    diagnostics(root, primary, final, manifest, valid)


def main():
    available = sorted(os.sched_getaffinity(0))
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    p.add_argument("--cpu", type=int, default=available[-1])
    p.add_argument("--alterno", type=int, default=available[-2] if len(available) > 1 else available[0])
    p.add_argument("--continuar", action="store_true", help="usar una serie inicial completa de medir.py")
    args = p.parse_args()
    root = args.destino.resolve()
    check(args.cpu in available and args.alterno in available, "afinidad no disponible")
    if not args.continuar:
        launch(root, args.cpu)
    finish(root, args.alterno)
    report(root, root / "resultados")
    print("Informe", root / "resultados/informe.md")


if __name__ == "__main__":
    main()
