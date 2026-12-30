/* Adaptador externo de prueba. qoi.h sólo se aporta al compilar. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define QOI_IMPLEMENTATION
#include "qoi.h"

static void check(int ok) {
    if (!ok) exit(1);
}

int main(int argc, char **argv) {
    check(argc == 8 && strcmp(argv[2], "qoi") == 0);
    FILE *input = fopen(argv[3], "rb");
    check(input && fseek(input, 0, SEEK_END) == 0);
    long length = ftell(input);
    check(length > 0 && length < 1 << 22 && fseek(input, 0, SEEK_SET) == 0);
    unsigned char *data = malloc((size_t)length);
    check(data && fread(data, 1, (size_t)length, input) == (size_t)length && fclose(input) == 0);
    int w = atoi(argv[5]), h = atoi(argv[6]), b = atoi(argv[7]);
    check(w > 0 && w <= 1024 && h > 0 && h <= 1024 && (b == 3 || b == 4));
    qoi_desc desc = {w, h, b, QOI_SRGB};
    void *result;
    int size = w * h * b;
    if (!strcmp(argv[1], "read")) {
        result = qoi_decode(data, (int)length, &desc, b);
        check(result && desc.width == (unsigned)w && desc.height == (unsigned)h);
    } else {
        check(!strcmp(argv[1], "write") && length == size);
        result = qoi_encode(data, &desc, &size);
        check(result && size > 0);
    }
    FILE *output = fopen(argv[4], "wb");
    check(output && fwrite(result, 1, size, output) == (size_t)size && fclose(output) == 0);
    free(data);
    free(result);
    return 0;
}
