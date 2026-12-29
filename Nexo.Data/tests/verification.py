"""Controles negativos del verificador sobre copias de las evidencias de los pilotos."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
from verify_results import dialect_probe, inspect, read, resources_probe, verify

WORK = Path(os.environ.get("NEXO_DATA_WORK", ROOT / "bench" / ".work")).resolve() / "verification"
RESULTS = ROOT / "bench" / "results"

CASES = {
    "resources": [
        (("fields",), []),
        (("control_kib",), [200000, 200000]),
        (("control_kib",), [9000, 14000]),
        (("control_kib",), [9000]),
        (("unit", "rss_kib"), 0),
        (("unit", "rss_kib"), 262144),
        (("heap", "rss_kib"), -10),
        (("normal_rss_kib",), 0),
        (("instrumented_rss_kib",), 0),
        (("reader", "peak_add"), 0),
        (("sparse", "before"), 0),
        (("heap", "final_text"), 0),
        (("reverse", "peak_text"), 265),
        (("fields", 2, "bytes"), 65536),
        (("fields", 0, "growth"), []),
        (("fields", 0, "growth", 0), 200),
        (("fields", 3, "examined"), 0),
        (("fields", 4, "discarded"), False),
        (("fields", 4, "retained"), 1048576),
        (("fields", 1, "to_text"), 99),
        (("costs_sha256",), "0"*64),
    ],
    "dialect": [
        (("compiled", "count"), 0),
        (("interpreted", "count"), 0),
        (("interpreted", "sha256"), "7"*64),
        (("compiled", "seconds"), 0),
        (("invalid_mutations",), 499),
        (("directed",), 10),
    ],
    "csv-6400": [
        (("environment", "code"), {}),
        (("environment", "code", "bench/main.n", "sha256"), "a"*64),
        (("manifest", "files", "shard000.csv", "sha256"), "z"*64),
        (("oracle", "outputs", "C2", "bytes"), 1),
        (("series", 0, "before", "rss_kib"), 25000),
        (("series", 0, "before", "status"), 1),
        (("series", 0, "after", "elapsed_ns"), 0),
        (("series", 0, "samples", 1, "version"), "0.0"),
        (("series", 0, "samples", 2, "spilled_bytes"), -1),
        (("series", 0, "samples", 0, "workers"), 2),
        (("checks", "plans", "C1"), ""),
        (("checks", "one", "bytes"), 0),
    ],
    "mixed-6400": [
        (("environment", "code"), {}),
        (("checks", "provenance", "meter"), "4"*64),
        (("checks", "edges"), []),
        (("series", 0, "before", "raw", "estado"), 1),
        (("series", 0, "before", "raw", "GiB"), 22),
        (("series", 0, "after", "raw", "exe"), "original"),
        (("series", 1, "fifo", "original", "bytes"), 75),
        (("series", 1, "fifo", "integrated", "answers_ns"), 0),
        (("series", 1, "samples", 0, "ready_ns"), -2),
    ],
}


def main():
    verify(RESULTS, True)
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        for name, changes in CASES.items():
            original = read(RESULTS / (name + ".json"))
            for path, value in changes:
                changed = deepcopy(original)
                item = changed
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
                try:
                    if name == "resources":
                        resources_probe(changed)
                    elif name == "dialect":
                        dialect_probe(changed)
                    else:
                        target = Path(tmp) / (name + ".json")
                        target.write_text(json.dumps(changed))
                        inspect(target, name.split("-")[0], 6400)
                except ValueError:
                    continue
                raise AssertionError((name, path, value))
    print(f"Rechazadas las {sum(map(len, CASES.values()))} alteraciones de control.")


if __name__ == "__main__":
    main()
