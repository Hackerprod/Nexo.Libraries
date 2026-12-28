// RSS máximo del hijo (KiB en Linux). El padre queda fuera del intervalo del comparador.
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    pid_t pid = fork();
    if (pid < 0) return 2;
    if (pid == 0) {
        execv(argv[1], argv + 1);
        _exit(127);
    }
    int status;
    struct rusage usage;
    if (wait4(pid, &status, 0, &usage) < 0 || !WIFEXITED(status)) return 2;
    fprintf(stderr, "rss=%ld\n", usage.ru_maxrss);
    return WEXITSTATUS(status);
}
