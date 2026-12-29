"""Reproduce o verifica las dos exploraciones previas a la elección del cálculo de índices."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import shutil
from statistics import median
import subprocess

from build import digest, run
from reference import cycle
from report import table
from spec import for_job, jobs

GROUPS = [("binaries", "arithmetic", "cached", "direct"),
          ("binaries", "minimum", "safe", "thin", "arithmetic")]
FILES = ("image.n", "geometry.n", "rows.n", "nexo.toml", "bench/nexo/main.n",
         "bench/nexo/work.n", "bench/nexo/model.n", "bench/nexo/nexo.toml")


def replace(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1
    path.write_text(text.replace(old, new))


def make(source, target, name):
    """Cada variante parte de las fuentes Nexo de 6e4c3c8."""
    (target / "bench/nexo").mkdir(parents=True, exist_ok=False)
    for key in FILES:
        shutil.copyfile(source / key, target / key)
    if name == "binaries":
        return
    geometry, image = target / "geometry.n", target / "image.n"
    replace(target / "bench/nexo/work.n", "sum += I64(byte);", "sum = sum.WrappingAdd(I64(byte));")
    store = "rows.Store(edit self.data, area.At(x, y), area.Channels, pixel.Pack());"
    replace(image, "let layout = self.layout;\n        return layout.Set(edit self.data, x, y, pixel);",
            "let area = self.layout.area;\n        if not area.Contains(x, y) { return Err(Error.OutOfBounds); }"
            "\n        " + store + "\n        return Ok(());")
    if name != "safe":
        replace(geometry, "return self.Offset + y * self.Stride + x * self.Channels;",
                "return self.Offset.WrappingAdd(y.WrappingMul(self.Stride)).WrappingAdd(x.WrappingMul(self.Channels));")
    span = "return (self.Height - 1) * self.Stride + self.RowBytes();"
    end = "return self.Offset() + self.Span();"
    if name in ("safe", "cached"):
        replace(geometry, "pub Offset: I64;", "pub Offset: I64;\n    pub End: I64;")
        replace(geometry, "height, stride, offset));", "height, stride, offset, offset + span));")
        replace(geometry, span, "return self.End - self.Offset;")
        replace(geometry, "self.Stride, origin));",
                "self.Stride, origin, origin + (rect.Height - 1) * self.Stride + rect.Width * self.Channels));")
        replace(image, end, "return self.area.End;")
    elif name == "thin":
        replace(image, end, "return self.area.At(0, self.Height().WrappingSub(1))"
                ".WrappingAdd(self.Width().WrappingMul(self.area.Channels));")
    elif name in ("arithmetic", "direct"):
        replace(geometry, span, "return self.Height.WrappingSub(1).WrappingMul(self.Stride).WrappingAdd(self.RowBytes());")
        replace(geometry, "return self.Width * self.Channels;", "return self.Width.WrappingMul(self.Channels);")
        replace(image, end, "return self.Offset().WrappingAdd(self.Span());")
    if name == "direct":
        replace(image, store, """let at = area.At(x, y);
        let raw = pixel.Pack();
        for k in 0..<area.Channels { self.data[at.WrappingAdd(k)] = raw[k]; }""")
        replace(image, "rows.Store(edit data, self.area.At(x, y), self.area.Channels, pixel.Pack());",
                """let at = self.area.At(x,y);
        let raw = pixel.Pack();
        for k in 0..<self.area.Channels { data[at.WrappingAdd(k)] = raw[k]; }""")
        replace(image, "return Ok(P.Unpack(rows.Load(self.data, area.At(x, y), area.Channels)));",
                """let at = area.At(x,y);
        var raw: Array<U8, length: 4> = [0,0,0,0];
        for k in 0..<area.Channels { raw[k] = self.data[at.WrappingAdd(k)]; }
        return Ok(P.Unpack(raw));""")


def plan():
    for group, names in enumerate(GROUPS):
        for job in jobs("completo"):
            if job.j not in (0, 1, 2, 3, 12, 13):
                continue
            n = {0: 512, 1: 512, 2: 512, 3: 256,
                 12: [16384, 2048, 8, 1][job.f], 13: [8192, 128, 1, 1][job.f]}[job.j]
            for i in range(7):
                order = list(names)
                Random(127 + i).shuffle(order)
                for name in order:
                    yield group, job, i, n, name


def explore(source, work, cpu):
    for name in sorted(set().union(*GROUPS)):
        target = work / name
        make(source, target, name)
        pkg = target / "bench/nexo"
        run("nexo", "lock", cwd=pkg)
        run("nexo", "build", "--no-hot", "-o", target / "nexo", cwd=pkg)
    run("gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        source / "bench/launch.c", "-o", work / "binaries/launch")
    with (work / "records.jsonl").open("w") as stream:
        for _, job, i, n, name in plan():
            cmd = for_job(job)[0].command(work / name, "comun", n, cycle(job))
            proc = subprocess.run([work / "binaries/launch", str(cpu), "10", "0", *cmd],
                                  capture_output=True, check=True, text=True)
            data = dict(job=str(job), mode=name, i=i, n=n, stdout=proc.stdout, stderr=proc.stderr)
            print(json.dumps(data), file=stream, flush=True)


def summarize(raw):
    groups = {}
    for (group, job, i, n, name), line in zip(plan(), raw.splitlines(), strict=True):
        data = json.loads(line)
        assert (data["job"], data["i"], data["n"], data["mode"]) == (str(job), i, n, name)
        count, elapsed, total, sn, sc, dn, dc = map(int, data["stdout"].split())
        assert count == n and total == n * cycle(job) and elapsed > 0
        assert sc >= sn == job.shape(False)[-1] and dc >= dn == job.shape(True)[-1]
        label, usr, sys, rss, status, timeout = data["stderr"].split()
        assert label == "@usage" and status == timeout == "0"
        rows = groups.setdefault((group, job, name, n), [])
        rows.append((elapsed / (n * job.per_cycle), int(usr) + int(sys), int(rss)))
    result = []
    for (group, job, name, n), values in sorted(groups.items()):
        assert len(values) == 7
        ns, cpu, rss = map(median, zip(*values, strict=True))
        result.append(dict(group=group, job=str(job), variant=name, cycles=n,
                           median_ns_op=ns, median_cpu_us=cpu, median_rss_KiB=rss))
    return table(result)


def export(work, output, cpu):
    raw = (work / "records.jsonl").read_bytes()
    info = {"base": "6e4c3c8", "cpu": cpu, "raw_sha256": sha256(raw).hexdigest(),
            "launcher": digest(work / "binaries/launch"), "variants": {}}
    for name in sorted(set().union(*GROUPS)):
        root = work / name
        info["variants"][name] = {"sources": {p: digest(root / p) for p in FILES},
                                  "binary": digest(work / name / "nexo")}
    output.mkdir(parents=True, exist_ok=True)
    (output / "variants.csv").write_bytes(summarize(raw))
    (output / "variants.json").write_text(json.dumps(info, indent=2) + "\n")
    (output / "variants.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--base", type=Path, help="Fuentes Nexo.Image de 6e4c3c8 para repetir el ensayo")
    parser.add_argument("--work", type=Path, help="Directorio temporal nuevo")
    parser.add_argument("--cpu", type=int, default=3)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Activa assert en Python.")
    folder = args.results
    if args.base:
        explore(args.base.resolve(), args.work.resolve(), args.cpu)
        export(args.work, folder, args.cpu)
    data = json.loads((folder / "variants.json").read_text())
    raw = gzip.decompress((folder / "variants.jsonl.gz").read_bytes())
    assert sha256(raw).hexdigest() == data["raw_sha256"]
    assert (folder / "variants.csv").read_bytes() == summarize(raw)
    print(f"{len(raw.splitlines())} medidas de variantes verificadas.")


if __name__ == "__main__":
    main()
