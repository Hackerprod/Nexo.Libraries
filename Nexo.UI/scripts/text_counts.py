"""Contar reservas dinámicas de texto en el runtime de la copia de pruebas."""
from text_probe import inject

# Se observa nx_strbuf, sin sus cabeceras. Se lleva por separado lo escrito
# en valores cortos (no los descriptores que pasan por asignación o llamada).
STATS = r'''
static long long born, requested, written, freed, gone, short_bytes, moves;
static long long live, high, count_live, count_high, initial, initial_count;

static void text_add(nx_i64 size) {
    ++born; requested += size;
    ++count_live; live += size;
    if (live > high) high = live;
    if (count_live > count_high) count_high = count_live;
}

static void text_discard(nx_strbuf *b) {
    ++freed; gone += b->cap;
    --count_live; live -= b->cap;
    if (count_live < 0 || live < 0) abort();
}

static void mark_text(nx_i64 step) {
    if (!step) {
        initial = live;
        initial_count = count_live;
    } else {
        fprintf(stderr, "%lld %lld %lld %lld %lld %lld %lld %lld %lld %lld %lld %lld\n",
                (long long)step, born, requested, written, freed, gone, short_bytes, moves,
                live - initial, high - initial, count_live - initial_count, count_high - initial_count);
    }
    born = requested = written = freed = gone = short_bytes = moves = 0;
    high = live;
    count_high = count_live;
}
'''

COLUMNS = "phase born requested written freed gone short realloc live peak count count_peak".split()


def instrument_counts(src):
    """Exigir el diseño exacto del runtime en la revisión fijada."""
    src = inject(src, r"^NX_INLINE nx_str nx_str_short\(const char\* p, nx_i64 n\) \{",
                 lambda s: STATS + s + " short_bytes += n;")
    src = inject(src, r"^NX_INLINE nx_str nx_str_short_in\(const char\* p, nx_i64 n\) \{",
                 lambda s: s + " short_bytes += n;")
    effects = [
        ("static nx_strbuf* nx_strbuf_new(nx_i64 cap) {", " text_add(cap);"),
        ("r.n = n; r.b = nx_strbuf_new(n);", " written += n;"),
        ("b = s[0]->b; NX_HOLD(b->rc);", " written += total - first;"),
        ("b->used = total; r.p = to = b->data; i = 0;", " written += total;"),
        ("static char* nx_sb_room(nx_sb* s, nx_i64 n) {", " written += n;"),
        ("if (nx_str_last(s, n)) {", " written += n;"),
        ("else if (nx_str_in(s) && nx_str_n(s) + n <= NX_SHORT) {", " short_bytes += n;"),
        ("nx_strbuf *b = nx_strbuf_new(n + bytes);", " written += n;"),
    ]
    for old, extra in effects:
        src = replace(src, old, old + extra)
    src = replace(src, "NX_LEAVE(s->b->rc)) nx_free(s->b);",
                  "NX_LEAVE(s->b->rc)) { text_discard(s->b); nx_free(s->b); }")
    src = replace(src, "nx_str_short(b->data, b->used); nx_free(b);",
                  "nx_str_short(b->data, b->used); text_discard(b); nx_free(b);")
    # Para el constructor de texto contar los cambios de capacidad lógica
    # como baja y alta. No suponer que realloc movió bytes físicamente.
    src = replace(src, "s->b = (nx_strbuf*)nx_realloc(s->b,",
                  "++moves; text_discard(s->b); text_add(cap); s->b = (nx_strbuf*)nx_realloc(s->b,")
    return inject(src, r"^static .* f[0-9]+_TextMark\(nx_i64 l0,nx_bool l1\)\{", lambda s: s + " mark_text(l0);")


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"Revisar el control de reservas de esta revisión de Nexo ({old})")
    return src.replace(old, new)
