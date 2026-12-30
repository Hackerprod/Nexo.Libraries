"""Recalcula la matriz completa, sus contrastes y sus metas a partir de las observaciones."""
import argparse
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
import re
from statistics import median

from common import (ADAPTER, BASE, COMPILERS, CONTROL, DEST, HERE, HISTORY, METER, PATCH, PHASES, RESULTS,
                    REVISION, ROOT, SEED, SETS, TREE, files, fingerprint, inventory, parse, read, require,
                    same_record, save, tree)
from build import EXES, GEN, NEGATIVE, PROJECTS
from corpus import expected
from history import CHANGES
from matrix import (EDGES, EXTERNAL, FIFO, NATIVE, THREADS, cells, command, dataset, digest, digest_record,
                    executable_name, fixed_sources, key, schedule, sequence)
from verify_results import VERSIONS, integer, number, valid_hash, launch_row, stats, dialect_probe

STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}\+00:00"
LIMIT = 8 * 2**30
COSTS = "4c4226229561a4b33797238c1f49acf368b4e5635d3f2d563020ea38dfcb53c3"
DOC = "f6f051aafcc0d85db6ed5fa23b63f35763b476bdd6ad959e2dc5cc556e19ad25"
TESTS = ("Defaults FileError Basic OwnershipAndState BlockBoundaries ValidityAndPredicates NumbersAndRoundTrip "
         "PlanErrors WriterLimits MetadataAndPlanLimits Grouping GroupOverflowAndPlans GroupCapacity "
         "SortedPrefixes SorterStateAndLimits AllLimits HeapByteAccounting OrderedOutputTarget "
         "IntegerRuns IntegerRunErrors IntegerSortBlocks").split()


def stamp(value):
    require(type(value) is str and re.fullmatch(STAMP, value), "Fecha UTC")
    instant = datetime.fromisoformat(value)
    require(datetime(2026, 12, 30, tzinfo=timezone.utc) <= instant <= datetime.now(timezone.utc), value)
    return instant


def hash_record(item):
    require(set(item) == {"bytes", "sha256"} and integer(item["bytes"], 1) and valid_hash(item["sha256"]), item)


def telemetry(v):
    require(integer(v["available"], 1) and integer(v["memory"], 1) and len(v["load"]) == 3 and
            all(map(number, v["load"])) and integer(v["cpu_stat"]["usage_usec"], 1), "Telemetría")
    return stamp(v["at"])


def validate_history(folder):
    history = read(folder / "history.json")
    original = {k.removeprefix("bench/results/"):v for k,v in known_package(BASE)[1].items()
                if k.startswith("bench/results/")}
    same_record(history["files"], original, "No se utilizó el histórico fijado")
    same_record(history["files"], files(HISTORY, [p.name for p in HISTORY.iterdir() if p.is_file()]),
                "Histórico alterado")
    require(history["package"] == BASE and history["tree"] == TREE and
            stamp(history["start"]) < stamp(history["end"]), "Procedencia")
    checks = history["checks"]
    same_record([r["status"] for r in checks], [0]*6 + [1]*13, "Controles históricos")
    require("48" in checks[2]["stdout"], "Controles históricos")
    same_record([r["mutation"] for r in checks[6:]], CHANGES, "Cobertura histórica")
    require({p.name for p in (folder / "corpus").iterdir()} == {n+".json" for n in SETS}, "Inventario de corpus")
    entries = {}
    for name in SETS:
        record = read(folder / "corpus" / (name + ".json"))
        require(stamp(record.pop("start")) < stamp(record.pop("end")), name)
        same_record(record, expected(name), name)
        entries[name] = digest_record(record)
    return entries


@cache
def known_package(revision):
    return tree(revision), inventory(revision)


