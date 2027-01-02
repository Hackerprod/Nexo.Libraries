#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    char *end = NULL;
    uint64_t count = strtoull(argv[1], &end, 10);
    if (!end || *end) return 2;
    uint32_t hash = UINT32_C(2166136261);
    for (uint64_t i = 0; i < count; ++i)
        hash = (hash ^ UINT32_C(65)) * UINT32_C(16777619);
    printf("%" PRIu64 " %" PRIu32 "\n", count, hash);
    return 0;
}
