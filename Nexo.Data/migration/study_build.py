"""Un único cambio por extracción de 0.1.0. Comprueba el comportamiento sin medir series."""
import argparse
import os
from pathlib import Path
import select
import struct
import subprocess
import time

from common import (ADAPTER, BASE, CONTROL, DEST, HERE, HISTORY, INPUT, RESULTS, TREE, WORK, compiler,
                    digest, files, fingerprint, parse, read, require, same_record, save, setup, tree, utc)
from history import extract
from build import Check, MANIFEST, normalize
from matrix import FIFO
import client
import faults
import run
import vectors

STUDIES = HERE / "studies"
OUT = RESULTS / "studies"
JOBS = WORK / "studies"
CASES = {
    "base": [],
    "consumer": ["examples/consumer/main.n"],
    **{tag: ["bench/main.n"] for tag in ("writer", "reserve", "merge", "cli", "clock")},
    "direct": ["engine/csv.n"],
    "select": ["engine/plan.n", "engine/table.n"],
    "encode": ["engine/plan.n", "engine/writer.n"],
    "sortby": ["engine/sort.n"],
    "lookup": ["engine/plan.n"],
    "types": [],
    "fifo": [],
}
CHECKS = [("C1",1,8192), ("C2",1,8192), ("C2",1,37), ("C2",4,37), ("C3",1,8192), ("C4",1,8192)]


