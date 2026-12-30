"""Cliente de los dos paquetes sin instrumentar. Todos los controles se ejecutan sin cronómetro."""
import argparse
import csv
from io import StringIO
from itertools import product
import operator
from pathlib import Path
import subprocess

from build import MANIFEST
from common import (BASE, DEST, HERE, RESULTS, WORK, compiler, digest, files, fingerprint,
                    inventory, read, require, same_record, save, setup, tree, utc)
from history import extract
from verify import hash_record, stamp

ITEMS = ["guard.n.in", "views.n.in", "check_views.py"]
COMMANDS = [["nexo", "lock"], ["nexo", "check"], ["nexo", "build", "--no-hot", "-o", "views"]]
MODES = {"run": ["nexo", "run", "--no-hot"], "exe": ["./views", "wide"]}
LITERALS = ['""""', "", "NA", "á", "a"*22, "a"*23, "a"*24, "a"*23+"b",
            "é", "e\u0301", "💱", "\ufeff", "\x00", "x\x00y", "x\r\ny", "ñ;,\t|"]
SEPARATORS = [",", ";", "\t", "|"]
TOKENS = ["NA", "", "á"]


def quote(value, sep, token):
    if value is None:
        return token
    special = value == token or value.startswith("\ufeff") or any(c in value for c in (sep, "\n", "\r", '"'))
    return '"' + value.replace('"', '""') + '"' if special else value


def fixture(full):
    alphabet = 'a"á𐀀\x00\t,;\r\n|\ufeff'
    data = [None] + LITERALS + [None, "a"*23+"z", 'z'*255+'"', '"""x"""', "NA\ufeff", "\ufeffNA"]
    if full:
        data.extend("".join(row) for n in (1, 2, 3) for row in product(alphabet, repeat=n))
        data += [None, ""] + [s * 1024 for s in ['"', "a", "á", "𐀀"]]
    raw = "".join(f"{i}," + ('NA' if v is None else '"' + v.replace('"', '""') + '"') + "\n"
                  for i, v in enumerate(data))
    parts = []
    for s, token in product(SEPARATORS, TOKENS):
        rows = [f"id{s}v\n"] + [f"{i}{s}{quote(v,s,token)}\n" for i, v in enumerate(data)]
        encoded = "".join(rows)
        parsed = csv.reader(StringIO(encoded, newline=""), delimiter=s, strict=True)
        assert list(parsed) == [["id","v"]] + [[str(i), token if v is None else v] for i, v in enumerate(data)]
        parts.append(encoded)
    for value in LITERALS:
        for rel in (operator.eq, operator.ne, operator.lt, operator.le, operator.gt, operator.ge,
                    operator.is_, operator.is_not):
            rows = ["v,id\n"]
            for i, v in enumerate(data):
                match = (rel(v, None) if rel in (operator.is_, operator.is_not)
                         else v is not None and rel(v.encode(), value.encode()))
                if match:
                    rows.append(f"{quote(v, ',', 'NA')},{i}\n")
            parts.append("".join(rows))
    return len(data), raw.encode(), [item.encode() for item in parts]


def source():
    prefix, _ = (HERE / "guard.n.in").read_text().split("fn Main()")
    return ("use std.fs;\nuse std.console;\n" + prefix + (HERE / "views.n.in").read_text()).encode()


def frame(chunks):
    return b"".join(str(len(chunk)).encode() + b" " + chunk for chunk in chunks)


def expected(mode):
    count, csv_data, parts = fixture(mode == "exe")
    return dict(rows=count, input=digest(csv_data), output=digest(frame(parts)), queries=len(parts),
                cmd=MODES[mode], quotas=64, widths=[64, 65, 1024] if mode == "exe" else [64, 65])


def package(revision):
    names = inventory(revision)
    return {k: v for k, v in names.items() if k in ("data.n", "nexo.toml", "engine.n") or k.startswith("engine/")}


def verify(record, candidate):
    same_record(record["tools"], files(HERE, ITEMS), "Fuente del control")
    same_record(record["client"], digest(source()), "Cliente compuesto")
    same_record(record["manifest"], digest(MANIFEST.encode()), "Dependencia externa")
    require(stamp(record["start"]) < stamp(record["end"]), "Cronología")
    require(record["compiler"]["revision"] == DEST, "Destino incorrecto")
    same_record(record["compiler"], read(HERE / "evidence/compiler/B.json")["compiler"], "Compilador")
    for side, revision in (("A", BASE), ("B", candidate)):
        data = record[side]
        require(data["package"] == revision and data["tree"] == tree(revision), "Revisión")
        same_record(data["sources"], package(revision), "Fuentes del paquete")
        same_record(data["build"], COMMANDS, "Órdenes del cliente")
        same_record(data["samples"], {mode: expected(mode) for mode in MODES}, "Vistas y cuotas")
        hash_record(data["executable"])
        hash_record(data["lock"])
    require(record["A"]["lock"] != record["B"]["lock"], "El bloqueo no identificó el cambio")


def collect(candidate):
    setup()
    env, identity = compiler(DEST)
    report = dict(start=utc(), compiler=identity, tools=files(HERE, ITEMS),
                  client=digest(source()), manifest=digest(MANIFEST.encode()))
    for side, revision in (("A", BASE), ("B", candidate)):
        home = WORK / "views" / side
        root = extract(revision, home)
        folder = home / "client"
        folder.mkdir()
        (folder / "main.n").write_bytes(source())
        (folder / "nexo.toml").write_text(MANIFEST)
        for cmd in COMMANDS:
            subprocess.run(cmd, cwd=folder, env=env, capture_output=True, timeout=120, check=True)
        samples = {}
        report[side] = dict(package=revision, tree=tree(revision), sources=files(root, package(revision)),
                            build=COMMANDS, lock=fingerprint([folder / "nexo.lock"]),
                            executable=fingerprint([folder / "views"]), samples=samples)
        for mode, cmd in MODES.items():
            _, csv_data, parts = fixture(mode == "exe")
            (folder / "rows.csv").write_bytes(csv_data)
            proc = subprocess.run(cmd, cwd=folder, env=env, capture_output=True, timeout=120)
            require(not proc.returncode and not proc.stderr, (cmd, proc.stderr[:512]))
            require(proc.stdout == frame(parts), (side, mode, digest(proc.stdout)))
            samples[mode] = expected(mode)
    report["end"] = utc()
    verify(report, candidate)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--product", required=True)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        verify(read(args.check / "views.json"), args.product)
    else:
        path = RESULTS / "views.json"
        require(not path.exists(), "Ya se completó este control")
        save(path, collect(args.product))
