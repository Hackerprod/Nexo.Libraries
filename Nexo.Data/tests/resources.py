"""Mide asignaciones lógicas y RSS sin cambiar los archivos de producto."""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
WORK = Path(os.environ.get("NEXO_DATA_WORK", ROOT / "bench" / ".work")).resolve() / "resources"


def instrument(csv):
    def change(old, new, n=1):
        nonlocal csv
        assert csv.count(old) == n, old
        csv = csv.replace(old, new)

    change("pub struct Machine {", """pub struct Machine {
    pub Counters: Array<I64,length:14>;""")
    change("return Machine(move scan,", "return Machine([0,0,0,0,0,0,0,0,0,0,0,0,0,0],move scan,")
    scan = "let done = edit self.cursor.Scan(bytes, edit at, self.options.Separator, self.limits, self.scan.Input)?;"
    change(scan, """let oldSpan = self.cursor.spans.Capacity();
            """ + scan + """
            self.Counters[0] += at-start;
            if self.cursor.spans.Capacity() > oldSpan { self.Counters[5] += 1; }""")
    append = "edit self.pending.Append(bytes[start..<end]);"
    change(append, """let oldPending = self.pending.Capacity();
                    """ + append + """
                    self.Counters[1] += end-start;
                    if self.pending.Capacity() > oldPending { self.Counters[4] += 1; }""")
    change("fn Decode(bytes:", "fn Decode(meter: edit Array<I64,length:14>, bytes:")
    change("Decode(bytes[start..<end],", "Decode(edit self.Counters,bytes[start..<end],")
    change("Decode(self.pending,", "Decode(edit self.Counters,self.pending,", 2)
    change("let record = match bytes.ToText()", """meter[2] += Len(bytes);
    meter[9] += 1;
    let record = match bytes.ToText()""")
    col = "Append(edit block.Columns[j], cursor.spans[scan.Indices[j]], record, row)?;"
    change(col, """let beforeText = block.Columns[j].Bytes.Capacity();
            let beforeBits = block.Columns[j].Bits.Capacity();
            let beforeOffsets = block.Columns[j].Offsets.Capacity();
            let kept = block.Columns[j].Bytes.Len();
            """ + col + """
            meter[3] += block.Columns[j].Bytes.Len()-kept;
            if block.Columns[j].Bytes.Capacity() > beforeText { meter[6] += 1; }
            if block.Columns[j].Bits.Capacity() > beforeBits { meter[7] += 1; }
            if block.Columns[j].Offsets.Capacity() > beforeOffsets { meter[8] += 1; }""")
    change("return Replace(edit self.block, table.Empty(self.scan.Output));", """let fresh = table.Empty(self.scan.Output);
        if fresh.Columns.Capacity() > 0 { self.Counters[10] += 1; }
        if fresh.Fields.Capacity() > 0 { self.Counters[11] += 1; }
        for col in fresh.Columns {
            if col.Offsets.Capacity() > 0 { self.Counters[12] += 1; }
        }
        self.Counters[13] += 2 + 6*fresh.Columns.Len();
        return Replace(edit self.block,move fresh);""")
    return csv


def build(traced):
    name = "traced" if traced else "normal"
    project = WORK / name
    project.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "engine", project / "engine", dirs_exist_ok=True)
    shutil.copy(ROOT / "engine.n", project)
    shutil.copy(ROOT / "nexo.toml", project)
    sort = project / "engine/sort.n"
    sort.write_text(sort.read_text() + (TESTS / "ranker.n.in").read_text())
    root = (ROOT / "data.n").read_text() + "\n" + (TESTS / "internal.n.in").read_text()
    if traced:
        csv = project / "engine/csv.n"
        csv.write_text(instrument(csv.read_text()))
        root = root.replace("// AUDIT", 'Print(reader.machine.Counters);')
    (project / "data.n").write_text(root)
    binary = WORK / ("probe-" + name)
    subprocess.run(["nexo", "build", "--no-hot", project, "-o", binary], check=True)
    return binary


def measured(command):
    path = WORK / "capture"
    proc = subprocess.check_output([sys.executable, "-I", "-S", ROOT / "bench" / "launch.py",
                                    path, "file", "120", "", *command])
    info = json.loads(proc)
    if info["status"]:
        raise RuntimeError(path.with_suffix(".err").read_text())
    return info["rss_kib"], path.read_text().splitlines()


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    costs = subprocess.check_output(["nexo", "check", "--costs"], cwd=ROOT)
    (WORK / "costs.txt").write_bytes(costs)
    binary = build(False)
    traced = build(True)
    results = {"costs_sha256": hashlib.sha256(costs).hexdigest()}
    start, _ = measured(["/bin/true"])
    for variant in ("dense", "unit", "reader", "sparse", "heap", "reverse"):
        rss, lines = measured([binary, variant])
        assert rss < 256*1024 and lines[0].split()[0] == variant
        numbers = list(map(int, lines[0].split()[1:]))
        labels = ["peak_text", "final_text"] if variant in ("heap", "reverse") else ["peak_add", "before", "after"]
        results[variant] = dict(rss_kib=rss, **dict(zip(labels, numbers, strict=True)))
    for key in ("before", "after"):
        assert results["unit"][key] <= 2*results["dense"][key]+4608
    rss, normal = measured([binary, "long"])
    trss, instrumented = measured([traced, "long"])
    results.update(normal_rss_kib=rss, instrumented_rss_kib=trss, fields=[])
    prev = None
    assert len(normal) == 5 and len(instrumented) == 10
    for i, line in enumerate(normal):
        _, n, discard, elapsed = line.split()
        assert line.split()[:-1] == instrumented[2*i].split()[:-1]
        c = json.loads(instrumented[2*i+1])
        n = int(n)
        growth = c[4:9]+c[10:13]
        counts = [c[0], c[1], c[2], c[3]]
        assert counts == ([n+3, n+2, n+2, 1] if discard == "true" else [n+1, n, n, n])
        if prev:
            assert all(v <= 2.1*p for p, v in zip(prev, counts))
        prev = counts
        assert sum(growth) <= 4+4*math.ceil(math.log2(n+1)) and c[9]+c[13] <= 64
        results["fields"].append(dict(bytes=n, discarded=discard == "true", ns=int(elapsed), examined=c[0],
                                     residue=c[1], validation=c[2], retained=c[3], growth=growth,
                                     to_text=c[9], lists_including_copies=c[13]))
    end, _ = measured(["/bin/true"])
    results["control_kib"] = [start, end]
    assert max(start, end) <= 24576 and abs(start-end) <= 4096
    print(json.dumps(results, indent=2))
    (WORK / "summary.json").write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    main()