def validate_commands(record, phase, revision, side):
    """Comprueba también las órdenes que solo dejan un resultado en el registro."""
    commands = record["commands"]
    expected = []
    def add(where, *rows):
        expected.extend((where, row.split()) for row in rows)

    root = "Nexo.Data"
    out = f"$WORK/{phase}/{side}/out"
    add(root, "nexo fmt . --check", "nexo test --json", "nexo test --doc --json")
    if phase == "compiler" and side == "B":
        mixed = out+"/mixed-build"
        add(root, f"nexo test {mixed}/adapter",
            f"nexo build --no-hot {mixed}/control/otra.n -o {mixed}/original",
            f"nexo build --no-hot {mixed}/adapter -o {mixed}/integrated")
    else:
        add(root, "$PY -B bench/adapt.py --nexo-ref $NEXO_SRC_BASE")
    for name, path in PROJECTS.items():
        add(path, "nexo check")
        if name != "library":
            add(path, "nexo lock --check")
        add(path, "nexo check --trust --json", "nexo check --costs --json", "nexo doc --json")
    add(root, "nexo run --no-hot examples/consumer",
        "nexo build --no-hot examples/consumer -o ../out/consumer", "../out/consumer",
        "nexo build --no-hot bench -o ../out/data-bench")
    add("client", "nexo lock", *(["nexo check --json"]*6), *(["nexo lock --check"]*3),
        "nexo build --no-hot -o statuses", "nexo run --no-hot", "./statuses")
    add(root, "$PY -B bench/baseline.py", "$PY -B tests/sources.py",
        f"$PY -B tests/parallel_errors.py --binary {out}/data-bench",
        "$PY -B tests/differential.py --seed 6400000")
    same_record([(c["cwd"], c["cmd"]) for c in commands], expected, "Órdenes de construcción")
    for entry in commands:
        cmd, tag = entry["cmd"], entry.get("name", "")
        if cmd in (["nexo", "run", "--no-hot", "examples/consumer"], ["../out/consumer"]):
            require(digest(entry["stdout"].encode())["sha256"] ==
                    "d4e3cbfb3dca6b348aa3375b8722249d8016a7d844db93033cf6eb390e0c79bb", "Informe del ejemplo")
        elif cmd in (["nexo", "run", "--no-hot"], ["./statuses"]):
            require(entry["stdout"] == ("23 23\n" if revision == REVISION else "17 23\n"), "cli.Status")
        elif tag.startswith("NX-"):
            require(tag[:8] in [e["code"] for e in parse(entry["stdout"])], tag)
        elif tag == "lock-table" and revision == DEST:
            require("NX-E0002" in entry["stderr"], "Lock mal formado")
        elif tag == "checksum":
            require("su código ha cambiado" in entry["stdout"], tag)


