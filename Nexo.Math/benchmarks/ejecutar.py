#!/usr/bin/env python3
"""Una orden para el ensayo principal, una campaña independiente si hay ruido y diagnósticos."""
import argparse
import json
import os
from pathlib import Path

from medir import (Campaign, HERE, LIBS, MINIMUM_MS, RETRY_MS, build, build_inputs, cases,
                   check, digest, external, preflight, save, unchanged, validate)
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
    # Misma calibración con una duración mayor y otra afinidad.
    def __init__(self, root, cpu, manifest, validation, factor):
        super().__init__(root, cpu, manifest, validation)
        self.factor = factor

    def calibrate(self, c, minimum):
        return super().calibrate(c, self.factor*minimum)


def confirm(root, cpu, manifest, valid, pending, name, factor):
    folder = root / name
    folder.mkdir(exist_ok=False)
    for file in [*root.glob("entrada-*.bin"), root / "rss", *(root / lib for lib in LIBS)]:
        os.link(file, folder / file.name)
    trial = Confirmation(folder, cpu, manifest, valid, factor)
    settings = dict(núcleo=cpu, objetivo_inicial_ms=factor*MINIMUM_MS, objetivo_tras_ruido_ms=factor*RETRY_MS,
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


def finish(root, alternate, reserve):
    manifest = read(root, "entradas.json")
    meta = read(root,"entorno.json")
    valid = read(root, "validación.json")
    series = read(root, "resumen.json")
    primary = meta["núcleo"]
    for lib in LIBS:
        check(digest((root/lib).read_bytes()) == meta["ejecutables"][lib], "binario modificado")
    for name, expected in meta["fuentes"].items():
        check(digest((HERE/name).read_bytes()) == expected, f"cambió el fuente {name}")
    final = {c.name:dict(campaña="inicial", núcleo=primary, **series[c.name][-1]) for c in cases()}
    used = {primary}
    for name, cpu, factor in (("confirmación", alternate, 3.5), ("ampliación", reserve, 7.0)):
        pending = [c for c in cases() if final[c.name]["estado"] != "verificado"]
        if not pending or cpu is None:
            break
        check(cpu not in used, "se requiere otro núcleo para una condición independiente")
        used.add(cpu)
        print(name, cpu, [c.name for c in pending], flush=True)
        extra = confirm(root, cpu, manifest, valid, pending, name, factor)
        for c in pending:
            final[c.name] = dict(campaña=name, núcleo=cpu, **extra[c.name][-1])
    save(root/"selección.json", final)
    for c in cases():
        check(final[c.name]["estado"] == "verificado", f"caso inconcluso {c.name}")
    diagnostics(root, primary, final, manifest, valid)


def main():
    available = sorted(os.sched_getaffinity(0))
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    p.add_argument("--cpu", type=int, default=available[min(1,len(available)-1)])
    p.add_argument("--alterno", type=int)
    p.add_argument("--reserva", type=int)
    p.add_argument("--continuar", action="store_true", help="usar una serie inicial completa de medir.py")
    args = p.parse_args()
    root = args.destino.resolve()
    external(root)
    snapshot = preflight()
    used = set()
    for attr in ("cpu", "alterno", "reserva"):
        cpu = getattr(args, attr)
        if cpu is None:
            cpu = next((v for v in available[1:]+available[:1] if v not in used), None)
            setattr(args, attr, cpu)
        if cpu is not None:
            check(cpu in available and cpu not in used, "afinidad no disponible")
            used.add(cpu)
    if not args.continuar:
        launch(root, args.cpu)
    finish(root, args.alterno, args.reserva)
    report(root, root / "resultados")
    unchanged(snapshot)
    print("Informe", root / "resultados/informe.md")


if __name__ == "__main__":
    main()
