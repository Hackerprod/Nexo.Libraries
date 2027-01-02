"""Verificación adicional de prefijos formales, calendario y crudos anclados."""
import base64, hashlib, json
from pathlib import Path

import journal, recover

PLAN = Path(__file__).with_name("plan.json")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()

def expected_calendar(plan):
    operations = list(plan["approved_operation_labels"])
    primitives = []
    groups = plan["primitives"]["groups"]
    for size in plan["primitives"]["size_bytes"]:
        for group in groups[:11]:
            primitives.append(f"{group}.{size}")
    for size in (8, 64, 16384):
        primitives.extend((f"list.fill.{size}", f"list.push.{size}"))
    need(len(primitives) == 28, "fixed primitive list is not 28")
    time = [(x, "operations") for x in operations]
    time += [(x, "primitives") for x in primitives]
    time += [(x, "langarena") for x in plan["langarena"]["large_cases"]]
    return time + [(case, group) for case, group in time]

def validate_schedule(schedule, identity=None):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    want = expected_calendar(plan)
    got_items = schedule.get("items")
    got_rss = schedule.get("rss_items")
    need(isinstance(got_items, list) and isinstance(got_rss, list), "schedule item arrays missing")
    need(len(got_items) == 96 and len(got_rss) == 96, "calendar must contain exactly 96 time and 96 RSS series")
    for ix, (case, group) in enumerate(want):
        current = got_items[ix] if ix < 96 else got_rss[ix - 96]
        expected_kind = "time" if ix < 96 else "rss"
        need(current == {"case_id": case, "kind": expected_kind, "group": group, "index": ix},
             f"calendar identity/order mismatch at index {ix}")
    need(schedule.get("operation_timing_cases") == plan["approved_operation_labels"], "operation list/order mismatch")
    need(schedule.get("primitive_cases") == [x for x, group in want[66:94]], "primitive list/order mismatch")
    need(schedule.get("primitive_engine_series") == 56, "primitive side coverage mismatch")
    need(schedule.get("functional_operations") == {"total": 215, "nexo": 197, "pcre_only": 18}, "functional coverage mismatch")
    need(schedule.get("product_tree") == plan["product_tree"], "product tree mismatch")
    need(schedule.get("base_compiler") == plan["base_compiler"] and schedule.get("candidate_compiler") == plan["candidate_compiler"], "compiler pin mismatch")
    if identity is not None:
        need(identity.get("schedule_sha256") == sha_bytes(json.dumps(schedule, ensure_ascii=False, indent=2).encode()+b"\n") or identity.get("schedule_sha256") == "__checked_by_file__", "identity schedule mismatch")
        need(identity.get("product_tree") == plan["product_tree"], "identity product mismatch")
        need(identity.get("compilers") == {"base": plan["base_compiler"], "candidate": plan["candidate_compiler"]}, "identity compiler mismatch")
    return want

def raw_inventory(log_path):
    rows = [json.loads(x) for x in Path(log_path).read_text(encoding="utf-8").splitlines()]
    entries = []
    def visit(seq, value, where=""):
        if isinstance(value, dict):
            for key, child in sorted(value.items()):
                path = f"{where}/{key}" if where else key
                if key in ("stdout_raw_b64", "stderr_raw_b64") and isinstance(child, str):
                    try: raw = base64.b64decode(child, validate=True)
                    except Exception as exc: raise ValueError(f"invalid raw base64 at seq {seq} {path}") from exc
                    entries.append({"seq": seq, "field": path, "bytes": len(raw), "sha256": sha_bytes(raw)})
                else:
                    visit(seq, child, path)
        elif isinstance(value, list):
            for ix, child in enumerate(value): visit(seq, child, f"{where}/{ix}")
    for row in rows:
        visit(row["seq"], row)
    return entries

