// Sonda externa sobre Save. La lista pertenece al llamante.
// Cada resultado cuenta todas las reservas del runtime, incluidas las de ruta.
#define main nexo_main
#include FILE_SOURCE
#undef main
#include <assert.h>

static uint8_t buffer[65536];
int main(void) {
    NX_START();
    nx_u8s bytes = {buffer, 65536, 65536};
    for (int i = 0; i < 65536; ++i) buffer[i] = i % 251;
    int sizes[] = {0, 1, 1024, 65535, 65536};
    for (unsigned i = 0; i < 5; ++i) {
        int n = sizes[i];
        nx_u64 start = nx_allocs;
#ifdef EXAMPLE
        nx_str path = nx_str_lit("output");
        __auto_type reply = SAVE(&path, &bytes, n);
        assert(reply.tag == 0);
#else
        nx_t_Counts counts = {0};
        SAVE(&bytes, n, &counts);
        assert(counts.f3 == (n > 0) && counts.f4 == (n > 0 && n < 65536));
        assert(counts.f5 == (n == 65536 ? 0 : n));
#endif
        printf("%d %llu\n", n, (unsigned long long)(nx_allocs - start));
    }
    NX_END();
    return 0;
}
