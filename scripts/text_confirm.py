"""Planificar una confirmación por carga, medir una vez y comprobar los registros."""
import argparse
import csv
from dataclasses import asdict
from fractions import Fraction
import json
import os
from pathlib import Path
import platform
import random
import sys

from text_inference import UNRESOLVED, calibration, evaluate
from text_loads import reference
from text_measure import ALLOCATOR, ROOT, check, digest, throttles, verify
from text_process import execute
from text_publication import INHERITED, command, line, parse, publication
from text_summary import read, save
from text_tiebreak import PENDING, SLOWER, UNCONFIRMED


def load(path):
    return json.loads(path.read_text())


def encoded(value):
    return json.dumps(value, default=str, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def store(path, value):
    with path.open("x") as f:
        f.write(encoded(value) + "\n")


def selection(bench, extra):
    chosen = set(INHERITED)
    for mode in ("build", "run"):
        with (bench / f"tiebreak-{mode}.csv").open() as f:
            data = list(csv.DictReader(f))
        all_cases = [r for r in data if r["order"] == "all" and r["ratio"] == "C/max"]
        check(len(data) == 264 and len({r["name"] for r in all_cases}) == len(all_cases) == 22,
              f"Faltan resultados de las ternas en {mode}")
        for row in all_cases:
            check(row["status"] in (UNCONFIRMED, PENDING, SLOWER) and row["mode"] == mode, "Decisión desconocida")
            if row["status"] != UNCONFIRMED:
                chosen.add((mode, row["name"]))
    return sorted(chosen | {(mode, name) for mode, name in extra})


def inventory(bench, pub, cpu):
    def files(root, paths):
        return {str(p): digest(root / p) for p in paths}

    headers = ("files.json", "inputs.sha256", "answers.json", "environment.json", "tiebreak.json",
               "tiebreak-build.csv", "tiebreak-run.csv", "tiebreak-build.jsonl", "tiebreak-run.jsonl")
    for path, sha in load(pub / "files.json").items():
        check(digest(pub/path) == sha, f"Cambió {path}")
    sources = [p.relative_to(bench) for name in ("base-ui", "candidate-ui")
               for p in sorted((bench/name).rglob("*")) if p.is_file() and (p.suffix == ".n" or p.name == "nexo.toml")]
    scripts = ["scripts/" + s + ".py" for s in ("text_confirm", "text_inference", "test_text_inference",
               "text_publication", "text_work", "text_process", "text_measure", "text_loads", "text_tiebreak")]
    scripts += ["tests/textpublication.n", "tests/textmeasure.n", "tests/textmeasure.cpp",
                "tests/nexo.lock", "docs/etapas/10-retencion-texto-plan.md"]
    environment = load(bench / "environment.json")
    check(cpu == environment["cpu"] and environment["platform"] == platform.platform() and
          environment["quota"] == Path("/sys/fs/cgroup/cpu.max").read_text().strip() and
          environment["env"] == ALLOCATOR, "Cambió el entorno respecto de las ternas")
    return dict(cpu=cpu, python=sys.version, benchmark=files(bench, headers), sources=files(bench, sources),
                publication=digest(pub / "files.json"), tools=files(ROOT, scripts), environment=environment)


def draw(seed):
    return sorted(random.Random(seed).sample(range(32), 16))


def case_id(mode, name):
    return mode + "-" + name


def make_plan(bench, pub, root, cpu, jobs, also):
    root.mkdir()
    extra = []
    if also:
        other = load(also)
        extra = [[c["mode"], c["name"]] for c in other["cases"]]
        check(other["m"] == len(extra) == len({tuple(k) for k in extra}), "Selección previa incompleta")
    cases = []
    for mode, name in selection(bench, extra):
        j = jobs[name]
        repeats = 2 * getattr(j, mode)
        check(repeats > 0, "Carga sin repeticiones")
        key = case_id(mode, name)
        seed = int.from_bytes(os.urandom(32), "big")
        spec = dict(mode=mode, name=name, key=key, job=asdict(j), repeats=repeats,
                    reference=reference(j, mode), publication=publication(mode, j),
                    seed=seed, outer=draw(seed), inputs={})
        for phase, n in (("verify", 1), ("measure", repeats)):
            file = root / (key + "-" + phase + ".txt")
            file.write_text(line(j, mode, n) if spec["publication"] else j.row(n))
            spec["inputs"][phase] = digest(file)
        cases.append(spec)
    data = dict(inventory=inventory(bench, pub, cpu), extra=extra, m=len(cases), cases=cases,
                generator="Python random.Random(seed).sample(range(32), 16)", outer="CRRC", inner="RCCR",
                warmups=2, calibration_pairs=16, blocks=32, alpha="1/20")
    store(root / "plan.json", data)
    stamp = digest(root / "plan.json")
    store(root / "plan.sha256.json", stamp)
    print("Plan", stamp, len(cases), "comparaciones", flush=True)


def check_plan(bench, pub, root, cpu, jobs):
    plan = load(root / "plan.json")
    stamp = digest(root / "plan.json")
    check(stamp == load(root / "plan.sha256.json"), "Cambió la huella del sorteo")
    check(plan["inventory"] == inventory(bench, pub, cpu), "Cambió el entorno, los datos o los instrumentos")
    expected = selection(bench, plan["extra"])
    check(len(expected) == plan["m"] == len(plan["cases"]), "Cambió el número de comparaciones")
    for (mode, name), spec in zip(expected, plan["cases"], strict=True):
        j = jobs[name]
        check((spec["mode"], spec["name"], spec["key"]) == (mode, name, case_id(mode, name)), "Carga alterada")
        check(spec["job"] == asdict(j) and spec["publication"] == publication(mode, j)
              and spec["reference"] == reference(j, mode) and spec["repeats"] == 2 * getattr(j, mode),
              "Cambio del comparador, receta o intervalo")
        check(spec["outer"] == draw(spec["seed"]), "Cambió el orden sorteado")
        for phase, repeats in (("verify", 1), ("measure", spec["repeats"])):
            path = batch(root, spec, phase)
            row = line(j, mode, repeats) if spec["publication"] else j.row(repeats)
            check(digest(path) == spec["inputs"][phase] and path.read_text() == row, "Entrada de tanda alterada")
    return plan, stamp


def batch(root, spec, phase):
    return root / f'{spec["key"]}-{phase}.txt'


def sequence(spec):
    for k in range(2):
        yield "warm", k, 0, "R"
    for k in range(16):
        for slot in (0, 1):
            yield "aa", k, slot, "R"
    for k in range(2):
        yield "warm", k, 0, "C"
    for k in range(32):
        for slot, role in enumerate("CRRC" if k in spec["outer"] else "RCCR"):
            yield "block", k, slot, role


def version(spec, role):
    return spec["reference"] if role == "R" else "candidate"


def sample(bench, pub, root, spec, step, stamp, job, answers):
    stage, index, slot, role = step
    mode = spec["mode"]
    variant = version(spec, role)
    private = spec["publication"]
    directory = (pub if private else bench) / ("base" if variant == "material" else variant)
    isolated = stage == "verify"
    tag = "verify" if isolated else "measure"
    path = batch(root, spec, tag)
    args = command(mode, path, variant, isolated)
    with (root / "stderr").open("ab") as err:
        before = throttles()
        output, process = execute(bench, directory, args, err)
        limited = throttles() - before
    check(len(output) == 1, f"Salida inesperada {output[-2:]}")
    row = parse(output[0], job, 1 if isolated else spec["repeats"], answers, private)
    return dict(key=spec["key"], stamp=stamp, input=spec["inputs"][tag], stage=stage, index=index, slot=slot,
                role=role, version=variant, row=row, throttled=limited, **process)


def get_calibration(entries):
    values = [s["row"]["read"] for s in entries if s["stage"] == "aa"]
    return calibration([values[i:i+2] for i in range(0, len(values), 2)])


def run(bench, pub, root, plan, stamp, jobs, answers):
    # Dos verificaciones por carga en procesos propios, antes de todas
    # las comparaciones. Las ejecuciones medidas nunca leen sus tiempos.
    with (root / "verify.jsonl").open("x") as log:
        for spec in plan["cases"]:
            for role in ("R", "C"):
                result = sample(bench, pub, root, spec, ("verify", 0, 0, role), stamp, jobs[spec["name"]], answers)
                log.write(encoded(result) + "\n")
    for spec in plan["cases"]:
        key = spec["key"]
        entries = []
        with (root / (key + ".jsonl")).open("x") as log:
            for step in sequence(spec):
                result = sample(bench, pub, root, spec, step, stamp, jobs[spec["name"]], answers)
                log.write(encoded(result) + "\n")
                log.flush()
                entries.append(result)
                if step == ("aa", 15, 1, "R"):
                    store(root / (key + "-aa.json"), get_calibration(entries))
        print(key, len(entries), "procesos, períodos limitados", sum(s["throttled"] for s in entries), flush=True)
    check(not (root / "stderr").stat().st_size, "Diagnóstico del consumidor en stderr")
    logs = [*root.glob("*.jsonl"), *root.glob("*-aa.json"), root / "stderr"]
    store(root / "records.json", {p.name: digest(p) for p in sorted(logs)})


def audit(spec, steps, records, stamp, cpu, expected):
    check(len(steps) == len(records), "Registro truncado o duplicado")
    check(len({s["pid"] for s in records}) == len(records), "Proceso duplicado")
    for step, record in zip(steps, records, strict=True):
        check(tuple(record[k] for k in ("stage", "index", "slot", "role")) == step, "Orden o fase incorrectos")
        check(record["stamp"] == stamp and record["key"] == spec["key"], "Huella o carga incorrecta")
        check(record["version"] == version(spec, step[-1]), "Comparador incorrecto")
        isolated = step[0] == "verify"
        check(record["input"] == spec["inputs"]["verify" if isolated else "measure"], "Huella de entrada incorrecta")
        check(record["affinity"] == [cpu] and record["status"] == 0 and record["wall"] > 0, "Proceso inválido")
        row = record["row"]
        check(row["name"] == spec["name"] and row["repeats"] == (1 if isolated else spec["repeats"])
              and row["read"] > 0, "Medida inválida")
        check([row[k] for k in ("fields", "size", "content")] == expected, "Resultado alterado")


def compute(spec, records, aa, m):
    checked = get_calibration(records)
    check(encoded(checked) == encoded(aa), "Cambió la calibración")
    orders = [1 if k in spec["outer"] else -1 for k in range(32)]
    values = [r["row"]["read"] for r in records if r["stage"] == "block"]
    result = evaluate(orders, [values[i:i+4] for i in range(0, len(values), 4)], checked["h"], m)
    result["limited"] = sum(s["throttled"] for s in records)
    if result["limited"]:
        result["status"] = UNRESOLVED
    return result


def summary(root, plan, stamp, answers):
    for file, sha in load(root / "records.json").items():
        check(digest(root / file) == sha, f"Cambió el registro {file}")
    validations = list(read(root / "verify.jsonl"))
    check(len(validations) == 2 * plan["m"], "Faltan verificaciones aisladas")
    cpu = plan["inventory"]["cpu"]
    results, table, effects = {}, [], []
    for i, spec in enumerate(plan["cases"]):
        key = spec["key"]
        expected = answers[spec["name"]]
        audit(spec, [("verify", 0, 0, role) for role in ("R", "C")], validations[2*i:2*i+2], stamp, cpu, expected)
        records = list(read(root / (key + ".jsonl")))
        audit(spec, list(sequence(spec)), records, stamp, cpu, expected)
        aa = load(root / (key + "-aa.json"))
        result = compute(spec, records, aa, plan["m"])
        results[key] = result
        for index, block in enumerate(result["blocks"]):
            effects.append(dict(key=key, index=index, z=block["z"], q=block["q"], ratio=block["ratio"],
                                c1=block["c1"], c2=block["c2"], r1=block["r1"], r2=block["r2"],
                                s1=result["one"]["signs"][index], b1=result["one"]["b"][index],
                                sh=result["calibrated"]["signs"][index], bh=result["calibrated"]["b"][index]))
        groups = result["groups"]
        report = dict(key=key, reference=spec["reference"], publication=spec["publication"], repeats=spec["repeats"],
                      m=plan["m"], h=float(Fraction(aa["h"])), median=groups["all"]["ratios"][2],
                      outer=groups["outer"]["ratios"][2], inner=groups["inner"]["ratios"][2],
                      upper=result["one"]["upper"], lower=result["calibrated"]["lower"],
                      limited=result["limited"], status=result["status"])
        table.append(report)
        print(key, report["status"], report["median"], "h", report["h"], report["upper"], report["lower"])
    (root / "result.json").write_text(encoded(results) + "\n")
    save(root, "blocks", effects)
    save(root, "summary", table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("plan", "run", "summary"))
    for argument in ("benchmark", "publication", "dest"):
        parser.add_argument(argument, type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--also", type=Path, help="plan.json de C para incluir toda su familia en la revisión de D")
    args = parser.parse_args()
    os.environ.update(ALLOCATOR, LC_ALL="C")
    os.sched_setaffinity(0, {args.cpu})
    bench, pub, root = args.benchmark.resolve(), args.publication.resolve(), args.dest.resolve()
    jobs = {j.name: j for j in verify(bench)}
    answers = load(bench / "answers.json")
    if args.phase == "plan":
        make_plan(bench, pub, root, args.cpu, jobs, args.also)
    plan, stamp = check_plan(bench, pub, root, args.cpu, jobs)
    if args.phase == "run":
        run(bench, pub, root, plan, stamp, jobs, answers)
        check_plan(bench, pub, root, args.cpu, jobs)
    if args.phase != "plan":
        summary(root, plan, stamp, answers)
