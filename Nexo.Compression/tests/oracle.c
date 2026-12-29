// Contraste de zlib y libdeflate. Tamaños y datos con el mismo protocolo que oracle.go.
#include <libdeflate.h>
#include <zlib.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CAP (4u << 20)
static unsigned char input[CAP], output[CAP + 65536];
static const int windows[] = {-15, 15, 31};

static int zlib_call(int op, size_t size, size_t *used, size_t *written) {
    int encode = op >= 6, fmt = (op % 6) / 2;
    z_stream z = {0};
    int init = encode ? deflateInit2(&z, op % 2 ? 0 : 6, Z_DEFLATED, windows[fmt], 8, Z_DEFAULT_STRATEGY)
                      : inflateInit2(&z, windows[fmt]);
    if (init != Z_OK) abort();
    z.next_in = input + *used;
    z.avail_in = (uInt)(size - *used);
    z.next_out = output + *written;
    z.avail_out = (uInt)((encode ? sizeof output : CAP + 1) - *written);
    int status = encode ? deflate(&z, Z_FINISH) : inflate(&z, Z_FINISH);
    *used += z.total_in;
    *written += z.total_out;
    int done = encode ? deflateEnd(&z) : inflateEnd(&z);
    return status == Z_STREAM_END && done == Z_OK && (encode || *written <= CAP);
}

static int lib_call(int op, size_t size, size_t *used, size_t *written) {
    int fmt = (op % 6) / 2;
    if (op >= 6) {
        struct libdeflate_compressor *c = libdeflate_alloc_compressor(op % 2 ? 0 : 6);
        if (!c) abort();
        *written = (fmt == 0 ? libdeflate_deflate_compress :
                    fmt == 1 ? libdeflate_zlib_compress : libdeflate_gzip_compress)
            (c, input, size, output, sizeof output);
        libdeflate_free_compressor(c);
        *used = size;
        return *written > 0;
    }
    struct libdeflate_decompressor *d = libdeflate_alloc_decompressor();
    if (!d) abort();
    size_t got = 0, made = 0;
    enum libdeflate_result result =
        (fmt == 0 ? libdeflate_deflate_decompress_ex :
         fmt == 1 ? libdeflate_zlib_decompress_ex : libdeflate_gzip_decompress_ex)
        (d, input + *used, size - *used, output + *written, CAP - *written, &got, &made);
    libdeflate_free_decompressor(d);
    if (result != LIBDEFLATE_SUCCESS) return 0;
    *used += got;
    *written += made;
    return 1;
}

int main(int argc, char **argv) {
    if (argc != 2 || strcmp(ZLIB_VERSION, "1.4") || strcmp(zlibVersion(), "1.4") ||
        strcmp(LIBDEFLATE_VERSION_STRING, "1.27")) return 2;
    int lib = !strcmp(argv[1], "libdeflate");
    if (!lib && strcmp(argv[1], "zlib")) return 2;
    for (;;) {
        int op = fgetc(stdin);
        if (op == EOF) break;
        uint32_t size;
        if (fread(&size, sizeof size, 1, stdin) != 1 || size > CAP || op > 11) return 2;
        if (fread(input, 1, size, stdin) != size) return 2;
        size_t used = 0, written = 0;
        int ok;
        do {
            size_t before = used;
            ok = (lib ? lib_call : zlib_call)(op, size, &used, &written);
            if (op < 6 && used <= before) ok = 0;
        } while (op == 5 && ok && used < size);
        if (op % 2 && used != size) ok = 0;
        int32_t out[2] = {ok ? (int32_t)used : -1, ok ? (int32_t)written : 0};
        if (fwrite(out, sizeof out, 1, stdout) != 1) return 2;
        if (ok && fwrite(output, 1, written, stdout) != written) return 2;
    }
    return ferror(stdin) || fflush(stdout) != 0;
}
