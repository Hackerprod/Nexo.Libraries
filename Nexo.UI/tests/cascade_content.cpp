// Solo ABI pública. El nodo generado ya contiene texto sin comillas.
#define main original_public_main
#include "test_stylesheet_source_order.cpp"
#undef main

int main() {
    for (std::string destination : {"before", "after"}) {
        for (int mode : {0, 1, 2, 3}) {
            Fixture f;
            auto selector = ".a::" + destination;
            f.sheet(".never{opacity:.1}" + selector + "{content:'old'" +
                    (mode == 1 || mode == 3 ? "!important" : "") + ";opacity:.4}");
            auto id = f.sheet(selector + "{--word:'new';content:" + (mode == 2 ? "var(--word)" : "'new'") +
                              (mode == 1 ? "!important" : "") + ";opacity:.8}");
            f.resolve();
            require(f.pseudos.size() == 1 && f.pseudos[0].text == (mode == 3 ? "old" : "new"),
                    "texto generado");
            require(aether_node_get_child_count(f.target) == 1, "hijo real");
            f.remove(id);
            f.resolve();
            require(f.pseudos.size() == 1 && f.pseudos[0].text == "old", "texto tras baja");
            require(aether_node_get_child_count(f.target) == 1, "hijo tras baja");
        }
    }
    std::puts("PASS 16 textos públicos de before y after");
}
