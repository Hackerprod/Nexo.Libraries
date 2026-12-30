/* Instrumentación para el C de diagnóstico de un solo hilo. Cuenta peticiones de Nexo,
   sin sumar redondeo, arenas libres, reservas del sistema ni cabeceras del asignador.
   Una redimensión sustituye la petición anterior al regresar de la llamada. */
static struct { void *p; size_t n; } requests[4096];
static size_t used_requests, outstanding, observed_peak, request_count;
static size_t call_peak, starting_bytes, max_extra, starting_count, starting_audit;
static size_t invocations, allocations, highest, within, largest, initiated;

static size_t request_slot(void *p) {
    for (size_t i = 0; i < used_requests; ++i)
        if (requests[i].p == p) return i;
    abort();
}
static void erase_request(size_t i) {
    outstanding -= requests[i].n;
    requests[i] = requests[--used_requests];
}
static void *note_request(void *p, size_t n) {
    if (!p) return p;
    if (used_requests == 4096) abort();
    requests[used_requests].p = p;
    requests[used_requests++].n = n;
    outstanding += n;
    ++request_count;
    if (outstanding > observed_peak) observed_peak = outstanding;
    if (within && outstanding > call_peak) call_peak = outstanding;
    if (within && n > largest) largest = n;
    return p;
}
static void *watch_get(size_t n) { return note_request(nx_get(n), n); }
static void *watch_zero(size_t n) { return note_request(nx_get_zero(n), n); }
static void *watch_more(void *old, size_t n) {
    int had = old != NULL;
    size_t i = had ? request_slot(old) : 0;
    void *p = nx_get_more(old, n);
    if (p && had) erase_request(i);
    return note_request(p, n);
}
static void watch_free(void *p) {
    if (p) erase_request(request_slot(p));
    nx_free(p);
}
#undef nx_get
#undef nx_get_zero
#undef nx_get_more
#undef nx_free
#define nx_get watch_get
#define nx_get_zero watch_zero
#define nx_get_more watch_more
#define nx_free watch_free
static void start_measurement(void) {
    if (within) abort();
    if (!invocations) initiated = outstanding;
    within = 1;
    starting_audit = nx_allocs;
    starting_count = request_count;
    starting_bytes = call_peak = outstanding;
}
static void finish_measurement(void) {
    if (!within || request_count - starting_count != nx_allocs - starting_audit) abort();
    within = 0;
    ++invocations;
    allocations += nx_allocs - starting_audit;
    if (call_peak - starting_bytes > max_extra) max_extra = call_peak - starting_bytes;
    if (call_peak > highest) highest = call_peak;
}
