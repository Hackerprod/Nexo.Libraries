"""Bitácora auxiliar de aperturas y cierres, independiente de las series y de failures.jsonl."""
import gzip
import json
import os
from pathlib import Path
import re
import time
import uuid

from block_trace import Replay
from contracts import load
import journal
import pairs
from sources import sha, write


def append(path, event, sync=True):
    with path.open("a") as stream:
        print(json.dumps(event, separators=(",", ":")), file=stream)
        stream.flush()
        if sync:
            os.fsync(stream.fileno())


def root_head(folder):
    return dict(count=0, previous=sha(folder / "identity.json"), cursor=0, windows=0)


def initialize(folder):
    (folder / "records").mkdir()
    (folder / "prefixes").mkdir()
    (folder / "attempts.jsonl").touch(exist_ok=False)
    write(folder / "head.json", root_head(folder))


def record(folder, i):
    return folder / "records" / f"{i:04d}.json.gz"


def prefix(folder, n):
    return folder / "prefixes" / f"{n:04d}.json"


def outcome(folder, row):
    if row["status"] == "failed":
        return folder / f"error-{row['start_ns']}.json"
    return record(folder, row["index"])


def part_digest(row, part):
    return pairs.seal(row["events"][part["start"]:part["stop"]])


class Log:
    def __init__(self, folder):
        self.folder = folder
        self.head = load(folder / "head.json")
        self.partial = folder / "current.part"

    def add(self, action, **fields):
        event = dict(seq=self.head["count"], previous=self.head["previous"], time_ns=time.time_ns(),
                     action=action, **fields)
        append(self.folder / "attempts.jsonl", event)
        self.head.update(count=event["seq"]+1, previous=pairs.seal(event))
        write(self.folder / "head.json", self.head)

    def start(self, slot):
        self.head["windows"] += 1
        self.add("window-open", slot=slot, cursor=self.head["cursor"], identity=sha(self.folder / "identity.json"))

    def finish(self, reason):
        self.add("window-close", cursor=self.head["cursor"], reason=reason, identity=sha(self.folder / "identity.json"))
        path = prefix(self.folder, self.head["windows"])
        assert not path.exists()
        write(path, self.head)

    def series(self, item, cpu):
        uid = uuid.uuid4().hex
        index = self.head["cursor"]
        self.add("series-open", uid=uid, index=index, item=pairs.seal(item), cpu=cpu)
        row = dict(uid=uid, index=index, spec=item["spec"], item=item, cpu=cpu,
                   attempts=[], events=[], start_ns=time.time_ns())
        assert not self.partial.exists()
        append(self.partial, row)
        return row

    def begin(self, row, epoch):
        attempt = dict(epoch=epoch, start=len(row["events"]))
        row["attempts"].append(attempt)
        self.add("attempt-open", uid=row["uid"], **attempt)

    def event(self, row, event):
        row["events"].append(event)
        append(self.partial, event, sync=False)

    def end(self, row, status):
        part = row["attempts"][-1]
        part.update(status=status, stop=len(row["events"]))
        self.add("attempt-close", uid=row["uid"], **part, events=part_digest(row, part))

    def save(self, row, root, error):
        row["end_ns"] = time.time_ns()
        if error is not None:
            journal.failure(self.folder, root, row, error)
        else:
            row.update(status="ok")
            path = outcome(self.folder, row)
            assert not path.exists()
            data = json.dumps(row, separators=(",", ":")).encode()
            temp = path.with_suffix(".tmp")
            temp.write_bytes(gzip.compress(data, compresslevel=2, mtime=0))
            temp.replace(path)
            self.head["cursor"] += 1
        path = outcome(self.folder, row)
        self.add("series-close", uid=row["uid"], status=row["status"], sha256=sha(path))
        self.partial.unlink()


