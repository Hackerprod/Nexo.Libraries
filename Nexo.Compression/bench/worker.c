// Trabajador C con entrada residente, destino propio o prestado, flujo y archivos.
// El enlace estático selecciona la versión comprobada por tests/native.py.
#define _POSIX_C_SOURCE 200809L
#include <libdeflate.h>
#include <zlib.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "%s:%d %s\n", __FILE__, __LINE__, #expr); exit(2); } } while (0)
enum { OWN, PRE, FLOW, FILES, SINK };
typedef unsigned char byte;
typedef struct {
    int mode, encode, fmt, level, repeats, lib;
    size_t chunk, expected;
    int64_t target;
} Config;
typedef struct {
    byte *src, *dst, *part;
    size_t size, room;
} Buffers;
typedef struct {
    size_t read, made;
    uint32_t hash;
    int opens;
} Counts;

static const int windows[] = {-15, 15, 31};
static const uint32_t seed = 2166136261u;

static int64_t ticks(void) {
    struct timespec stamp;
    CHECK(clock_gettime(CLOCK_MONOTONIC, &stamp) == 0);
    return (int64_t)stamp.tv_sec * 1000000000 + stamp.tv_nsec;
}

static uint32_t digest(uint32_t h, const byte *src, size_t n) {
    for (size_t i = 0; i < n; i++) h = (h ^ src[i]) * 16777619u;
    return h;
}

static byte *space(size_t n) {
    byte *p = malloc(n ? n : 1);
    CHECK(p);
    return p;
}

static void prepare(Config c, Buffers *b) {
    if (c.mode != FILES) {
        FILE *f = fopen("input", "rb");
        CHECK(f && !fseek(f, 0, SEEK_END));
        long n = ftell(f);
        CHECK(n >= 0 && !fseek(f, 0, SEEK_SET));
        b->size = n;
        b->src = space(b->size);
        CHECK(fread(b->src, 1, b->size, f) == b->size && !fclose(f));
    } else {
        b->part = space(c.chunk);
        memset(b->part, 162, c.chunk);
    }
    b->room = c.mode == PRE ? c.expected + 1 : c.mode == FLOW || c.mode == FILES ? c.chunk : 0;
    if (b->room) {
        b->dst = space(b->room);
        memset(b->dst, 161, b->room);
    }
}

static Counts lib_run(Config c, Buffers *b) {
    Counts stats = {.hash=seed};
    if (c.encode) {
        struct libdeflate_compressor *z = libdeflate_alloc_compressor(c.level);
        CHECK(z);
        if (c.mode == OWN) {
            b->room = (c.fmt == 0 ? libdeflate_deflate_compress_bound :
                       c.fmt == 1 ? libdeflate_zlib_compress_bound : libdeflate_gzip_compress_bound)(z, b->size);
            b->dst = space(b->room);
        }
        stats.made = (c.fmt == 0 ? libdeflate_deflate_compress :
                      c.fmt == 1 ? libdeflate_zlib_compress : libdeflate_gzip_compress)
                        (z, b->src, b->size, b->dst, b->room);
        libdeflate_free_compressor(z);
        CHECK(stats.made);
        stats.read = b->size;
    } else {
        struct libdeflate_decompressor *z = libdeflate_alloc_decompressor();
        CHECK(z);
        if (c.mode == OWN) {
            // Política fija de la interfaz de búfer completo para el corpus de este banco.
            b->room = 2u << 20;
            b->dst = space(b->room);
        }
        do {
            size_t used = 0, made = 0;
            int status = (c.fmt == 0 ? libdeflate_deflate_decompress_ex :
                          c.fmt == 1 ? libdeflate_zlib_decompress_ex : libdeflate_gzip_decompress_ex)
                         (z, b->src + stats.read, b->size - stats.read, b->dst + stats.made,
                          b->room - stats.made, &used, &made);
            CHECK(status == LIBDEFLATE_SUCCESS && used);
            stats.read += used;
            stats.made += made;
        } while (c.fmt == 2 && stats.read < b->size);
        libdeflate_free_decompressor(z);
    }
    return stats;
}

static void begin(Config c, z_stream *z) {
    int status = c.encode ?
        deflateInit2(z, c.level == 11 ? 1 : c.level, Z_DEFLATED, windows[c.fmt], 8,
                     c.level == 11 ? Z_FIXED : Z_DEFAULT_STRATEGY) :
        inflateInit2(z, windows[c.fmt]);
    CHECK(status == Z_OK);
}

static Counts whole(Config c, Buffers *b) {
    Counts stats = {.hash=seed};
    z_stream z = {0};
    begin(c, &z);
    if (c.mode == OWN) {
        b->room = c.encode ? deflateBound(&z, b->size) : 8192;
        b->dst = space(b->room);
    }
    for (;;) {
        z.next_in = b->src + stats.read;
        z.avail_in = b->size - stats.read;
        z.next_out = b->dst + stats.made;
        z.avail_out = b->room - stats.made;
        int result = c.encode ? deflate(&z, Z_FINISH) : inflate(&z, Z_FINISH);
        stats.read = b->size - z.avail_in;
        stats.made = b->room - z.avail_out;
        if (result == Z_STREAM_END) {
            if (c.encode || c.fmt != 2 || stats.read == b->size) break;
            CHECK(inflateReset(&z) == Z_OK);
        } else {
            CHECK(c.mode == OWN && !c.encode && !z.avail_out && (result == Z_OK || result == Z_BUF_ERROR));
        }
        if (stats.made == b->room) {
            CHECK(c.mode == OWN && b->room <= (2u << 20));
            b->room *= 2;
            b->dst = realloc(b->dst, b->room);
            CHECK(b->dst);
        }
    }
    CHECK((c.encode ? deflateEnd(&z) : inflateEnd(&z)) == Z_OK);
    return stats;
}

