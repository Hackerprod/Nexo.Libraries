// Lanzador mínimo para obtener el pico residente de cada proceso en Linux.
// El hijo nace aquí para que la memoria del intérprete Python que genera y
// comprueba las muestras no eleve artificialmente el pico previo a exec.
#include <chrono>
#include <cstdio>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    using clock = std::chrono::steady_clock;
    const auto start = clock::now();
    const auto pid = fork();
    if (pid < 0) return 1;
    if (pid == 0) {
        execl(argv[1], argv[1], "--variables", static_cast<char*>(nullptr));
        _exit(127);
    }
    int status = 0;
    rusage usage{};
    if (wait4(pid, &status, 0, &usage) != pid || !WIFEXITED(status) || WEXITSTATUS(status)) return 1;
    const std::chrono::duration<double, std::milli> elapsed = clock::now() - start;
    std::fprintf(stderr, "%.6f %ld\n", elapsed.count(), usage.ru_maxrss);
}
