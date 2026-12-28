"""Ejecución de controles nativos, auditoría de reservas y escalado."""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "tests/.work/verify"


def run(*args, cwd=ROOT):
    cmd = [str(x) for x in args]
    result = subprocess.run(cmd, check=True, cwd=cwd, stdout=subprocess.PIPE,
                            text=True, timeout=300)
    return result.stdout


def contracts():
    costs = json.loads(run("nexo", "check", "--costs", "--json"))
    trust = json.loads(run("nexo", "check", "--trust", "--json"))
    assert not costs["errors"] and not trust["errors"]
    assert all(m["library"] for m in trust["modules"])
    expected = {"engine.vm.Search", "engine.vm.Next", "engine.vm.Direct", "Tally"}
    labels = [f["name"] for f in costs["functions"]
              if f["allocates"] == "never" and f["certainty"] == "verified"
              and "no_alloc" in f["promises"]]
    assert expected <= set(labels)
    return {
        "version": run("nexo", "--version").strip(),
        "no_alloc": sorted(expected),
        "trust": sorted(s["symbol"] for s in trust["functions"]),
    }


def audit(c):
    """Envuelve las tres funciones emitidas con el contador propio NX_AUDIT."""
    counters = []
    for label in ("Search", "Next", "Tally"):
        head = re.compile(r"^(static (?:inline )?nx_i64 )(f\d+_" + label
                          + r")\(([^)]*nx_t_Work[^)]*)\)\{", re.M)

        def wrapper(match):
            prototype, name, args = match.groups()
            calls = ",".join(re.findall(r"\bl\d+\b", args))
            assert calls and name not in counters
            counters.append(name)
            return f"""
static unsigned long long calls_{name}, allocs_{name};
{prototype}raw_{name}({args});
{prototype}{name}({args}){{
    nx_u64 before=nx_allocs;
    nx_i64 answer=raw_{name}({calls});
    ++calls_{name};
    allocs_{name}+=nx_allocs-before;
    return answer;
}}
{prototype}raw_{name}({args}){{"""

        c, n = head.subn(wrapper, c)
        if n != 1:
            raise RuntimeError("No se encontró una única definición para " + label)
    report = "static void counts(void){\n"
    for name in counters:
        report += f'printf("reservas {name.split("_")[-1]} %llu %llu\\n",calls_{name},allocs_{name});\n'
    report += "}\n"
    start = "static int nx_program(void){"
    if c.count(start) != 1:
        raise RuntimeError("No se pudo instalar el informe de contadores")
    return c.replace(start, report + start + "atexit(counts);")


def verify():
    WORK.mkdir(parents=True, exist_ok=True)
    results = contracts()
    print(results, flush=True)
    run("nexo", "build", "--no-hot", "tests/stress.n", "-o", WORK / "stress")
    stress = run(WORK / "stress")
    print(stress, end="")
    package = WORK / "instrumented"
    package.mkdir(exist_ok=True)
    for filename in ("engine.n", "nexo.toml"):
        shutil.copyfile(ROOT / filename, package / filename)
    shutil.copytree(ROOT / "engine", package / "engine", dirs_exist_ok=True)
    source = (ROOT / "regex.n").read_text() + (ROOT / "tests/metrics.n.in").read_text()
    (package / "regex.n").write_text(source)
    run("nexo", "build", "--no-hot", "-o", WORK / "metrics", cwd=package)
    raw = run(WORK / "metrics")
    run("nexo", "build", "--no-hot", "--emit-c", "-o", WORK / "metrics.c", cwd=package)
    (WORK / "audit.c").write_text(audit((WORK / "metrics.c").read_text()))
    run("gcc", "-O3", "-std=gnu11", "-DNX_AUDIT", "audit.c", "-o", "audit",
        "-pthread", "-lm", cwd=WORK)
    instrumented = run(WORK / "audit")
    lines = instrumented.splitlines()
    counts = [line for line in lines if line.startswith("reservas ")]
    assert len(counts) == 3
    assert all(int(x.split()[2]) > 0 and x.split()[3] == "0" for x in counts)
    assert [line for line in lines if line not in counts] == raw.splitlines()
    q = [line for line in lines if line.startswith("cuadrático")]
    assert len(q) == 2 and q[0] == q[1]
    sizes = [line.split() for line in lines if line.startswith("memoria")]
    assert len(sizes) == 2 and sizes[0][3] == sizes[1][3]
    print(instrumented, end="")
    results.update(stress=stress.splitlines(), metrics=raw.splitlines(), audit=counts)
    (WORK / "verified.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    verify()