def read(folder, schedule, cpu, jobs=None, consume=None, earliest=0):
    """Comprobar una cadena completa. Las series fallidas no adelantan el cursor."""
    assert not (folder / "current.part").exists() and not list(folder.rglob("*.tmp"))
    items = schedule["items"]
    failures = journal.failures(folder, [item["spec"] for item in items])
    head = root_head(folder)
    digest = head["previous"]
    uid_set, windows = set(), []
    files, prefixes = set(), set()
    index = nfail = 0
    window = opening = part = None
    clock = earliest
    elapsed = 0
    for line in (folder / "attempts.jsonl").read_text().splitlines():
        e = json.loads(line)
        assert e["seq"] == head["count"] and e["previous"] == head["previous"]
        head.update(count=e["seq"]+1, previous=pairs.seal(e))
        assert e["time_ns"] >= clock
        clock = e["time_ns"]
        action = e["action"]
        if action == "window-open":
            assert window is None and e["cursor"] == index < len(items) and e["identity"] == digest
            slot = next(s for s in schedule["slots"] if s["start"] <= index < s["stop"])
            assert slot == e["slot"]
            head["windows"] += 1
            window = dict(number=head["windows"], slot=slot["slot"], start=index, start_ns=clock,
                          gap_ns=clock-windows[-1]["end_ns"] if windows else None)
            reason = None
        elif action == "window-close":
            assert window and opening is None and e["identity"] == digest and e["cursor"] == index
            assert e["reason"] == (reason or ("ok" if index == slot["stop"] else "stop"))
            window.update(reason=e["reason"], stop=index, end_ns=clock, previous=head["previous"])
            windows.append(window)
            window = None
            path = prefix(folder, head["windows"])
            assert load(path) == head
            prefixes.add(path)
        elif action == "series-open":
            assert window and opening is None and not reason and e["index"] == index < slot["stop"]
            assert e["item"] == pairs.seal(items[index]) and e["cpu"] == cpu
            assert re.fullmatch("[a-f0-9]{32}", e["uid"]) and e["uid"] not in uid_set
            uid_set.add(e["uid"])
            opening, attempts = e, []
        else:
            assert window and opening and e["uid"] == opening["uid"]
            if action == "attempt-open":
                assert part is None and e["start"] == (attempts[-1]["stop"] if attempts else 0)
                part = dict(epoch=e["epoch"], start=e["start"], opened=clock)
            elif action == "attempt-close":
                assert part and e["start"] == part["start"] <= e["stop"] and part["epoch"] == e["epoch"]
                part.update(stop=e["stop"], closed=clock, status=e["status"], events=e["events"])
                attempts.append(part)
                part = None
            else:
                assert action == "series-close" and part is None and attempts
                if e["status"] == "ok":
                    path = record(folder, index)
                    row = json.loads(gzip.decompress(path.read_bytes()))
                    files.add(path)
                else:
                    assert e["status"] == "failed" and nfail < len(failures)
                    row = failures[nfail]
                    path = outcome(folder, row)
                    nfail += 1
                    reason = "failed"
                assert e["sha256"] == sha(path) and row["status"] == e["status"]
                assert row["uid"] == opening["uid"] and row["cpu"] == cpu and row["index"] == index
                assert row["item"] == items[index] and row["spec"] == items[index]["spec"]
                assert opening["time_ns"] <= row["start_ns"] <= attempts[0]["opened"]
                assert attempts[-1]["closed"] <= row["end_ns"] <= clock and attempts[-1]["stop"] == len(row["events"])
                for a, b in zip(attempts, row["attempts"], strict=True):
                    assert b == {k: a[k] for k in ("epoch", "start", "stop", "status")}
                    assert part_digest(row, b) == a["events"]
                    for v in row["events"][a["start"]:a["stop"]]:
                        assert v["epoch"] == b["epoch"] and a["opened"] <= v["start_ns"] <= v["end_ns"] <= a["closed"]
                        assert elapsed <= v["mono_start_ns"] <= v["mono_end_ns"]
                        elapsed = v["mono_end_ns"]
                if jobs is not None:
                    replay = Replay(row, jobs).verify()
                    if consume:
                        consume(replay)
                if not reason:
                    index += 1
                    head["cursor"] = index
                opening = None
    assert window is None and not opening and not part
    assert nfail == len(failures)
    assert set((folder / "records").iterdir()) == files and set((folder / "prefixes").iterdir()) == prefixes
    assert load(folder / "head.json") == head
    return dict(cursor=index, windows=windows, failures=nfail, head=head)