class Trial(Check):
    def __init__(self, name):
        self.env, identity = compiler(DEST)
        self.dir = JOBS / name
        self.out = self.dir / "out"
        self.out.mkdir(exist_ok=False, parents=True)
        self.env.update(NEXO_DATA_WORK=str(self.out), NEXO_DATA_RESULTS=str(self.dir / "results"))
        self.root = extract(BASE, self.dir)
        self.mixed = self.out / "mixed-build"
        self.records = dict(start=utc(), label=name, compiler=identity, package=BASE,
                            tree=tree(BASE), commands=[], templates={}, executables={})
        self.name = name

    def prepare(self):
        paths = CASES[self.name]
        self.records["before"] = files(self.root, paths)
        if paths:
            patch = STUDIES / (self.name + ".diff")
            data = patch.read_bytes()
            same_record([line[6:] for line in data.decode().splitlines() if line.startswith("+++ b/")],
                        paths, "Ficheros del parche")
            self.run(["patch", "-p1", "--batch", "--forward", "--fuzz=0"], data=data)
            self.records["patch"] = digest(data)
            self.nexo("fmt", ".", "--check")
        self.records["after"] = files(self.root, paths)
        require(all(self.records["before"][p] != self.records["after"][p] for p in paths), "Cambio vacío")
        if any(p.startswith("engine/") for p in paths):
            self.locks()
            for cmd in (("test","--json"), ("test","--doc","--json")):
                report = parse(self.nexo(*cmd))
                require(report["passed"] == (21 if len(cmd) == 2 else 1) and not report["failed"]
                        and not report["errors"] and not report["warnings"], cmd)
            api = normalize(parse(self.nexo("doc", "--json", keep=False)))
            same_record(api, read(HERE / "evidence/compiler/B.json")["api"], "Cambio de API")
        if self.name == "consumer":
            self.example()
        if self.name == "base" or "bench/main.n" in paths or self.name in ("direct", "sortby"):
            self.pilots()
        if self.name in ("base", "select", "encode", "lookup"):
            self.template("operations", dependency=True)
        if self.name in ("select", "encode", "sortby", "lookup"):
            self.extended("client")
        if self.name == "direct":
            self.extended("vectors")
        if self.name == "types":
            self.utilities()
        if self.name == "fifo":
            self.ready()
        self.records["end"] = utc()

    def locks(self):
        result = {}
        for target in ("bench", "examples/consumer"):
            folder = self.root / target
            before = fingerprint([folder / "nexo.lock"])
            raw = self.nexo("lock", "--check", cwd=folder, expected=1, name="old-lock")
            require("su código ha cambiado" in raw.decode(), target)
            self.nexo("lock", cwd=folder)
            self.nexo("lock", "--check", cwd=folder)
            after = fingerprint([folder / "nexo.lock"])
            require(before != after, "Lock sin actualizar")
            result[target] = dict(before=before,after=after)
        self.records["locks"] = result

    def register(self, name, path):
        self.records["executables"][name] = dict(path=str(path.relative_to(self.dir)),
                                                  **fingerprint([path]))

    def template(self, name, dependency=False):
        folder = self.dir / name
        folder.mkdir()
        source = (STUDIES / (name + ".n.in")).read_bytes()
        self.records["templates"][name] = digest(source)
        (folder / "main.n").write_bytes(source)
        if dependency:
            (folder / "nexo.toml").write_text(MANIFEST)
            self.nexo("lock", cwd=folder)
        source_args = [] if dependency else ["main.n"]
        self.nexo("check", *source_args, cwd=folder)
        self.nexo("build", "--no-hot", *source_args, "-o", name, cwd=folder)
        self.register(name, folder / name)
        return folder

    def extended(self, kind):
        target = self.dir / "client"
        target.mkdir()
        (target / "nexo.toml").write_text(MANIFEST)
        code = vectors.dialect_source((self.root / "tests/dialect.n").read_text())
        (target / "main.n").write_text(code)
        self.nexo("lock", cwd=target)
        if kind == "vectors":
            self.nexo("build", "--no-hot", "-o", "extended", cwd=target)
            observed = vectors.check_vectors(self.run, "./extended", target)
            self.register("extended", target / "extended")
        else:
            observed = client.exercise(self, target)
            self.register("contracts", target / "contracts")
        same_record(observed, read(HERE / "evidence/compiler/functional-B.json")[kind], kind)
        self.records[kind] = observed

    def example(self):
        self.python("tests/sources.py")
        binary = self.out / "sources/consumer"
        self.register("consumer", binary)
        checks = {}
        for mode, cmd in [("exe", [binary]), ("run", ["nexo", "run", "--no-hot", "examples/consumer"])]:
            content = self.run(cmd)
            closed = faults.closed_pipe(cmd, cwd=self.root, env=self.env)
            require(digest(content)["sha256"] == "d4e3cbfb3dca6b348aa3375b8722249d8016a7d844db93033cf6eb390e0c79bb",
                    "Informe del ejemplo")
            same_record(closed, dict(status=1, stderr="error: no se pudo escribir en la consola (-9002)\n"), mode)
            checks[mode] = dict(report=digest(content),closed=closed)
        self.records["example"] = checks

    def pilots(self):
        binary = self.out / "data-bench"
        self.nexo("lock", "--check", cwd=self.root / "bench")
        self.nexo("check", "bench")
        self.nexo("build", "--no-hot", "bench", "-o", "../out/data-bench")
        self.register("bench", binary)
        self.records["checks"] = []
        target = self.out / "output"
        directory = INPUT / "csv-6400"
        for case, workers, rows in CHECKS:
            cmd = [binary, case, directory / "shards", target, str(workers), str(rows)]
            raw = parse(self.run(cmd))
            require((raw["batch_rows"],raw["workers"]) == (rows,workers), "Argumentos del banco")
            self.records["checks"].append(dict(case=case,workers=workers,rows=rows,
                                                output=run.same(target,directory / case)))
            target.unlink()
        if self.name == "cli":
            self.python("tests/parallel_errors.py", "--binary", binary)
            old = read(HISTORY / "parallel-errors.json")
            same_record(read(self.out / "errors/summary.json"), old, "Errores originales")
            folder = self.dir / "rutas con tilde á"
            folder.mkdir()
            trials = faults.races(binary, folder)
            same_record(trials, read(HERE / "evidence/compiler/functional-B.json")["errors"]["races"],
                        "Carreras entre tareas")
            self.records["cli"] = dict(previous=old, races=trials)
        elif self.name == "merge":
            self.merge(binary, target)
        elif self.name == "writer":
            self.writer(binary, target)

    def merge(self, binary, target):
        # Un producto repetido y 64 únicos. El primero aporta tanto el mínimo como una fila.
        folder = self.out / "shards"
        folder.mkdir()
        for i in range(64):
            body = f"{i},1,0,0,1,{i},1,pos,x,y\n{i+64},1,0,0,{i+2},{63-i},1,pos,x,y\n"
            (folder / f"shard{i:03d}.csv").write_bytes(faults.HEADER+body.encode())
        self.run([binary,"C2",folder,target,"4"])
        expected = b"1,64,64,2016,0,63\n" + b"".join(
            f"{i+2},1,1,{63-i},{63-i},{63-i}\n".encode() for i in range(64))
        require(target.read_bytes() == expected, "Primer subtotal, mínimos, máximos u orden")
        self.records["merge"] = digest(expected)
        target.unlink()

    def writer(self, binary, target):
        folder = self.out / "shards"
        folder.mkdir()
        for i in range(64):
            (folder / f"shard{i:03d}.csv").write_bytes(faults.HEADER)
        self.records["writer"] = []
        cmd = [binary,"C3",folder,target,"1"]
        for size in (0,3,8192,8195):
            (folder / "shard000.csv").write_bytes(faults.HEADER + b"".join(
                f"{j},1,0,0,1,6,1,pos,x,y\n".encode() for j in range(size)))
            faults_at = [None,"close:error=EIO:when=1"]
            if size:
                faults_at.append("write:error=EIO:when=1")
            if size > 8192:
                faults_at.append("write:error=EIO:when=2")
            for op in faults_at:
                target.write_bytes(b"anterior")
                p, row, _ = faults.trace(cmd, [target], self.out / "io.log", op)
                count = size if not op or op.startswith("close") else (8192 if op.endswith("=2") else 0)
                expected = struct.pack(f"<{count}q", *range(count))
                require(row["open"] == row["close"] == 1 and target.read_bytes() == expected, (size, op, row))
                require((p.returncode,p.stderr) == ((1,faults.failure(target,-9299)) if op else (0,b""))
                        and bool(p.stdout) == (op is None), (size, op, row))
                self.records["writer"].append(dict(ids=size, fault=op, output=digest(expected), **row))

    def utilities(self):
        for name in ("reserve", "compact", "layout"):
            folder = self.template(name)
            if name == "reserve":
                capacity = {}
                for mode, cmd in [("exe", ["./reserve"]), ("run", ["nexo","run","--no-hot","main.n"])]:
                    capacity[mode] = int(self.run(cmd, cwd=folder))
                    require(capacity[mode] >= 65539, mode)
                self.records["capacity"] = capacity
            if name == "compact":
                for n in (23,24):
                    for option in ("compact","raw"):
                        for cmd in (["./compact"], ["nexo","run","--no-hot","main.n"]):
                            require(self.run([*cmd,option,str(n),"2"], cwd=folder) ==
                                    f"2 {2*n}\n".encode(), "Contenido del recorte")
            if name == "layout":
                n = 8192
                expected = n + sum(i%101-50 for i in range(n))
                for layout in ("list", "aos", "soa"):
                    result = self.run(["./layout",layout,"1",str(n),str(expected)],cwd=folder)
                    require(int(result.split()[1]) == expected, layout)

    def ready(self):
        self.python("bench/adapt.py","--nexo-ref",self.env["NEXO_SRC_BASE"])
        result = {}
        for exe, path, expected in (("integrated","adapter/main.n",ADAPTER), ("original","control/otra.n",CONTROL)):
            source = self.mixed / path
            old = source.read_text()
            require(fingerprint([source])["sha256"] == expected, exe)
            mark = "console.Println(Ready(d))?;"
            require(old.count(mark) == 3, mark)
            # Solo las dos funciones de lote. La tercera aparición pertenece al servidor.
            extra = old.replace(mark,mark+"\n    console.Flush()?;",2)
            source.write_text(extra)
            dest = self.mixed / (exe+"-flush")
            self.nexo("build","--no-hot", source.parent if exe=="integrated" else source, "-o", dest)
            self.register(exe, self.mixed / exe)
            self.register(exe+"-flush", dest)
            result[exe] = dict(source=digest(old.encode()), patched=digest(extra.encode()), cases=[])
            for workers in (1,4):
                for flush in (False,True):
                    selected = dest if flush else self.mixed / exe
                    observed = fifo_case(self.dir, selected, workers)
                    require(observed["before_query"] is flush, (exe,workers,observed))
                    result[exe]["cases"].append(dict(workers=workers,flush=flush,**observed))
        self.records["fifo"] = result


