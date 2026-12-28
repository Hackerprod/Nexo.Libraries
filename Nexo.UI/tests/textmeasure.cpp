// Después de exec se crea el hijo que se quiere medir. Así el máximo
// residente anterior a exec del generador Python queda en el lanzador.
// Los datos de control van por un descriptor ajeno al consumidor.
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    const int channel = std::atoi(argv[1]);
    if (channel < 3) return 1;
    using clock = std::chrono::steady_clock;
    const auto start = clock::now();
    const pid_t pid = fork();
    if (pid < 0) return 1;
    if (pid == 0) {
        close(channel);
        execvp(argv[2], argv + 2);
        _exit(127);
    }
    if (dprintf(channel, "%ld\n", static_cast<long>(pid)) < 0) return 1;
    int status = 0;
    rusage usage{};
    pid_t reaped;
    do {
        reaped = wait4(pid, &status, 0, &usage);
    } while (reaped < 0 && errno == EINTR);
    if (reaped != pid) return 1;
    const auto wall = std::chrono::duration_cast<std::chrono::nanoseconds>(clock::now() - start).count();
    const auto cpu = (usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000000000LL
                   + (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) * 1000LL;
    if (dprintf(channel, "%ld %d %lld %lld %ld\n", static_cast<long>(pid), status,
                static_cast<long long>(wall), cpu, usage.ru_maxrss) < 0) return 1;
    return 0;
}
