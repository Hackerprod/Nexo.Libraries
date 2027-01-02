#!/usr/bin/env python3
"""Auditor versionado del esquema real C: runner usa program=original|integrated para M."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import statistics
from decimal import Decimal
from pathlib import Path

RUNNER_M_TO_PLAN = {"original": "M-original", "integrated": "M-integrated"}


def is_m_program(program: str) -> bool:
    return program in RUNNER_M_TO_PLAN


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def stream_equal(left: Path, right: Path) -> bool:
    if left.stat().st_size != right.stat().st_size:
        return False
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            x, y = a.read(1024 * 1024), b.read(1024 * 1024)
            if x != y:
                return False
            if not x:
                return True


def captured(evidence: Path, sample_dir: Path, relative: str, expected: object, label: str) -> None:
    candidate = Path(relative)
    require(not candidate.is_absolute() and ".." not in candidate.parts, f"unsafe {label} path")
    path = sample_dir / candidate
    require(path.is_file() and not path.is_symlink(), f"missing {label} capture")
    require(identity(path) == expected, f"{label} capture identity mismatch")


def verify_raw_control(evidence: Path, key: str, side: str, when: str, control: dict) -> None:
    folder = evidence / key / f"control-{when}-{side}"
    require(folder.is_dir() and not folder.is_symlink(), f"missing control capture {key}/{when}/{side}")
    path_names = (("meter.stdout", "meter.stderr") if control["raw"].get("meter") is not None
                  else ("launcher.stdout", "launcher.stderr"))
    raw = control["raw"]
    require(raw.get("status") == control.get("status") == 0, f"control status mismatch {key}/{when}/{side}")
    if path_names[0] == "meter.stdout":
        captured(evidence, folder, path_names[0], raw["stdout"], "control meter stdout")
        captured(evidence, folder, path_names[1], raw["stderr"], "control meter stderr")
        meter = raw.get("meter") or {}
        require(json.loads((folder / path_names[0]).read_text(encoding="utf-8")) == meter,
                f"M control stdout JSON mismatch {key}/{when}/{side}")
        require(meter.get("estado") == 0 and meter.get("filas") == 0 and
                meter.get("salida") == hashlib.sha256(b"").hexdigest()[:16],
                f"M pipe /bin/true control payload mismatch {key}/{when}/{side}")
        expected_rss = float(Decimal(str(meter.get("GiB", 0))) * Decimal(2**20))
        require(math.isclose(control.get("rss_kib", -1), expected_rss, rel_tol=0, abs_tol=1e-9),
                f"M pipe control RSS conversion mismatch {key}/{when}/{side}")
    else:
        captured(evidence, folder, path_names[0], raw["launcher_stdout"], "control launcher stdout")
        captured(evidence, folder, path_names[1], raw["launcher_stderr"], "control launcher stderr")
        launcher = raw.get("launcher") or {}
        require(json.loads((folder / path_names[0]).read_text(encoding="utf-8")) == launcher,
                f"launcher control stdout JSON mismatch {key}/{when}/{side}")
        require(launcher.get("status") == 0 and launcher.get("rss_kib") == control.get("rss_kib"),
                f"launcher control payload mismatch {key}/{when}/{side}")
    record_path = folder / "control.json"
    require(record_path.is_file() and json.loads(record_path.read_text(encoding="utf-8")) == control,
            f"control record mismatch {key}/{when}/{side}")


def gzip_identity(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with gzip.open(path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def expected_ready(rows: int) -> bytes:
    require(rows % 2 == 0, f"odd M row count {rows}")
    return f'{{"ready":true,"records":{rows},"json":{rows//2},"csv":{rows//2}}}\n'.encode()


def answer_identity(oracle_path: Path, rows: int) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with oracle_path.open("rb") as stream:
        ready = stream.readline()
        require(ready == expected_ready(rows), f"M ready line mismatch at scale {rows}")
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def reported_ns(value: object) -> int:
    number = Decimal(str(value))
    require(number >= 0 and number * 1000 == (number * 1000).to_integral_value(),
            ("meter seconds exceed reported 3-decimal resolution", value))
    return int(number * Decimal(1_000_000_000))


def reported_rss_kib(value: object) -> float:
    return float(Decimal(str(value)) * Decimal(2**20))


def check_m_inputs(inputs: Path) -> None:
    for rows in (6400, 6400000):
        folder = inputs / f"mixed-{rows}"
        oracle, queries = folder / "M", folder / "queries.jsonl"
        require(oracle.is_file() and queries.is_file(), f"missing M inputs {rows}")
        expected = answer_identity(oracle, rows)
        require(expected["bytes"] > 0 and len(expected["sha256"]) == 64, f"empty M answers {rows}")
        with queries.open("rb") as stream:
            require(sum(1 for _ in stream) == 1200, f"M query count differs from 1200 at scale {rows}")


def verify_output_semantics(sample: dict, cell: dict, inputs: Path, sample_dir: Path, label: str) -> None:
    program = cell["program"]
    is_pipe = is_m_program(program) and cell["channel"] == "pipe"
    if is_pipe:
        expected = answer_identity(inputs / f"mixed-{cell['rows']}" / "M", cell["rows"])
        meter = sample["launcher"].get("meter") or {}
        try:
            captured_meter = json.loads((sample_dir / "meter.stdout").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            raise SystemExit(f"error: invalid M pipe meter capture {label}: {error}")
        require(captured_meter == meter, f"M pipe meter capture JSON mismatch {label}")
        require(sample.get("output_match_basis") ==
                "meter-16-hex-prefix-and-1200-row-count; C02 separately verifies complete bytes" and
                sample.get("matched_oracle") is None and sample.get("matched_summary") is True and
                sample.get("output") is None and sample.get("oracle") == expected,
                f"M pipe must record summary-only match, not byte-exact output {label}")
        require(meter.get("estado") == 0 and meter.get("filas") == 1200 and
                meter.get("salida") == expected["sha256"][:16], f"M pipe meter summary mismatch {label}")
        metrics = sample["metrics"]
        require(metrics.get("wall_ns") == reported_ns(meter.get("total", 0)) and
                metrics.get("ready_ns") == reported_ns(meter.get("listo", 0)) and
                metrics.get("answers_ns") == reported_ns(meter.get("consultas", 0)) and
                metrics.get("cpu_s") == meter.get("cpu") and
                metrics.get("rss_kib") == reported_rss_kib(meter.get("GiB", 0)),
                f"M pipe metrics differ from rounded raw medidor values {label}")
        return
    require(sample.get("output_match_basis") == "byte-exact-output-against-oracle" and
            sample.get("matched_oracle") is True and sample.get("matched_summary") is None and
            sample.get("output") == sample.get("oracle"), f"byte-exact output identity mismatch {label}")
    if program.startswith("C"):
        oracle = inputs / f"csv-{cell['rows']}" / ("C2" if program == "C2one" else program)
        expected = identity(oracle)
        require(sample["output"] == sample["oracle"] == expected, f"CSV output/oracle identity {label}")
        try:
            app_result = json.loads((sample_dir / "application.stdout").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            raise SystemExit(f"error: missing C application metrics {label}: {error}")
    else:
        oracle = inputs / f"mixed-{cell['rows']}" / "M"
        expected = identity(oracle)
        require(sample["output"] == sample["oracle"] == expected and
                stream_equal(sample_dir / "application.stdout", oracle),
                f"M PTY output bytes mismatch {label}")
        app_result = None
    launcher = sample["launcher"].get("launcher") or {}
    metrics = sample["metrics"]
    require(metrics.get("wall_ns") == launcher.get("elapsed_ns") and
            metrics.get("cpu_s") == launcher.get("cpu_s") and
            metrics.get("rss_kib") == launcher.get("rss_kib"),
            f"launcher metrics differ from raw launcher values {label}")
    if app_result is not None:
        require(metrics.get("operation_ns") == app_result.get("ns"), f"C operation metric mismatch {label}")
    else:
        require(metrics.get("operation_ns") is None and
                metrics.get("ready_ns") == launcher.get("ready_ns") and
                metrics.get("answers_ns") == launcher.get("answers_ns"),
                f"M PTY phase metrics mismatch {label}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--input-reference", type=Path, required=True, help="C01 inputs-before.json")
    parser.add_argument("--binary-reference", type=Path, required=True, help="C01 evidence-binaries-c01.json")
    parser.add_argument("--plan-source", type=Path, required=True, help="fixed measurement_plan.py")
    parser.add_argument("--synthetic", action="store_true", help="accept only the named synthetic fixture authorization")
    args = parser.parse_args()
    inputs, evidence = args.inputs.resolve(strict=True), args.evidence.resolve(strict=True)
    check_m_inputs(inputs)
    reference = json.loads(args.input_reference.resolve(strict=True).read_text(encoding="utf-8"))
    binary_reference = json.loads(args.binary_reference.resolve(strict=True).read_text(encoding="utf-8"))
    plan_path = args.plan_source.resolve(strict=True)
    spec = importlib.util.spec_from_file_location("measurement_plan_c04fixed", plan_path)
    require(spec is not None and spec.loader is not None, "cannot load fixed measurement plan")
    plan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plan)
    manifest = json.loads((evidence / "manifest.json").read_text(encoding="utf-8"))
    require(manifest.get("schema") == "nexo-data-timed-series-v1", "wrong manifest schema")
    expected_authorization = "synthetic-preflight-c04fixed" if args.synthetic else "Data-C-546862c-20270102-01"
    expected_roles = ("C", "D") if args.synthetic else ("C",)
    require(manifest.get("authorization") == expected_authorization and manifest.get("role") in expected_roles,
            "wrong authorization/role for selected real/synthetic mode")
    require(manifest.get("timeout_seconds") == 300, "wrong full-cell timeout")
    require(manifest.get("meter_precision") == {
        "seconds_fields_decimals": 3, "cpu_seconds_decimals": 2, "GiB_fields_decimals": 3,
        "time_quantum_ns": 1000000,
        "zero_policy": "preserve raw zero; exclude from ratios and record pair index"},
        "medidor precision/zero policy changed")
    require(manifest.get("functional_references", {}).get("M_pipe_complete_bytes") ==
            "../evidence-transport-c02/README.md", "missing complete-byte M pipe reference")
    source_identity = manifest.get("input_identity")
    require(isinstance(source_identity, dict) and
            {k: source_identity.get(k) for k in ("product_tree", "sources", "datasets")} ==
            {k: reference.get(k) for k in ("product_tree", "sources", "datasets")},
            "product/data fingerprints differ from C01 reference")
    require(isinstance(manifest.get("launcher"), dict) and isinstance(manifest.get("meter"), dict),
            "missing fixed launcher/meter identities")
    binaries = manifest.get("initial_binaries")
    required_binary_keys = {f"{side}-{program}" for side in ("A", "B")
                            for program in ("C1", "C2", "C2one", "C3", "C4", "original", "integrated")}
    require(isinstance(binaries, dict) and set(binaries) == required_binary_keys,
            "initial binary inventory incomplete")
    require(all(isinstance(v, dict) and v.get("bytes", 0) > 0 and len(v.get("sha256", "")) == 64
                for v in binaries.values()), "invalid binary identity")
    ref_bins = binary_reference.get("binaries", {})
    c01_keys = {
        **{f"A-{name}": "base_bench" for name in ("C1", "C2", "C2one", "C3", "C4")},
        **{f"B-{name}": "pin_bench" for name in ("C1", "C2", "C2one", "C3", "C4")},
        "A-original": "base_m_original", "A-integrated": "base_m_integrated",
        "B-original": "pin_m_original", "B-integrated": "pin_m_integrated",
    }
    require(all(binaries[key] == ref_bins.get(ref_name) for key, ref_name in c01_keys.items()),
            "formal binary identities differ from C01")
    require(all(binaries[f"A-{program}"] != binaries[f"B-{program}"]
                for program in ("C1", "C2", "C2one", "C3", "C4", "original", "integrated")),
            "base and pin binary identities must differ")
    cells = manifest.get("cells")
    require(isinstance(cells, list) and len(cells) == 33, "expected 33 cells")
    expected_keys = set()
    for program, scales, workers in (("C1", (6400, 640000, 6400000), (1,)),
                                     ("C2", (6400, 640000, 6400000), (1, 4)),
                                     ("C2one", (6400, 6400000), (1,)),
                                     ("C3", (6400, 640000, 6400000), (1,)),
                                     ("C4", (6400, 640000, 6400000), (1,))):
        expected_keys.update("-".join(map(str, (program, rows, n, "file"))) for rows in scales for n in workers)
    expected_keys.update("-".join(map(str, (program, rows, n, channel)))
                         for program in ("original", "integrated") for rows in (6400, 6400000)
                         for n in (1, 4) for channel in ("pipe", "pty"))
    expected_order = [
        "-".join(map(str, (program, rows, workers, channel)))
        for program, scales, worker_counts in (
            ("C1", (6400, 640000, 6400000), (1,)),
            ("C2", (6400, 640000, 6400000), (1, 4)),
            ("C2one", (6400, 6400000), (1,)),
            ("C3", (6400, 640000, 6400000), (1,)),
            ("C4", (6400, 640000, 6400000), (1,)),
        )
        for rows in scales for workers in worker_counts for channel in ("file",)
    ]
    expected_order += [
        "-".join(map(str, (program, rows, workers, channel)))
        for program in ("original", "integrated") for rows in (6400, 6400000)
        for workers in (1, 4) for channel in ("pipe", "pty")
    ]
    actual_order = [r.get("key") for r in cells]
    require(actual_order == expected_order, "runner cell order differs from exact C matrix")
    records = {r["key"]: r for r in cells}
    require(len(records) == len(cells) and set(records) == expected_keys,
            "cell set mismatch or duplicate keys")
    plan_cells = plan.cells()
    require(isinstance(plan_cells, list) and len(plan_cells) == 33, "plan must contain 33 ordered cells")
    plan_order = []
    for cell in plan_cells:
        planned = cell["program"]
        runner_name = planned[2:] if planned in ("M-original", "M-integrated") else planned
        plan_order.append("-".join(map(str, (runner_name, cell["rows"], cell["workers"], cell["channel"]))))
    require(plan_order == expected_order, "ordered runner C/M matrix differs from fixed measurement plan")
    witnesses = set()
    growth = {}
    for key, record in records.items():
        cell = record["cell"]
        require(cell.get("program") in {"C1", "C2", "C2one", "C3", "C4", "original", "integrated"},
                f"unexpected runner program name {key}")
        require(record["role"] == manifest["role"], f"role mismatch {key}")
        require(len(record["warmups"]) == 2 and len(record["samples"]) == 12, f"sample count {key}")
        wanted_pairs = [["A", "B"], ["B", "A"]] * 3
        if manifest["role"] == "D":
            wanted_pairs = [["B", "A"], ["A", "B"]] * 3
        require(record["pair_order"] == wanted_pairs, f"pair order {key}")
        require(record.get("launcher_sha256") == manifest["launcher"] and
                record.get("meter_sha256") == manifest["meter"], f"instrument identity drift {key}")
        require(len(record["controls_before"]) == len(record["controls_after"]) == 2,
                f"control capture count {key}")
        for when, controls in (("before", record["controls_before"]), ("after", record["controls_after"])):
            require({entry["side"] for entry in controls} == {"A", "B"}, f"control sides {key}/{when}")
            for entry in controls:
                verify_raw_control(evidence, key, entry["side"], when, entry)
        require(record["warmup_order"] == wanted_pairs[0], f"warmup order {key}")
        require([row["side"] for row in record["warmups"]] == wanted_pairs[0], f"warmup sample ordering {key}")
        for warmup_index, warmup in enumerate(record["warmups"], 1):
            side = warmup["side"]
            is_pipe = is_m_program(cell["program"]) and cell["channel"] == "pipe"
            require(warmup.get("warmup_index") == warmup_index and warmup.get("status") == 0 and
                    warmup.get("exact") is True and
                    (warmup.get("matched_summary") is True if is_pipe else warmup.get("matched_oracle") is True),
                    f"warmup status/exactness {key}/{warmup_index}")
            binary_key = cell["program"]
            require(warmup.get("binary_before") == warmup.get("binary_after") == binaries[f"{side}-{binary_key}"],
                    f"warmup binary identity/drift {key}/{warmup_index}")
            require(warmup.get("stderr") is not None and warmup["stderr"].get("bytes") == 0,
                    f"warmup stderr {key}/{warmup_index}")
            warmup_dir = evidence / key / f"warmup-{side}"
            require(json.loads((warmup_dir / "sample.json").read_text(encoding="utf-8")) == warmup,
                    f"warmup record mismatch {key}/{warmup_index}")
            captured(evidence, warmup_dir, warmup["stdout_path"], warmup["stdout"], "warmup stdout")
            captured(evidence, warmup_dir, warmup["stderr_path"], warmup["stderr"], "warmup stderr")
            if not is_pipe:
                require(warmup.get("output") == warmup.get("oracle"),
                        f"warmup output/oracle identity {key}/{warmup_index}")
            require(isinstance(warmup.get("metrics"), dict) and
                    all(value is None or isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
                        for value in warmup["metrics"].values()) and warmup["metrics"].get("rss_kib", 0) > 0,
                    f"warmup metrics {key}/{warmup_index}")
            if is_m_program(cell["program"]) and cell["channel"] == "pipe":
                raw = warmup["launcher"]
                captured(evidence, warmup_dir, "meter.stdout", raw["stdout"], "warmup meter stdout")
                captured(evidence, warmup_dir, "meter.stderr", raw["stderr"], "warmup meter stderr")
            else:
                raw = warmup["launcher"]
                captured(evidence, warmup_dir, "launcher.stdout", raw["launcher_stdout"], "warmup launcher stdout")
                captured(evidence, warmup_dir, "launcher.stderr", raw["launcher_stderr"], "warmup launcher stderr")
            verify_output_semantics(warmup, cell, inputs, warmup_dir, f"warmup {key}/{warmup_index}")
            if cell["program"].startswith("C"):
                require(warmup.get("witness") is not None, f"missing warmup gzip witness {key}/{warmup_index}")
                witness_path = evidence / warmup["witness"]
                require(witness_path.resolve().is_relative_to(evidence) and
                        identity(witness_path) == warmup["witness_identity"] and
                        gzip_identity(witness_path) == warmup["output"],
                        f"warmup gzip witness mismatch {key}/{warmup_index}")
                witnesses.add(witness_path)
            elif cell["channel"] == "pty":
                oracle_path = inputs / f"mixed-{cell['rows']}" / "M"
                require(stream_equal(warmup_dir / "application.stdout", oracle_path),
                        f"warmup M PTY bytes {key}/{warmup_index}")
        for side in ("A", "B"):
            controls = [x for x in (*record["controls_before"], *record["controls_after"]) if x["side"] == side]
            require(len(controls) == 2 and all(x["status"] == 0 for x in controls), f"controls {key}/{side}")
            high = max(x["rss_kib"] for x in controls)
            low = min(x["rss_kib"] for x in controls)
            require(high <= 24576 and high-low <= 4096, f"control threshold {key}/{side}")
            require(record.get("control_high_kib", {}).get(side) == high and
                    record.get("control_low_kib", {}).get(side) == low,
                    f"control summary values mismatch {key}/{side}")
            for row in (*record["warmups"], *record["samples"]):
                if row["side"] == side:
                    require(row["launch_dominated"] == (row["metrics"]["rss_kib"] <= high+2048),
                            f"launch-dominated flag {key}/{side}")
        for index, sample in enumerate(record["samples"]):
            is_pipe = is_m_program(cell["program"]) and cell["channel"] == "pipe"
            require(sample["exact"] and sample["status"] == 0 and
                    (sample.get("matched_summary") is True if is_pipe else sample.get("matched_oracle") is True),
                    f"sample failure {key}/{index}")
            binary_key = sample["cell"]["program"]
            require(sample["binary_before"] == sample["binary_after"] == binaries[f"{sample['side']}-{binary_key}"],
                    f"binary identity/drift {key}/{index}")
            require(sample["stderr"] is not None and sample["stderr"]["bytes"] == 0, f"stderr {key}/{index}")
            sample_dir = evidence / key / f"pair-{sample['pair_index']}-{sample['side']}"
            sample_path = sample_dir / "sample.json"
            require(json.loads(sample_path.read_text(encoding="utf-8")) == sample, f"sample record mismatch {key}/{index}")
            captured(evidence, sample_dir, sample["stdout_path"], sample["stdout"], "sample stdout")
            captured(evidence, sample_dir, sample["stderr_path"], sample["stderr"], "sample stderr")
            require(isinstance(sample.get("metrics"), dict) and
                    all(value is None or isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
                        for value in sample["metrics"].values()), f"invalid sample metrics {key}/{index}")
            require(sample["metrics"].get("rss_kib", 0) > 0, f"missing absolute RSS {key}/{index}")
            raw = sample["launcher"]
            if is_m_program(cell["program"]) and cell["channel"] == "pipe":
                captured(evidence, sample_dir, "meter.stdout", raw["stdout"], "meter stdout")
                captured(evidence, sample_dir, "meter.stderr", raw["stderr"], "meter stderr")
            else:
                captured(evidence, sample_dir, "launcher.stdout", raw["launcher_stdout"], "launcher stdout")
                captured(evidence, sample_dir, "launcher.stderr", raw["launcher_stderr"], "launcher stderr")
            if cell["program"].startswith("C"):
                ceiling = (1536 if cell["program"] == "C3" else 256) * 1024
                require(0 < sample["metrics"]["rss_kib"] < ceiling, f"RSS ceiling {key}")
            require(sample["pair_index"] == index // 2 + 1 and sample["side"] == wanted_pairs[index // 2][index % 2],
                    f"sample ordering {key}/{index}")
            verify_output_semantics(sample, cell, inputs, sample_dir, f"sample {key}/{index}")
            if sample["witness"]:
                path = evidence / sample["witness"]
                require(path.resolve().is_relative_to(evidence), f"witness path escape {key}")
                require(identity(path) == sample["witness_identity"] and gzip_identity(path) == sample["output"],
                        f"witness roundtrip {key}")
                witnesses.add(path)
        expected_metrics = {metric for sample in record["samples"] for metric, value in sample["metrics"].items()
                            if isinstance(value, (int, float)) and not isinstance(value, bool)}
        require(set(record["summary"]) == expected_metrics, f"summary metric set mismatch {key}")
        summary_fields = {"ratios_pin_over_base", "excluded_rss_pair_indices", "unresolved_pair_indices",
                          "ratio_median", "ratio_mad", "ratio_min", "ratio_max",
                          "differences_pin_minus_base", "difference_median", "difference_mad",
                          "difference_min", "difference_max"}
        for metric, summary in record["summary"].items():
            require(set(summary) == summary_fields, f"summary fields mismatch {key}/{metric}")
            ratios, differences, excluded, unresolved = [], [], [], []
            for pair in range(6):
                left, right = record["samples"][pair*2:pair*2+2]
                if metric == "rss_kib" and (left["launch_dominated"] or right["launch_dominated"]):
                    excluded.append(pair + 1)
                    continue
                a, b = left["metrics"][metric], right["metrics"][metric]
                base, pin_value = (a,b) if left["side"] == "A" else (b,a)
                if (isinstance(base, (int, float)) and isinstance(pin_value, (int, float)) and
                        not isinstance(base, bool) and not isinstance(pin_value, bool) and base > 0 and pin_value > 0):
                    ratios.append(pin_value/base)
                    differences.append(pin_value-base)
                else:
                    unresolved.append(pair + 1)
            require(ratios == summary["ratios_pin_over_base"] and
                    differences == summary["differences_pin_minus_base"] and
                    excluded == summary["excluded_rss_pair_indices"] and
                    unresolved == summary["unresolved_pair_indices"],
                    f"ratios/exclusion lists differ {key}/{metric}")
            require(len(ratios) + len(unresolved) + len(excluded) == 6, f"summary pair accounting differs {key}/{metric}")
            if ratios:
                ratio_median = statistics.median(ratios)
                ratio_mad = statistics.median([abs(v-ratio_median) for v in ratios])
                require(math.isclose(summary["ratio_median"], ratio_median, rel_tol=1e-12) and
                        math.isclose(summary["ratio_mad"], ratio_mad, rel_tol=1e-12) and
                        math.isclose(summary["ratio_min"], min(ratios), rel_tol=1e-12) and
                        math.isclose(summary["ratio_max"], max(ratios), rel_tol=1e-12),
                        f"summary ratio statistics differ {key}/{metric}")
                dm = statistics.median(differences)
                dmad = statistics.median([abs(v-dm) for v in differences])
                require(summary["differences_pin_minus_base"] == differences and
                        math.isclose(summary["difference_median"], dm, rel_tol=1e-12, abs_tol=1e-12) and
                        math.isclose(summary["difference_mad"], dmad, rel_tol=1e-12, abs_tol=1e-12) and
                        math.isclose(summary["difference_min"], min(differences), rel_tol=1e-12, abs_tol=1e-12) and
                        math.isclose(summary["difference_max"], max(differences), rel_tol=1e-12, abs_tol=1e-12),
                        f"summary difference statistics differ {key}/{metric}")
            else:
                require(summary["ratio_median"] is None and summary["ratio_mad"] is None and
                        summary["ratio_min"] is None and summary["ratio_max"] is None and
                        summary["difference_median"] is None and summary["difference_mad"] is None and
                        summary["difference_min"] is None and summary["difference_max"] is None,
                        f"empty ratio summary must remain unresolved {key}/{metric}")
        if cell["program"] in ("C1", "C2", "C4") and cell["workers"] == 1:
            for side in ("A", "B"):
                rss = max(row["metrics"]["rss_kib"] for row in (*record["warmups"], *record["samples"])
                          if row["side"] == side)
                growth[(side, cell["program"], cell["rows"])] = rss
    for side in ("A", "B"):
        for program in ("C1", "C2", "C4"):
            require(growth[(side, program, 6400000)] - growth[(side, program, 640000)] < 65536,
                    f"RSS growth threshold {side}/{program}")
    print(f"PASS: verified {len(cells)} cells and {len(witnesses)} compressed output witnesses")


if __name__ == "__main__":
    main()