def validate_build(record, product, revision, side, work=None):
    source_tree, hashes = known_package(product)
    require(record["package"] == product and record["tree"] == source_tree and
            stamp(record["start"]) < stamp(record["end"]) and record["side"] == side, "Identidad")
    same_record(record["files"], hashes, "Fuentes distintas")
    identity = record["compiler"]
    phase = "compiler" if revision == REVISION or (side == "B" and product == BASE) else "implementation"
    validate_commands(record, phase, revision, side)
    require(identity["revision"] == revision and identity["version"] == "nexo 0.9.0" and
            re.fullmatch("[0-9a-f]{40}", identity["tree"]), "Revisión del compilador")
    hash_record(identity["executable"])
    require(identity["executable"]["sha256"] == COMPILERS[revision], "Ejecutable de Nexo")
    if revision == DEST:
        same_record(identity["details"], dict(version="0.9.0", revision=DEST, dirty=False), "Versionado de Nexo")
    generated = record["generated"]
    require(set(generated) == set(GEN) and set(record["executables"]) == set(EXES), "Inventario de M")
    for group in (generated, record["executables"]):
        for value in group.values():
            hash_record(value)
    if work:
        same_record(files(work / side / "out", EXES), record["executables"], "Binarios intercambiados")
        same_record(files(work / side / "out/mixed-build", GEN), generated, "Fuentes generadas")
        same_record(files(work / side / "Nexo.Data", hashes), hashes, "Árbol de compilación")
    manifest = record["provenance"]
    require((manifest["reference"], manifest["control"], manifest["meter"], manifest["license"]) ==
            (REVISION, CONTROL, METER, "Apache-2.0"), "Procedencia de M")
    for name, sha in (("adapter/main.n", ADAPTER), ("adapter.diff", PATCH), ("control/otra.n", CONTROL)):
        require(generated[name]["sha256"] == sha, name)
    for key, name in (("adapter", "adapter/main.n"), ("patch", "adapter.diff")):
        same_record(manifest[key], generated[name], name)
    expected_tests = ["Test" + label for label in TESTS]
    negative = {}
    tests = {}
    cmds = []
    for entry in record["commands"]:
        cmd, status = entry["cmd"], entry["status"]
        cmds.append((entry["cwd"], cmd))
        if "name" in entry:
            require(entry["name"] not in negative, entry["name"])
            negative[entry["name"]] = status
        else:
            require(integer(status) and status == 0, cmd)
        if cmd in (["nexo", "test", "--json"], ["nexo", "test", "--doc", "--json"]):
            raw = parse(entry["stdout"])
            require(integer(raw["failed"]) and raw["failed"] == 0 and not raw["errors"] and not raw["warnings"]
                    and all(t["passed"] is True and t["failure"] is None for t in raw["tests"]), cmd)
            names = [t["name"] for t in raw["tests"]]
            require(integer(raw["passed"], 1) and len(names) == raw["passed"], cmd)
            tests[len(cmd)] = names
    same_record(negative, {**dict.fromkeys([*NEGATIVE, "NX-E1311", "checksum"], 1),
                           "lock-table": int(revision == DEST)}, "Controles de privacidad, préstamos y lock")
    require(sorted(tests[3]) == sorted(expected_tests) and len(tests[4]) == 1 and
            tests[4][0].startswith("README.md:"), "Pruebas de Nexo")
    require(set(record["projects"]) == set(PROJECTS), "Proyectos")
    for key, path in PROJECTS.items():
        project = record["projects"][key]
        for output in ("trust", "costs", "doc"):
            hash_record(project[output])
        for cmd in [["check"], ["check", "--costs", "--json"], ["check", "--trust", "--json"], ["doc", "--json"]]:
            require((path, ["nexo", *cmd]) in cmds, (key, cmd))
        if key != "library":
            require((path, ["nexo", "lock", "--check"]) in cmds, key)
        implicit = {"task_stopping"} if "std.task" in project["modules"] else set()
        require(project["modules"] and all(v.startswith("std.") for v in project["modules"])
                and {v for v in project["symbols"] if not v.startswith("std.")} == implicit, key)
        if product == BASE:
            i = list(PROJECTS).index(key)
            require(len(project["functions"]) == (124, 7, 20, 75)[i] and
                    len(project["symbols"]) == ((17, 32, 50, 57) if revision == REVISION else (17, 33, 51, 57))[i],
                    ("Costes y confianza", key))
            if key == "library":
                require(project["doc"]["sha256"] == DOC and project["costs"]["sha256"] == COSTS, key)
    same_record(record["errors"], read(HISTORY / "parallel-errors.json"), "Errores del consumidor")
    dialect_probe(record["dialect"])


