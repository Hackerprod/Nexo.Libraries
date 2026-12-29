/* Lanzador Linux de pruebas. Un fork pequeño mantiene el pico de RSS del generador
 * de vectores fuera de la medida. El hijo hereda las tres corrientes estándar. */
#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

static volatile sig_atomic_t child;
static volatile sig_atomic_t expired;

static void timeout_child(int sig) {
    (void)sig;
    expired = 1;
    if (child > 0) kill(child, SIGKILL);
}

static long number(const char *s, long lo, long hi) {
    char *end;
    errno = 0;
    long v = strtol(s, &end, 10);
    if (errno || !*s || *end || v < lo || v > hi) exit(125);
    return v;
}

static long long micros(struct timeval t) {
    return (long long)t.tv_sec * 1000000 + t.tv_usec;
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "uso: launch cpu segundos limite_KiB ejecutable [argumentos...]\n");
        return 125;
    }
    int cpu = (int)number(argv[1], -1, CPU_SETSIZE - 1);
    unsigned seconds = (unsigned)number(argv[2], 1, 3600);
    long kib = number(argv[3], 0, 1L << 30);
    struct sigaction action = {.sa_handler = timeout_child};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGALRM, &action, NULL)) return 125;
    pid_t pid = fork();
    if (pid < 0) return 125;
    if (pid == 0) {
        if (cpu >= 0) {
            cpu_set_t set;
            CPU_ZERO(&set);
            CPU_SET(cpu, &set);
            if (sched_setaffinity(0, sizeof(set), &set)) {
                perror("sched_setaffinity");
                _exit(125);
            }
        }
        if (kib) {
            struct rlimit limit = {(rlim_t)kib * 1024, (rlim_t)kib * 1024};
            if (setrlimit(RLIMIT_AS, &limit)) {
                perror("setrlimit");
                _exit(125);
            }
        }
        execv(argv[4], argv + 4);
        perror("execv");
        _exit(126);
    }
    child = pid;
    alarm(seconds);
    int status;
    struct rusage usage;
    pid_t waited;
    do {
        waited = wait4(pid, &status, 0, &usage);
    } while (waited < 0 && errno == EINTR);
    child = 0;
    alarm(0);
    if (waited != pid) return 125;
    int code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
    fprintf(stderr, "@usage %lld %lld %ld %d %d\n", micros(usage.ru_utime),
            micros(usage.ru_stime), usage.ru_maxrss, code, (int)expired);
    return expired ? 124 : code;
}