def fifo_case(folder, binary, workers):
    """Abrir el escritor confirma que el lector ya publicó o encoló ready."""
    import errno
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=folder) as work:
        data = Path(work)
        run.tiny(data)
        requests = data / "requests"
        os.mkfifo(requests)
        command = [binary,"batch","--data",data,"--queries",requests,"--threads",str(workers)]
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
            try:
                deadline = time.monotonic()+10
                while True:
                    try:
                        writer = os.open(requests,os.O_WRONLY | os.O_NONBLOCK)
                        break
                    except OSError as exc:
                        if exc.errno != errno.ENXIO or p.poll() is not None or time.monotonic() > deadline:
                            raise
                        time.sleep(0.001)
                with os.fdopen(writer, "wb") as f:
                    present = bool(select.select([p.stdout],[],[],0.25)[0])
                    line = os.read(p.stdout.fileno(),4096) if present else b""
                    require(not present or line == FIFO.splitlines(True)[0], "Señal inesperada")
                    f.write(b'{"qid":1,"op":"get","id":1}\n')
                body, err = p.communicate(timeout=10)
                require(not p.returncode and not err and line+body == FIFO, (p.returncode,err,line+body))
                return dict(before_query=present, output=digest(line+body))
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()


def main():
    setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("names", choices=["all",*CASES], nargs="+")
    opts = parser.parse_args()
    require(tree(BASE) == TREE, "Árbol de partida")
    for name in (CASES if opts.names == ["all"] else opts.names):
        result = OUT / "checks" / (name+".json")
        if result.exists():
            print("Ya verificado", name, flush=True)
            continue
        print("Preparando", name, utc(), flush=True)
        trial = Trial(name)
        trial.prepare()
        save(result, trial.records)


if __name__ == "__main__":
    main()
