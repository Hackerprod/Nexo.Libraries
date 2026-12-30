// Copia de diagnóstico. Contadores enteros por banco y por rama real de actualización.
#include <stdio.h>
#include <stdlib.h>
typedef unsigned long long m_u;
typedef struct {
    m_u productos, filas, rapidas, lentas, lecturas, consumos;
} m_cuentas;
static volatile m_cuentas m_b[2];
static unsigned m_j;
static void m_banco(long j, long r) {
    if (j < 0 || j > 1 || j != r % 2 || (m_u)r != m_b[0].productos + m_b[1].productos) abort();
    m_j = (unsigned)j;
}
static void m_componente(long i, long j) {
    if ((m_u)(i * 128 + j) != m_b[m_j].lecturas % 16384) abort();
    m_b[m_j].lecturas++;
}
static void m_resumen(void) {
    for (unsigned j = 0; j < 2; ++j) {
        volatile m_cuentas *b = &m_b[j];
        fprintf(stderr, "%u %llu %llu %llu %llu %llu %llu\n", j, b->productos, b->filas,
                b->rapidas, b->lentas, b->lecturas, b->consumos);
    }
}
