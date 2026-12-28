"""Contadores por fase de copias de prueba del C emitido por Nexo."""
import re

from text_counts import COLUMNS, instrument_counts, replace
from text_measure import check
from text_probe import inject

WORK = """
byte_at slices sliced_bytes full_slices concatenations concatenated_bytes
long_calls part_calls folds read_names identifiers plain_names plain_bytes
plain_byte_at plain_named amp_search amp_bytes escape_search escape_bytes
copied copy_hold inline_copies inline_bytes dropped drop_release slice_hold concat_hold
pushes grows singles replaced cloned_lists builder_short
""".split()


def instrument(source, version, observe=False):
    """Separar la reserva de texto, la referencia y la escritura de lista."""
    source = instrument_counts(source)
    fields = ["diag_" + name for name in WORK]
    declarations = "static int plain_name;\nstatic long long " + ", ".join(fields) + ";\n"
    source = replace(source, "static long long born,", declarations + "static long long born,")
    output = 'if(step) fprintf(stderr,"W' + ' %lld' * len(WORK) + '\\n", ' + ', '.join(fields) + ');'
    mark = "static void mark_text(nx_i64 step) {"
    source = replace(source, mark, mark + "\n    " + output + "\n    " + " = ".join(fields) + " = 0;")

    def add(pattern, code):
        nonlocal source
        source = inject(source, "^" + pattern, lambda header: header + " " + code)

    def function(pattern, code):
        add(r"static .* f[0-9]+_" + pattern + r"\{", code)

    add(r"NX_INLINE nx_str nx_str_copy\(const nx_str\* s\) \{",
        "++diag_copied; diag_copy_hold+=(intptr_t)s->b>0; "
        "if(nx_str_in(s)){++diag_inline_copies; diag_inline_bytes+=nx_str_n(s);}")
    add(r"NX_INLINE void nx_str_drop\(nx_str\* s\) \{",
        "++diag_dropped; diag_drop_release+=(intptr_t)s->b>0;")
    # El formateador puede terminar en un valor corto y soltar su búfer
    # directamente. Un cambio de capacidad conserva la misma referencia.
    source = replace(source, "text_discard(b); nx_free(b);", "++diag_builder_short; text_discard(b); nx_free(b);")
    source = replace(source, "if (r.b) NX_HOLD(r.b->rc);", "if (r.b) {++diag_slice_hold; NX_HOLD(r.b->rc);}")
    source = replace(source, "b = s[0]->b; NX_HOLD(b->rc);", "b = s[0]->b; ++diag_concat_hold; NX_HOLD(b->rc);")
    add(r"static inline nx_str nx_text_slice\(const nx_str \*s, int64_t start, int64_t end\) \{",
        "++diag_slices; diag_sliced_bytes+=end-start; diag_full_slices+=start==0 && end==nx_str_n(s);")

    # Contabilizar también las inserciones integradas con NX_FEW. En la
    # lista literal hay una reserva exacta y una transferencia, sin Push.
    pattern = (r"if\(NX_UNLIKELY\(([^;\n ]+?)\.n==\1\.c\)\)\1\.p=\(nx_str\*\)"
               r"nx_array_grow\(\1\.p,&\1\.c,sizeof\(nx_str\)\);")
    source, hits = re.subn(pattern, lambda m: f"++diag_pushes; diag_grows+={m[1]}.n=={m[1]}.c; " + m[0], source)
    add(r"static void nx_strs_push\(nx_strs\* a, nx_str s\) \{", "++diag_pushes; diag_grows+=a->n==a->c;")
    check(hits > 0 and hits + 1 == source.count("(nx_str*)nx_array_grow("), "Revisar crecimientos de List<String>")
    single = "(nx_str*)nx_alloc(1*sizeof(nx_str));"
    source = source.replace(single, single + " ++diag_singles;")
    source, hits = re.subn(r"nx_str_drop\(&l[0-9]+\.p\[l[0-9]+\]\);", lambda m: "++diag_replaced; " + m[0], source)
    check(version != "candidate" or hits, "Revisar la sustitución de cadenas en la lista")
    add(r"static nx_strs nx_copy_[0-9]+\(const nx_strs\* a\)\{", "++diag_cloned_lists;")

    function(r"String_ByteAt\(nx_str\* l0,nx_i64 l1\)", "++diag_byte_at; diag_plain_byte_at+=plain_name;")
    function(r"Named\(uint8_t l0\)", "diag_plain_named+=plain_name;")
    function(r"String_Concat\(nx_str\* l0,nx_str\* l1\)",
             "++diag_concatenations; diag_concatenated_bytes+=nx_str_n(l0)+nx_str_n(l1);")
    function(r"Fold\(nx_str\* l0(?:,nx_bool\* l1)?\)", "++diag_folds;")
    function(r"ReadName_Free\(nx_str\* l0,.*\)", "++diag_read_names;")
    function(r"String_IndexOf\(nx_str\* l0,nx_str\* l1\)", """
    if(nx_str_n(l1)==1 && *nx_str_p(l1)==38){++diag_amp_search; diag_amp_bytes+=nx_str_n(l0);}
    if(nx_str_n(l1)==1 && *nx_str_p(l1)==92){++diag_escape_search; diag_escape_bytes+=nx_str_n(l0);}""")
    if version != "base":
        function(r"Long\(nx_str\* l0\)", "++diag_long_calls;")
        function(r"Part\(nx_str\* l0\)", "++diag_part_calls;")

    def identify(body):
        check(body.count(" return ") == 3, "Revisar las salidas de Identifier")
        body = body.replace(" return ", " plain_name=0; return ")
        return body.replace("{", """{
    if(plain_name) abort();
    ++diag_identifiers;
    if(!memchr(nx_str_p(l0),92,nx_str_n(l0))){
        ++diag_plain_names; diag_plain_bytes+=nx_str_n(l0); plain_name=1;
    }""", 1)

    source = inject(source, r"^static (?:inline )?nx_t_Option_[0-9]+ f[0-9]+_Identifier"
                    r"\(nx_str\* l0(?:,nx_bool\* l1)?\)\{\n(?:[^\n]*\n)*?^\}", identify)
    if observe:
        # Mantener el origen vivo mientras se compara la dirección. No
        # deducir identidad entre observaciones de casos diferentes.
        function(r"TextObserve\(nx_i64 l0,nx_str\* l1\)", r"""
    static nx_strbuf *origin;
    nx_strbuf *buffer=nx_str_buf(l1);
    if(l0<0) origin=buffer;
    fprintf(stderr,"T %lld %lld %lld %lld %lld %d\n",
            (long long)l0, (long long)nx_str_n(l1), (long long)(buffer?buffer->used:0),
            (long long)(buffer?buffer->cap:0), (long long)(buffer?nx_str_p(l1)-buffer->data:0),
            buffer && buffer==origin);""")
    return source


