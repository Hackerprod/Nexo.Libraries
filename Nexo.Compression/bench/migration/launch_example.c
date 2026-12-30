// El mismo wait4 del lanzador histórico. El reloj abarca un único hijo,
// no la validación del archivo, ni la carga del lanzador ni la limpieza.
#define main launch_history_main
#include "launch.c"
#undef main

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    int64_t start = ticks();
    long rss = child(argv + 1, 0);
    int64_t elapsed = ticks() - start;
    printf("%" PRId64 " %ld\n", elapsed, rss);
    return 0;
}
