// Auditoría sobre los objetos de Core y su registro real. Los resultados
// esperados provienen de las ofertas del adaptador, con sus dos canales.
#include "variable_audit.h"
#include "declaration_vectors.h"

namespace {
struct Trace {
    aether_doc_t doc = nullptr;
    aether_style_runtime_t engine = nullptr;
    Audit audit;
    Trace() {
        Text html, attr;
        int count;
        verify(bool(std::cin >> html >> attr >> count), "escenario");
        verify(aether_doc_create(&doc) == AETHER_OK &&
               aether_doc_parse_html(doc, decode(html).c_str()) == AETHER_OK, "documento");
        audit.nodes = {aether_doc_get_element_by_id(doc, "p"), aether_doc_get_element_by_id(doc, "c")};
        audit.markers = {"--audit-p", "--audit-c"};
        verify(audit.nodes[0] && audit.nodes[1], "elementos de auditoría");
        if (attr != "-")
            verify(aether_element_set_attribute(audit.nodes[0], "style", decode(attr).c_str()) == AETHER_OK,
                   "atributo de auditoría");
        aether_style_runtime_options_t options{};
        options.max_variable_depth = 32;
        options.max_variable_expansion_length = 65536;
        aether_style_environment_t env{500, 600, 1, 16, 0, 0, 0};
        verify(aether_style_runtime_create(&options, &env, nullptr, nullptr, &engine) == AETHER_OK, "crear motor");
        for (int i = 0; i < count; ++i) {
            Text css;
            int layer;
            int64_t handle;
            verify(bool(std::cin >> layer >> css) && aether_style_runtime_add_stylesheet(engine,
                    decode(css).c_str(), layer, "audit.css", &handle, nullptr) == AETHER_OK, "hoja de auditoría");
        }
    }
    ~Trace() {
        style_runtime_set_value_audit(engine, nullptr);
        aether_style_runtime_destroy(engine);
        aether_doc_destroy(doc);
    }
    void inspect(int step, int state) {
        aether_element_set_state(audit.nodes[0], state);
        auto root = aether_doc_get_body(doc);
        if (step) {
            aether_style_environment_t env{800, 600, 1, 16, 0, 0, 0};
            aether_style_update_t* updates = nullptr;
            int n = aether_style_runtime_set_environment(engine, &env, root, &updates);
            verify(n >= 0, "cambio de entorno");
            aether_style_updates_free(updates, n);
            aether_style_runtime_clear_cache(engine);
        }
        style_value_audit_s observer{nullptr, &audit, on_scope, on_value};
        style_runtime_set_value_audit(engine, &observer);
        aether_style_update_t* updates = nullptr;
        auto n = aether_style_runtime_resolve_subtree(engine, root, &updates);
        style_runtime_set_value_audit(engine, nullptr);
        verify(n >= 0, "resolver");
        aether_style_updates_free(updates, n);
        verify(!audit.unexpected && audit.other_scopes == 1, "ámbito ajeno");
        audit.other_scopes = 0;
    }
    void compare(int step, int node) {
        int current, state, count;
        verify(bool(std::cin >> current >> state >> count) && current == 2*step+node, "orden de nodos");
        if (!node) inspect(step, state);
        Values expected;
        for (int i = 0; i < count; ++i) {
            Text name, value;
            int status;
            verify(bool(std::cin >> name >> status >> value), "terminal");
            expected.emplace(decode(name), std::pair{Status(status), decode(value)});
        }
        verify(audit.scopes[node].size() == 1 && audit.scopes[node][0] == expected, "terminales normales");
        std::vector<Event> events;
        for (int i : {0, 1}) {
            Text destination, source, result;
            verify(bool(std::cin >> destination >> source >> result), "sustitución");
            verify(destination == (i ? "backdrop-filter" : "width"), "destino de evento");
            events.emplace_back(destination, decode(source), result == "-" ? std::nullopt :
                                std::optional<Text>(decode(result)));
        }
        std::sort(events.begin(), events.end());
        std::sort(audit.events[node].begin(), audit.events[node].end());
        verify(audit.events[node] == events, "eventos de valor");
        audit.scopes[node].clear();
        audit.events[node].clear();
    }
};

void diagnostic(const char* code, const char*, const char*, const char*, void* data) {
    static_cast<std::vector<Text>*>(data)->emplace_back(code);
}

void budgets() {
    Text body = "opacity:.9;margin:9px;font-size:99px;" + Text(129, ' ');
    Text sheet = ".a{" + body + "}";
    verify(body.size() == 166 && sheet.size() == 170, "muestra de límite");
    for (bool limit : {false, true}) {
        style_source_budget_s budget{}, attr{};
        if (limit) budget.source_bytes_limit = attr.source_bytes_limit = 128;
        std::vector<Text> messages, extra;
        std::vector<compiled_rule_s> rules(1);
        rules[0].rule_id = 77;
        int32_t next = 2;
        auto status = style_source_compile(sheet.c_str(), 3, 2, rules, next, diagnostic, &messages, nullptr, &budget);
        compiled_rule_s values;
        values.declarations.resize(1);
        values.declarations[0].property_id = 77;
        values.custom_declarations.push_back({"--kept", "before"});
        values.shorthand_declarations.push_back({"margin", "before"});
        const auto p = values.declarations;
        const auto c = values.custom_declarations;
        const auto s = values.shorthand_declarations;
        auto code = style_source_compile_inline(body.c_str(), values.declarations, values.custom_declarations,
            values.shorthand_declarations, diagnostic, &extra, nullptr, nullptr, &attr);
        if (limit) {
            verify(status == -2 && code == -2 && messages == Names{"AETHER-CSS-LIMIT"} && extra == messages,
                   "rechazos reales");
            verify(next == 2 && rules.size() == 1 && rules[0].rule_id == 77, "hoja rechazada");
            for (const auto& b : {budget, attr})
                verify(!b.source_bytes && !b.declarations && !b.rules && !b.compiled_rules &&
                       !b.expanded_declarations && !b.compiled_bytes && b.source_bytes_limit == 128,
                       "presupuesto intacto");
            same(values.declarations, p);
            same(values.custom_declarations, c);
            same(values.shorthand_declarations, s);
        } else {
            verify(status == AETHER_OK && code == AETHER_OK && messages.empty() && extra.empty() &&
                   next == 3 && rules.size() == 2 && rules[0].rule_id == 77 && rules[1].rule_id == 2 &&
                   budget.source_bytes == 170 && attr.source_bytes == 166 && values.declarations.size() == 6,
                   "admisión predeterminada");
        }
    }
    std::cout << "PASS presupuestos 170 y 166 bytes, 1 regla y 6 propiedades, 2 rechazos con 128\n";
}
} // namespace

int main() {
    Text name;
    try {
        int count = 0;
        while (std::cin >> name) {
            verify(name == "audit-" + std::to_string(count), "id");
            Trace trace;
            for (int step : {0, 1})
                for (int node : {0, 1}) trace.compare(step, node);
            if (count == 0) budgets();
            ++count;
        }
        verify(std::cin.eof() && count == 16, "total de escenarios");
        std::cout << "PASS 16 escenarios, 64 ámbitos, 128 valores, 64 backdrop distintos\n";
    } catch (const std::exception& error) {
        std::cerr << name << ": " << error.what() << '\n';
        return 1;
    }
}
