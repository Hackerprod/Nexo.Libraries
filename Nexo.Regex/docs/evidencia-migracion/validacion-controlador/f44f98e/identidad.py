"""Prueba aislada de los controles de reanudación. No prepara ni ejecuta tramos reales."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from piloto import C, SCHEDULE, load
sys.path.insert(0,str(Path("bench/migration").resolve()))
import block_log
import blockctl
from sources import write
import verify_migration


def check(root, temp):
    folder = temp/"validation"
    # Solo se copian evidencias pequeñas. La serie formal conserva otro destino.
    verify_migration.collect(root,folder,())
    manifest = load(SCHEDULE/"manifest.json")
    write(folder/"schedule.json",manifest)
    normal,jobs,plan = blockctl.snapshot(C,SCHEDULE,root,folder,None)
    assert plan == manifest and len(jobs)==243
    assert normal["machine"]["cpu_mask"] == sorted(os.sched_getaffinity(0))
    write(folder/"identity.json",normal)
    block_log.initialize(folder)
    blockctl.inspect(C,SCHEDULE,root,folder,None)
    with redirect_stdout(io.StringIO()):
        state = blockctl.status(folder)
    assert state["cursor"] == 0 and not state["windows"]
    locked = False
    with blockctl.exclusive(folder):
        try:
            with blockctl.exclusive(folder):
                raise AssertionError("Dos propietarios del mismo directorio")
        except BlockingIOError:
            locked = True
    assert locked
    # La máscara activa se mantiene intacta. Se contrasta la identidad almacenada
    # con cambios de un único campo y se exige constancia independiente del rechazo.
    changes = [
        "compiler.old","compiler.new","machine.boot","machine.cpu_mask","machine.commands.gcc",
        "machine.build","machine.response_timeout","machine.arena_timeout","machine.python",
        "machine.clock","machine.elapsed_clock","machine.measured_clock","environment.quota",
        "environment.memory","environment.platform","environment.model","environment.cpu",
        "environment.python","environment.re2","environment.pcre2","environment.versions.old.binary",
        "storage.new.plain","schedule","tools.controller","inputs","plan","pilot",
    ]
    def bad(path):
        expected = deepcopy(normal)
        keys = path.split(".")
        data = expected
        for k in keys[:-1]:
            data = data[k]
        assert keys[-1] in data
        data[keys[-1]] = "changed"
        write(folder/"identity.json",expected)
        try:
            blockctl.inspect(C,SCHEDULE,root,folder,None)
        except ValueError:
            return
        raise AssertionError(path)
    # El cálculo del estado activo se ejercita realmente al principio y al final.
    # Se reutiliza la misma lectura en las inyecciones entre ambos momentos.
    with patch.object(blockctl,"snapshot",return_value=(normal,jobs,plan)):
        for key in changes:
            bad(key)
    write(folder/"identity.json",normal)
    differences = folder/"differences"
    assert len(list(differences.glob("*.json"))) == len(changes)
    blockctl.inspect(C,SCHEDULE,root,folder,None)
    try:
        with patch.object(blockctl.block_run,"Backend",side_effect=RuntimeError("No se permite abrir trabajadores")):
            blockctl.run(C,SCHEDULE,root,folder,None,1)
    except AssertionError:
        pass
    else:
        raise AssertionError("El historial de diferencias no impidió reanudar")
    assert not (folder/"attempts.jsonl").read_bytes()
    stored = folder/"old/controls.csv"
    original = stored.read_bytes()
    stored.write_bytes(original + b"\n")
    try:
        blockctl.inspect(C,SCHEDULE,root,folder,None)
    except AssertionError:
        pass
    else:
        raise AssertionError("Se aceptó una alteración del control")
    assert len(list(differences.glob("*.json"))) == len(changes)+1
    return dict(locked=locked,fields=changes,recorded=len(changes)+1,altered_evidence_rejected=True,
                diagnostic_only=True,started=0)


def main():
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    p = argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    work = p.parse_args().root.resolve()
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(check(work,Path(temp)),sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
