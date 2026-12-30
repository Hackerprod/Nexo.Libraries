// Sonda externa sobre el C emitido sin editar. Solo para el compilador fijado.
// Los campos f0, f1, … siguen el orden de declaración de cada struct Nexo.
#define main nexo_main
#include "worker.c"
#undef main
#include "names.h"
#include <assert.h>
#include <inttypes.h>

static uint8_t input[2 << 20], output[4096];

static void inspect(const void *p, size_t width, nx_i64 length, nx_i64 capacity,
                    nx_i64 want, int initial, int fill) {
    assert(length == want && capacity == want);
    assert((p == NULL) == (want == 0));
    if (initial)
        for (size_t i = 0; i < (size_t)want * width; i++)
            assert(((const uint8_t *)p)[i] == fill);
}

#define LIST(x, want, fill) inspect((x).p, sizeof *(x).p, (x).n, (x).c, want, initial, fill)

static void decoder(const nx_t_Decoder *x, int initial) {
    const nx_t_Raw *r = &x->f0.f0;
    const nx_t_Tables *t = &r->f8;
    LIST(r->f6, 32768, 0);
    LIST(t->f0.f0, 1084, 0);
    LIST(t->f1.f0, 128, 0);
    LIST(t->f2.f0, 166, 0);
    LIST(t->f3, 318, 0);
    if (initial) {
        assert(!x->f1 && !x->f2 && r->f5 == 32768 && x->f0.f11 == 1);
        assert(t->f0.f3 && t->f1.f3 && t->f2.f3);
    }
}

static void encoder(const nx_t_Encoder *x, int fast, int initial) {
    const nx_t_Block *b = &x->f0.f8;
    LIST(b->f0, fast ? 65536 : 32768, 0);
    LIST(b->f3, fast ? 32768 : 0, 0);
    LIST(b->f5, fast ? 65536 : 0, 255);
    LIST(x->f0.f9.f0, 32774, 0);
    if (initial) {
        assert(!x->f1 && !x->f2 && x->f0.f7 == 1);
        assert(b->f1 == (fast ? 32768 : 0) && !b->f2 && !b->f4);
    }
}

int main(int argc, char **argv) {
    assert(argc == 4);
    const int read = argv[1][0] == 'D', fast = argv[1][0] == 'F';
    const int create = !strcmp(argv[2], "create"), width = atoi(argv[3]);
    const unsigned count = read ? 5 : fast ? 4 : 2;
    assert(width == 7 || width == 4096);
    assert(sizeof(nx_t_Decoder) == 504 && sizeof(nx_t_Encoder) == 248);
    assert(sizeof(uint8_t) == 1 && sizeof(uint32_t) == 4 && sizeof(nx_i64) == 8);
    FILE *file = fopen("input", "rb");
    assert(file);
    const nx_i64 n = fread(input, 1, sizeof input, file);
    assert(feof(file) && !ferror(file));
    fclose(file);
    NX_START();
    nx_t_Format format = {.tag = 1};  // Zlib
    nx_t_Mode mode = {.tag = 0};      // First
    nx_t_Strategy strategy = {.tag = fast ? 0 : 1};
    nx_t_Limits limits = DefaultLimits();
    nx_u8s src = {input, n, n}, dst = {output, sizeof output, sizeof output}, empty = {0};
    nx_u64 start = nx_allocs;
    nx_t_Outcome reference = Work(read, &strategy, create, &src, &dst, 0, &empty);
    assert(nx_allocs - start == count && reference.f4 && !empty.n);
    start = nx_allocs;
    nx_t_Decoder d;
    nx_t_Encoder e;
    if (read) {
        __auto_type result = MakeDecoder(&format, &mode, &limits);
        assert(result.tag == 0);
        d = result.u.v0.f0;
        decoder(&d, 1);
    } else {
        __auto_type result = MakeEncoder(&format, &strategy, &limits);
        assert(result.tag == 0);
        e = result.u.v0.f0;
        encoder(&e, fast, 1);
    }
    assert(nx_allocs - start == count);
    nx_i64 at = 0, end = n < width ? n : width, made = 0, calls = 0;
    uint32_t hash = create ? 1 : 2166136261U;
    int eof = 0;
    while (!create) {
        nx_part in = {input + at, end - at}, out = {output, width};
        __auto_type result = read ? (eof ? Decoder_Finish(&d, out) : Decoder_Feed(&d, in, out))
                                  : (eof ? Encoder_Finish(&e, out) : Encoder_Feed(&e, in, out));
        calls++;
        assert(result.tag == 0 && calls < (4 << 20));
        if (read) decoder(&d, 0);
        else encoder(&e, fast, 0);
        assert(nx_allocs - start == count);
        nx_t_Step s = result.u.v0.f0;
        assert(s.f0 >= 0 && s.f0 <= in.n && s.f1 >= 0 && s.f1 <= width);
        at += s.f0;
        made += s.f1;
        for (nx_i64 i = 0; i < s.f1; i++) hash = (hash ^ output[i]) * 16777619U;
        if (s.f2.tag == 2) break; // End
        if (s.f2.tag == 0) { // NeedInput
            assert(!eof && at == end);
            eof = end == n;
            end = n - end < width ? n : end + width;
        } else {
            assert(s.f2.tag == 1 && s.f1 == width); // NeedOutput
        }
    }
    if (read) DropDecoder(&d);
    else DropEncoder(&e);
    assert(nx_allocs - start == count && at == n && at == reference.f0);
    assert(made == reference.f1 && hash == reference.f3);
    if (width == 4096) assert(calls == reference.f2);
    printf("%u %lld %lld %lld %u %zu\n", count, (long long)calls, (long long)at,
           (long long)made, hash, read ? sizeof d : sizeof e);
    NX_END();
    return 0;
}
