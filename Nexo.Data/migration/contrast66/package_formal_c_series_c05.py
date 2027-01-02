#!/usr/bin/env python3
"""Prepare a reproducible tar.zst and readable summary for the closed formal C series."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile

AUTH = "Data-C-546862c-20270102-01"
PRIVATE_MARKERS = ("/workspace/" + "nexo-libs-agent", "/tmp/" + "fijo66/luna_data66_c")
PRIVATE_REPLACEMENTS = ((PRIVATE_MARKERS[0], "$R"), (PRIVATE_MARKERS[1], "$AGENT_TMP"))


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(f"error: {message}")


def digest(path: Path) -> dict[str, object]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
            size += len(block)
    return {"bytes": size, "sha256": h.hexdigest()}


def scrub(value: object) -> object:
    if isinstance(value, str):
        for private, portable in PRIVATE_REPLACEMENTS:
            value = value.replace(private, portable)
        return value
    if isinstance(value, list):
        return [scrub(item) for item in value]
    if isinstance(value, dict):
        return {key: scrub(item) for key, item in value.items()}
    return value


def portable_json(source: Path, target: Path) -> None:
    data = json.loads(source.resolve(strict=True).read_text(encoding="utf-8"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(scrub(data), sort_keys=True, indent=2) + "\n", encoding="utf-8")


def summary_text(manifest: dict) -> str:
    rows = [
        "# Resumen de la serie formal C",
        "",
        "A es base y B es pin. Las medianas absolutas, MAD y extremos se calculan sobre las seis muestras útiles de cada lado; la fila de razón usa parejas del manifest. Delta significa B menos A. Los tiempos conservan las unidades del medidor.",
        "La dirección se marca inconclusa cuando el intervalo de razones cruza 1. Los ceros/no resueltos se conservan y no se sustituyen. El pico RSS incluye muestras, calentamientos y controles.",
        "",
        "| Celda | Orden | Métrica | A mediana / MAD [min,max] | B mediana / MAD [min,max] | B/A mediana [min,max] | MAD razón | Delta mediana [min,max] | Dirección | Excluidas | Pico RSS A/B KiB |",
        "|---|---|---|---:|---:|---:|---:|---:|---|---|---:|",
    ]
    metrics = ("operation_ns", "wall_ns", "cpu_s", "rss_kib", "ready_ns", "answers_ns")

    def vals(records: list[dict], metric: str) -> list[float]:
        return [sample["metrics"][metric] for sample in records
                if isinstance(sample.get("metrics", {}).get(metric), (int, float))]

    def stats(records: list[dict], metric: str) -> str:
        values = vals(records, metric)
        if not values:
            return "—"
        med = statistics.median(values)
        mad = statistics.median(abs(x - med) for x in values)
        return f"{med:.6g} / {mad:.6g} [{min(values):.6g},{max(values):.6g}]"

    def peak(records: list[dict]) -> str:
        values = vals(records, "rss_kib")
        return "—" if not values else f"{max(values):.6g}"

    for cell in manifest["cells"]:
        order = "/".join("".join(pair) for pair in cell["pair_order"])
        all_records = cell["samples"] + cell["warmups"]
        side_records = {side: [x for x in cell["samples"] if x["side"] == side] for side in ("A", "B")}
        peak_records = {side: [x for x in all_records if x["side"] == side] for side in ("A", "B")}
        control_peaks = {}
        for side in ("A", "B"):
            control_values = [x.get("rss_kib") for group in (cell["controls_before"], cell["controls_after"])
                              for x in group if x.get("side") == side and isinstance(x.get("rss_kib"), (int, float))]
            control_peaks[side] = max(control_values) if control_values else None
        peaks = {}
        for side in ("A", "B"):
            candidates = vals(peak_records[side], "rss_kib")
            if control_peaks[side] is not None:
                candidates.append(control_peaks[side])
            peaks[side] = "—" if not candidates else f"{max(candidates):.6g}"
        for metric in metrics:
            if metric not in cell["summary"]:
                continue
            m = cell["summary"][metric]
            ratio, low, high = m.get("ratio_median"), m.get("ratio_min"), m.get("ratio_max")
            if ratio is None or low is None or high is None:
                direction = "sin razón válida"
            elif low <= 1 <= high:
                direction = "inconclusa (cruza 1)"
            elif ratio > 1:
                direction = "B mayor"
            else:
                direction = "B menor"
            excluded = m.get("excluded_rss_pair_indices", [])
            unresolved = m.get("unresolved_pair_indices", [])
            tags = []
            if excluded:
                tags.append("RSS excluye " + ",".join(map(str, excluded)))
            if unresolved:
                tags.append("sin resolver " + ",".join(map(str, unresolved)))
            reason = "; ".join(tags) if tags else "—"
            ratio_text = "—" if ratio is None else f"{ratio:.6g} [{low:.6g},{high:.6g}]"
            mad_ratio = "—" if m.get("ratio_mad") is None else f"{m['ratio_mad']:.6g}"
            delta_text = "—" if m.get("difference_median") is None else (
                f"{m['difference_median']:.6g} [{m['difference_min']:.6g},{m['difference_max']:.6g}]")
            rows.append(f"| {cell['key']} | {order} | {metric} | {stats(side_records['A'], metric)} | "
                        f"{stats(side_records['B'], metric)} | {ratio_text} | {mad_ratio} | {delta_text} | "
                        f"{direction} | {reason} | {peaks['A']}/{peaks['B']} |")
    rows.extend(["", "La captura completa, stdout/stderr, controles y JSON detallados están en el archivo comprimido C05.", ""])
    return "\n".join(rows)


def create_archive(series: Path, contrast: Path, archive: Path) -> None:
    tar_bin, zstd_bin = shutil.which("tar"), shutil.which("zstd")
    require(tar_bin is not None and zstd_bin is not None, "GNU tar and zstd are required")
    name = series.name
    fixed_files = [
        "evidence-binaries-c01.json", "measurement_plan.py",
        "verify_measurement_series_c04fixed.py", "preflight_measurement_series_c04fixed.py",
        "preflight_measurement_real_c04fixed.py", "package_formal_c_series_c05.py",
        "formal-c-series-c05.md",
        "evidence-inputs-c01/README.md", "evidence-inputs-c01/inputs-before.json",
        "evidence-transport-c02/README.md",
    ]
    tar_cmd = [
        tar_bin, "--sort=name", "--mtime=@0", "--owner=0", "--group=0", "--numeric-owner",
        "--mode=u+rwX,go+rX,go-w", "--pax-option=delete=atime,delete=ctime",
        f"--transform=s,^{name},series,", "-c", "-f", "-", "-C", str(series.parent), name,
        "-C", str(contrast), *fixed_files,
    ]
    tar = subprocess.Popen(tar_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    require(tar.stdout is not None, "tar output unavailable")
    with archive.open("xb") as output:
        zstd = subprocess.Popen([zstd_bin, "-q", "-T1", "-8", "--long=27", "--check", "-c"],
                                stdin=tar.stdout, stdout=output, stderr=subprocess.PIPE)
        tar.stdout.close()
        _, zerr = zstd.communicate()
        terr = tar.stderr.read() if tar.stderr else b""
        trc = tar.wait()
    require(trc == 0 and zstd.returncode == 0,
            f"archive failed; tar={trc}; {terr.decode(errors='replace')}; {zerr.decode(errors='replace')}")


def verify_extraction(archive: Path, inputs: Path) -> None:
    tar_bin = shutil.which("tar")
    require(tar_bin is not None, "GNU tar is required for extraction verification")
    with tempfile.TemporaryDirectory(prefix="formal-c-c05-check-") as empty:
        extracted = Path(empty)
        proc = subprocess.run([tar_bin, "--use-compress-program=zstd", "-xf", str(archive), "-C", str(extracted)],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=300, check=False)
        require(proc.returncode == 0, "archive extraction failed")
        command = [sys.executable, str(extracted / "verify_measurement_series_c04fixed.py"),
                   "--inputs", str(inputs), "--evidence", str(extracted / "series"),
                   "--input-reference", str(extracted / "evidence-inputs-c01" / "inputs-before.json"),
                   "--binary-reference", str(extracted / "evidence-binaries-c01.json"),
                   "--plan-source", str(extracted / "measurement_plan.py")]
        audit = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=300, check=False)
        require(audit.returncode == 0, "auditor rejected extracted package: " +
                audit.stderr.decode("utf-8", "replace"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("series", "inputs", "preflight-synthetic-results", "preflight-real-results", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    series, inputs, output = args.series.resolve(strict=True), args.inputs.resolve(strict=True), args.output.resolve()
    require(series.is_dir() and not series.is_symlink(), "series must be a real directory")
    require(all(not path.is_symlink() for path in series.rglob("*")), "series contains a symlink")
    require(inputs.is_dir(), "supply the immutable C01 corpus for extraction verification")
    require(not output.exists(), "refusing to overwrite package output")
    manifest = json.loads((series / "manifest.json").read_text(encoding="utf-8"))
    require(manifest.get("authorization") == AUTH and manifest.get("role") == "C" and
            len(manifest.get("cells", [])) == 33, "wrong formal C manifest")
    output.mkdir(parents=True)
    contrast = Path(__file__).resolve().parent
    archive = output / "formal-c-series-c05.tar.zst"
    create_archive(series, contrast, archive)
    verify_extraction(archive, inputs)
    (output / "manifest.json").write_bytes((series / "manifest.json").read_bytes())
    (output / "summary.md").write_text(summary_text(manifest), encoding="utf-8")
    synthetic_result = json.loads(args.preflight_synthetic_results.resolve(strict=True).read_text(encoding="utf-8"))
    real_result = json.loads(args.preflight_real_results.resolve(strict=True).read_text(encoding="utf-8"))
    require(synthetic_result.get("all_negatives_rejected") is True and
            real_result.get("all_rejected") is True, "preflight result report is not all-pass")
    portable_json(args.preflight_synthetic_results, output / "preflights" / "synthetic-results.json")
    portable_json(args.preflight_real_results, output / "preflights" / "real-results.json")
    invocation = {
        "authorization": AUTH, "role": "C", "status": 0, "stdout": "PASS: 33 paired cells recorded", "stderr": "",
        "started_utc": "2027-01-02T19:28:16.078179175Z", "finished_utc": "2027-01-02T20:02:18.968381071Z",
        "per_product_invocation_timeout_seconds": 300, "affinity_cpus": [0, 1, 2, 3], "locale": "C.UTF-8",
        "cache": "NEXO_CACHE=no", "unset_environment": ["NEXO_CC", "NEXO_PROPIO", "NEXO_UNIT"],
        "meter_revision": "4badaa41d921902731fe644de9a8f8d27aefe680",
        "meter_sha256": "354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407",
        "manifest_sha256": digest(series / "manifest.json")["sha256"],
        "archive_extraction_audit": "passed",
        "partition": {"csv_cells": 17, "m_cells": 16, "useful_samples": 396, "warmups": 66,
                      "controls": 132, "total_processes": 594},
    }
    (output / "invocation.json").write_text(json.dumps(invocation, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    index = [{"path": p.relative_to(output).as_posix(), **digest(p)} for p in sorted(output.rglob("*"))
             if p.is_file() and p.name != "integrity.json"]
    integrity = {"schema": "nexo-data-formal-c-package-integrity-v1", "files": index}
    (output / "integrity.json").write_text(json.dumps(integrity, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print("Created, extracted, and audited the compressed C evidence package.")


if __name__ == "__main__":
    main()
