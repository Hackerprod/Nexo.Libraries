"""Inyectar un lote imposible directamente en Replay sin alterar sus otros controles."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

from piloto import SCHEDULE, load
from simulador import Oracle, Time, series, init, execute, replay
import inventory
import block_trace


def inject(source,jobs,stage):
    row = deepcopy(source)
    ceiling = 300000000000 if stage=="arena" else 90000000000
    target = next(e for e in row["events"] if e["stage"]==stage and e["op"] in ("response","program"))
    if stage=="calibration":
        # Un primer lote por encima del objetivo se recalibra a una sola repetición.
        # Ajustar los controles posteriores, sin introducir fallos de conteo.
        assert target["side"]=="old"
        controls = jobs[row["spec"]["case"]].expected
        for e in row["events"]:
            if e["op"]=="response" and e["side"]=="old" and e["epoch"]>=0:
                e["value"]=[1,e["value"][1],*controls]
    point = target["end_ns"]
    extra = ceiling+1-(target["mono_end_ns"]-target["mono_start_ns"])
    target["end_ns"] += extra
    target["mono_end_ns"] += extra
    for e in row["events"]:
        if e["start_ns"]>point:
            for field in ("start_ns","end_ns","mono_start_ns","mono_end_ns"):
                e[field] += extra
    row["end_ns"] += extra
    if stage=="arena":
        value = target["value"]
        value["ns"] = ceiling+1
        value["mib_s"] = value["input_bytes"]*value["runs"]/(value["ns"]*1e-9*2**20)
        value["mib_s_13"] = 13*value["mib_s"]
    else:
        target["value"][1] = ceiling+1
    return row


def main(data):
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    jobs = inventory.read(data)
    plan = load(SCHEDULE/"manifest.json")
    accepted = []
    for stage in ("calibration","warmup","sample","memory","arena"):
        kind = "memory" if stage=="memory" else "time"
        case = "arena.log" if stage=="arena" else "compile.errors"
        control = deepcopy(next(t for t in plan["items"] if t["kind"]==kind and t["spec"]["case"]==case))
        control["spec"]["n"] = 10
        control["sizes"] = [1]*10
        control["capacity"] = 1
        model = series([control])
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)/"test"
            init(folder,model)
            execute(folder,model,Oracle(folder,jobs,Time()))
            state,(valid,) = replay(folder,model,jobs)
            assert state["cursor"]==1
            changed = inject(valid.row,jobs,stage)
            try:
                block_trace.Replay(changed,jobs).verify()
            except (AssertionError,ValueError,TimeoutError):
                continue
            accepted.append(stage)
    print(json.dumps(dict(control_cases=5,replay_accepted=accepted),indent=2))
    assert not accepted, "El verificador aceptó muestras internas por encima del plazo"


if __name__=="__main__":
    main(Path(sys.argv[1]))
