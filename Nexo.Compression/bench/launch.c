// Lanzador mínimo para esperar a un hijo nuevo sin transmitir la memoria
// residente del intérprete que organiza el banco. Linux proporciona KiB en wait4.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int64_t ticks(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) exit(2);
    return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

static long child(char **args, int files) {
    pid_t pid = fork();
    if (pid < 0) exit(2);
    if (!pid) {
        if (files) {
            int src = open("input", O_RDONLY);
            int dst = open("output", O_CREAT | O_TRUNC | O_WRONLY, 0600);
            if (src < 0 || dst < 0 || dup2(src, 0) < 0 || dup2(dst, 1) < 0) _exit(125);
            close(src); close(dst);
        }
        execvp(args[0], args);
        _exit(126);
    }
    int status;
    struct rusage usage;
    while (wait4(pid, &status, 0, &usage) < 0) if (errno != EINTR) exit(2);
    if (!WIFEXITED(status) || WEXITSTATUS(status)) {
        fprintf(stderr, "estado de %s = %d\n", args[0], status);
        exit(2);
    }
    return usage.ru_maxrss;
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "empty")) return 0;
    if (strcmp(argv[1], "gnu")) {
        long rss = child(argv + 1, 0);
        printf("%ld\n", rss);
        return 0;
    }
    if (argc != 5) return 2;
    char *gzip[] = {"gzip", atoi(argv[2]) ? "-nc" : "-dc", NULL};
    char *empty[] = {argv[0], "empty", NULL};
    int64_t target = strtoll(argv[3], NULL, 10);
    off_t size = strtoll(argv[4], NULL, 10);
    struct stat in, out;
    if (stat("input", &in)) return 2;
    int64_t elapsed = 0;
    long calls = 0, peak = 0;
    do {
        int64_t start = ticks();
        long rss = child(target < 0 ? empty : gzip, 1);
        elapsed += ticks() - start;
        if (rss > peak) peak = rss;
        if (stat("output", &out) || (target > 0 && out.st_size != size)) return 2;
        calls++;
    } while (elapsed < target);
    printf("%" PRId64 " %ld %ld %ld 2166136261 2 0 0 0\n%ld\n",
           elapsed, calls, (long)in.st_size, (long)out.st_size, peak);
    return 0;
}
