"""Oráculos independientes. Releen los archivos, nunca las salidas de los competidores."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sqlite3
import struct

from fixtures import COLUMNS, SEED, arguments, checked, compact, fingerprint, folder, require, save


def read_csv(source):
    stream = csv.reader(source, strict=True)
    require(next(stream) == COLUMNS, source.name)
    for row in stream:
        require(len(row) == len(COLUMNS), source.name)
        yield [*map(int, row[:7]), *row[7:]]


def input_rows(root, manifest):
    paths = sorted((root / "shards").glob("shard*"))
    require(len(paths) == len(manifest["files"]), "Número de archivos")
    for path in paths:
        expected = manifest["files"][path.name]
        require(fingerprint([path]) == {k: expected[k] for k in ("bytes", "sha256")}, path)
        number = 0
        with path.open("r", encoding="utf-8", newline="") as source:
            records = (read_csv(source) if path.suffix == ".csv" else
                       ([obj[k] for k in COLUMNS] for obj in map(json.loads, source)))
            for record in records:
                number += 1
                yield record
        require(number == expected["rows"], path.name)


def numeric(values):
    return (",".join(map(str, values)) + "\n").encode("ascii")


def csv_reference(root, manifest):
    rows = manifest["rows"]
    sums, groups = [0] * 11, defaultdict(list)
    database = root / "pairs.sqlite"
    database.unlink(missing_ok=True)
    connection = sqlite3.connect(database)
    try:
        connection.execute("PRAGMA temp_store=FILE")
        connection.execute("CREATE TABLE pairs(id INTEGER PRIMARY KEY, amount INTEGER)")

        def pairs():
            for record in input_rows(root, manifest):
                sums[0] += 1
                require(record[0] == sums[0], record[0])
                for j, value in enumerate(record, 1):
                    sums[j] += value if j < 8 else len(value.encode("utf-8"))
                if record[6] == 1 and record[5] >= 0:
                    groups[record[4]].append(record[5])
                yield record[0], record[5]

        connection.executemany("INSERT INTO pairs VALUES (?,?)", pairs())
        connection.commit()
        require(sums[:2] == [rows, rows*(rows+1)//2], sums)
        (root / "C1").write_bytes(numeric(sums))
        totals = [(p, len(v), len(v), sum(v), min(v), max(v)) for p, v in groups.items()]
        totals.sort(key=lambda item: (-item[3], -item[1], item[0]))
        (root / "C2").write_bytes(b"".join(map(numeric, totals)))
        (root / "C2top").write_bytes(b"".join(map(numeric, totals[:30])))
        first = []
        with (root / "C3").open("wb") as stream:
            for (key,) in connection.execute("SELECT id FROM pairs ORDER BY amount DESC,id"):
                stream.write(struct.pack("<q", key))
                if len(first) < 100:
                    first.append(key)
        (root / "C4").write_bytes(struct.pack("<100q", *first))
    finally:
        connection.close()
        database.unlink(missing_ok=True)
    counts = dict(selected=sum(map(len, groups.values())), groups=len(groups),
                  sum_id=sums[1], first_ids=first[:4], first_group=totals[0])
    if rows == SEED:
        require(counts["selected"] == 781511 and len(groups) == 20000, counts)
        require(sums[1] == 20480003200000, counts)
    outputs = {k: checked(k, [root / k], rows) for k in ("C1", "C2", "C2top", "C3", "C4")}
    return dict(counts=counts, outputs=outputs)


def report(records, query):
    values = defaultdict(list)
    amounts = []
    for timestamp, product, amount in records:
        if query["start"] <= timestamp < query["end"] and amount >= query["min_amount"]:
            amounts.append(amount)
            values[product].append(amount)
    products = [dict(product=p, count=len(v), sum=sum(v)) for p, v in values.items()]
    products.sort(key=lambda g: (-g["sum"], -g["count"], g["product"]))
    return dict(count=len(amounts), sum=sum(amounts), min=min(amounts, default=None),
                max=max(amounts, default=None), top=products[:query["k"]])


def mixed_reference(root, manifest):
    queries = list(map(json.loads, (root / "queries.jsonl").read_text().splitlines()))
    require(len(queries) == 1200, "Número de consultas")
    gets = {q["id"]: None for q in queries if q["op"] == "get"}
    accounts = {q["account"]: [] for q in queries if q["op"] == "account"}
    last = max(q["end"] for q in queries if "end" in q)
    products = defaultdict(list)
    channels = Counter()
    for record in input_rows(root, manifest):
        key, account, timestamp, region, product, amount, status, channel = record[:8]
        channels[channel] += 1
        if key in gets:
            gets[key] = dict(zip(COLUMNS, record, strict=True))
        if timestamp < last:
            products[region, status].append((timestamp, product, amount))
            if account in accounts:
                accounts[account].append(dict(zip(COLUMNS, record, strict=True)))
    rows = manifest["rows"]
    require(channels["pos"] == rows // 2 and sum(channels.values()) == rows, channels)
    missing = empty = 0
    with (root / "M").open("w", encoding="utf-8", newline="") as out:
        out.write(compact(dict(ready=True, records=rows, json=rows//2, csv=rows//2)))
        for j, q in enumerate(queries):
            require(j == q["qid"], j)
            result = dict(qid=j, op=q["op"])
            if q["op"] == "get":
                result["row"] = gets[q["id"]]
                missing += result["row"] is None
            elif q["op"] == "account":
                subset = [r for r in accounts[q["account"]] if q["start"] <= r["ts"] < q["end"]]
                subset.sort(key=lambda r: (-r["ts"], r["id"]))
                empty += not subset
                result.update(count=len(subset), sum=sum(r["amount"] for r in subset),
                              rows=subset[:q["limit"]])
            else:
                result.update(report(products[q["region"], q["status"]], q))
            out.write(compact(result))
    require(missing == 40, missing)
    outputs = dict(M=checked("M", [root / "M"], rows),
                   answers=checked("answers", [root / "M"], rows, True))
    return dict(counts=dict(channels=channels, missing=missing, empty_accounts=empty), outputs=outputs)


def reference(profile, rows):
    root = folder(profile, rows)
    manifest = json.loads((root / "manifest.json").read_text())
    require(manifest["rows"] == rows and manifest["profile"] == profile, manifest["rows"])
    result = (csv_reference if profile == "csv" else mixed_reference)(root, manifest)
    result["oracle"] = fingerprint([Path(__file__)])
    save(root / "oracle.json", result)
    return result


if __name__ == "__main__":
    args = arguments()
    print(reference(args.profile, args.rows))
