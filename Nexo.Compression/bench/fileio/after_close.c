// Solo para el hijo de una prueba en una carpeta desechable.
// Al volver de un cierre real del temporal simula cambios posteriores al cierre.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

int close(int fd) {
    char from[64], to[4096];
    snprintf(from, sizeof from, "/proc/self/fd/%d", fd);
    ssize_t n = readlink(from, to, sizeof to - 1);
    int status = (int)syscall(SYS_close, fd);
    to[n > 0 ? n : 0] = 0;
    const char *path = getenv("TEST_OUTPUT");
    if (!path || strcmp(to, path) || status) return status;
    const char *action = getenv("TEST_AFTER");
    if (!action) _exit(222);
    if (!strcmp(action, "shorten")) {
        if (truncate(path, 0)) _exit(223);
    } else if (!strcmp(action, "lose")) {
        if (unlink(path)) _exit(224);
    } else if (!strcmp(action, "occupy")) {
        int out = open(getenv("TEST_DESTINATION"), O_WRONLY | O_CREAT | O_EXCL, 0600);
        if (out < 0 || write(out, "PRI", 3) != 3 || syscall(SYS_close, out)) _exit(225);
    } else _exit(226);
    if (write(2, "after close\n", 12) != 12) _exit(227);
    return 0;
}
