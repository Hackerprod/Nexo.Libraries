"""Integridad de fuentes, contrato público, controles funcionales y memoria."""
import hashlib
import json
from pathlib import Path
import re

from corpora_extra import SIZES
from sources import BASE, NEW, OLD, TREE, VARIANTS, sha
from tables import check_arena
import reports
import storage

COMPILERS = {
    OLD: "87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68",
    NEW: "186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d",
}
TRUST = {
    OLD: "5a9deaa15040f83dda2981dbff54f5e25009c60a1964ed2eb5217c5e485aa2f9",
    NEW: "34b6a23e222c52c766b92725d1e3d0e028eec202720bd9d04952e35245d24a63",
}
API = "312c1986c132eb33d9a90d911784d13979f04ba62823017617c8cc580fe95bcf"
COSTS = "1380788d26fe94649bab76c2e38a14dfd1d159adacdd318dc3d3a83c781e6f71"
ROOT = "$WORK/Nexo.Regex"
GENERAL = "$WORK/general/Nexo.Regex"


def load(path):
    return json.loads(Path(path).read_text())


def digests(mapping):
    assert mapping and all(re.fullmatch("[0-9a-f]{64}", h) for h in mapping.values())


def clean_positions(data):
    if isinstance(data, list):
        return list(map(clean_positions, data))
    if isinstance(data, dict):
        return {k: clean_positions(v) for k, v in data.items() if k not in ("line", "column", "start", "end")}
    return data


def check_costs(folder, historic, reference):
    trust = load(folder / "trust.json")
    costs = load(folder / "costs.json")
    expected = load(historic / "docs/evidencia/verified.json")
    assert not costs["errors"] and not trust["errors"]
    assert len(trust["modules"]) == 1 and trust["modules"][0]["name"] == "std.prelude"
    assert all(m["library"] and not m["links"] for m in trust["modules"])
    assert all(f["kind"] == "runtime" and f["class"] == "memory" for f in trust["functions"])
    if reference:
        assert len(costs["functions"]) == 98
        assert sorted(v["symbol"] for v in trust["functions"]) == expected["trust"]
    by_name = {f["name"]: f for f in costs["functions"]}
    assert len(by_name) == len(costs["functions"])
    for name in expected["no_alloc"]:
        f = by_name[name]
        assert (f["allocates"], f["certainty"], f["max_allocations"]) == ("never", "verified", 0)
        assert set(f["promises"]) == {"no_alloc", "no_io", "no_block", "no_suspend"}
    call = by_name["Regex.ReplaceWith"]
    assert (call["allocates"], call["certainty"]) == ("maybe", "unknown")
    assert set(call["promises"]) == {"no_io", "no_block", "no_suspend"}
    for variant in VARIANTS:
        reported = load(folder / (variant + "-verified.json"))
        if reference:
            assert sha(folder / (variant + "-verified.json")) == sha(historic / "docs/evidencia/verified.json")
        assert reported["trust"] == sorted(v["symbol"] for v in trust["functions"])
        assert {k: v for k, v in reported.items() if k != "trust"} == {
            k: v for k, v in expected.items() if k != "trust"}
        assert all(int(row.split()[2]) > 0 and int(row.split()[3]) == 0 for row in reported["audit"])
        metrics = reported["metrics"]
        assert len([v for v in metrics if v.startswith("lineal ")]) == 44
        assert metrics.count("cuadrático 1024 6 24982 75018 681 0") == 2
        assert metrics[-3:] == ["memoria 65536 3 264 8192", "memoria 8388608 3 264 1048576",
                                "máximo 16384 32 17695840"]
        previous = {}
        for line in metrics[:44]:
            _, case, *values = line.split()
            size, m, boundaries, visits, work = map(int, values)
            assert visits <= m * (size + 1) and work == boundaries + visits
            if size > 65537:
                assert visits * 10 <= 21 * previous[case]
            previous[case] = visits


