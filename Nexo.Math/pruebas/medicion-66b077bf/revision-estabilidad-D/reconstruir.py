#!/usr/bin/env python3
"""Audita los registros publicados de Math sin cargar el lanzador ni sus resúmenes."""
import argparse
import base64
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from functools import cache
from hashlib import file_digest, sha256
from io import BytesIO
import json
import os
import platform
from pathlib import Path
import re
import shlex
from statistics import median
import struct
import subprocess
import tarfile

SOURCE_HASH = "1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035"
INSTRUMENT_HASH = "be0af88ca794d9b0f11587861d823d6b2a5087e70daa580e0482e160528de041"
WAIT4_HASH = "a9145918e9535879aec4b64313b4c2bed1a4f0892d213e3217d25a9552c05986"
CASES = ("MM-32x32x32-nueva", "MM-128x128x128-nueva", "MM-256x256x256-nueva", "QR-48")
PROGRAMS = {
    "compiladores": ("b87", "66"),
    "eigen": ("b87", "66", "Eigen"),
    "nalgebra": ("b87", "66", "nalgebra"),
}
TARGET = 500_000_000
MINIMUM = 100_000_000
MAX_BATCH = 2_147_483_646
TICKS = ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal")
TELEMETRY = ("cgroup_cpu_pressure", "host_cpu_pressure", "governor",
             "frequency_khz", "frequency_min_khz", "frequency_max_khz")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def read_lines(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def order(series, round_no, baseline="b87"):
    if series == "compiladores":
        outer, inner = (baseline, "66") if round_no % 2 else ("66", baseline)
        return outer, inner, inner, outer
    reference = PROGRAMS[series][-1]
    rotation = ("66", baseline, reference)
    offset = (round_no - 1) % len(rotation)
    return rotation[offset:] + rotation[:offset]


@cache
def expected_control(pair, repetitions):
    total = 0.0
    first, second = pair
    for _ in range(repetitions // 2):
        total += first
        total += second
    if repetitions % 2:
        total += first
    return int.from_bytes(struct.pack(">d", total), "big")


def row_payload(row, encoded):
    payloads = {}
    for stream in ("stdout", "stderr"):
        raw = row[stream].encode("ascii")
        if encoded:
            require(raw == base64.b64decode(row[stream + "_base64"], validate=True),
                    f"{stream}: base64 distinto de la copia textual")
        require(sha256(raw).hexdigest() == row[stream + "_sha256"], f"{stream}: SHA distinto")
        payloads[stream] = raw
    output = re.fullmatch(rb"(\d+) (\d+)\n", payloads["stdout"])
    metrics = re.fullmatch(rb"rss_kib=(\d+) user_us=(\d+) system_us=(\d+)\n", payloads["stderr"])
    require(output and metrics, "stdout o stderr mal formado")
    values = dict(zip(("ns", "control", "rss_kib", "user_us", "system_us"),
                      map(int, output.groups() + metrics.groups())))
    require(all(row[k] == v for k, v in values.items()), "campos interpretados divergentes")
    require(values["ns"] > 0 and row["estado"] == 0 and not row.get("error_parseo"),
            "duración no positiva, retorno no cero o error de parseo")
    if encoded:
        require(row["wait4_return_code"] == 0, "retorno de wait4 distinto de cero")
    return values


def checked_sample(row, preflight, encoded):
    values = row_payload(row, encoded)
    case = preflight["principal"].get(row["caso"]) or preflight["qr"][row["caso"]]
    program = row["programa"]
    reference = "66" if program == "66_gcc" else program
    require(row["entrada_sha256"] == case["entrada_sha256"], "entrada de fila distinta")
    require(row["medidor_sha256"] == WAIT4_HASH, "medidor de fila distinto")
    if reference == program:
        elf_key = program + ("_QR" if row["caso"] in preflight["qr"] else "")
        require(row["programa_sha256"] == preflight["programas"][elf_key], "ELF de fila distinto")
    reps = row["repeticiones"]
    require(type(reps) is int and 0 < reps <= MAX_BATCH and reps % 2 == 0, "lote inválido")
    control = expected_control(tuple(case["sumas"][reference]), reps)
    require(values["control"] == control == row["control_esperado"] and row["control_correcto"] is True,
            "palabra de control distinta de la suma alternada")
    return values


def exact_distribution(rows):
    times = sorted(Fraction(row["ns"]) for row in rows)
    middle = median(times)
    deviation = median(sorted(abs(value - middle) for value in times))
    return {
        "n": len(times), "mediana_ns": str(middle), "MAD_ns": str(deviation),
        "MAD_relativa": str(deviation / middle), "MAD_pct": round(float(100 * deviation / middle), 6),
        "MAD_excede": 20 * deviation > middle, "mínimo_ns": int(times[0]),
        "p90_rango_próximo_ns": int(times[(9 * len(times) + 9) // 10 - 1]),
        "cortas": sum(value < MINIMUM for value in times),
        "RSS_KiB_máximo": max(row["rss_kib"] for row in rows),
    }


def even_at_least(numerator, denominator):
    quotient, remainder = divmod(numerator, 2 * denominator)
    return 2 * (quotient + bool(remainder))


def indexed_rows(rows):
    groups = defaultdict(list)
    for number, row in enumerate(rows, 1):
        groups[row["caso"], row["serie"]].append(dict(row, línea=number))
    return groups


def pilot_samples(evidence, preflight):
    rows = read_lines(evidence / "muestras.jsonl")
    for number, row in enumerate(rows, 1):
        try:
            checked_sample(row, preflight, True)
        except (ValueError, KeyError) as exc:
            raise ValueError(f"piloto, fila {number}: {exc}") from exc
    groups = indexed_rows(rows)
    require(tuple(groups) == tuple((case, series) for case in CASES for series in PROGRAMS),
            "matriz de grupos piloto distinta")
    # La agrupación conserva orden interno y el concatenado detecta grupos intercalados o repetidos.
    require([row["línea"] for group in groups.values() for row in group] == list(range(1, len(rows) + 1)),
            "grupos no contiguos en el registro crudo")
    blocks = []
    reports = []
    for (case, series), group in groups.items():
        participants = PROGRAMS[series]
        offset = 0

        def receive(stage, label, schedule, batch, attempt):
            nonlocal offset
            taken = group[offset:offset + len(schedule)]
            require(len(taken) == len(schedule), f"{case}/{series}: bloque incompleto")
            for row, (program, position, round_no) in zip(taken, schedule):
                row_key = (row["programa"], row["posición"], row["ronda"], row["fase"],
                           row["repeticiones"], row["intento"], row["lote"])
                require(row_key == (program, position, round_no, stage, batch, attempt, 1),
                        f"{case}/{series}: plan divergente en fila {row['línea']}")
            offset += len(schedule)
            blocks.append(((case, series, stage, label), taken))
            return taken

        warm = receive("calentamiento", "pareja-2x",
                       [(p, i, r) for i, p in enumerate(participants) for r in (1, 2)], 2, 0)
        batch = even_at_least(TARGET, min(row["ns"] // 2 for row in warm))
        trials = []
        for attempt in range(1, 5):
            calibrated = receive("calibración", f"intento-{attempt}",
                                 [(p, i, 0) for i, p in enumerate(participants)], batch, attempt)
            quickest = min(row["ns"] for row in calibrated)
            trials.append({"intento": attempt, "repeticiones": batch, "mínimo_ns": quickest,
                           "líneas": [row["línea"] for row in calibrated]})
            if quickest >= TARGET:
                break
            next_batch = even_at_least(batch * TARGET, quickest)
            require(batch < next_batch <= MAX_BATCH, f"{case}/{series}: ajuste fuera de rango")
            batch = next_batch
        require(quickest >= TARGET, f"{case}/{series}: objetivo de calibración sin confirmar")
        useful = []
        positions = defaultdict(list)
        pairings = []
        for round_no in range(1, 16):
            schedule = order(series, round_no)
            block = receive("útil", round_no, [(p, i, round_no) for i, p in enumerate(schedule)], batch, 1)
            useful.extend(block)
            for row in block:
                positions[row["programa"], row["posición"], "/".join(schedule)].append(row)
            if series == "compiladores":
                for first, second in (block[:2], block[2:]):
                    direction = "XY" if first["programa"] == "b87" else "YX"
                    pairings.append([round_no, direction, first["línea"], second["línea"]])
        require(offset == len(group), f"{case}/{series}: filas fuera de calendario")
        by_program = {p: exact_distribution([row for row in useful if row["programa"] == p])
                      for p in participants}
        reports.append({
            "caso": case, "serie": series, "calibración": trials, "útiles": len(useful),
            "por_programa": by_program,
            "estratos": [{"programa": p, "posición": i, "orden": s, **exact_distribution(rs)}
                         for (p, i, s), rs in positions.items()],
            "pares": pairings, "cortas": sum(item["cortas"] for item in by_program.values()),
            "MAD_excede": any(item["MAD_excede"] for item in by_program.values()),
        })
    return rows, blocks, reports


def snapshot_key(snapshot):
    return (snapshot["caso"], snapshot["serie"], snapshot.get("fase", "útil"),
            snapshot.get("bloque", snapshot.get("ronda")))


def cgroup_stats(snapshot):
    return {field: int(value) for field, value in
            (line.split() for line in snapshot["cpu.stat"].splitlines())}


def timeline(evidence, blocks):
    snapshots = read_lines(evidence / "contexto.jsonl")
    require(len(snapshots) == 2 * len(blocks), "número de snapshots distinto del calendario")
    require(all(s["cpu"] == 2 and s["affinity"] == [2] and s["cpu.max"] == "400000 100000"
                for s in snapshots), "CPU, afinidad o cuota cambia en snapshots")
    require(all(field in s for s in snapshots for field in TELEMETRY + ("loadavg", "utc")),
            "campos de contexto ausentes")
    stamps = [s["monotonic_ns"] for s in snapshots]
    require(all(a < b for a, b in zip(stamps, stamps[1:])), "reloj monotónico no creciente")
    epochs = [epoch_ns(s["utc"]) for s in snapshots]
    require(epochs == sorted(epochs), "reloj UTC retrocede en el registro")
    require(all(a["ticks"][k] <= b["ticks"][k] for a, b in zip(snapshots, snapshots[1:]) for k in TICKS),
            "contadores de CPU2 decrecen")
    stop = []
    for (key, rows), before, after in zip(blocks, snapshots[::2], snapshots[1::2]):
        require(snapshot_key(before) == snapshot_key(after) == key, f"{key}: contexto de otro bloque")
        require((before["momento"], after["momento"]) == ("inicio", "fin"), f"{key}: orden de snapshots")
        if key[2] == "útil":
            schedule = [row["programa"] for row in rows]
            require(before["orden"] == after["orden"] == schedule, f"{key}: orden de contexto")
        wall = after["monotonic_ns"] - before["monotonic_ns"]
        measured = sum(row["ns"] for row in rows)
        require(0 < measured <= wall, f"{key}: reloj del banco excede el bloque que lo contiene")
        bi, bf = cgroup_stats(before), cgroup_stats(after)
        require(all(bf[name] >= before_value for name, before_value in bi.items()),
                f"{key}: contadores de cgroup decrecen")
        delta = {name: after["ticks"][name] - before["ticks"][name] for name in TICKS}
        stop.append({
            "caso": key[0], "serie": key[1], "fase": key[2], "bloque": key[3],
            "primera_fila": rows[0]["línea"], "última_fila": rows[-1]["línea"],
            "pared_ns": wall, "suma_ns": measured, "ticks_cpu": sum(delta.values()),
            "ticks_steal": delta["steal"], "delta_nr_throttled": bf["nr_throttled"] - bi["nr_throttled"],
            "delta_throttled_usec": bf["throttled_usec"] - bi["throttled_usec"],
        })
    first, last = snapshots[0], snapshots[-1]
    all_ticks = sum(last["ticks"][k] - first["ticks"][k] for k in TICKS)
    all_steal = last["ticks"]["steal"] - first["ticks"]["steal"]
    return {
        "snapshots": len(snapshots), "CPU": first["cpu"], "afinidad": first["affinity"],
        "cpu.max": first["cpu.max"], "primero_utc": first["utc"], "último_utc": last["utc"],
        "tramo_total_ns": stamps[-1] - stamps[0],
        "suma_tramos_bloques_ns": sum(block["pared_ns"] for block in stop),
        "steal_todos_ticks": all_steal, "CPU2_todos_ticks": all_ticks,
        "steal_todos_pct": round(100 * all_steal / all_ticks, 6),
        "por_fase": {
            stage: {
                "bloques": len(items := [b for b in stop if b["fase"] == stage]),
                "ticks": sum(item["ticks_cpu"] for item in items),
                "steal_ticks": sum(item["ticks_steal"] for item in items),
                "delta_nr_throttled": sum(item["delta_nr_throttled"] for item in items),
                "delta_throttled_usec": sum(item["delta_throttled_usec"] for item in items),
            } for stage in ("calentamiento", "calibración", "útil")
        },
        "delta_nr_throttled": cgroup_stats(last)["nr_throttled"] - cgroup_stats(first)["nr_throttled"],
        "delta_throttled_usec": cgroup_stats(last)["throttled_usec"] - cgroup_stats(first)["throttled_usec"],
        "carga_mínima": [min(s["loadavg"][i] for s in snapshots) for i in range(3)],
        "carga_máxima": [max(s["loadavg"][i] for s in snapshots) for i in range(3)],
        "observaciones_disponibles": {k: sum(s[k] is not None for s in snapshots) for k in TELEMETRY},
        "bloques": stop,
    }


def epoch_ns(timestamp):
    seconds, _, nanos = timestamp.rstrip("Z").partition(".")
    base = datetime.fromisoformat(seconds).replace(tzinfo=timezone.utc)
    return int(base.timestamp()) * 1_000_000_000 + int(nanos.ljust(9, "0") or "0")


def supervision(evidence, context):
    metadata = read_json(evidence / "control-supervision.json")
    for stream in ("stdout", "stderr"):
        path = evidence / stream
        require(digest(path) == metadata[stream + "_sha256"] and
                path.stat().st_size == metadata[stream + "_bytes"], "salida de supervisión divergente")
    start = epoch_ns(metadata["inicio_utc"])
    finish = epoch_ns(metadata["fin_utc"])
    first, last = (epoch_ns(context[k]) for k in ("primero_utc", "último_utc"))
    require(start < first + 1_000_000_000 and last <= finish, "snapshots fuera de supervisión")
    require(context["tramo_total_ns"] < finish - start and
            metadata["wrapper_exit_code"] == 0, "envoltorio sin cierre limpio")
    return dict(metadata, pared_ns=finish - start)


def manifests(directory, root):
    count = 0
    for line in (directory / "SHA256SUMS").read_text().splitlines():
        expected, label = line.split(maxsplit=1)
        local = directory / label
        path = local if local.is_file() else root / label
        require(digest(path) == expected, f"SHA-256 divergente en manifiesto de {directory.name}")
        count += 1
    return count


def historic(directory, preflight):
    raw = read_lines(directory / "muestras.jsonl")
    contexts = read_lines(directory / "contexto.jsonl")
    identity = directory / "identidad-serie.json"
    diagnostic = read_json(identity)["programas"] if identity.exists() else {}
    for row in raw:
        checked_sample(row, preflight, False)
        if row["programa"] == "66_gcc":
            name = "66_gcc_QR" if row["caso"] in preflight["qr"] else "66_gcc"
            require(row["programa_sha256"] == diagnostic[name], "identidad ELF del diagnóstico GCC")
    groups = indexed_rows(raw)
    complete = {}
    partial = {}
    for (case, series), rows in groups.items():
        comparison = "66_gcc" if any(r["programa"] == "66_gcc" for r in rows) else "b87"
        got = [r for r in rows if r["fase"] == "útil"]
        wanted = [(program, position, rnd) for rnd in range(1, 16)
                  for position, program in enumerate(order(series, rnd, comparison))]
        label = f"{case}/{series}"
        schedule = [(r["programa"], r["posición"], r["ronda"]) for r in got]
        require(schedule == wanted[:len(schedule)], f"orden distinto en {directory.name}/{label}")
        if schedule != wanted:
            partial[label] = {"fases": dict(Counter(r["fase"] for r in rows)),
                              "última_fila": {k: rows[-1][k] for k in
                                             ("programa", "fase", "intento", "repeticiones", "línea")}}
            continue
        stats = [exact_distribution([r for r in got if r["programa"] == p])
                 for p in {p for p, _, _ in wanted}]
        complete[label] = {"MAD_excede": any(s["MAD_excede"] for s in stats),
                           "cortas": sum(s["cortas"] for s in stats)}
    return {
        "filas": len(raw), "fases": dict(Counter(row["fase"] for row in raw)),
        "snapshots": len(contexts), "grupos_completos": len(complete), "grupos_incompletos": partial,
        "grupos_MAD_excede": sum(g["MAD_excede"] for g in complete.values()),
        "cortas": sum(g["cortas"] for g in complete.values()),
        "grupos_con_cortas": [k for k, g in complete.items() if g["cortas"]],
        "cierre_completo_publicado": (directory / "resumen.json").is_file(),
    }


def verify_private(config_path, wait4_path, supervisor_path, pilot_path, preflight, evidence):
    require(digest(config_path) == SOURCE_HASH, "SHA de configuración original distinto")
    config = read_json(config_path)
    require(set(config["programas"]) == set(preflight["programas"]), "participantes distintos")
    program_hashes = {}
    elf_sections = {}
    for name, item in config["programas"].items():
        program = Path(item["path"])
        with program.open("rb") as stream:
            header = stream.read(64)
        require(header[:6] == b"\x7fELF\x02\x01" and int.from_bytes(header[18:20], "little") == 62,
                f"No ELF x86-64 little-endian: {name}")
        elf_sections[name] = int.from_bytes(header[60:62], "little")
        observed = digest(program)
        require(observed == item["sha256"] == preflight["programas"][name], f"SHA del ELF {name}")
        program_hashes[name] = observed
    require(all(elf_sections[name] == 0 for name in ("66", "66_QR")) and
            all(elf_sections[name] > 0 for name in ("b87", "b87_QR")), "huellas de backend distintas")
    require(digest(wait4_path) == digest(Path(config["medidor"]["path"])) ==
            config["medidor"]["sha256"] == preflight["medidor_sha256"] == WAIT4_HASH, "SHA de wait4")
    frozen = preflight["principal"] | preflight["qr"]
    require([c["nombre"] for c in config["casos"]] == list(frozen), "matriz original distinta")
    require({c["nombre"] for c in config["casos"] if c.get("qr")} == set(preflight["qr"]), "QR distinto")
    inputs = {}
    args_pilot = {}
    for case in config["casos"]:
        name = case["nombre"]
        expected = frozen[name]
        observed = digest(Path(case["entrada"]))
        require(observed == case["entrada_sha256"] == expected["entrada_sha256"] and
                case["sumas"] == expected["sumas"] and
                case["salidas_sin_reloj_sha256"] == expected["salidas_sha256"],
                f"identidad, sumas o salidas de preflight divergentes en {name}")
        inputs[name] = observed
        if name in CASES:
            args_pilot[name] = {"args": case["args"], "lote": case["lote"]}
    require(args_pilot == {CASES[0]: {"args": [7, 32, 32, 32], "lote": 1},
                           CASES[1]: {"args": [7, 128, 128, 128], "lote": 1},
                           CASES[2]: {"args": [7, 256, 256, 256], "lote": 1},
                           CASES[3]: {"args": [48], "lote": 1}}, "argumentos del piloto divergentes")
    raw_matches = {}
    for name in ("muestras.jsonl", "contexto.jsonl", "resumenes.jsonl", "resumen.json"):
        raw_matches[name] = digest(pilot_path / name)
        require(raw_matches[name] == digest(evidence / name), "copia pública difiere del original")
    for name in ("stdout", "stderr"):
        require(digest(supervisor_path / name) == digest(evidence / name), "supervisión original divergente")
    meta = read_json(evidence / "control-supervision.json")
    for private, public in (("inicio-utc", "inicio_utc"), ("fin-utc", "fin_utc"),
                            ("estado", "wrapper_exit_code")):
        require((supervisor_path / private).read_text().strip() == str(meta[public]),
                f"supervisión original distinta en {private}")
    argv = shlex.split((supervisor_path / "orden-privada").read_text())
    require(len(argv) == 14 and argv[:5] == ["taskset", "-c", "2,3", "python3", "-B"] and
            Path(argv[5]).name == "serie_estabilidad.py" and
            argv[6::2] == ["--config", "--wait4", "--out", "--cpu"] and
            Path(argv[7]).resolve() == config_path.resolve() and
            Path(argv[9]).resolve() == wait4_path.resolve() and
            Path(argv[11]).resolve() == pilot_path.resolve() and argv[13] == "2",
            "invocación de supervisión distinta")
    pids = [int((supervisor_path / name).read_text()) for name in ("monitor.pid", "proceso.pid")]
    require(len(set(pids)) == 2 and all(pid > 0 for pid in pids), "registros de PID inválidos")
    require(not (pilot_path / "fallos.jsonl").exists(), "hay un registro privado de fallos")
    return {"SHA_config": digest(config_path), "SHA_wait4": digest(wait4_path),
            "ELF": program_hashes, "ELF_cantidad_secciones": elf_sections,
            "entradas_por_caso": inputs, "argumentos_piloto": args_pilot,
            "archivos_iguales_al_corte_privado": raw_matches,
            "supervisión_privada_cotejada": True, "argv_y_PID_cotejados": True,
            "volcado_de_variables_del_proceso": False}


def archive(path):
    decoded = subprocess.run(["zstd", "-dc", str(path)], check=True, stdout=subprocess.PIPE).stdout
    with tarfile.open(fileobj=BytesIO(decoded), mode="r:") as stream:
        content = {m.name: stream.extractfile(m).read() for m in stream.getmembers() if m.isfile()}
    file_manifest = content.pop("SHA256SUMS")
    expected = {}
    for line in file_manifest.decode("ascii").splitlines():
        value, name = line.split(maxsplit=1)
        expected[name] = value
    require({k: sha256(v).hexdigest() for k, v in content.items()} == expected,
            "manifiesto interno de Callgrind divergente")
    return content


def ir_metric(raw):
    require(re.findall(rb"^events:\s+([^\r\n]+)", raw, re.M) == [b"Ir"], "evento distinto de Ir")
    summary = re.findall(rb"^summary:\s+(\d+)", raw, re.M)
    totals = re.findall(rb"^totals:\s+(\d+)", raw, re.M)
    require(len(summary) == 1 and summary == totals, "sumario y total Ir divergentes")
    return int(summary[0])


def csv_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def callgrind_diagnostics(directory, preflight):
    main_dir = directory / "diagnostico-compiladores-C2"
    mat4_dir = directory / "diagnostico-Mat4-C2"
    zero = defaultdict(dict)
    for row in csv_rows(main_dir / "indice-salidas-rep0.csv"):
        case, program = row["caso"], row["programa"]
        spec = preflight["principal"].get(case) or preflight["qr"][case]
        require(row["codigo"] == "0" and row["stderr_bytes"] == "0" and
                row["stdout_sha256"] == row["expected_stdout_sha256"] == spec["salidas_sha256"]["66"],
                "índice de repetición cero divergente del preflight")
        zero[case][program] = row["stdout_sha256"]
    require(set(zero) == set(preflight["principal"] | preflight["qr"]) and
            all(set(p) == {"66", "66_gcc"} and len(set(p.values())) == 1 for p in zero.values()),
            "cobertura del índice de repetición cero incompleta")
    profile_archive = archive(main_dir / "callgrind-capsule.tar.zst")
    by_case = {}
    for i, row in enumerate(csv_rows(main_dir / "indice-callgrind.csv"), 1):
        case = row["caso"]
        prefix = f"{i:02d}-{case}"
        data = {}
        control = set()
        for name, index in (("66", "ir_66_propio"), ("66_gcc", "ir_66_gcc")):
            stem = f"{prefix}-{name}"
            data[name] = ir_metric(profile_archive[stem + ".callgrind"])
            require(data[name] == int(row[index]), f"Ir distinto del índice de {case}")
            control.add(profile_archive[stem + ".stdout"].split()[-1])
        require(len(control) == 1, f"control de Callgrind divergente en {case}")
        by_case[case] = data
    require(set(by_case) == set(zero), "cobertura incompleta de Callgrind")
    minima = {}
    for folder, case_type, tar, table in [
        (main_dir, "escalar", "minimo-callgrind-capsule.tar.zst", "indice-minimo-escalar.csv"),
        (mat4_dir, "Mat4", "mat4-callgrind-capsule.tar.zst", "registros.csv"),
    ]:
        capsule = archive(folder / tar)
        measurements = defaultdict(dict)
        controls = defaultdict(set)
        for row in csv_rows(folder / table):
            n, program = row["N"], row["compilador"]
            mat4 = case_type == "Mat4"
            mode = row.get("modo")
            run = row["repeticion" if mat4 else "réplica"]
            stem = f"n{n}-m{mode}-{program}-r{run}" if mat4 else f"minimo-callgrind-{n}-{program}-r{run}"
            profile, out = capsule[stem + ".callgrind"], capsule[stem + ".stdout"]
            value = ir_metric(profile)
            require(value == int(row["Ir"]) and row["codigo"] == "0", "Ir o código en mínimo divergente")
            require(int(out.strip()) == int(row["control_instrumentado" if mat4 else "control"]),
                    "control de mínimo divergente")
            if mat4:
                require(row["control_instrumentado"] == row["control_sin_instrumentar"] and
                        sha256(profile).hexdigest() == row["perfil_publicado_sha256"] and
                        sha256(out).hexdigest() == row["stdout_instrumentado_sha256"],
                        "identidad de perfil o salida de Mat4 divergente")
            key = f"{n}/modo-{mode}" if mat4 else n
            measurements[key].setdefault(program, []).append(value)
            controls[key].add(int(out.strip()))
        require(all(len(c) == 1 for c in controls.values()) and
                all(set(p) == {"gcc", "own"} and
                    all(len(v) == 2 and v[0] == v[1] for v in p.values())
                    for p in measurements.values()), "pares de mínimos incompletos o distintos")
        minima[case_type] = measurements
    return {"pares_repetición_cero_segun_indice": len(zero), "perfiles_casos": by_case, "mínimos": minima}


def local_compilers(package, compiler_paths):
    provenance = read_json(package / "pruebas" / "migracion-66b077bf" / "identidad.json")
    observed = {}
    for side, path in zip(("base", "objetivo"), compiler_paths):
        pin = provenance[side]
        require(digest(path) == pin["sha256"], f"SHA del compilador {side} divergente")
        observed[side] = {"pin": pin["compilador"], "sha256": pin["sha256"]}
    return {
        "binarios_compilador": observed, "python": platform.python_version(), "SO": platform.system(),
        "kernel": platform.release(), "arquitectura": platform.machine(),
        "afinidad_de_la_auditoría": sorted(os.sched_getaffinity(0)),
        "ticks_por_segundo": os.sysconf("SC_CLK_TCK"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directorio", type=Path,
                        default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--privado", type=Path, nargs=4,
                        metavar=("CONFIG", "WAIT4", "SUPERVISIÓN", "PILOTO"))
    parser.add_argument("--compiladores", type=Path, nargs=2, metavar=("B87", "66"))
    options = parser.parse_args()
    directory = options.directorio.resolve()
    root = directory.parents[2]
    pilot = directory / "estabilidad-C3" / "piloto-C3-01-evidencia"
    preflight = read_json(directory / "preflight.json")
    require(digest(directory / "estabilidad-C3" / "serie_estabilidad.py") == INSTRUMENT_HASH,
            "instrumento público de otra revisión")
    historical = ("resultados-C-6113ee8", "resultados-C2-parcial-61407", "resultados-serie-cc-01")
    verified_names = historical + ("diagnostico-compiladores-C2", "diagnostico-Mat4-C2")
    verified = {p.name: manifests(p, root) for p in (pilot, *(directory / name for name in verified_names))}
    rows, blocks, groups = pilot_samples(pilot, preflight)
    context = timeline(pilot, blocks)
    output = {
        "manifiestos_archivos_cotejados": verified,
        "fases_piloto": dict(Counter(row["fase"] for row in rows)),
        "grupos_piloto": groups,
        "grupos_piloto_MAD_excede": sum(group["MAD_excede"] for group in groups),
        "útiles_piloto_cortas": sum(group["cortas"] for group in groups),
        "contexto": context, "supervisión": supervision(pilot, context),
        "series_anteriores": {name: historic(directory / name, preflight) for name in historical},
        "diagnóstico_Callgrind": callgrind_diagnostics(directory, preflight),
    }
    if options.privado:
        output["cotejo_privado_saneado"] = verify_private(*options.privado, preflight, pilot)
    if options.compiladores:
        output["identidad_local"] = local_compilers(directory.parents[1], options.compiladores)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
