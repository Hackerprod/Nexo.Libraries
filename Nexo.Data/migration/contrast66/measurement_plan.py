#!/usr/bin/env python3
"""Emite el plan C/D de celdas y orden pareado, sin lanzar ni medir procesos."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCALES = (6400, 640000, 6400000)


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def cells() -> list[dict[str, object]]:
    result = []
    for program, scales, workers in (
        ("C1", SCALES, (1,)), ("C2", SCALES, (1, 4)),
        ("C2one", (6400, 6400000), (1,)), ("C3", SCALES, (1,)), ("C4", SCALES, (1,)),
    ):
        for rows in scales:
            for count in workers:
                result.append({"program": program, "rows": rows, "workers": count,
                               "channel": "file", "control": "product-oracle"})
    for program in ("original", "integrated"):
        for rows in (6400, 6400000):
            for count in (1, 4):
                for channel in ("pipe", "pty"):
                    result.append({"program": "M-" + program, "rows": rows, "workers": count,
                                   "channel": channel, "control": "M-oracle"})
    return result


def order(reverse: bool) -> dict[str, object]:
    first = ("B", "A") if reverse else ("A", "B")
    other = ("A", "B") if reverse else ("B", "A")
    pairs = [first if index % 2 == 0 else other for index in range(6)]
    counts = {"AB": sum(pair == ("A", "B") for pair in pairs),
              "BA": sum(pair == ("B", "A") for pair in pairs)}
    require(counts == {"AB": 3, "BA": 3}, "pair orders must be balanced three and three")
    return {"warmup": list(first), "pairs": [list(pair) for pair in pairs], "counts": counts}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--role", choices=("C", "D"), required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists(), "refusing to overwrite plan")
    reverse = args.role == "D"
    plan = {
        "schema": "nexo-data-measurement-plan-v1",
        "role": args.role,
        "authorized_execution": False,
        "c_cells": cells(),
        "warmups_per_variant_per_cell": 1,
        "measured_pairs_per_cell": 6,
        "sample_order": order(reverse),
        "controls": {"same_channel_before_after": "/bin/true", "max_kib": 24576,
                     "max_delta_kib": 4096, "launch_dominated_margin_kib": 2048},
        "retained": ["raw stdout/stderr", "exit states", "12 measured absolute timings per cell",
                     "two warmup timings", "six pair ratios", "six pair differences", "median", "MAD",
                     "min/max", "absolute RSS including warmups", "CPU process time"],
        "instrumentation_policy": "instrumented and traced builds are correctness-only; never timed",
        "timing_status": "closed until explicit coordinator authorization",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(plan, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(f"Wrote non-executing plan for {len(plan['c_cells'])} cells")


if __name__ == "__main__":
    main()