def commands(folder, historical, original):
    entries = load(folder / "contracts.json")
    def check(cmd, cwd=ROOT, status=0):
        entry = entries.pop(0)
        assert entry["cmd"] == cmd.split() and entry["cwd"] == cwd and entry["code"] == status
        out = entry["stdout"]
        if isinstance(out, dict):
            assert out["sha256"] == sha(folder / out["file"])
            return out["file"]
        return out + entry["stderr"]
    if historical:
        output = check("python3 bench/verify_results.py")
        for count in ("12 series", "36 series", "197 controles", "1024 series", "394 filas", "56 series"):
            assert count in output
    check("nexo check")
    assert check("nexo doc --json") == "api.json"
    for key in ("costs", "trust"):
        assert check(f"nexo check --{key} --json") == key + ".json"
    check("nexo fmt . --check")
    for variant, cwd in zip(VARIANTS, [ROOT, GENERAL], strict=True):
        file = check("nexo test --json", cwd)
        assert file == variant + "-tests.json"
        test = load(folder / file)
        assert test["passed"] == len(test["tests"]) >= 21 and test["failed"] == 0
        assert all(v["passed"] for v in test["tests"])
        assert "engine.utf.TestBytes" in [v["name"] for v in test["tests"]]
    assert "5 pruebas: 5 bien" in check("nexo test --doc")
    check("nexo check examples/consumer")
    check("nexo lock --check", ROOT + "/examples/consumer")
    assert check("nexo run --no-hot examples/consumer") == "hola $1\n"
    check("nexo build --no-hot examples/consumer -o $WORK/consumer")
    assert check("$WORK/consumer") == "hola $1\n"
    neg = ROOT + "/examples/negative"
    for diagnostic in ("NX-E1308", "NX-E0415", "NX-E1308", "NX-E1308", "NX-E1311"):
        assert diagnostic in check("nexo check", neg, 1)
    assert "ha cambiado" in check("nexo lock --check", neg, 1)
    result = check("python3 tests/differential.py --seed 20261228")
    for field in ("'valid': 10440", "'invalid': 2085", "'cases': 12525", "'substitutions': 10440",
                  "'dialect_checks': 10", "'unexplained': 0", "'reference_limits': 4"):
        assert field in result
    assert check("sha256sum -c ../../docs/evidencia/lotes.sha256", ROOT + "/tests/.work").count(": OK") == 6
    check("cmp tests/.work/summary.json docs/evidencia/summary.json")
    assert "42432" in check("python3 tests/prefixes.py")
    check("cmp tests/.work/prefixes.jsonl docs/evidencia/prefixes.jsonl")
    check("python3 tests/verify.py")
    if original:
        check("cmp tests/.work/verify/verified.json docs/evidencia/verified.json")
    check("python3 tests/verify.py", GENERAL)
    assert not entries


def sources(folder, compiler, revision, extraction, historic, initial):
    meta = load(folder / "sources.json")
    original = revision == BASE
    assert meta["compiler"] == compiler and meta["version"] == "nexo 0.9.0"
    assert meta["revision"] == revision and meta["sha256"] == COMPILERS[compiler]
    if compiler == NEW:
        assert meta["json"] == dict(version="0.9.0", revision=NEW, dirty=False)
    if original:
        assert meta["tree"] == TREE
        assert sha(folder / "api.json") == API and sha(folder / "costs.json") == COSTS
        assert sha(folder / "trust.json") == TRUST[compiler]
    assert clean_positions(load(initial / "api.json")) == clean_positions(load(folder / "api.json"))
    for variant, key in zip(VARIANTS, ("files", "general"), strict=True):
        expected = extraction[variant]
        assert expected["files"] == meta[key] and expected["tree"] == meta["tree"]
        binaries = load(folder / "binaries.json")
        digests(binaries)
        instrument = load(folder / ("instrument-" + variant + ".json"))
        assert instrument["mutations"] == 9 and instrument["ticks"] == (2 if compiler == OLD else 3)
        for field, program in [("audit", "audit"), ("poison", "poison"), ("raw", "op.c"), ("trace", "audit.c")]:
            assert instrument[field] == binaries["bin/" + variant + "/" + program]
        builds = load(folder / ("build-" + variant + ".json"))
        assert all(row["code"] == 0 for row in builds)
        for item, target in zip(builds[:2], ("operations", "main"), strict=True):
            assert item["cmd"] == ["nexo", "build", "--no-hot", "bench/" + target + ".n", "-o",
                                   f"$WORK/bin/{variant}/{target}"]
            assert f"bin/{variant}/{target}" in binaries
        assert "-DNX_AUDIT" in builds[3]["cmd"] and "-DNX_AUDIT" in builds[4]["cmd"]
        if variant == "nexo":
            assert instrument["native"]["jit"] == 1
    checks = meta["checks"]
    digests(checks)
    assert checks["Nexo.Regex/tests/.work/summary.json"] == sha(historic / "docs/evidencia/summary.json")
    assert checks["Nexo.Regex/tests/.work/prefixes.jsonl"] == sha(historic / "docs/evidencia/prefixes.jsonl")
    assert checks["Nexo.Regex/tests/.work/prefix-divergences.jsonl"] == hashlib.sha256(b"").hexdigest()
    commands(folder, compiler == OLD, original)
    check_costs(folder, historic, original)
    return meta


