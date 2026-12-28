// El observador usa los mismos objetos de aether_core que la biblioteca de
// la prueba. Su símbolo no tiene por qué estar exportado en el .so.
#include "variable_audit.h"

namespace {
compiled_rule_s compile(const Text& body, bool inlined) {
    compiled_rule_s rule;
    if (inlined) {
        verify(style_source_compile_inline(body.c_str(), rule.declarations, rule.custom_declarations,
               rule.shorthand_declarations, nullptr, nullptr) == AETHER_OK, "compilar atributo");
        return rule;
    }
    std::vector<compiled_rule_s> rules;
    int32_t next = 1;
    const Text sheet = "#target{" + body + "}";
    verify(style_source_compile(sheet.c_str(), 1, 2, rules, next, nullptr, nullptr) == AETHER_OK &&
           rules.size() == 1, "compilar hoja");
    return std::move(rules.front());
}

struct Runtime {
    aether_doc_t doc{};
    aether_style_runtime_t engine{};
    Runtime() {
        verify(aether_doc_create(&doc) == AETHER_OK, "documento");
        verify(aether_doc_parse_html(doc, "<body><div id='p'><div id='c'></div></div></body>") == AETHER_OK,
               "árbol de prueba");
        aether_style_runtime_options_t options{};
        options.max_variable_depth = 32;
        options.max_variable_expansion_length = 65536;
        aether_style_environment_t env{400, 200, 1, 16, 0, 0, 0};
        verify(aether_style_runtime_create(&options, &env, nullptr, nullptr, &engine) == AETHER_OK, "motor");
    }
    ~Runtime() {
        aether_style_runtime_destroy(engine);
        aether_doc_destroy(doc);
    }
    void inspect(Audit& audit) {
        style_value_audit_s hook{nullptr, &audit, on_scope, on_value};
        style_runtime_set_value_audit(engine, &hook);
        aether_style_update_t* updates = nullptr;
        auto count = aether_style_runtime_resolve_subtree(engine, aether_doc_get_body(doc), &updates);
        style_runtime_set_value_audit(engine, nullptr);
        verify(count >= 0, "resolver subárbol");
        aether_style_updates_free(updates, count);
    }
};

size_t inspect(const Text& name, size_t& backdrops, size_t& differing) {
    Runtime runtime;
    Audit audit;
    Text sheet;
    std::array<compiled_rule_s, 2> rules;
    std::array<size_t, 2> counts{};
    for (int i : {0, 1}) {
        Text mode, hex;
        verify(bool(std::cin >> mode >> hex >> audit.markers[i] >> counts[i]), "entrada del observador");
        const Text body = decode(hex);
        const char* id = i == 0 ? "p" : "c";
        audit.nodes[i] = aether_doc_get_element_by_id(runtime.doc, id);
        verify(audit.nodes[i] && (mode == "D" || mode == "I"), "elemento del caso");
        if (mode == "I") {
            verify(aether_element_set_attribute(audit.nodes[i], "style", body.c_str()) == AETHER_OK,
                   "establecer atributo");
        } else {
            sheet += Text("#") + id + "{" + body + "}";
        }
        rules[i] = compile(body, mode == "I");
    }
    if (!sheet.empty()) {
        int64_t handle{};
        verify(aether_style_runtime_add_stylesheet(runtime.engine, sheet.c_str(), 2, "audit.css",
               &handle, nullptr) == AETHER_OK, "añadir hoja");
    }
    runtime.inspect(audit);
    verify(!audit.unexpected && audit.other_scopes == (sheet.empty() ? 7 : 1),
           "ámbitos sin marca vacíos en la traza original");
    Version scope;
    auto* registry = style_property_registry_get_global();
    for (int i : {0, 1}) {
        const auto& rule = rules[i];
        Names keys;
        auto sources = classify(rule.custom_declarations, keys);
        for (int ch : {0, 1}) scope[ch] = compute(scope[ch], sources[ch]);
        verify(audit.scopes[i].size() == 1 && audit.scopes[i][0] == capture(scope[0].frozen.get()),
               "terminales normales");
        std::vector<Event> expected;
        auto add_event = [&](const Text& destination, const Text& source) {
            bool backdrop = destination == "backdrop-filter";
            auto result = resolve(scope[backdrop], source);
            if (backdrop) {
                ++backdrops;
                differing += result.value != resolve(scope[0], source).value;
            }
            expected.emplace_back(destination, source, result.status == Status::valid ?
                                  std::optional<Text>(result.value) : std::nullopt);
        };
        for (const auto& p : rule.declarations)
            if (p.value.mode == compiled_value_mode::deferred)
                add_event(registry->definitions.at(p.property_id).name, p.value.deferred_source);
        for (const auto& p : rule.shorthand_declarations) add_event(p.name, p.source);
        std::sort(expected.begin(), expected.end());
        std::sort(audit.events[i].begin(), audit.events[i].end());
        verify(expected.size() == counts[i] && audit.events[i] == expected, "eventos de valor no coincidentes");
    }
    verify(counts[1] > 0, "hijo sin eventos");
    std::cout << name << " ámbitos=2 valores=" << counts[0] << '+' << counts[1] << '\n';
    return counts[0] + counts[1];
}
} // namespace

int main() {
    Text name;
    try {
        size_t cases = 0, events = 0, backdrops = 0, differing = 0;
        while (std::cin >> name) {
            verify(name == "audit-" + std::to_string(cases), "orden de escenarios");
            events += inspect(name, backdrops, differing);
            ++cases;
        }
        verify(std::cin.eof() && cases == 14 && backdrops == 5 && differing == 4, "totales de auditoría");
        std::cout << "PASS auditoría " << cases << " casos, " << cases * 2 << " ámbitos, " << events
                  << " valores, " << backdrops << " backdrop, " << differing << " distintos\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << name << " " << e.what() << '\n';
        return 1;
    }
}