def validate_manifest(folder, phase, candidate, work):
    require((phase == "implementation") == (candidate is not None), "Indica el SHA del candidato")
    root = folder / phase
    start = read(root / "matrix/start.json")
    end = read(root / "matrix/end.json")
    meta = start["manifest"]
    require(meta["phase"] == phase and type(meta["reverse"]) is bool, phase)
    require(all(integer(r["workspace"], 1) and r["workspace"] <= LIMIT for r in [start, end]), "Disco")
    begin, finish = telemetry(start["start"]), telemetry(end["end"])
    require(begin < finish, "Cronología")
    require(re.fullmatch("[0-9a-f]{40}", meta["protocol"]), "SHA de los instrumentos")
    same_record(meta["sources"], fixed_sources(meta["protocol"]), "Instrumentos")
    same_record(meta["binaries"], files(root, ["A.json", "B.json"]), "Manifiestos de compilación")
    same_record(meta["declarations"], files(ROOT / "bench", ["reference.py", "run.py", "launch.py", "requirements.txt"]),
                "Referencias externas")
    historical = read(HISTORY / "csv-6400000.json")["environment"]
    env = meta["environment"]
    for k in ("platform", "cpu", "python", "gcc", "cpu_max", "memory_max", "disk", "allowed"):
        same_record(env[k], historical[k], k)
    require(env["meter"] == METER, "Medidor de M")
    for item in ("python_bin", "true_bin"):
        hash_record(env[item])
    same_record(env["versions"], {"polars": "2.2.0", "duckdb": "2.0.1", "pyarrow": "27.0.0",
                                  "pandas": "2.2.3", "numpy": "2.3.5"}, "Motores")
    require(set(env["native"]) == set(NATIVE), "Módulos nativos")
    for name, info in env["native"].items():
        label = "polars" if name == "polars-runtime-32" else name
        require(info["version"] == env["versions"][label] and info["files"], name)
        for path, value in info["files"].items():
            require(not path.startswith("/") and ".so" in path, path)
            hash_record(value)
    inputs = validate_history(folder)
    same_record(start["inputs"], inputs, "Entradas iniciales")
    same_record(end["inputs"], inputs, "Entradas finales")
    a, b = read(root / "A.json"), read(root / "B.json")
    validate_build(a, BASE, REVISION if phase == "compiler" else DEST, "A", work)
    validate_build(b, BASE if phase == "compiler" else candidate, DEST, "B", work)
    require(stamp(a["end"]) <= stamp(b["start"]) < stamp(b["end"]) < begin, "Orden de preparación")
    same_record(a["api"], b["api"], "Contrato público")
    if phase == "compiler":
        same_record(a["generated"], b["generated"], "Aplicación distinta")
        for name in PROJECTS:
            for output in ("doc", "costs"):
                same_record(a["projects"][name][output], b["projects"][name][output], output)
    else:
        same_record(a["compiler"], b["compiler"], "No se usó el mismo compilador")
        require(a["executables"]["mixed-build/original"] == b["executables"]["mixed-build/original"]
                or a["generated"]["control/otra.n"] == b["generated"]["control/otra.n"], "Control M")
    return meta, begin, finish


def validate_meter(item, exe, workers, reference):
    row = item["raw"]
    require(set(row) == {"kind", "hilos", "exe", "listo", "consultas", "total", "GiB", "cpu", "filas",
                         "salida", "estado"} and row["kind"] == "batch" and row["exe"] == exe, "Medidor")
    require(all(integer(row[k]) for k in ("hilos", "filas", "estado")) and
            (row["hilos"], row["filas"], row["estado"]) == (workers, 0 if exe == "true" else 1200, 0),
            "Estado de medir.py")
    require(row["salida"] == ("e3b0c44298fc1c14" if exe == "true" else
                             reference["outputs"]["answers"]["sha256"][:16]), "Respuestas de M")
    require(all(number(row[k]) for k in ("cpu", "GiB", "total", "listo", "consultas")) and
            row["listo"] + row["consultas"] <= row["total"] + .002 and
            row["total"] <= 300 and item["rss_kib"] == round(row["GiB"] * 2**20), "Métricas de medir.py")
    if exe != "true":
        require(row["total"] > 0 and row["cpu"] > 0, "Muestra vacía")


@cache
def reference_for(name):
    return expected(name)