def controls(folder, historic, jobs, original):
    old = historic / "bench/results/visits.csv"
    current = folder / "visits.csv"
    if original:
        assert sha(old) == sha(current)
    ordinary = reports.rows(folder / "controls.csv")
    visits = reports.rows(current)
    expected = [(v, j) for v in VARIANTS for j in jobs.values() if "nexo" in j.engines]
    assert len(expected) == len(visits) == len(ordinary) == 394
    limits = total = 0
    for (variant, job), row, v, prev in zip(expected, ordinary, visits, reports.rows(old), strict=True):
        assert row["engine"] == v["engine"] == variant and v["case"] == row["case"] == job.label
        assert row["code"] == "0"
        job.check([int(row[key]) for key in "abc"], 1)
        assert all(value == prev[k] for k, value in v.items() if k != "alloc_total")
        assert int(v["max_visits"]) <= int(v["instructions"]) * (1 + int(v["bytes"]))
        assert int(v["alloc_search"]) == 0
        if job.op in ("exists", "count", "find"):
            assert v["alloc_total"] == v["alloc_prepare"]
        if job.op == "limit":
            assert v["status"] == "WorkLimit" and v["search_work"] == "100000"
            limits += 1
        total += int(v["searches"])
    assert total == 53495486 and limits == 22
    assert load(folder / "poison.json") == [
        dict(case=key, engine=v, injected=n) for v in VARIANTS
        for key, n in (("find.missing.4096", 1), ("count.letters.4096", 513), ("quadratic.1024", 25))]
    expected = [(v, mode, case) for v in VARIANTS for mode in corpora_modes() for case in ("log", "template")]
    for (variant, mode, case), row in zip(expected, load(folder / "arena.json"), strict=True):
        assert row["engine"] == variant
        check_arena(row, mode, case, False)


def corpora_modes():
    return ("test", "run")


def supplement(folder, reference, compiler, spans):
    meta = load(folder / "supplement.json")
    assert meta["langarena"] == spans
    for variant in VARIANTS:
        digests(meta[variant])
        for suffix in ("-thresholds.txt", "-unicode.txt"):
            file = variant + suffix
            assert sha(folder / file) == sha(reference / file)
        work = (folder / (variant + "-thresholds.txt")).read_text().splitlines()
        assert len(work) == 138
        for k, row in enumerate(work[:50]):
            label, i, n, needed, offset, visits, boundaries = row.split()
            assert label == "umbral" and int(i) == k % 10 + 1
            assert int(n) == [4, 64, 1024, 65536, 1048576][k // 10]
            assert int(needed) > 1 and int(offset) >= 0 and int(visits) > 0 and int(boundaries) > 0
            if variant == "nexo" and int(i) <= 4:
                assert int(needed) == (int(n) + 2 if int(i) <= 3 else 5 * int(n) + 5)
        content = (folder / (variant + "-unicode.txt")).read_text()
        assert "escalares 1112064" in content and "ASCII 52" in content
        assert "cierres 4 0 1 4 grupos 0..32" in content
    logs = load(folder / "supplement-build.json")
    if compiler == NEW:
        assert {x["stdout"] for x in logs if isinstance(x["stdout"], str) and x["stdout"].startswith("consultas ")} == {
            "consultas 16335\n", "consultas 278784\n"}
    for key, count in SIZES.items():
        output = folder / ("extra-" + key + ".json")
        row = load(output)
        assert row == load(reference / output.name)
        assert row["family"] == key and row["rows"] == count == sum(row["status"].values())
        if key == "mixed":
            assert 0 < row["status"]["ok"] < count
        elif key == "operators":
            assert row["status"] == {"Code.Unsupported": 800}
        else:
            assert row["status"] == {"ok": count}
        digests({k: row[k] for k in ("inputs", "answers")})


def requests(folder):
    digests(load(folder / "storage.json"))
    assert all(r["code"] == 0 for r in load(folder / "storage-build.json"))
    observations = reports.rows(folder / "requests.csv")
    for case, row in zip(storage.cases(), observations, strict=True):
        assert case == (row["kind"], int(row["n"]), row["mode"])
        storage.checked("MEM " + " ".join(row[f] for f in storage.FIELDS), *case)
    return observations
