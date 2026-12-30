// Control POSIX sin códec. Reproduce solo la E/S de P con dos políticas de apertura.
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

enum { CHUNK = 65536, BYTES = 16 * CHUNK + 1024, SOURCE = 7039 };
static unsigned char payload[BYTES], src[CHUNK];

static int checked(const char *path, int mode) {
    struct stat state;
    int found = stat(path, &state);
    assert((found == 0 && S_ISREG(state.st_mode)) || (found == -1 && errno == ENOENT));
    int fd = open(path, mode | O_CLOEXEC, 0666);
    assert(fd >= 0);
    return fd;
}

int main(int argc, char **argv) {
    assert(argc == 3);
    int single = !strcmp(argv[1], "W");
    assert(single || !strcmp(argv[1], "V"));
    int repetitions = atoi(argv[2]);
    assert(repetitions == 1 || repetitions == 100);
    int plain = open("payload", O_RDONLY | O_CLOEXEC);
    assert(plain >= 0 && read(plain, payload, BYTES) == BYTES);
    assert(close(plain) == 0);
    for (int i = 0; i < repetitions; i++) {
        int dst = checked("output", O_WRONLY | O_CREAT | O_TRUNC);
        if (!single) assert(close(dst) == 0);
        int input = checked("input", O_RDONLY);
        assert(read(input, src, CHUNK) == SOURCE);
        for (size_t off = 0; off < BYTES; off += CHUNK) {
            size_t n = BYTES - off < CHUNK ? BYTES - off : CHUNK;
            if (!single) dst = checked("output", O_WRONLY | O_CREAT | O_APPEND);
            assert(write(dst, payload + off, n) == (ssize_t)n);
            if (!single) assert(close(dst) == 0);
        }
        assert(read(input, src, CHUNK) == 0);
        assert(close(input) == 0);
        if (single) assert(close(dst) == 0);
    }
    printf("%d %d %d %d\n", repetitions, SOURCE, BYTES, single ? 2 : 19);
    return 0;
}
