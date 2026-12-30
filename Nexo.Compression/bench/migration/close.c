// Adaptado del control de cierre real de compilador/tests/salida.rs en 07ac8865.
// Se limita al descriptor de la ruta exacta de este hijo y al ordinal pedido.
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

int close(int fd) {
    static unsigned count;
    char from[64], to[4096];
    snprintf(from, sizeof from, "/proc/self/fd/%d", fd);
    ssize_t n = readlink(from, to, sizeof to - 1);
    int status = (int)syscall(SYS_close, fd);
    to[n > 0 ? n : 0] = 0;
    const char *path = getenv("TEST_OUTPUT");
    if (!path || strcmp(to, path) || status) return status;
    ++count;
    (void)!write(2, "close ok\n", 9);
    if (count != strtoul(getenv("TEST_ORDINAL"), NULL, 10)) return status;
    (void)!write(2, "EIO\n", 4);
    errno = EIO;
    return -1;
}
