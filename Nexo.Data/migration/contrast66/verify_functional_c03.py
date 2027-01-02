#!/usr/bin/env python3
"""Verifica índice, capturas y dictámenes funcionales portables de C03."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile


def require(ok: bool, detail: object) -> None:
    if not ok:
        raise SystemExit(f"error: {detail}")


def digest_stream(stream) -> tuple[int, str]:
    h, size = hashlib.sha256(), 0
    while True:
        chunk = stream.read(1024 * 1024)
        if not chunk:
            break
        size += len(chunk)
        h.update(chunk)
    return size, h.hexdigest()


def identity_bytes(data: bytes) -> dict[str, object]:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load_json(contents: dict[str, bytes], path: str):
    require(path in contents, f"missing indexed JSON {path}")
    return json.loads(contents[path])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    evidence = args.evidence.resolve(strict=True)
    index = json.loads((evidence / "integrity.json").read_text(encoding="utf-8"))
    require(index.get("schema") == "nexo-data-functional-c03-v1", "wrong C03 schema")
    archive = evidence / "captures.tar.gz"
    require(archive.is_file() and not archive.is_symlink(), "missing capture archive")
    archive_size, archive_sha = digest_stream(archive.open("rb"))
    require(index.get("archive") == {"bytes": archive_size, "sha256": archive_sha}, "archive identity mismatch")
    rows = index.get("members")
    require(isinstance(rows, list) and len(rows) == 607, "member inventory count mismatch")
    expected = {row["path"]: row for row in rows}
    require(len(expected) == len(rows), "duplicate index paths")
    contents: dict[str, bytes] = {}
    seen = set()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            name = member.name
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and member.isfile(), f"unsafe archive member {name}")
            require(name in expected and name not in seen, f"unindexed or repeated archive member {name}")
            stream = tar.extractfile(member)
            require(stream is not None, f"cannot read archive member {name}")
            size, sha = digest_stream(stream)
            row = expected[name]
            require((size, sha) == (row.get("bytes"), row.get("sha256")), f"capture identity mismatch {name}")
            contents[name] = tar.extractfile(member).read()
            seen.add(name)
    require(seen == set(expected), "missing indexed archive members")

    differential = load_json(contents, "precision-differential-v2/manifest.json")
    require(differential.get("schema") == "nexo-data-precision-vectors-v1" and
            differential.get("total_vectors") == 2073 and differential.get("random_count") == 1000,
            "differential corpus count/schema mismatch")
    drows = {row["label"]: row for row in differential["executions"]}
    require(set(drows) == {"base-binary", "pin-binary", "base-nexo", "pin-nexo"}, "differential execution coverage")
    for label, count in (("base-binary", 2073), ("pin-binary", 2073), ("base-nexo", 2069), ("pin-nexo", 2069)):
        row = drows[label]
        require(row["case_count"] == count and row["status"] == 0 and row["stderr"]["bytes"] == 0 and
                not row["failures"] and row["binary_before"] == row["binary_after"], f"differential result {label}")
        require(row["stdout"]["bytes"] > 0 and len(row["stdout"]["sha256"]) == 64 and
                row["input_bytes"] > 0 and len(row["input_sha256"]) == 64, f"differential capture {label}")

    portable_check = load_json(contents, "portable-check-v2.json")
    require(portable_check.get("schema") == "nexo-data-portable-client-check-v1" and portable_check.get("lock_unchanged") is True and
            [(r["side"], r["phase"], r["status"]) for r in portable_check.get("runs", [])] ==
            [("base", "lock-check", 0), ("base", "build-resolution", 0), ("pin", "lock-check", 0), ("pin", "build-resolution", 0)],
            "portable client lock/build preflight failed")
    client = load_json(contents, "client-build.json")
    for name, digest in (("main.n", client["main_sha256"]), ("nexo.toml", client["portable_manifest_sha256"]),
                         ("nexo.lock", client["portable_lock_sha256"])):
        member = f"client/{name}"
        require(member in expected and expected[member]["sha256"] == digest, f"portable client identity {name}")
    legacy = load_json(contents, "precision-legacy-aux-v2/manifest.json")
    require(legacy.get("schema") == "nexo-data-legacy-precision-v1" and legacy.get("failures") == [],
            "legacy precision auxiliary failed")
    counts = {"alphabet": 55987, "lexical": 29952, "conversion": 36350, "integer": 5100}
    require(legacy.get("sections") == counts and len(legacy.get("runs", [])) == 16, "legacy vector coverage")
    for row in legacy["runs"]:
        expected_count = counts[row["section"]] if row["mode"] == "compiled" else row["selected_count"]
        require(row["selected_count"] == expected_count and row["status"] == 0 and row["matches_oracle"] and
                row["stderr"]["bytes"] == 0 and row["binary_before"] == row["binary_after"],
                f"legacy result {row['key']}")
        require(row["input"]["bytes"] > 0 and row["stdout"]["bytes"] == row["oracle"]["bytes"],
                f"legacy capture {row['key']}")
    require(sum(r["selected_count"] for r in legacy["runs"] if r["mode"] == "compiled") == 254778,
            "legacy compiled total mismatch")
    for section in counts:
        oracle_path = f"legacy-oracles/{section}.oracle"
        oracle_identity = next(r["oracle"] for r in legacy["runs"] if r["section"] == section and r["mode"] == "compiled")
        require(identity_bytes(contents[oracle_path]) == oracle_identity, f"legacy oracle capture {section}")

    intact = load_json(contents, "precision-legacy-intact-v1/manifest.json")
    require(intact.get("failures") == ["lexical-base-compiled", "lexical-pin-compiled"],
            "intact vector probe failure identity changed")
    for side in ("base", "pin"):
        row = next(x for x in intact["runs"] if x["key"] == f"lexical-{side}-compiled")
        require(row["status"] == 101 and row["stdout"]["bytes"] > 0 and row["stderr"]["bytes"] > 0,
                f"intact test-harness capture missing: {side}")
    first = [load_json(contents, f"precision-first-assert/manifest.json")] if "precision-first-assert/manifest.json" in contents else None
    # The minimal three-way reproduction uses raw status files and byte-for-byte stderr captures.
    stderr_names = [f"precision-first-assert/{name}.stderr" for name in ("base-default", "pin-default", "pin-cc-gcc")]
    status_names = [f"precision-first-assert/{name}.status" for name in ("base-default", "pin-default", "pin-cc-gcc")]
    require(all(name in contents for name in (*stderr_names, *status_names)), "missing first-assert reproduction")
    require(len({contents[name] for name in stderr_names}) == 1 and
            all(contents[name].strip() == b"101" for name in status_names), "first-assert pin/cc reproduction differs")

    contract = load_json(contents, "contracts/manifest.json")
    require(contract.get("schema") == "nexo-data-contract-cli-v1" and len(contract.get("executions", [])) == 3,
            "contract API coverage mismatch")
    for execution in contract["executions"]:
        for side in ("base", "pin"):
            row = execution["sides"][side]
            require(row["status"] == 0 and row["stderr"]["bytes"] == 0 and
                    row["compiler_before"] == row["compiler_after"], f"contract CLI result {execution['name']}/{side}")

    def io_rows(label):
        result = load_json(contents, f"io-{label}/manifest.json")
        require(result.get("schema") == "nexo-data-io-fault-v2" and len(result.get("cases", [])) == 6,
                f"IO case coverage {label}")
        rows = {r["case"]: r for r in result["cases"]}
        require(len(rows) == 6 and rows["control-no-injection"]["control_complete"] is True,
                f"IO clean control {label}")
        require(all(rows[name]["injection_confirmed"] and rows[name]["injection_trace_verified"]
                    for name in rows if rows[name]["injections"]), f"IO injected syscall identity {label}")
        require(all(rows[name]["control_complete"] is None for name in rows if rows[name]["injections"]),
                f"IO control labeling {label}")
        return rows

    base_io, pin_io, gcc_io = io_rows("base-v2"), io_rows("pin-v2"), io_rows("pin-cc-gcc")
    for rows in (base_io, pin_io, gcc_io):
        for name, size in (("control-no-injection", 65560), ("finish-eio", 65536 if rows is not base_io else 65560),
                           ("write1-enospc-close-eio", 0), ("write2-eio", 65536),
                           ("write2-eio-close2-enospc", 65536), ("close2-eio", 65560)):
            require(rows[name]["output"]["bytes"] == size, f"IO expected output bytes {name}")
    for name in pin_io:
        a, b = pin_io[name], gcc_io[name]
        require((a["status"], a["output"], a["injection_confirmed"]) ==
                (b["status"], b["output"], b["injection_confirmed"]), f"pin/cc IO semantic drift {name}")
    for rows, side in ((base_io, "base"), (pin_io, "pin"), (gcc_io, "pin-cc-gcc")):
        require(rows["write1-enospc-close-eio"]["status"] == 1 and rows["write1-enospc-close-eio"]["output"]["bytes"] == 0,
                f"first E/S error {side}")
        require(rows["write2-eio"]["status"] == rows["write2-eio-close2-enospc"]["status"] == 1,
                f"write 2 status {side}")
    old = load_json(contents, "io-pin-v1/manifest.json")
    require(all(r["control_complete"] is True for r in old["cases"]), "v1 IO labeling was not preserved")
    print(f"PASS: {len(seen)} captures; differential, legacy precision, API, E/S and GCC controls verified")


if __name__ == "__main__":
    main()
