"""Contadores de desarrollo independientes de las ejecuciones cronometradas.

Se usa el C emitido por Nexo b87b803 y se comprueba su forma antes de
insertar las sondas. El código de la biblioteca permanece intacto.
"""
import argparse
import re
import shutil
import subprocess

from cases import DATA, matrix
from corpora import ROOT, WORK
from reports import save

OUT = WORK / "audit"
FIELDS = ("instructions", "simple", "single", "stop", "routes", "preparations", "alloc_prepare",
          "searches", "boundaries", "visits", "max_visits", "search_work", "alloc_search",
          "alloc_total", "enabled", "low", "high")
LAYOUT = (
    "struct nx_t_Work{nx_t_List_Thread f0;nx_t_List_Frame f1;nx_i64s f2;nx_i64s f3;nx_i64 f4;"
    "nx_i64 f5;nx_i64 f6;nx_i64 f7;nx_t_Span f8;nx_i64 f9;nx_i64 f10;nx_i64 f11;nx_i64 f12;};",
    "struct nx_t_Program{nx_t_Options f0;nx_t_Filter f1;nx_t_List_Inst f2;nx_i64 f3;nx_t_List_Set f4;nx_strs f5;};",
    "struct nx_t_Filter{nx_bool f0;nx_t_Mask f1;nx_i64 f2;nx_i64 f3;nx_str f4;nx_i64 f5;nx_i64s f6;};",
    "struct nx_t_Mask{nx_u64 f0;nx_u64 f1;};",
    "struct nx_t_Regex{nx_t_Program f0;};",
)

BEGIN = """
tracing = 1;
trace.instructions = l5->f0.f2.n;
trace.simple = l5->f0.f1.f2;
trace.single = l5->f0.f1.f3;
trace.stop = l5->f0.f1.f5;
trace.routes = l5->f0.f1.f6.n;
trace.enabled = l5->f0.f1.f0;
trace.low = (long long)l5->f0.f1.f1.f0;
trace.high = (long long)l5->f0.f1.f1.f1;
nx_u64 trace_base = nx_allocs;
"""

BEFORE = """
nx_u64 base = nx_allocs;
nx_i64 left = l2->f9, visits = l2->f10, boundaries = l2->f11;
"""

AFTER = """
if(tracing) {
    ++trace.searches;
    trace.boundaries += l2->f11 - boundaries;
    trace.visits += l2->f10 - visits;
    if (trace.max_visits < l2->f10 - visits) trace.max_visits = l2->f10 - visits;
    trace.search_work += left - l2->f9;
    trace.alloc_search += nx_allocs - base;
}
"""

PREPARATIONS = """
if(tracing) {
    ++trace.preparations;
    trace.alloc_prepare += nx_allocs - base;
}
"""


def instrument(source):
    for item in LAYOUT:
        if source.count(item) != 1:
            raise RuntimeError("Cambió la representación interna en el C emitido")
    clock = "=nx_time_ticks();"
    if source.count(clock) != 2:
        raise RuntimeError("No se pudieron identificar los límites del lote")
    declaration = ("static int tracing;\nstatic struct {long long " +
                   ", ".join(FIELDS) + ";} trace;\n")
    batch = re.search(r"^static nx_t_Result_\d+ f\d+_Batch\([^)]*nx_t_Regex\* l5,[^)]*\)\{",
                      source, re.M)
    if not batch:
        raise RuntimeError("No se encontró Batch")
    source = source[:batch.start()] + declaration + source[batch.start():]
    end = "\ntracing=0;\ntrace.alloc_total = nx_allocs - trace_base;\n"
    end += 'fprintf(stderr, "AUDIT' + " %lld" * len(FIELDS) + '\\n",'
    end += ", ".join("trace." + name for name in FIELDS) + ");\n"
    a, b, c = source.split(clock)
    source = a + clock + BEGIN + b + clock + end + c

    def wrap(source, function, before, after):
        head = re.compile(r"^static (?:inline )?(nx_t_Result_\d+|nx_i64) (f\d+_" + function
                          + r")\((nx_t_Program\* l0,[^)]*)\)\{", re.M)

        def insert(match):
            kind, name, args = match.groups()
            if function == "Search" and "nx_t_Work* l2" not in args:
                raise RuntimeError("Cambió la firma de Search")
            params = ",".join(re.findall(r"\bl\d+\b", args))
            return f"""static {kind} raw_{name}({args});
{match.group(0)}
{before}
{kind} answer=raw_{name}({params});
{after}
return answer;
}}
static {kind} raw_{name}({args}){{"""

        source, n = head.subn(insert, source)
        if n != 1:
            raise RuntimeError("No hay una única definición de " + function)
        return source

    source = wrap(source, "Search", BEFORE, AFTER)
    return wrap(source, "Prepare", "nx_u64 base = nx_allocs;", PREPARATIONS)


