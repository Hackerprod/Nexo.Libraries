"""Conservar también intentos abortados, sin incorporarlos a las series válidas."""
import json
import os
from pathlib import Path
import re

from sources import sha, write


def failure(folder, root, entry, exc):
    message = str(exc).replace(str(root), "$ROOT")
    entry.update(status="failed", error=message, exception=type(exc).__name__)
    record = folder / ("error-" + str(entry["start_ns"]) + ".json")
    assert not record.exists()
    write(record, entry)
    with (folder / "failures.jsonl").open("a") as ledger:
        print(json.dumps({"file": record.name, "sha256": sha(record)}), file=ledger)
        ledger.flush()
        os.fsync(ledger.fileno())


def failures(folder, tasks):
    files = {f.name for f in folder.glob("error-*.json")}
    path = folder / "failures.jsonl"
    if not files and not path.exists():
        return []
    entries = []
    for line in path.read_text().splitlines():
        item = json.loads(line)
        name = item["file"]
        assert re.fullmatch(r"error-[0-9]+\.json", name)
        files.remove(name)
        record = folder / name
        assert sha(record) == item["sha256"]
        entry = json.loads(record.read_text())
        assert entry["status"] == "failed" and name == f"error-{entry['start_ns']}.json"
        assert entry["spec"] == tasks[entry["index"]] and entry["exception"]
        entries.append(entry)
    assert not files
    return entries
