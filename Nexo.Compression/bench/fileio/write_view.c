// Sonda externa, sin editar el C emitido. Comprueba de qué dirección lee write(2).
#define _GNU_SOURCE
#include <assert.h>
#include <stdint.h>
#include <unistd.h>

static uint8_t buffer[65536];
static int active, calls, direct, expected;

static ssize_t inspect_write(int fd, const void *ptr, size_t len) {
    if (active) {
        assert(fd > 2 && !calls && len == (size_t)expected);
        direct = ptr == buffer;
        ++calls;
    }
    return write(fd, ptr, len);
}

#define main nexo_main
#define write inspect_write
#include FILE_SOURCE
#undef write
#undef main

int main(void) {
    NX_START();
    nx_str file = nx_str_lit("output");
    nx_u8s bytes = {buffer, 65536, 65536};
    for (int i = 0; i < 65536; ++i) buffer[i] = i % 251;
    int sizes[] = {0, 1, 1024, 65535, 65536};
#ifdef SINGLE_OPEN
    nx_u64 start = nx_allocs;
    __auto_type opened = OPEN_WRITE(&file, 0);
    assert(opened.tag == 0);
    __auto_type writer = opened.u.v0.f0;
    printf("open %llu\n", (unsigned long long)(nx_allocs - start));
#endif
    for (unsigned i = 0; i < sizeof sizes / sizeof sizes[0]; ++i) {
        expected = sizes[i];
        direct = calls = 0;
        active = 1;
        nx_u64 prior = nx_allocs;
#ifdef SINGLE_OPEN
        if (expected) {
            nx_part view = {bytes.p, expected};
            __auto_type res = WRITER_WRITE(&writer, view);
            assert(res.tag == 0);
        }
#elif defined(EXAMPLE)
        __auto_type res = SAVE(&file, &bytes, expected);
        assert(res.tag == 0);
#else
        nx_t_Counts counts = {0};
        SAVE(&bytes, expected, &counts);
        assert(counts.f3 == (expected > 0));
        assert(counts.f4 == (expected && !direct));
        assert(counts.f5 == (direct ? 0 : expected));
#endif
        active = 0;
        assert(calls == (expected != 0));
        printf("%d %llu %d %d\n", expected, (unsigned long long)(nx_allocs - prior), calls, direct);
    }
#ifdef SINGLE_OPEN
    start = nx_allocs;
    __auto_type end = WRITER_FINISH(writer);
    assert(end.tag == 0);
    printf("finish %llu\n", (unsigned long long)(nx_allocs - start));
#endif
    NX_END();
    return 0;
}
