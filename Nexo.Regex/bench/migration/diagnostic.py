"""Sonda de visitas de ambos emisores. El reloj de la máquina virtual queda fuera de Batch."""
import re
import sys

from sources import HERE, OLD, sha

sys.path.insert(0, str(HERE.parent))
import audit

SIGNATURES = {
    "Batch": (r"nx_t_Result_\d+", "nx_str* l0,nx_str* l1,nx_str* l2,nx_t_Map* l3,nx_str* l4,nx_t_Regex* l5,nx_i64 l6"),
    "Prepare": (r"nx_t_Result_\d+", "nx_t_Program* l0,nx_str* l1,nx_i64 l2,nx_bool l3"),
    "Search": ("nx_i64", "nx_t_Program* l0,nx_str* l1,nx_t_Work* l2,nx_i64s* l3,nx_bool l4,nx_bool l5"),
}
DECLARATIONS = {
    "Work": ("engine/vm.n", "threads stack marks bank width generation previous From Hit Left Visits Boundaries At"),
    "Program": ("engine.n", "Config Filter Code Start Classes Names"),
    "Filter": ("engine/prefix.n", "Enabled Bits Simple Single Probe Stop Dispatch"),
    "Mask": ("engine/classes.n", "Low High"),
    "Regex": ("regex.n", "program"),
}
CLOCK = "=nx_time_ticks();"
OTHER = "=nx_external_tick_marker();"
NO_PROBE = "struct nx_t_Filter{nx_bool f0;nx_t_Mask f1;nx_i64 f2;nx_i64 f3;nx_i64 f4;nx_i64s f5;};"


def one(pattern, s):
    matches = list(re.finditer(pattern, s, re.M))
    if len(matches) != 1:
        raise ValueError(f"Se esperaban una definición y una firma exactas para {pattern}")
    return matches[0]


def layout(root, source):
    compact = NO_PROBE in source
    for name, (file, keys) in DECLARATIONS.items():
        body = one(r"^pub struct " + name + r" \{([^}]*)\}", (root / file).read_text())[1]
        actual = re.findall(r"^\s*(?:pub )?(\w+):", body, re.M)
        if compact and name == "Filter":
            keys = keys.replace(" Probe ", " ")
        assert actual == keys.split(), (name, actual)
    return compact


def adapt(source, compact):
    heads = {}
    for name, (kind, args) in SIGNATURES.items():
        head = one(r"^static (?:inline )?\S+ f\d+_" + name + r"\([^)]*\)\{", source)
        if not re.fullmatch(r"static " + kind + r" f\d+_" + name + r"\(" + re.escape(args) + r"\)\{", head[0]):
            raise ValueError("Cambió la firma de " + name)
        heads[name] = head
    pos = heads["Batch"].end()
    end = source.index("\n}\nstatic ", pos)
    body = source[pos:end]
    assert body.count(CLOCK) == body.count("nx_time_ticks") == 2 and OTHER not in source
    masked = source[:pos].replace(CLOCK, OTHER) + body + source[end:].replace(CLOCK, OTHER)
    # La instrumentación original sigue siendo la única que escribe las sondas.
    # El mapa alternativo solo vale para la retirada comprobada del campo Probe.
    previous = audit.LAYOUT, audit.BEGIN
    try:
        if compact:
            audit.LAYOUT = (*audit.LAYOUT[:2], NO_PROBE, *audit.LAYOUT[3:])
            audit.BEGIN = audit.BEGIN.replace("f1.f5;", "f1.f4;").replace("f1.f6.n;", "f1.f5.n;")
        return audit.instrument(masked).replace(OTHER, CLOCK)
    finally:
        audit.LAYOUT, audit.BEGIN = previous


def inject(root, raw, revision):
    compact = layout(root, raw)
    result = adapt(raw, compact)
    if revision == OLD:
        assert result == audit.instrument(raw)
    elif not compact:
        try:
            audit.instrument(raw)
        except RuntimeError as exc:
            assert str(exc) == "No se pudieron identificar los límites del lote"
        else:
            raise AssertionError("No se reprodujo el diagnóstico del instrumento histórico")
    start = re.search(r"^static .*?_Batch\([^)]*\)\{", raw, re.M).end()
    changes = [
        raw[:start] + raw[start:].replace(CLOCK, "=0;", 1),
        raw[:start] + "\nl9" + CLOCK + raw[start:],
        raw + raw, raw.replace("nx_t_Work* l2", "nx_t_Work* lv"),
    ]
    for expected in audit.LAYOUT:
        if compact and "nx_t_Filter{" in expected:
            expected = NO_PROBE
        changes.append(raw.replace(expected, expected.replace("f0", "fX")))
    for altered in changes:
        try:
            adapt(altered, compact)
        except (AssertionError, RuntimeError, ValueError):
            continue
        raise AssertionError("El adaptador aceptó una mutación")
    return result, dict(removed_probe=compact, ticks=raw.count(CLOCK), mutations=len(changes))


def compile_trace(log, bin_dir, revision):
    work = log.root
    log.run("nexo", "build", "--no-hot", "--emit-c", "bench/operations.n", "-o", bin_dir / "op.c")
    raw = (bin_dir / "op.c").read_text()
    trace, checks = inject(work, raw, revision)
    poison, count = re.subn(r"^static nx_i64 raw_f\d+_Search\([^)]*\)\{", r"\g<0>\nnx_free(nx_alloc(32));\n", trace, flags=re.M)
    assert count == 1
    for name, src in (("audit", trace), ("poison", poison)):
        out = bin_dir / name
        out.with_suffix(".c").write_text(src)
        log.run("gcc", "-O3", "-std=gnu11", "-DNX_AUDIT", out.with_suffix(".c"), "-o", out, "-pthread", "-lm")
        checks[name] = sha(out)
    checks.update(raw=sha(bin_dir / "op.c"), trace=sha(bin_dir / "audit.c"))
    return checks
