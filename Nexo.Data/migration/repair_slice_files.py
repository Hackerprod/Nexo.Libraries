"""Recuenta comillas, coordenadas y bytes en los CSV sin usar el lector de Data."""
import argparse
import csv
from io import BytesIO, TextIOWrapper
from pathlib import Path

from common import HERE, HISTORY, INPUT, RESULTS, SETS, digest, files, read, require, same_record, save, utc
from verify import stamp

HEADER = "id account ts region product amount status channel merchant note".split()
TOOLS = ["repair_slice_files.py"]


def spec(name):
    profile, amount = name.split("-")
    return profile == "mixed", int(amount)


def expected(name, shard):
    mixed, n = spec(name)
    step = 2 if mixed else 1
    origin = shard * (n // 64) + int(mixed)
    rows = n // (64 * step)
    indices = [i for i in range(origin + (-origin) % 17, origin + rows * step, 17) if not mixed or i % 2]
    merchant = sum(len(f'Tienda {i % 4096}, "Norte"') for i in indices)
    positions = b"".join(i.to_bytes(8,"little") for i in indices)
    return dict(rows=rows, Escape=len(indices), Pairs=2*len(indices), Copied=merchant,
                EscapedBytes=merchant+2*len(indices), positions=digest(positions))


def inspect(name):
    start = utc()
    tools = files(HERE, TOOLS)
    mixed, n = spec(name)
    result = []
    manifest = read(HISTORY/(name+".json"))["manifest"]
    for shard in range(64):
        file = f"shard{shard:03}.csv"
        raw = (INPUT/name/"shards"/file).read_bytes()
        ids = bytearray()
        pairs = escaped = copied = retained = rows = 0
        with TextIOWrapper(BytesIO(raw), newline="", encoding="utf-8", errors="strict") as stream:
            reader = csv.reader(stream, strict=True)
            same_record(next(reader), HEADER, "Cabecera")
            for fields in reader:
                i = shard * (n//64) + rows * (2 if mixed else 1) + int(mixed)
                require(len(fields)==10 and int(fields[0])==i+1, "Fila y orden del archivo")
                a,b,c = fields[7:]
                require('"' not in a and '"' not in c, "Escapes fuera del comercio")
                retained += len(a.encode())+len(b.encode())+len(c.encode())
                if '"' in b:
                    require(b.count('"')==2 and b.endswith(', "Norte"'), "Contenido con escapes")
                    ids.extend(i.to_bytes(8,"little"))
                    escaped += 1
                    pairs += b.count('"')
                    copied += len(b.encode())
                rows += 1
        signature = dict(rows=rows, **digest(raw))
        same_record(signature, manifest["files"][file], "Huella del archivo contado")
        require(raw.count(b'""')==pairs and raw.count(b'""Norte""')==escaped, "Pares de comillas del CSV")
        result.append(dict(file=file, source=signature, rows=rows, Retained=retained, Escape=escaped,
                           Pairs=pairs, Copied=copied, EscapedBytes=copied+pairs, positions=digest(bytes(ids))))
    same_record(tools, files(HERE, TOOLS), "Instrumento de recuento")
    return dict(name=name, start=start, end=utc(), tools=tools, files=result)


def check(row, name):
    require(row["name"]==name and stamp(row["start"])<stamp(row["end"]), "Identidad del recuento")
    same_record(row["tools"], files(HERE, TOOLS), "Instrumento de recuento")
    manifest = read(HISTORY/(name+".json"))["manifest"]
    require(len(row["files"])==64, "Conjunto de 64 CSV")
    for shard, observed in enumerate(row["files"]):
        file = f"shard{shard:03}.csv"
        require(observed["file"]==file and 0<observed["Copied"]<=observed["Retained"], "Bytes de texto")
        same_record(observed["source"], manifest["files"][file], "Huella CSV")
        target = expected(name,shard)
        same_record({k:observed[k] for k in target}, target, "Posiciones, pares y bytes por archivo")


def align(inputs, row):
    mixed, n = spec(inputs["name"])
    require(row["rows"]==n and row["case"]==("M" if mixed else "C1"), "Comparación de archivos y cargas")
    for shard, observed in enumerate(inputs["files"]):
        actual = row["counters"][str(2*shard+1 if mixed else shard)]
        for key in ("Escape", "Pairs", "Copied", "EscapedBytes", "Retained"):
            same_record(actual.get(key,0), observed[key], f"{key} en {observed['file']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sets", nargs="+", choices=SETS)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    for name in args.sets:
        path = (args.check or RESULTS)/"csv-inputs"/(name+".json")
        if not args.check and not path.exists():
            save(path, inspect(name))
        row = read(path)
        check(row, name)
        print(name, {key:sum(x[key] for x in row["files"])
                     for key in ("Escape", "Pairs", "Copied", "EscapedBytes", "Retained")}, flush=True)