def validate_sample(item, cell, side, batch=8192, turn=None, high=None):
    _, case, workers, engine = cell
    oracle = reference_for(dataset(cell))["oracle"]
    require(item["side"] == side and integer(item["rss_kib"], 1), (case, side))
    same_record(item["cmd"], command(cell, side, batch), "Orden incorrecta")
    required = {"side", "started", "end", "cmd", "rss_kib", "executable"}
    if turn is not None:
        required.update(("turn", "launch_dominated"))
        require(integer(item["turn"]) and turn == item["turn"] and
                item["launch_dominated"] is (item["rss_kib"] <= high+2048), "Turno o arranque")
    begin, finish = stamp(item["started"]), stamp(item["end"])
    require(begin < finish, "Fecha de muestra")
    if case == "pipe":
        required.add("raw")
        exe = "true" if side == "control" else ("original" if side == "O" else engine)
        validate_meter(item, exe, workers, oracle)
    else:
        required.update(["status", "elapsed_ns", "cpu_s", "lines", "eof_ns", "ready_ns", "answers_ns"])
        launch_row(item, case == "tty", 1201 if case == "tty" and side != "control" else 0)
        if side != "control":
            required.add("output")
            label = "M" if case == "tty" else "C2" if case == "C2one" else case
            same_record(item["output"], oracle["outputs"][label], "Salida incompleta")
            require(item["cpu_s"] > 0, "CPU nula")
            if engine == "data":
                required.update(("workers", "ns"))
                require(integer(item["workers"]) and item["workers"] == workers and
                        integer(item["ns"], 1) and item["ns"] <= item["elapsed_ns"], "Trabajadores o intervalo")
                if side in EXTERNAL:
                    required.update(("version", "numpy"))
                    require(VERSIONS[side] == item["version"] and item["numpy"] == "2.3.5", "Motor externo")
                    if side == "duckdb":
                        for k in ("buffer_bytes", "temp_bytes", "spilled_bytes"):
                            require(integer(item[k]), k)
                            required.add(k)
                else:
                    required.update(("batch_rows", "capacity"))
                    require(integer(item["batch_rows"]) and item["batch_rows"] == batch
                            and integer(item["capacity"], 65536), "Tamaño de bloque o capacidad")
                    require(item["rss_kib"] < (1536 if case == "C3" else 256)*1024, "Cuota de memoria")
    require(set(item) == required, ("Campos desconocidos o ausentes", set(item) ^ required))
    return begin, finish


def validate_controls(cell, item):
    before = validate_sample(item["before"], cell, "control")
    after = validate_sample(item["after"], cell, "control")
    low, high = sorted(item[k]["rss_kib"] for k in ["before", "after"])
    require(high <= 24576 and high-low <= 4096, "RSS de control")
    require(before[1] < after[0], "Orden de controles")
    return high, before, after


def validate_preflight(phase, cell, info):
    _, case, _, _ = cell
    expected_sides = set(sequence(phase, cell, 1)) if case == "tty" else set()
    require(set(info) == expected_sides, "Preflight")
    for side, piece in info.items():
        same_record(piece["edges"], EDGES, "Controles de dominio de M")
        same_record(piece["cmd"], command(cell, side)[8:], "Tubería completa")
        require(integer(piece["status"]) and piece["status"] == 0, "Tubería")
        same_record(piece["output"], reference_for(dataset(cell))["oracle"]["outputs"]["M"], "Salida de M")
        fifo = piece["fifo"]
        launch_row(fifo, True, 2, 10)
        require(fifo["ready_before_query"] is True and integer(fifo["bytes"]) and fifo["bytes"] == 76,
                "Disponibilidad")
        same_record(fifo["output"], digest(FIFO), "FIFO")


def validate_binary(item, cell, exes):
    side = item["side"]
    if side == "control":
        binary = exes["true_bin"]
    elif side in EXTERNAL:
        binary = exes["python_bin"]
    else:
        binary = exes["A" if side == "O" else side][executable_name(cell, side)]
    same_record(item["executable"], binary, "No coincide el binario invocado")


def validate_extras(path, exes):
    data = read(path)
    require(set(data) == {"6400", "640000", str(SEED)}, "Escalas de planes")
    for n, row in data.items():
        require(set(row["plans"]) == {"C1", "C2", "C3", "C4"} and
                all("multi-scan[csv]" in plan for plan in row["plans"].values()), "Planes de Polars")
        for probe, case, batch in zip(row["checks"], ["C2", "C2top"], [2048, 8192], strict=True):
            cell = int(n), case, 1, "data"
            require(probe["case"] == case and integer(probe["workers"]) and probe["workers"] == 1, case)
            _, before, after = validate_controls(cell, probe)
            for observed in [probe["before"], *probe["samples"], probe["after"]]:
                validate_binary(observed, cell, exes)
            last = before[1]
            for item, side in zip(probe["samples"], "AB", strict=True):
                start, stop = validate_sample(item, cell, side, batch)
                require(last < start and stop < after[0], "Cronología de comprobaciones")
                last = stop


