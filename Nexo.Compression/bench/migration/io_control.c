// Control de RSS sin códec. Mismos bytes de E/S y tamaños de entrega,
// dos búferes tocados, temporal y publicación. El contenido de salida es cero.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>

int main(int argc, char **argv) {
    assert(argc >= 5);
    const int once = atoi(argv[1]);
    const size_t in = strtoul(argv[2], NULL, 10), out = strtoul(argv[3], NULL, 10);
    const char *part = "output.part";
    assert(access("output", F_OK) && access(part, F_OK));
    int fd = open(part, O_CREAT | O_EXCL | O_WRONLY, 0600);
    assert(fd >= 0);
    if (!once) assert(!close(fd));
    int src = open("input", O_RDONLY);
    assert(src >= 0);
    char *buffer = malloc(65536), *zeros = malloc(65536);
    assert(buffer && zeros);
    memset(buffer, 1, 65536);
    memset(zeros, 0, 65536);
    size_t consumed = 0, produced = 0;
    for (int i = 4; i < argc; i++) {
        char op = argv[i][0];
        ssize_t size = atol(argv[i] + 1);
        assert(size >= 0 && size <= 65536);
        if (op == 'r') {
            assert(read(src, buffer, 65536) == size);
            consumed += size;
        } else {
            assert(op == 'w' && size);
            if (!once) fd = open(part, O_APPEND | O_WRONLY);
            assert(fd >= 0 && write(fd, zeros, size) == size);
            if (!once) assert(!close(fd));
            produced += size;
        }
    }
    assert(in == consumed && out == produced);
    assert(!close(src));
    if (once) assert(!close(fd));
    assert(!rename(part, "output"));
    free(buffer);
    free(zeros);
    printf("%zu %zu\n", consumed, produced);
    return 0;
}
