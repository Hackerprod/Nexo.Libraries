"""Sonda del consumidor textmemory.n. Solo se modifica una copia del C emitido."""
from pathlib import Path
import re
import sys


def inject(src, pattern, transform):
    modified, count = re.subn(pattern, lambda m: transform(m.group()), src, flags=re.M)
    if count != 1:
        raise SystemExit(f"Revisar la instrumentación de esta revisión de Nexo ({count} veces, {pattern})")
    return modified


# Identificar el búfer vivo, no un descriptor ni una dirección reutilizable.
# El número de observaciones simultáneas tiene una cota en el catálogo.
OBSERVER = r'''
static struct { nx_strbuf *buf; int id; } live_text[128];
static int active_text, next_text;

static void record_text(nx_i64 tag, const nx_str *s) {
    nx_i64 n = nx_str_n(s);
    nx_strbuf *b = nx_str_buf(s);
    if (!b) {
        fprintf(stderr, "S %lld %lld 0\n", (long long)tag, (long long)n);
        return;
    }
    int i = 0;
    while (i < active_text && live_text[i].buf != b) ++i;
    if (i == active_text) {
        if (i >= 128) { fprintf(stderr, "Demasiados búferes vivos\n"); exit(2); }
        live_text[i].buf = b;
        live_text[i].id = ++next_text;
        ++active_text;
    }
    fprintf(stderr, "S %lld %lld %d %lld %lld %lld\n",
            (long long)tag, (long long)n, live_text[i].id,
            (long long)b->used, (long long)b->cap, (long long)(nx_str_p(s) - b->data));
}

static void release_text(nx_strbuf *b) {
    for (int i = 0; i < active_text; ++i) {
        if (live_text[i].buf == b) {
            fprintf(stderr, "F %d\n", live_text[i].id);
            live_text[i] = live_text[--active_text];
            break;
        }
    }
}
'''


def instrument(src):
    src = inject(src, r"^NX_INLINE void nx_str_drop\(nx_str\* s\) \{.*nx_free\(s->b\); \}$",
                 lambda s: OBSERVER + s.replace("nx_free(s->b);", "{ release_text(s->b); nx_free(s->b); }"))
    src = inject(src, r"^static .* f[0-9]+_TextObserve\(nx_i64 l0,nx_str\* l1\)\{",
                 lambda s: s + "\n record_text(l0, l1);")
    return inject(src, r"^static .* f[0-9]+_TextPhase\(nx_i64 l0\)\{",
                  lambda s: s + '\n fprintf(stderr, "P %lld\\n", (long long)l0);')


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(instrument(Path(sys.argv[1]).read_text()))
