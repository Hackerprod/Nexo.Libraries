"""Releer la identidad de D y demostrar que la preparación no abrió ninguna ventana."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("bench/migration").resolve()))
import block_log
import blockctl


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(work):
    root = Path("docs/evidencia-migracion")
    pilot = root / "compiladores"
    old_plan = root / "controlador-confirmacion"
    new_plan = root / "controlador-confirmacion-plazos"
    folder = work / "confirmation"
    old, new = [blockctl.load(p / "manifest.json") for p in (old_plan, new_plan)]
    old_tools, new_tools = [p["tools"]["migration"] for p in (old, new)]
    differs = sorted(k for k in set(old_tools) | set(new_tools) if old_tools.get(k) != new_tools.get(k))
    assert differs == ["block_run.py", "block_trace.py", "check_blocks.py", "check_deadlines.py"]
    clone = deepcopy(new)
    clone["tools"]["migration"] = old_tools
    assert clone == old
    assert digest(pilot / "sha256.json") == new["pilot"] == "c994fb5097ae3325a56a32879d06af1ed4b0caf070059e72cb5af52b82f930f3"
    assert digest(new_plan / "sha256.json") == "206742fe72c16f70c285204b0589618f2a25be01f30f0df2a80943d870e5b50a"
    for name in ("calendar.tsv", "phases.csv"):
        assert (old_plan / name).read_bytes() == (new_plan / name).read_bytes()
    assert (new_plan / "manifest.json").read_bytes() == (folder / "schedule.json").read_bytes()
    info, jobs, schedule = blockctl.snapshot(pilot, new_plan, work, folder, None)
    assert info == blockctl.load(folder / "identity.json") and schedule == new
    assert len(jobs) == 243 and info["primary"] is None
    assert info["machine"]["cpu_mask"] == info["environment"]["available"] == [0, 1, 2, 3, 4]
    assert info["machine"]["cpu"] == info["environment"]["cpu"] == 3
    changes = blockctl.provenance(pilot, folder, info, jobs)
    assert changes == blockctl.load(folder / "binaries-changed.json")
    change, = changes
    assert (change["side"], change["file"], change["key"]) == ("new", "binaries.json", "bin/index")
    assert change["confirmation"] == digest(work / "new/bin/index")
    state = block_log.read(folder, schedule, 3, jobs)
    assert state["cursor"] == state["failures"] == state["head"]["count"] == 0
    assert not state["windows"] and not (folder / "attempts.jsonl").read_bytes()
    assert not (folder / "differences").exists() and not (folder / "STOP").exists()
    assert len(schedule["items"]) == 344 and len(schedule["slots"]) == 26
    return dict(pilot=info["pilot"], plan=info["plan"], calendar=schedule["calendar"],
                phases=digest(new_plan / "phases.csv"), changed_tools=differs,
                identity=digest(folder / "identity.json"), schedule=info["schedule"],
                inputs=info["inputs"], compilers=info["compiler"], changed_binaries=changes,
                cpu_mask=info["machine"]["cpu_mask"], measure_cpu=info["machine"]["cpu"],
                quota=info["environment"]["quota"], memory=info["environment"]["memory"],
                jobs=len(jobs), state=state, first_slot=schedule["slots"][0],
                first_job=schedule["items"][0]["spec"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    print(json.dumps(verify(Path(sys.argv[1]).resolve()), indent=2))
