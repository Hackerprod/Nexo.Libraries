// Sonda complementaria. No modifica el C emitido ni el auditor de 0.2.0.
#define main nexo_main
#include "worker.c"
#undef main
#include "names.h"
#include <assert.h>

typedef struct {
    const void *p;
    nx_i64 n, c;
    size_t w;
} Layout;

static Layout saved[5];
static unsigned char input[2 << 20], dest[4098];
static nx_u64 acquired;

static void verify(unsigned slot, Layout v, int first, nx_i64 want, size_t width, int fill) {
    assert(v.n == want && v.c == want && v.w == width && (v.p == NULL) == (want == 0));
    if (first) {
        saved[slot] = v;
        for (size_t i = 0; i < v.w * v.n; ++i) assert(((const uint8_t *)v.p)[i] == fill);
    }
    const Layout *ref = &saved[slot];
    assert(ref->p == v.p && ref->n == v.n && ref->c == v.c && ref->w == v.w);
}

#define CHECK(i, x, want, width, fill) \
    verify(i, (Layout){(x).p, (x).n, (x).c, sizeof *(x).p}, first, want, width, fill)

static void inspect_all(const nx_t_Decoder *d, const nx_t_Encoder *e, int fast, int first) {
    assert(nx_allocs == acquired);
    if (d) {
        const nx_t_Raw *r = &d->f0.f0;
        const nx_t_Tables *t = &r->f8;
        CHECK(0, r->f6, 32768, 1, 0);
        CHECK(1, t->f0.f0, 1084, 8, 0);
        CHECK(2, t->f1.f0, 128, 8, 0);
        CHECK(3, t->f2.f0, 166, 8, 0);
        CHECK(4, t->f3, 318, 1, 0);
    } else {
        const nx_t_Block *b = &e->f0.f8;
        CHECK(0, b->f0, fast ? 65536 : 32768, 1, 0);
        CHECK(1, b->f3, fast ? 32768 : 0, 4, 0);
        CHECK(2, b->f5, fast ? 65536 : 0, 8, 255);
        CHECK(3, e->f0.f9.f0, 32774, 1, 0);
    }
}

int main(int argc, char **argv) {
    assert(argc == 4);
    const int read = argv[1][0] == 'D', fast = argv[1][0] == 'F';
    const int create = !strcmp(argv[2], "create"), width = atoi(argv[3]);
    const int edge = width == 1, reject = !strcmp(argv[2], "reject");
    assert(edge || width == 7 || width == 4096);
    const unsigned count = read ? 5 : fast ? 4 : 2;
    FILE *f = fopen("input", "rb");
    assert(f);
    nx_i64 n = fread(input, 1, sizeof input, f);
    assert(feof(f) && !ferror(f) && !fclose(f));
    NX_START();
    nx_t_Format format = {.tag = 1};
    nx_t_Mode mode = {.tag = 0};
    nx_t_Strategy strategy = {.tag = fast ? 0 : 1};
    nx_t_Limits limits = DefaultLimits();
    if (reject) limits.f1 = 0;
    nx_t_Decoder d;
    nx_t_Encoder e;
    acquired = nx_allocs + count;
    if (read) {
        __auto_type result = MakeDecoder(&format, &mode, &limits);
        assert(!result.tag);
        d = result.u.v0.f0;
    } else {
        __auto_type result = MakeEncoder(&format, &strategy, &limits);
        assert(!result.tag);
        e = result.u.v0.f0;
    }
    inspect_all(read ? &d : NULL, &e, fast, 1);
    nx_i64 at = 0, end = edge || n < width ? n : width, made = 0;
    int calls = 0, errors = 0, eof = 0, done = 0;
    uint32_t hash = create ? 1 : 2166136261U;
    while (!create) {
        int empty = edge && (!calls || done);
        nx_i64 cap = empty ? 0 : width;
        memset(dest, 173, cap + 2);
        nx_part in = {input + at, end - at}, out = {dest + 1, cap};
        __auto_type result = read ? (eof ? Decoder_Finish(&d, out) : Decoder_Feed(&d, in, out))
                                  : (eof ? Encoder_Finish(&e, out) : Encoder_Feed(&e, in, out));
        assert(++calls < (4 << 20));
        inspect_all(read ? &d : NULL, &e, fast, 0);
        assert(dest[0] == 173 && dest[cap + 1] == 173);
        if (result.tag) {
            errors++;
            assert(edge);
            nx_t_Error err = result.u.v1.f0;
            assert(err.f0.tag == (done ? 1 : empty ? 0 : 5)); // estado, argumento, salida
            if (done) break;
            if (empty) continue;
            assert(reject);
            done = eof = 1;
            continue;
        }
        assert(!empty && !done && !reject);
        nx_t_Step s = result.u.v0.f0;
        assert(s.f0 >= 0 && s.f0 <= in.n && s.f1 >= 0 && s.f1 <= cap);
        if (eof) assert(!s.f0);
        at += s.f0;
        made += s.f1;
        for (nx_i64 i = 0; i < s.f1; i++) hash = (hash ^ dest[i + 1]) * 16777619U;
        for (nx_i64 i = s.f1; i < cap; ++i) assert(dest[i + 1] == 173);
        if (s.f2.tag == 2) {
            if (!edge) break;
            eof = done = 1;
        } else if (!s.f2.tag) {
            assert(!eof && at == end);
            eof = end == n;
            end = n - end < width ? n : end + width;
        } else {
            assert(s.f2.tag == 1 && s.f1 == cap);
        }
    }
    assert(errors == (edge ? 2 + reject : 0));
    assert(reject || at == n);
    inspect_all(read ? &d : NULL, &e, fast, 0);
    if (read) DropDecoder(&d);
    else DropEncoder(&e);
    assert(nx_allocs == acquired);
    printf("%u %d %d %lld %lld %u\n", count, calls, errors, (long long)at, (long long)made, hash);
    NX_END();
    return 0;
}
