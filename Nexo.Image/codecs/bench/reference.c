/* Referencia QOI externa. Compilación con -I apuntando a la cabecera fijada. */
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define QOI_IMPLEMENTATION
#include <qoi.h>

typedef struct {
    qoi_desc desc;
    int write;
    int in;
    int out;
    int capacity;
} Job;

static void check(int condition) {
    if (!condition) exit(1);
}

static uint64_t tick(clockid_t id) {
    struct timespec stamp;
    check(clock_gettime(id, &stamp) == 0);
    return stamp.tv_sec * UINT64_C(1000000000) + stamp.tv_nsec;
}

static void signal_phase(char phase) {
    char reply[4];
    check(putchar(phase) == phase && putchar('\n') == '\n' && fflush(stdout) == 0);
    check(fgets(reply, sizeof(reply), stdin) && strcmp(reply, "GO\n") == 0);
}

static void save(const char *name, const void *data, int n) {
    FILE *file = fopen(name, "wb");
    check(file && fwrite(data, 1, (size_t)n, file) == (size_t)n && fclose(file) == 0);
}

static unsigned char *once(const Job *j, const unsigned char *src, int *n) {
    unsigned char *result;
    if (j->write) {
        result = qoi_encode(src, &j->desc, n);
    } else {
        qoi_desc decoded;
        result = qoi_decode(src, j->in, &decoded, j->desc.channels);
        check(result && decoded.width == j->desc.width && decoded.height == j->desc.height);
        check(decoded.channels == j->desc.channels && decoded.colorspace == j->desc.colorspace);
        *n = decoded.width * decoded.height * decoded.channels;
    }
    check(result && *n == j->out);
    return result;
}

int main(int argc, char **argv) {
    check(argc == 9);
    char id = argv[1][0];
    int prepare = id == 'x';
    if (!prepare) {
        signal_phase('A');
        signal_phase('B');
    }
    Job job = {0};
    job.desc = (qoi_desc){atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), QOI_SRGB};
    int w = job.desc.width, h = job.desc.height, b = job.desc.channels;
    job.in = atoi(argv[5]);
    job.out = atoi(argv[6]);
    int n = atoi(argv[7]);
    check(w > 0 && w <= 1920 && h > 0 && h <= 1080 && (b == 3 || b == 4));
    check(job.in > 0 && job.in <= 10485760 && n > 0 && n <= 8);
    check(prepare || id == 'e' || id == 'f' || id == 'g' || id == 'h');
    job.write = prepare || id == 'f' || id == 'h';
    check((job.write ? job.in : job.out) == w * h * b);
    /* Petición hecha por la versión de qoi.h fijada, sin tamaño del asignador. */
    job.capacity = job.write ? w * h * (b + 1) + 22 : w * h * b;
    unsigned char *src = malloc((size_t)job.in);
    FILE *input = fopen(argv[8], "rb");
    check(input && src && fread(src, 1, job.in, input) == (size_t)job.in);
    check(fgetc(input) == EOF && !ferror(input) && fclose(input) == 0);
    int size = 0;
    if (prepare) {
        unsigned char *file = once(&job, src, &size);
        save("reference.qoi", file, size);
        free(file);
        free(src);
        return 0;
    }
    signal_phase('P');
    unsigned char *dst = once(&job, src, &size);
    signal_phase('W');
    uint64_t warm = dst[7 % size];
    int first = size;
    save("w.src", src, job.in);
    save("w.out", dst, size);
    free(dst);
    dst = NULL;
    uint64_t sum = 0;
    signal_phase('E');
    signal_phase('S');
    uint64_t cpu_start = tick(CLOCK_PROCESS_CPUTIME_ID);
    uint64_t start = tick(CLOCK_MONOTONIC);
    for (int i = 0; i < n; ++i) {
        free(dst);
        dst = once(&job, src, &size);
        sum += dst[(31 * i + 7) % size];
    }
    uint64_t end = tick(CLOCK_MONOTONIC);
    uint64_t cpu_end = tick(CLOCK_PROCESS_CPUTIME_ID);
    signal_phase('F');
    save("f.src", src, job.in);
    save("f.out", dst, size);
    printf("%d %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64
           " %" PRIu64 " %d %d %d %d %d %d 0\n", n, cpu_start, start, end, cpu_end,
           warm, sum, job.in, job.in, first, job.capacity, size, job.capacity);
    free(dst);
    free(src);
    return 0;
}