def validate_cell(phase, cell, item, reverse, allowed):
    rows, case, workers, engine = cell
    require(item["state"] == "valid" and integer(item["rows"]) and integer(item["workers"]) and
            (item["rows"], item["case"], item["workers"], item["engine"]) == cell, str(cell))
    same_record(item["threads"], {name: str(workers) for name in THREADS}, "Hilos")
    same_record(item["affinity"], allowed[:workers], "Afinidad")
    require(integer(item["workspace_bytes"], 1) and item["workspace_bytes"] <= LIMIT, "Uso del banco")
    validate_preflight(phase, cell, item["preflight"])
    high, before, after = validate_controls(cell, item)
    require(telemetry(item["start"]) < before[0] and after[1] < telemetry(item["end"]), "Ventana")
    previous = before[1]
    for sample, (turn, side) in zip(item["samples"], schedule(phase, cell, reverse), strict=True):
        start, finish = validate_sample(sample, cell, side, turn=turn, high=high)
        require(previous < start and finish < after[0], "Muestras simultáneas o desordenadas")
        previous = finish

def measures(cell, observed):
    rows, case, _, engine = cell
    original = reference_for(dataset(cell))
    values = dict(rss_mib=observed["rss_kib"]/1024)
    if case == "pipe":
        values.update(process_s=observed["raw"]["total"], cpu_s=observed["raw"]["cpu"])
    else:
        values.update(process_s=observed["elapsed_ns"]/1e9, cpu_s=observed["cpu_s"])
        if case == "tty":
            values.update(ready_s=observed["ready_ns"]/1e9, answers_s=observed["answers_ns"]/1e9,
                          eof_s=observed["eof_ns"]/1e9)
            values["queries_per_s"] = 1200 / values["answers_s"]
            size = sum(original["manifest"]["inputs"][k]["bytes"] for k in ["mixed.csv", "mixed.jsonl"])
            interval = values["ready_s"]
        else:
            size = (original["one"] if case == "C2one" else original["manifest"]["inputs"]["csv"])["bytes"]
            interval = values["operation_s"] = observed["ns"]/1e9
        values.update(rows_per_s=rows/interval, mib_per_s=size/2**20/interval)
    return values


def distribution(values):
    return dict(values=values, **stats(values))


def paired(a, b, order):
    ratios = [y/x for x, y in zip(a, b, strict=True)]
    center = distribution(ratios)
    differences = [y-x for x, y in zip(a, b, strict=True)]
    split = {tag: stats([r for r, pos in zip(ratios, order) if pos == tag]) for tag in ("AB", "BA")}
    low, high = min(ratios), max(ratios)
    uncertain = (low <= 1 <= high or (split["AB"]["median"]-1)*(split["BA"]["median"]-1) <= 0
                 or center["mad"] >= abs(center["median"]-1))
    return dict(ratios=center, interval=[low, high], order=order, by_order=split,
                differences=distribution(differences), uncertain=uncertain)


def summarize_cell(cell, series):
    observations = series["samples"]
    result = dict(sides={}, paired={})
    for side in sorted({r["side"] for r in observations}):
        all_values = [s for s in observations if s["side"] == side]
        values = [measures(cell, s) for s in all_values if s["turn"]]
        raw = {k: distribution([v[k] for v in values]) for k in values[0]}
        result["sides"][side] = dict(rss_peak_kib=max(s["rss_kib"] for s in all_values),
                                     launch_dominated=any(s["launch_dominated"] for s in all_values), **raw)
    a, b = (result["sides"][k] for k in "AB")
    order = ["".join(s["side"] for s in observations if s["turn"] == i and s["side"] in ("A", "B"))
             for i in range(1, 7)]
    for k in ("operation_s", "ready_s", "answers_s", "eof_s", "process_s", "cpu_s", "rss_mib"):
        if k not in a or (k == "rss_mib" and (a["launch_dominated"] or b["launch_dominated"])):
            continue
        result["paired"][k] = paired(a[k]["values"], b[k]["values"], order)
    return result


