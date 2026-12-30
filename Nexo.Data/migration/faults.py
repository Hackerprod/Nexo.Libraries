"""Fallos en entradas concurrentes y en escrituras. Ninguna traza se usa como tiempo."""
from collections import Counter
import hashlib
import os
import re
import struct
import subprocess
import sys

from common import DEST, HERE, INPUT, ROOT, SEED, canon, digest, files, parse, require, scrub
from run import same, pinned
sys.path.insert(0, str(ROOT / "tests"))
from parallel_errors import HEADER, ROW, problem
from profile_csv import heap_source


def failure(path, code):
    message = {-9201: "no existe el archivo o la carpeta", -9299: "falló la operación de archivo"}[code]
    return f"error: {message}: {path} ({code})\n".encode()


def report(path, code, offset, line, record, column, name):
    return (f"error: {path} Error(Code: Code.{code}, Detail: Registro CSV inválido., Offset: Some({offset}), "
            f"Line: Some({line}), Record: Some({record}), Column: Some({column}), Name: Some({name}), "
            "Limit: None)\n").encode()


def check_error(cmd, status, message):
    result = subprocess.run(cmd, timeout=30, capture_output=True)
    require((result.returncode, result.stdout, result.stderr) == (status, b"", message),
            (cmd, result.returncode, result.stdout, result.stderr, message))


def races(binary, folder):
    """240 ejecuciones del fallo de origen, más las 282 pruebas de orden y de escritura."""
    paths = [folder / f"shard{i:03d}.csv" for i in range(64)]
    for path in paths:
        path.write_bytes(HEADER)
    target = folder / "out"
    transcript = hashlib.sha256()
    counts = Counter()

    def race(workers, status, message, kind, destination=target):
        cmd = [binary, "C2", folder, destination, str(workers)]
        check_error(cmd, status, message)
        require(not destination.exists(), destination)
        counts[f"{workers}-{kind}"] += 1
        transcript.update(canon([workers, status, message.decode().replace(str(folder), "$DIR")]).encode())

    first, next_path = paths[1:3]
    next_path.write_bytes(b"bad\n")
    for workers in (1, 4):
        first.write_bytes(HEADER + b"x" + ROW)
        for _ in range(100):
            race(workers, 2, f"error: {problem(first, 'InvalidValue')}\n".encode(), "original-data")
        first.unlink()
        for _ in range(20):
            race(workers, 1, failure(first, -9201), "original-missing")
    first.write_bytes(HEADER)
    next_path.write_bytes(HEADER)
    for i in (0,1,2,3,4,7,8,15,16,31,48,60,62,63):
        path = paths[i]
        n = 8201 if i % 2 else 10
        prefix = HEADER + b'1,1,0,0,1,1,1,pos,x,"y\nz"\n'*n
        line, record = 2*n+2, n+2
        note = b"1,1,0,0,2,5,0,pos,x,"
        for j, other in enumerate(paths[i+1:i+4]):
            if j == 0:
                other.unlink()
            else:
                other.write_bytes(b"bad\n")
        for code, suffix, delta, col, name in [
                ("InvalidValue", b"bad" + ROW, 0, 1, "id"),
                ("UnclosedQuote", note+b'"end', len(note)+4, 10, "note"),
                ("BareCr", b"1\rY", 1, 1, "id"),
                ("InvalidUtf8", note+b'"\xed\xa0\x80"\n', len(note), 10, "note"),
                ("missing", None, 0, 0, "")]:
            if suffix is None:
                path.unlink()
                status, expected = 1, failure(path, -9201)
            else:
                path.write_bytes(prefix + suffix)
                status, expected = 2, report(path, code, len(prefix)+delta, line, record, col, name)
            for workers in (1,4,4,4):
                race(workers, status, expected, code)
        for affected in paths[i:i+4]:
            affected.write_bytes(HEADER)
    absent = folder / "no" / "report"
    for workers in (1,4):
        race(workers, 1, failure(absent, -9201), "open", absent)
    require(sum(counts.values()) == 522, counts)
    return dict(counts=dict(counts), transcript=transcript.hexdigest())


def trace(cmd, paths, log, inject=None, timeout=300):
    args = ["strace", "-f", "-qq", "-yy", "-s", "0", "-e", "trace=openat,read,write,close"]
    if inject:
        args.extend(["-e", "inject="+inject])
    for path in paths:
        args.extend(["-P", str(path)])
    result = subprocess.run([*args, "-o", log, *cmd], capture_output=True, timeout=timeout)
    entry = log.read_text()
    summary = {"open": entry.count(" openat("), "close": entry.count(" close("),
               "read": entry.count(" read("), "write": entry.count(" write("),
               "injected": entry.count("INJECTED"), "status": result.returncode,
               "stderr": scrub(result.stderr.decode())}
    require(summary["injected"] == int(bool(inject)), summary)
    if inject:
        require("EIO" in entry, entry[:4000])
    return result, summary, entry