static void send_part(Config c, Buffers *b, Counts *s, z_stream *z, byte *src, size_t n,
                      int finish, int *end, FILE *out) {
    z->next_in = src;
    z->avail_in = n;
    for (;;) {
        if (*end) {
            CHECK(!c.encode && c.fmt == 2);
            CHECK(inflateReset(z) == Z_OK);
            *end = 0;
        }
        z->next_out = b->dst;
        z->avail_out = b->room;
        unsigned before = z->avail_in;
        int result = c.encode ? deflate(z, finish ? Z_FINISH : Z_NO_FLUSH) : inflate(z, Z_NO_FLUSH);
        size_t made = b->room - z->avail_out;
        s->made += made;
        s->read += before - z->avail_in;
        if (c.mode == FLOW) s->hash = digest(s->hash, b->dst, made);
        if (out) CHECK(fwrite(b->dst, 1, made, out) == made);
        if (result == Z_STREAM_END) {
            *end = 1;
            if (!z->avail_in) break;
        } else {
            CHECK(result == Z_OK || (result == Z_BUF_ERROR && !z->avail_in && !finish));
            if (!finish && !z->avail_in && z->avail_out) break;
            CHECK(made || z->avail_in < before);
        }
    }
}

static Counts streaming(Config c, Buffers *b) {
    Counts s = {.hash=seed};
    FILE *in = c.mode == FILES ? fopen("input", "rb") : NULL;
    FILE *out = c.mode == FILES || !c.target ? fopen("output", "wb") : NULL;
    CHECK(c.mode != FILES || (in && out));
    CHECK(c.target || out);
    s.opens = (in != NULL) + (out != NULL);
    z_stream z = {0};
    begin(c, &z);
    int end = 0;
    if (in) {
        size_t got;
        while ((got = fread(b->part, 1, c.chunk, in)))
            send_part(c, b, &s, &z, b->part, got, 0, &end, out);
        CHECK(!ferror(in) && !fclose(in));
    } else {
        for (int i = 0; i < c.repeats; i++) {
            for (size_t pos = 0; pos < b->size; pos += c.chunk) {
                size_t n = b->size - pos > c.chunk ? c.chunk : b->size - pos;
                send_part(c, b, &s, &z, b->src + pos, n, 0, &end, out);
            }
        }
    }
    if (c.encode) send_part(c, b, &s, &z, NULL, 0, 1, &end, out);
    CHECK(end && (c.encode ? deflateEnd(&z) : inflateEnd(&z)) == Z_OK);
    if (out) CHECK(!fclose(out));
    return s;
}

static Counts execute(Config c, Buffers *b) {
    if (c.mode == SINK) {
        Counts s = {.read=b->size, .made=b->size, .hash=seed};
        for (size_t at = 0; at < b->size; at += c.chunk) {
            size_t n = b->size - at > c.chunk ? c.chunk : b->size - at;
            s.hash = digest(s.hash, b->src + at, n);
        }
        return s;
    }
    if (c.lib) return lib_run(c, b);
    if (c.mode == OWN || c.mode == PRE) return whole(c, b);
    return streaming(c, b);
}

int main(int argc, char **argv) {
    CHECK(argc == 10 && !strcmp(zlibVersion(), "1.4") && !strcmp(ZLIB_VERSION, "1.4"));
    CHECK(!strcmp(LIBDEFLATE_VERSION_STRING, "1.27"));
    int mode = !strcmp(argv[1], "own") ? OWN : !strcmp(argv[1], "pre") ? PRE :
        !strcmp(argv[1], "flow") ? FLOW : !strcmp(argv[1], "file") ? FILES : SINK;
    Config c = {mode, atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[6]),
                !strcmp(argv[9], "libdeflate"), strtoul(argv[5], NULL, 10),
                strtoul(argv[7], NULL, 10), strtoll(argv[8], NULL, 10)};
    CHECK(c.chunk && c.fmt >= 0 && c.fmt <= 2 && (!c.lib || mode <= PRE));
    Buffers b = {0};
    prepare(c, &b);
    if (c.target < 0) {
        printf("0 0 %zu %zu 0 0 0 0 %zu\n", b.size, b.room, b.part ? c.chunk : 0);
        return 0;
    }
    Counts s;
    int64_t elapsed = 0, calls = 0;
    uint32_t probe = 0;
    do {
        int64_t before = ticks();
        s = execute(c, &b);
        elapsed += ticks() - before;
        CHECK(c.target == 0 || s.made == c.expected);
        CHECK(c.mode == FILES || s.read == b.size * c.repeats);
        if (mode <= PRE) {
            if (s.made) probe += b.dst[calls % s.made];
            if (elapsed >= c.target) s.hash = digest(seed, b.dst, s.made);
            if (!c.target) {
                FILE *file = fopen("output", "wb");
                CHECK(file && fwrite(b.dst, 1, s.made, file) == s.made && !fclose(file));
            }
            if (mode == OWN) { free(b.dst); b.dst = NULL; }
        }
        calls++;
    } while (elapsed < c.target);
    printf("%" PRId64 " %" PRId64 " %zu %zu %u %d 0 0 %u\n", elapsed, calls, s.read, s.made, s.hash, s.opens, probe);
    free(b.src);
    free(b.part);
    free(b.dst);
    return 0;
}