def refresh_raw_seal(root):
    root = Path(root)
    entries = raw_inventory(root / "attempts.jsonl")
    path = root / "raw-seal.json"
    path.write_text(json.dumps({"schema": 1, "entries": entries}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return entries

def verify_raw_seal(root):
    root = Path(root)
    expected = json.loads((root / "raw-seal.json").read_text(encoding="utf-8"))
    need(expected.get("schema") == 1, "raw seal schema")
    need(expected.get("entries") == raw_inventory(root / "attempts.jsonl"), "raw transcript changed from independent raw seal")

def validate_worker_raw(value, case, warmup_count=2):
    need(value.get("ok") is True, case+" unsuccessful worker in closed series")
    try:
        stdout = base64.b64decode(value.get("stdout_raw_b64", ""), validate=True)
        stderr = base64.b64decode(value.get("stderr_raw_b64", ""), validate=True)
    except Exception as exc:
        raise ValueError(case+" invalid raw encoding") from exc
    need(stdout.endswith(b"\n"), case+" stdout raw lacks final LF")
    lines = stdout.splitlines()
    need(len(lines) >= 2 and lines[0] == b"READY", case+" stdout protocol header")
    expected = " ".join(map(str, [value.get("ns"), *value.get("result", [])])).encode()
    need(lines[-1] == expected, case+" raw result differs from recorded result")
    warmups = value.get("warmups", [])
    need(len(warmups) == warmup_count, case+f" requires {warmup_count} warmups")
    need(len(lines) == len(warmups)+2, case+" raw response count")
    parsed = []
    for line in lines[1:]:
        fields = line.split()
        need(len(fields) == 4, case+" raw response shape")
        try:
            parsed.append(tuple(map(int, fields)))
        except ValueError as exc:
            raise ValueError(case+" noninteger raw response") from exc
    need([row[0] for row in parsed[:-1]] == warmups, case+" raw warmup mismatch")
    need(value.get("transcript") == [line.decode(errors="replace") for line in lines], case+" transcript/raw mismatch")
    if value.get("rss_kib") is not None:
        rss = [line for line in stderr.splitlines() if line.startswith(b"RSS_KiB ")]
        need(len(rss) == 1 and int(rss[0].split()[1]) == value.get("rss_kib"), case+" wait4 raw mismatch")

def validate_complete_raw(value, case):
    need(value.get("ok") is True, case+" unsuccessful complete process")
    try:
        stdout = base64.b64decode(value.get("stdout_raw_b64", ""), validate=True)
        stderr = base64.b64decode(value.get("stderr_raw_b64", ""), validate=True)
    except Exception as exc:
        raise ValueError(case+" invalid complete raw encoding") from exc
    need(stdout and stdout.endswith(b"\n"), case+" complete stdout missing final LF")
    rss = [line for line in stderr.splitlines() if line.startswith(b"RSS_KiB ")]
    need(len(rss) == 1 and len(rss[0].split()) == 2, case+" complete wait4 record")
    try:
        measured = int(rss[0].split()[1])
    except ValueError as exc:
        raise ValueError(case+" invalid wait4 integer") from exc
    need(measured > 0 and (value.get("rss_kib") is None or measured == value.get("rss_kib")), case+" wait4 value mismatch")

def validate_time_attempts(pairs, closed, series_index):
    epochs = sorted({r.get("epoch", 0) for r in pairs})
    attempts = closed.get("attempts", [])
    need(epochs == list(range(len(attempts))) and bool(attempts), f"time attempt epochs are not contiguous in series {series_index}")
    need(len(pairs) == 10*len(attempts), f"time pair count differs from complete attempts in series {series_index}")
    need(all(a.get("epoch") == n and a.get("pairs") == 10 and isinstance(a.get("count"),int) and a["count"] > 0 for n,a in enumerate(attempts)), f"time attempt metadata malformed in series {series_index}")
    need(attempts[-1].get("valid") is True and all(a.get("valid") is False for a in attempts[:-1]), f"series {series_index} must end in exactly one valid attempt")
    for epoch, attempt in enumerate(attempts):
        group = [r for r in pairs if r.get("epoch", 0) == epoch]
        need(len(group) == 10 and [r["pair"].get("index") for r in group] == list(range(10)), f"pair indices incomplete in series {series_index} epoch {epoch}")
        need(all(r.get("count") == attempt.get("count") for r in group), f"batch count changed within epoch {epoch} series {series_index}")
        short = any(v.get("ns",0) < 100_000_000 or any(w < 100_000_000 for w in v.get("warmups",[])) for r in group for v in r["pair"]["sides"].values())
        need(short is (attempt.get("valid") is False), f"invalid attempt is not proven short in series {series_index} epoch {epoch}")
    return attempts

def verify_prefix(root):
    root = Path(root)
    schedule_path = root / "schedule.json"
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    identity = json.loads((root / "identity.json").read_text(encoding="utf-8"))
    expected = validate_schedule(schedule)
    need(identity.get("schedule_sha256") == sha_bytes(schedule_path.read_bytes()), "identity schedule SHA mismatch")
    need(identity.get("product_tree") == schedule.get("product_tree"), "identity product mismatch")
    need(identity.get("compilers") == {"base": schedule.get("base_compiler"), "candidate": schedule.get("candidate_compiler")}, "identity compiler mismatch")
    data_path = root / schedule["data_manifest"]
    need(sha_bytes(data_path.read_bytes()) == schedule.get("data_manifest_sha256"), "input manifest SHA mismatch")
    state = recover.inspect(root)
    need(state.get("status") in ("READY_BETWEEN_SERIES", "COMPLETE"), "prefix is not at a closed series boundary")
    cursor = state["cursor"]
    all_items = schedule["items"] + schedule["rss_items"]
    needs = all_items[:cursor]
    rows = [json.loads(x) for x in (root / "attempts.jsonl").read_text(encoding="utf-8").splitlines()]
    opens = [x for x in rows if x.get("action") == "series-open"]
    closes = [x for x in rows if x.get("action") == "series-close"]
    need(len(opens) == cursor and len(closes) == cursor, "closed prefix count differs from cursor")
    for ix, item in enumerate(needs):
        opened, closed = opens[ix], closes[ix]
        expected_key = (item["case_id"], item["kind"], item["index"])
        need((opened.get("case"), opened.get("kind"), opened.get("series_index")) == expected_key, f"opened series {ix} differs from exact calendar")
        need((closed.get("case"), closed.get("kind"), closed.get("series_index")) == expected_key, f"closed series {ix} differs from exact calendar")
        pairs = [r for r in rows if r.get("series_index") == ix and "pair" in r]
        if item["kind"] == "time" and item["group"] != "langarena":
            calibration = [r for r in rows if r.get("series_index") == ix and r.get("kind") == "calibration"]
            chosen = []
            for side in ("A", "B"):
                side_rows = sorted((r for r in calibration if r.get("side") == side), key=lambda r:r.get("attempt",-1))
                need(bool(side_rows) and [r.get("attempt") for r in side_rows] == list(range(len(side_rows))), f"calibration attempts missing/noncontiguous in series {ix} side {side}")
                for entry in side_rows:
                    obs = entry.get("observation", {})
                    need(entry.get("count",0) > 0 and obs.get("ok") is True and entry.get("ns") == obs.get("ns"), f"calibration result malformed in series {ix} side {side}")
                    validate_worker_raw(obs, f"calibration {ix} {side}", warmup_count=0)
                need(all(r["ns"] < 100_000_000 for r in side_rows[:-1]) and side_rows[-1]["ns"] >= 100_000_000, f"calibration threshold sequence invalid in series {ix} side {side}")
                final=side_rows[-1]
                chosen.append(max(1,(final["count"]*140_000_000+final["ns"]-1)//final["ns"]))
            need(chosen and max(chosen) == (next((r for r in pairs if r.get("epoch",0)==0),{}).get("count")), f"calibrated batch does not match first attempt in series {ix}")
        need(all(r.get("case") == item["case_id"] and r.get("kind") == item["kind"] for r in pairs), f"pair case/kind mismatch in series {ix}")
        # The fixed calendar order is reproducible and balanced; LangArena uses the fixed seed.
        from collect import order
        epochs = sorted({r.get("epoch", 0) for r in pairs})
        if item["kind"] == "rss" or item["group"] == "langarena":
            need(epochs == [0] and len(pairs) == 10, f"series {ix} must contain one exact ten-pair attempt")
        else:
            validate_time_attempts(pairs, closed, ix)
        for epoch in epochs:
            group = [r for r in pairs if r.get("epoch", 0) == epoch]
            need(len(group) == 10 and [r["pair"].get("index") for r in group] == list(range(10)), f"pair indices incomplete in series {ix} epoch {epoch}")
            seed = 20270102 if item["group"] == "langarena" or item["kind"] == "rss" else 20270102 + epoch
            need([r["pair"].get("order") for r in group] == order(seed, 10), f"AB/BA order mismatch in series {ix} epoch {epoch}")
            need(all(set(r["pair"].get("sides", {})) == {"A", "B"} and all(v.get("ok") is True for v in r["pair"]["sides"].values()) for r in group), f"failed sample in closed series {ix}")
            for event in group:
                sides = event["pair"]["sides"]
                if item["group"] == "langarena":
                    for side in ("A", "B"): validate_complete_raw(sides[side], f"series {ix} {side}")
                else:
                    for side in ("A", "B"): validate_worker_raw(sides[side], f"series {ix} {side}")
                left = sides["A"].get("result")
                right = sides["B"].get("result")
                if isinstance(left, dict):
                    left = {k:v for k,v in left.items() if k not in ("ns", "mib_s", "mib_s_13")}
                if isinstance(right, dict):
                    right = {k:v for k,v in right.items() if k not in ("ns", "mib_s", "mib_s_13")}
                need(left == right, f"semantic outputs differ in series {ix}")
        if item["kind"] == "time" and item["group"] == "langarena":
            need(closed.get("pairs") == 10, f"LangArena time series {ix} pair count")
        elif item["kind"] == "time":
            pass
        else:
            need(closed.get("pairs") == 10, f"RSS series {ix} pair count")
    if cursor:
        verify_raw_seal(root)
    return {"status": state["status"], "cursor": cursor, "total": len(all_items), "series_closed": cursor}
