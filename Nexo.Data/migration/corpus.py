"""Audita los insumos existentes en lectura, sin llamar a csv_setup ni a run.py."""
import argparse
import csv
import io
from pathlib import Path
import random
import tempfile

from common import (HISTORY, INPUT, ONE, RESULTS, ROOT, SEED, SETS, WORK, checked,
                    fingerprint, read, require, same_record, save, setup, utc)
from fixtures import COLUMNS, compact, row, write_queries
from oracle import csv_reference, mixed_reference
from run import same


def expected(name):
    original = read(HISTORY / (name + ".json"))
    result = dict(manifest=original["manifest"], oracle=original["oracle"])
    if name.startswith("csv"):
        result["one"] = original["checks"]["one"]
    return result


def audit(name):
    root = INPUT / name
    record = expected(name)
    manifest, oracle = record["manifest"], record["oracle"]
    same_record(read(root / "manifest.json"), manifest, name)
    same_record(read(root / "oracle.json"), oracle, name)
    same_record(manifest["generator"], fingerprint([ROOT / "bench/fixtures.py"]), "Generador")
    same_record(oracle["oracle"], fingerprint([ROOT / "bench/oracle.py"]), "Oráculo")
    mixed = name.startswith("mixed")
    rows = int(name.split("-")[1])
    require(set(p.name for p in (root / "shards").iterdir()) == set(manifest["files"]), name)
    for suffix in (["csv", "jsonl"] if mixed else ["csv"]):
        paths = [root / "shards" / f"shard{i:03d}.{suffix}" for i in range(64)]
        key = "mixed." + suffix if mixed else suffix
        same_record(checked(key, paths, rows), manifest["inputs"][key], key)
        for path in paths:
            # El único LF interior del generador va seguido del literal «segunda línea».
            data = path.read_bytes()
            n = data.count(b"\n")
            if suffix == "csv":
                n -= 1 + data.count("\nsegunda línea".encode())
            require(n == rows // len(manifest["files"]), path)
            same_record(dict(rows=n, **fingerprint([path])), manifest["files"][path.name], path)
    for key, value in oracle["outputs"].items():
        answers = key == "answers"
        same_record(checked(key, [root / ("M" if answers else key)], rows, answers), value, key)
    if mixed:
        same_record(checked("queries", [root / "queries.jsonl"], rows), manifest["inputs"]["queries"], name)
    else:
        same_record(fingerprint([root / "one.csv"]), record["one"], "Archivo único")
        if rows == SEED:
            require(record["one"] == dict(bytes=439016030, sha256=ONE), name)
        with (root / "C3").open("rb") as perm:
            require(perm.read(800) == (root / "C4").read_bytes(), "Prefijo C3")
        require(b"".join((root / "C2").read_bytes().splitlines(True)[:30]) ==
                (root / "C2top").read_bytes(), "Prefijo C2")
    return record


def regenerate(name, folder, manifest):
    """Regenera en memoria una partición cada vez y contrasta también el archivo único."""
    rows, mixed = manifest["rows"], manifest["profile"] == "mixed"
    get = random.Random(SEED).getrandbits
    accounts = {(j * 15485863) % rows: None for j in range(400)}
    single = (INPUT / name / "one.csv").open("rb") if not mixed else None
    try:
        for i in range(64):
            out = io.StringIO(newline="")
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(COLUMNS)
            lines = io.BytesIO()
            for j in range(i * rows // 64, (i+1) * rows // 64):
                values = row(j, get, mixed)
                if mixed and j in accounts:
                    accounts[j] = values[1]
                if mixed and not j % 2:
                    lines.write(compact(dict(zip(COLUMNS, values, strict=True))).encode())
                else:
                    writer.writerow(values)
            path = INPUT / name / "shards" / f"shard{i:03d}"
            raw = out.getvalue().encode()
            require(raw == path.with_suffix(".csv").read_bytes(), path)
            if single:
                part = raw if not i else raw.split(b"\n", 1)[1]
                require(single.read(len(part)) == part, i)
            else:
                require(lines.getvalue() == path.with_suffix(".jsonl").read_bytes(), i)
        if single:
            require(not single.read(1), "Sufijo de archivo único")
        else:
            write_queries(folder / "queries.jsonl", rows, accounts)
            same(folder / "queries.jsonl", INPUT / name / "queries.jsonl")
    finally:
        if single:
            single.close()


def validate(name):
    start = utc()
    data = audit(name)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        regenerate(name, root, data["manifest"])
        # Solo input_rows abre estas particiones, siempre en modo lectura.
        (root / "shards").symlink_to(INPUT / name / "shards", target_is_directory=True)
        validate_rows = mixed_reference if name.startswith("mixed") else csv_reference
        computed = validate_rows(root, data["manifest"])
        for key in computed["outputs"]:
            if key != "answers":
                same(root / key, INPUT / name / key)
        computed["oracle"] = fingerprint([ROOT / "bench/oracle.py"])
        same_record(computed, data["oracle"], name)
    return dict(start=start, end=utc(), **data)


if __name__ == "__main__":
    setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=[*SETS, "all"], default="all", nargs="?")
    args = parser.parse_args()
    for name in SETS if args.name == "all" else [args.name]:
        print(name, utc(), flush=True)
        save(RESULTS / "corpus" / (name + ".json"), validate(name))
