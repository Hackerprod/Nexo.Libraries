// Lanzador Linux de desarrollo. En un fork directo desde el generador,
// ru_maxrss del hijo puede incluir la marca de agua del proceso Python.
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    pid_t child = fork();
    if (child == -1) { perror("fork"); return 2; }
    if (child == 0) {
        execvp(argv[1], argv + 1);
        perror("execvp");
        _exit(2);
    }
    struct rusage usage;
    int status;
    while (wait4(child, &status, 0, &usage) == -1) {
        if (errno == EINTR) continue;
        perror("wait4");
        return 2;
    }
    fprintf(stderr, "RSS_KiB %ld\n", usage.ru_maxrss);
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
