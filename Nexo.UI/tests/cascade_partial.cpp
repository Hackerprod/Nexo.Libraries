// Misma unidad privada y mismos objetos del objetivo original.
// source_and_inline_rejection y reentrant_source_failure dependen de
// un límite simulado que source_charge_bytes no consulta en esta revisión.
#define main original_runtime_main
#include "test_stylesheet_source_order_runtime.cpp"
#undef main

int main() {
    counter_transaction();
    handle_transaction();
    if (checks != 78) return 2;
    reentrant_metadata_and_cache();
    reentrant_capacity_abort(false);
    reentrant_capacity_abort(true);
    reentrant_last_id();
    reentrant_handle_failure();
    diagnostic_payload_ownership();
    null_and_passive_counters();
    std::printf("Subconjunto privado %d comprobaciones\n", checks);
    if (checks != 225) return 4;
    {
        fixture f;
        f.add(".p{font-size:18px}.a{opacity:.4}");
        f.resolve();
        const std::string sheet = ".a{opacity:.9;margin:9px;font-size:99px;" + std::string(129, ' ') + "}";
        int64_t handle = -1;
        int32_t n = -1;
        if (sheet.size() != 170 || aether_style_runtime_add_stylesheet(f.runtime, sheet.c_str(), 2, nullptr,
            &handle, &n) != AETHER_OK || handle != 2 || n != 1) return 3;
        std::puts("Séptimo reject tras 78 comprobaciones, 170 bytes admitidos, hoja 2");
    }
    return 0;
}