def closed_pipe(cmd, **kwargs):
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as stream:
        result = subprocess.run(cmd, stdout=stream, stderr=subprocess.PIPE, timeout=30, **kwargs)
    return dict(status=result.returncode, stderr=scrub(result.stderr.decode()))


def boundaries(ctx):
    """Distingue el error de escritura del posterior al retorno de Main."""
    folder = ctx.dir / "pipe"
    folder.mkdir(exist_ok=True)
    (folder / "main.n").write_bytes((HERE / "pipe.n.in").read_bytes())
    ctx.nexo("build", "--no-hot", "main.n", "-o", "lengths", cwd=folder)
    result = dict(files=files(folder, ["main.n", "lengths"]), modes={})
    for mode, command in [("exe", ["./lengths"]), ("run", ["nexo", "run", "--no-hot", "main.n"])]:
        table = result["modes"][mode] = {}
        for kind in ("text", "bytes", "line", "print"):
            rows = table[kind] = []
            for n in (1, 65535, 65536, 65537, 131072, 1000000):
                (folder / "x").write_bytes(b"x" * n)
                rows.append([n, *(closed_pipe([*command, "x", kind, flag], cwd=folder, env=ctx.env)
                                  for flag in ("0", "1"))])
    return result


def exercise(ctx):
    reports = {}
    binary = ctx.out / "data-bench"
    modern = ctx.records["compiler"]["revision"] == DEST
    folder = ctx.dir / "entradas con tilde á"
    folder.mkdir(exist_ok=True)
    target = folder / "out"
    target.unlink(missing_ok=True)
    log = ctx.dir / "trace.log"
    reports["races"] = races(binary, folder)
    first = folder / "shard000.csv"
    for args, status, cause in [([], 1, "-9301"), (["C2", folder, target,"x"],1,"-9101"),
                                (["bad",folder,target,"1"],2,"Caso desconocido."),
                                (["C4",folder,target,"4"],2,"Configuración no admitida.")]:
        result = subprocess.run([binary, *args], capture_output=True, timeout=10)
        require(result.returncode == status and cause.encode() in result.stderr and not result.stdout, result)
        reports.setdefault("usage", []).append(dict(status=status, stderr=scrub(result.stderr.decode())))
    checks = []
    for case, n in [("C2","1"), ("C2","4"), ("C3","1"), ("C4","1")]:
        target.write_bytes(b"contenido anterior")
        cmd = [binary,case,folder,target,n]
        result, row, _ = trace(cmd, [target], log)
        require(not result.returncode and not result.stderr and target.read_bytes() == b"" and
                row["open"] == row["close"] == 1, row)
        checks.append(dict(case=case, workers=int(n), **row))
    reports["empty"] = checks
    prefix = HEADER + b'1,1,0,0,1,1,1,pos,x,"bad\nrow"\n'
    note = b'2,1,0,0,2,5,0,pos,x,'
    first.write_bytes(prefix + note + b'"\xed\xa0\x80"\n')
    later = folder / "shard001.csv"
    later.unlink()
    target.write_bytes(b"anterior")
    error = report(first, "InvalidUtf8", len(prefix)+len(note), 4, 3, 10, "note")
    for workers in ("1","4"):
        check_error([binary,"C2",folder,target,workers,"1"], 2, error)
        require(target.read_bytes() == b"anterior", "Se truncó antes de fallar la lectura")
    reports["prior_file"] = scrub(error.decode())
    later.write_bytes(HEADER)
    # Tres filas, incluidas dos con el mismo importe. El programa escribe todos los IDs.
    first.write_bytes(HEADER + b"3,1,0,0,1,6,1,pos,x,y\n1,1,0,0,2,7,1,pos,x,y\n2,1,0,0,2,6,1,pos,x,y\n")
    three = struct.pack("<3q",1,2,3)
    cmd = [binary,"C3",folder,target,"1"]
    for label, inject in [("write","write:error=EIO:when=1"), ("close","close:error=EIO:when=1")]:
        proc, row, _ = trace(cmd, [target], log, inject)
        expected = 0 if label == "close" and not modern else 1
        require(row["open"] == row["write"] == row["close"] == 1 and proc.returncode == expected, row)
        if expected:
            require(proc.stderr == failure(target, -9299) and not proc.stdout, proc)
        else:
            require(proc.stdout and not proc.stderr, proc)
        require(target.read_bytes() == (three if label == "close" else b""), target)
        reports[label] = dict(bytes=target.stat().st_size, **row)
    full = subprocess.run([binary,"C3",folder,"/dev/full","1"], capture_output=True, timeout=15)
    require(full.returncode == 1 and b"-9207" in full.stderr and not full.stdout, full)
    reports["full"] = dict(status=full.returncode, stderr=full.stderr.decode())
    first.write_bytes(HEADER + b"".join(f"{i},1,0,0,1,6,1,pos,x,y\n".encode() for i in range(1,8196)))
    payload = struct.pack("<8195q",*range(1,8196))
    for label, event, expected in [("tail",None,payload), ("late","write:error=EIO:when=2",payload[:65536])]:
        proc, row, _ = trace(cmd, [target], log, event)
        require(row["open"] == row["close"] and row["write"] == 2 and target.read_bytes() == expected, row)
        if event:
            require(proc.returncode == 1 and proc.stderr == failure(target, -9299) and not proc.stdout, proc)
        else:
            require(not proc.returncode and proc.stdout and not proc.stderr, proc)
        reports[label] = dict(bytes=len(expected), **row)
    result = closed_pipe([ctx.out / "consumer"])
    flush = "console.Flush(" in (ctx.root / "examples/consumer/main.n").read_text()
    expected = dict(status=1, stderr="error: no se pudo escribir en la consola (-9002)\n") if flush else (
        dict(status=-13, stderr=""))
    require(result == expected, result)
    reports["closed_pipe"] = result
    if modern:
        reports["boundaries"] = boundaries(ctx)
    return reports