def build(engine):
    source = OUT / engine
    source.mkdir(exist_ok=True)
    for name in ("regex.n", "engine.n", "nexo.toml"):
        shutil.copyfile(ROOT / name, source / name)
    shutil.copytree(ROOT / "engine", source / "engine", dirs_exist_ok=True)
    shutil.copyfile(ROOT / "bench" / "operations.n", source / "operations.n")
    if engine == "general":
        text = (source / "engine.n").read_text()
        token = "const Optimize: Bool = comptime true;"
        if text.count(token) != 1:
            raise RuntimeError("No se encontró Optimize")
        (source / "engine.n").write_text(text.replace(token, "const Optimize: Bool = comptime false;"))
    subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "operations.n", "-o", "op.c"],
                   cwd=source, check=True)
    (source / "audit.c").write_text(instrument((source / "op.c").read_text()))
    subprocess.run(["gcc", "-O3", "-std=gnu11", "-DNX_AUDIT", "audit.c", "-o", "audit",
                    "-pthread", "-lm"], cwd=source, check=True)
    return source / "audit"


def run(binary, engine, job):
    proc = subprocess.run([binary, *job.args()], text=True, input="1\n0\n", capture_output=True,
                          timeout=180, check=True)
    ready, totals = proc.stdout.splitlines()
    if ready != "READY":
        raise RuntimeError("Fallo en el protocolo de operaciones")
    _, a, b, c = map(int, totals.split())
    job.check((a, b, c), 1)
    label, *values = proc.stderr.split()
    if label != "AUDIT":
        raise RuntimeError(proc.stderr[:200])
    metrics = dict(zip(FIELDS, map(int, values), strict=True))
    n = (DATA / job.source).stat().st_size
    if metrics["alloc_search"] or metrics["max_visits"] > metrics["instructions"] * (n + 1):
        raise RuntimeError("Fallo de la cota de búsqueda en " + job.label)
    if job.op == "limit" and metrics["search_work"] != 100000:
        raise RuntimeError("Trabajo incorrecto en " + job.label)
    if job.op in ("count", "exists", "find") and metrics["alloc_total"] != metrics["alloc_prepare"]:
        raise RuntimeError("Hubo reservas fuera de Prepare en " + job.label)
    if job.op != "compile" and (metrics["searches"] < 1 or metrics["visits"] < 1):
        raise RuntimeError("Faltan contadores en " + job.label)
    status = "WorkLimit" if job.op == "limit" else "ok"
    trigger = metrics["single"] if metrics["single"] >= 0 else metrics["stop"]
    count = ""
    if trigger >= 0 and job.op != "compile":
        count = (DATA / job.source).read_bytes().count(bytes([trigger]))
    enabled = metrics.pop("enabled")
    mask = (metrics.pop("low") % 2**64) + (metrics.pop("high") % 2**64) * 2**64
    candidates = bitmap = ""
    if enabled and not metrics["simple"] and job.op != "compile":
        bitmap = f"{mask:032x}"
        table = bytes((mask >> b) & 1 for b in range(256))
        candidates = (DATA / job.source).read_bytes().translate(table).count(1)
    return dict(case=job.label, engine=engine, status=status, bytes=n, trigger_count=count,
                ascii_mask=bitmap, mask_count=candidates, **metrics)


def audit(pattern):
    OUT.mkdir(exist_ok=True, parents=True)
    jobs = [j for j in matrix() if "nexo" in j.engines and re.search(pattern, j.label)]
    if not jobs:
        raise ValueError("No hay casos seleccionados")
    rows = []
    for engine in ("nexo", "general"):
        executable = build(engine)
        previous = {}
        for job in jobs:
            row = run(executable, engine, job)
            if job.label.startswith("adverse."):
                family, n = job.label.rsplit(".", 1)
                if int(n) > 65536 and previous.get(family, (0,))[0] * 2 == int(n):
                    if row["visits"] * 10 > previous[family][1] * 21:
                        raise RuntimeError("Fallo de la cota de escalado en " + job.label)
                previous[family] = int(n), row["visits"]
            rows.append(row)
        print(engine, len(jobs), "casos verificados", flush=True)
    save(OUT / ("visits.csv" if not pattern else "subset.csv"), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="", help="subconjunto de operaciones")
    audit(parser.parse_args().case)
