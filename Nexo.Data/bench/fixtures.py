"""Datos reproducibles de los perfiles sintéticos C y M. No ejecuta el producto."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("NEXO_DATA_WORK", HERE / ".work")).resolve()
SEED = 6_400_000
COLUMNS = "id account ts region product amount status channel merchant note".split()
SIZES = (6_400, 640_000, SEED)
REVISION = "4badaa41d921902731fe644de9a8f8d27aefe680"
CONTROL = "29a14acbb0d636b0318acf90d5220fc3160227ccc6f915c21857676f11f45040"
# Fijados por la validación independiente, antes de medir el código bajo prueba.
LARGE = {
    "csv": (439020125, "49990c472b7091e3747d84f47bf6aa47aa017b7fac472cd368ba65abe8d3edf1"),
    "C1": (126, "aaf9bfbacf942671bb0224e7a0405189ca28a7a268a301dfa3eaf6862c11e31e"),
    "C2": (781934, "ea6d5769f02108bf45bcc4aaceefd9c8673029eb4b8621f4f0b171ef27255b43"),
    "C3": (51200000, "0e14b442e88c937bdce46dc068f316d481505958c68bdfedec89f146ebb59422"),
    "C4": (800, "50982dba1902a913f5623cff67c49fe91d27ef32b61784ad53877088c416176a"),
    "mixed.csv": (885892301, "1860214ab4fa9569c11f007b0c8485ef6eddd1f16250911f14b83b66e9fc8fe2"),
    "mixed.jsonl": (1181518362, "2db61e9e7c987ccbc0b3c37b6c83401e7ce145e4adb0635b0e94c2c5839495e9"),
    "queries": (95588, "faaf8e383a01984366f3e0623ac24536faa7a2398b27bc4c23e0f80675bd7254"),
    "M": (850282, "4b7c2a8e71f85ab036913400ef68fa6489dbc4c3a4f8f9fd165782f31891ef51"),
    "answers": (850220, "8934e28967ef9a4facf344fa06fb0743e6830c59263a47c8c9f606dccd411c31"),
}


def require(ok, context):
    if not ok:
        raise ValueError(context)


def fingerprint(paths, skip_line=False):
    size = 0
    digest = hashlib.sha256()
    for path in paths:
        with path.open("rb") as stream:
            if skip_line:
                stream.readline()
            while chunk := stream.read(65536):
                size += len(chunk)
                digest.update(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def checked(label, paths, rows, skip_line=False):
    record = fingerprint(paths, skip_line)
    if rows == SEED and label in LARGE:
        require((record["bytes"], record["sha256"]) == LARGE[label], (label, record))
    return record


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def folder(profile, rows):
    return WORK / f"{profile}-{rows}"


def row(i, random32, mixed):
    a, b, c, d, e, f = (random32(32) for _ in range(6))
    merchant = f"Tienda {i % 4096}" + (', "Norte"' if i % 17 == 0 else "")
    note = "pedido" if i % 13 else "café"
    if i % 97 == 0:
        note += "\nsegunda línea"
    if mixed:
        note += "x" * 208
    channel = ("web" if i % 4 == 0 else "app") if mixed and i % 2 == 0 else "pos"
    return [i + 1, 1 + a % 1_000_000 if i % 20 else 1, 1_700_000_000 + b % 31_536_000,
            c % 32, 1 + d % 20_000, e % 200_000_001 - 100_000_000, f % 4, channel, merchant, note]


def write_queries(path, rows, accounts):
    with path.open("w", encoding="utf-8", newline="") as out:
        for j in range(400):
            p = (j * 15485863) % rows
            start = 1700000000 + (j * 7919) % 31536000
            end = min(1731536000, start + 2592000)
            out.write(compact(dict(qid=3*j, op="get", id=p+1 if j % 10 else rows+1+j)))
            out.write(compact(dict(qid=3*j+1, op="account", account=accounts[p], start=start,
                                   end=end, limit=1+j % 100)))
            out.write(compact(dict(qid=3*j+2, op="report", region=j % 32, start=start, end=end,
                                   status=(j // 32) % 4, min_amount=(j % 5-2)*10000000, k=1+j % 30)))


def generate(profile, rows):
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 14), sys.version)
    require(profile in ("csv", "mixed") and rows in SIZES, (profile, rows))
    mixed = profile == "mixed"
    root = folder(profile, rows)
    data = root / "shards"
    data.mkdir(parents=True, exist_ok=True)
    accounts = {(j * 15485863) % rows: None for j in range(400)}
    get = random.Random(SEED).getrandbits
    count = rows // 64
    sample = []
    for shard in range(64):
        name = data / f"shard{shard:03d}"
        with name.with_suffix(".csv").open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(COLUMNS)
            json_out = name.with_suffix(".jsonl").open("w", encoding="utf-8", newline="") if mixed else None
            try:
                for i in range(shard * count, (shard+1) * count):
                    values = row(i, get, mixed)
                    if i < 3:
                        sample.append(values)
                    if mixed and i in accounts:
                        accounts[i] = values[1]
                    if mixed and i % 2 == 0:
                        json_out.write(compact(dict(zip(COLUMNS, values, strict=True))))
                    else:
                        writer.writerow(values)
            finally:
                if json_out:
                    json_out.close()
    inputs = {}
    files = {}
    if mixed:
        write_queries(root / "queries.jsonl", rows, accounts)
        inputs["queries"] = checked("queries", [root / "queries.jsonl"], rows)
    for suffix in ["csv", "jsonl"] if mixed else ["csv"]:
        paths = sorted(data.glob(f"*.{suffix}"))
        require(len(paths) == 64, paths)
        for path in paths:
            files[path.name] = dict(rows=count // (2 if mixed else 1), **fingerprint([path]))
        key = f"mixed.{suffix}" if mixed else "csv"
        inputs[key] = checked(key, paths, rows)
    manifest = dict(profile=profile, synthetic=True, seed=SEED, rows=rows, first=sample,
                    python=sys.version.split()[0], generator=fingerprint([Path(__file__)]),
                    files=files, inputs=inputs)
    save(root / "manifest.json", manifest)
    return manifest


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=("csv", "mixed"), required=True)
    parser.add_argument("--rows", type=int, choices=SIZES, default=SEED)
    return parser.parse_args()


if __name__ == "__main__":
    args = arguments()
    print(generate(args.profile, args.rows)["inputs"])