def large(ctx):
    binary = ctx.out / "data-bench"
    log = ctx.dir / "big-trace.log"
    target = ctx.dir / "permutation"
    target.write_bytes(b"old")
    folder = INPUT / f"csv-{SEED}"
    reports = {}
    with pinned(1):
        result, row, lines = trace([binary,"C3",folder / "shards",target,"1"], [target], log)
        require(not result.returncode and not result.stderr, result)
        sizes = Counter(int(line.rsplit("= ",1)[1]) for line in lines.splitlines() if " write(" in line)
        require(sizes == {65536:781, 16384:1} and row["open"] == row["close"] and row["write"] == 782, row)
        reports["C3"] = dict(sizes=dict(sizes), output=same(target,folder / "C3"), **row)
        target.unlink()
        source = folder / "one.csv"
        result, row, lines = trace([binary,"C2one",source,target,"1"], [source], log)
        require(not result.returncode and not result.stderr, result)
        reads = [line for line in lines.splitlines() if " read(" in line]
        require(reads and all(", 65536) = " in line for line in reads) and row["open"] == row["close"] == 1,
                reads[-2:])
        total = sum(int(line.rsplit("= ",1)[1]) for line in reads)
        require(total == source.stat().st_size, total)
        reports["C2one"] = dict(request=65536, capacity=parse(result.stdout)["capacity"], bytes=total,
                                output=same(target,folder / "C2"), **row)
        target.unlink()
        mixed = INPUT / f"mixed-{SEED}"
        paths = sorted((mixed / "shards").glob("*.csv"))
        cmd = [ctx.mixed / "integrated", "batch", "--data", mixed / "shards", "--queries", mixed / "queries.jsonl",
               "--threads", "1"]
        result, row, lines = trace(cmd, paths, log)
        require(not result.returncode and not result.stderr and result.stdout == (mixed / "M").read_bytes(), row)
        require(row["open"] == row["close"] == len(paths) == 64, row)
        sizes = Counter()
        for line in lines.splitlines():
            if " read(" in line:
                match = re.search(r"/(shard\d+\.csv)>.*?, 65536\) = (\d+)$", line)
                require(match, line)
                sizes[match[1]] += int(match[2])
        require(sizes == {p.name:p.stat().st_size for p in paths}, sizes)
        reports["M"] = dict(csv_bytes=dict(sizes), output=digest(result.stdout), **row)
    log.unlink()
    # Instrumentación de la prueba de 0.1.0 en una copia, sin medir su tiempo.
    import shutil
    heap = ctx.dir / "heap"
    shutil.copytree(ctx.root, heap, ignore=shutil.ignore_patterns("migration"))
    source = heap / "engine/sort.n"
    source.write_text(heap_source(source.read_text()))
    ctx.nexo("lock", cwd=heap / "bench")
    ctx.nexo("build", "--no-hot", "bench", "-o", "heap-bench", cwd=heap)
    ctx.run(["./heap-bench","C4",folder / "shards",target,"1"], cwd=heap)
    reports["heap"] = dict(rows=SEED, k=100, source=digest(source.read_bytes()), output=same(target,folder / "C4"))
    target.unlink()
    return reports