def decisions(phase, summary):
    growth, goals = {}, {}
    for case in ["C1", "C2", "C4"]:
        for side in "AB":
            def peak(n):
                return summary[key((n, case, 1, "data"))]["sides"][side]["rss_peak_kib"]
            value = peak(SEED)-peak(640000)
            require(value < 64*1024, ("Crecimiento de RSS", case, side, value))
            growth[case+"-"+side] = value
    if phase == "implementation":
        for case, target in (("C2", 2), ("C3", 3)):
            series = summary[key((SEED, case, 1, "data"))]["sides"]
            fastest = min(EXTERNAL[:3], key=lambda name: series[name]["operation_s"]["median"])
            for side in "AB":
                ratio = series[side]["operation_s"]["median"]/series[fastest]["operation_s"]["median"]
                goals[case+"-"+side] = dict(control=fastest, ratio=ratio, limit=target, met=ratio <= target)
    for workers in (1, 4):
        for side in "AB":
            for mode, metric, target in [("pipe", "rss_mib", 1.1), ("tty", "ready_s", 1.5),
                                         ("tty", "answers_s", 1.1)]:
                data = summary[key((SEED, mode, workers, "integrated"))]["sides"]
                control = (summary[key((SEED, mode, workers, "original"))]["sides"][side]
                           if phase == "compiler" else data["O"])
                require(metric != "rss_mib" or not (data[side]["launch_dominated"] or control["launch_dominated"]),
                        "Pico de M dominado por lanzamiento")
                ratio = data[side][metric]["median"]/control[metric]["median"]
                goals[f"M-{workers}-{side}-{metric}"] = dict(ratio=ratio, limit=target, met=ratio <= target)
    return dict(growth_kib=growth, goals=goals)


def inspect_matrix(folder, phase, meta, begin, finish):
    path = folder / phase / "matrix"
    exes = {**meta["environment"], **{side: read(path.parent / (side+".json"))["executables"] for side in "AB"}}
    validate_extras(path / "extras.json", exes)
    names = {"start.json", "extras.json", "end.json"}
    details, windows, rejected = {}, [], []
    for pilot in (True, False):
        for cell in cells(phase, pilot):
            attempts = sorted(path.glob(key(cell) + ".*.json"))
            require(0 < len(attempts) <= 3, key(cell))
            for attempt, source in enumerate(attempts, 1):
                record = read(source)
                names.add(source.name)
                require(source.name == f"{key(cell)}.{attempt}.json" and integer(record["attempt"], 1)
                        and attempt == record["attempt"], "Intentos")
                if attempt < len(attempts):
                    if record["state"] == "unstable":
                        low, high = sorted(record[k]["rss_kib"] for k in ("before", "after"))
                        require(low <= 0 or high > 24576 or high-low > 4096, "Control válido descartado")
                    else:
                        require(record["state"] == "interrupted" and record["error"], "Serie ignorada")
                    rejected.append(source.name)
                    continue
                validate_cell(phase, cell, record, meta["reverse"], meta["environment"]["allowed"])
                for observed in [record["before"], *record["samples"], record["after"]]:
                    validate_binary(observed, cell, exes)
                windows.append((telemetry(record["start"]), telemetry(record["end"])))
                if not pilot:
                    details[key(cell)] = summarize_cell(cell, record)
    require({p.name for p in path.iterdir()} == names, "Inventario de series")
    previous = begin
    for left, right in sorted(windows):
        require(previous < left < right < finish, "Superposición de series")
        previous = right
    end = read(path / "end.json")
    same_record(end["records"], files(path, names - {"end.json"}), "Huellas de observaciones")
    return dict(rejected=rejected, decisions=decisions(phase, details), cells=details)


def verify(folder, phase, product=None, work=None, write=False):
    meta, begin, finish = validate_manifest(folder, phase, product, work)
    summary = inspect_matrix(folder, phase, meta, begin, finish)
    target = folder / phase / "summary.json"
    if write:
        require(not target.exists(), "Ya hay un resumen")
        save(target, summary)
    same_record(read(target), summary, "Resumen manipulado")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--folder", type=Path, default=RESULTS)
    parser.add_argument("--product")
    parser.add_argument("--work", type=Path, help="Comprueba también los ficheros y binarios conservados de la fase")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    summary = verify(args.folder, args.phase, args.product, args.work, args.write)
    print("Matriz validada.", len(summary["cells"]), "series grandes.", summary["decisions"])