def phases(lines, steps):
    result, values = [], []
    live = count = balance = 0
    for stage in range(1, steps + 1):
        row = next(lines, "").split()
        while row and row[0] == "T":
            tag, size, used, capacity, offset, shared = map(int, row[1:])
            check(tag == len(values) - 1 and size >= 0 and shared in (0, 1), f"Descriptor inesperado {row}")
            check(not capacity or 0 <= offset <= used-size and used <= capacity, f"Capacidad incorrecta {row}")
            values.append(dict(size=size, used=used, capacity=capacity, offset=offset, shared=shared))
            row = next(lines, "").split()
        check(row and row[0] == "W", f"Falta el trabajo de la fase {stage}")
        item = dict(zip(WORK, map(int, row[1:]), strict=True))
        item.update(dict(zip(COLUMNS, map(int, next(lines, "").split()), strict=True)))
        result.append(item)
        live += item["requested"] - item["gone"]
        count += item["born"] - item["freed"]
        balance += item["born"] + item["copy_hold"] + item["slice_hold"] + item["concat_hold"] - item["drop_release"]
        balance -= item["builder_short"] + item["realloc"]
        check((item["phase"], item["live"], item["count"]) == (stage, live, count), "Saldo de reservas incorrecto")
        check(0 <= live <= item["peak"] and 0 <= count <= item["count_peak"], "Pico incorrecto")
    check(live == count == balance == 0, f"Quedan reservas o referencias {live} {count} {balance}")
    return result, values


def prepare(bench, focus, root, name, observe=False):
    import json
    import os
    from pathlib import Path
    import shutil
    import subprocess

    from text_focus import SECOND
    from text_measure import ROOT, digest

    files = list(root.rglob("*.txt")) + list((root / "inputs").iterdir())
    for version in ("base", "second", "candidate"):
        d = root / version
        d.mkdir()
        ui = (focus if version == "second" else bench) / (version + "-ui")
        sha = SECOND if version == "second" else (bench / version / "nexo.lock").read_text().split("sha256:")[1][:64]
        shutil.copyfile(ROOT / ("tests/" + name + ".n"), d / "main.n")
        (d / "nexo.toml").write_text('[package]\nname = "' + name + '"\nversion = "0.1.0"\nroot = "main.n"\n\n'
                                     '[dependencies]\nui = { path = ' + json.dumps(os.path.relpath(ui, d)) + ' }\n')
        subprocess.run(["nexo", "lock"], cwd=d, check=True)
        check(f'sha256:{sha}"' in (d / "nexo.lock").read_text(), f"Cambió el paquete {version}")
        subprocess.run(["nexo", "build", "--no-hot", "-o", "normal"], cwd=d, check=True)
        subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "-o", "consumer.c"], cwd=d, check=True)
        source = (d / "consumer.c").read_text()
        if name == "textpublication":
            body, = re.findall(r"^static .* f[0-9]+_Parts\(.*\)\{\n(?:[^\n]*\n)*?^\}", source, flags=re.M)
            check("nx_copy_" not in body and body.count("nx_time_ticks()") == 2 and "_Option_List_String_Or(" in body,
                  "Revisar los límites del intervalo o el movimiento de la lista")
        (d / "observed.c").write_text(instrument(source, version, observe))
        subprocess.run(["gcc", "-std=gnu11", "-O2", "-fno-strict-aliasing", "-ffp-contract=off", "-pthread",
                        "observed.c", "-lm", "-ldl", "-o", "observed"], cwd=d, check=True)
        files.extend(d / leaf for leaf in ("main.n", "nexo.toml", "nexo.lock", "consumer.c", "observed.c", "normal", "observed"))
        print(version, sha, flush=True)
    checks = {str(p.relative_to(root)): digest(p) for p in sorted(files)}
    (root / "files.json").write_text(json.dumps(checks, indent=1))
