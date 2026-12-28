// Contrastar el punto de extracción con los tres caminos reales del compilador.
// El registro conserva los valores recibidos, sin evaluar las gramáticas CSS.
#include "declaration_bridge.h"
#include "style_property_registry_internal.h"
#include <cassert>
#include <cstdio>
#include <tuple>
#ifdef NDEBUG
#error Las pruebas del compilador requieren aserciones
#endif

static style_property_registry_s registry;
style_property_registry_s* style_property_registry_get_global() { return &registry; }

namespace {
auto key(const compiled_property_declaration_s& d) {
    return std::tie(d.property_id, d.important, d.declaration_order, d.value.mode,
                    d.value.typed_value, d.value.deferred_source, d.value.typography_source);
}
auto key(const custom_property_declaration_s& d) {
    return std::tie(d.name, d.important, d.declaration_order, d.source, d.original_source);
}
auto key(const compiled_shorthand_declaration_s& d) {
    return std::tie(d.name, d.important, d.declaration_order, d.source);
}
auto key(const compiled_content_declaration_s& d) {
    return std::tie(d.important, d.declaration_order, d.source);
}
template<class T>
void same(const std::vector<T>& a, const std::vector<T>& b) {
    assert(a.size() == b.size());
    for (size_t i = 0; i < a.size(); ++i) assert(key(a[i]) == key(b[i]));
}

compiled_rule_s compare(const std::string& body) {
    auto direct = compile_direct(body, registry);
    compiled_rule_s inlined;
    assert(style_source_compile_inline(body.c_str(), inlined.declarations, inlined.custom_declarations,
           inlined.shorthand_declarations, nullptr, nullptr) == AETHER_OK);
    std::vector<compiled_rule_s> rules;
    int32_t next = 1;
    const auto css = ".a{" + body + "}";
    assert(style_source_compile(css.c_str(), 7, 2, rules, next, nullptr, nullptr) == AETHER_OK);
    assert(rules.size() == 1 && next == 2 && rules[0].condition == media_condition_always());
    for (const auto* other : {&inlined, &rules[0]}) {
        same(direct.declarations, other->declarations);
        same(direct.custom_declarations, other->custom_declarations);
        same(direct.shorthand_declarations, other->shorthand_declarations);
    }
    same(direct.content_declarations, rules[0].content_declarations);
    return direct;
}

void orders() {
    const std::string body =
        "unknown:skip;bad;COLOR:One!important;--Mix:1/**/2 !important;content:'Hi'!important;"
        "color:var();box:var();box:var(--n)!important;backdrop-filter:x/**/y;"
        "-webkit-backdrop-filter:y/**/z!important;box:plain;--Empty:;color:Last";
    const auto read = read_declarations(body);
    assert(read.segments == 13 && read.malformed == 1 && read.items.size() == 12);
    assert(read.items[0].name == "unknown" && read.items[1].segment == 2);
    assert(read.items[2].original == "1/**/2" && read.items[3].name == "content");
    assert(read.items[4].variable && !read.items[4].valid && !read.items[5].valid);
    const auto d = compare(body);
    const auto& p = d.declarations;
    assert(p.size() == 7 && p[0].declaration_order == 0 && p[0].important && p[0].value.typed_value == "One");
    assert(p[1].declaration_order == 3 && p[1].value.mode == compiled_value_mode::deferred &&
           p[1].value.deferred_source == "var()");
    assert(p[2].declaration_order == 6 && !p[2].important && p[2].value.typed_value == "x/**/y");
    assert(p[3].declaration_order == 7 && p[3].important && p[3].value.typed_value == "y/**/z");
    assert(p[2].property_id == p[3].property_id &&
           p[3].property_id == registry.try_get("backdrop-filter")->id);
    assert(p[4].declaration_order == 8 && p[5].declaration_order == 8 &&
           p[4].property_id != p[5].property_id && p[4].value.typed_value == "plain");
    assert(p[6].declaration_order == 10 && p[6].value.typed_value == "Last");
    const auto& c = d.custom_declarations;
    assert(c.size() == 2 && c[0].name == "--Mix" && c[0].important && c[0].declaration_order == 1);
    assert(c[0].source == "1    2" && c[0].original_source == "1/**/2");
    assert(c[1].name == "--Empty" && c[1].declaration_order == 9 && c[1].source.empty());
    const auto& content = d.content_declarations;
    assert(content.size() == 1 && content[0].source == "'Hi'" && content[0].important &&
           content[0].declaration_order == 2);
    const auto& pending = d.shorthand_declarations;
    assert(pending.size() == 1 && pending[0].name == "box" && pending[0].source == "var(--n)" &&
           pending[0].important && pending[0].declaration_order == 5);
}

void trimming() {
    const std::string body = "\\ color:abc\\ ;color:a\\41\t;color:b\\41\r\n;color:c\\41\f;--Name:var()";
    const auto read = read_declarations(body);
    assert(read.items.size() == 5 && read.items[0].name == " color" && read.items[0].value == "abc\\ ");
    assert(read.items[1].value == "a\\41\t" && read.items[2].value == "b\\41\r\n" &&
           read.items[3].value == "c\\41\f");
    const auto d = compare(body);
    const auto& p = d.declarations;
    assert(p.size() == 4 && p[0].value.typed_value == "abc\\" && p[1].value.typed_value == "a\\41");
    assert(p[2].value.typed_value == "b\\41" && p[3].value.typed_value == "c\\41\f");
    assert(d.custom_declarations.size() == 1 && d.custom_declarations[0].source == "var()");
}

void rollback(bool bytes) {
    const std::string body = "color:x;--x:v;box:var(--x)";
    style_source_budget_s budget;
    if (bytes) budget.source_bytes_limit = body.size() - 1;
    else budget.declarations_limit = 2;
    compiled_rule_s seed;
    seed.declarations.resize(1);
    seed.declarations.front().property_id = -47;
    seed.custom_declarations.push_back({"--kept", "old"});
    seed.shorthand_declarations.push_back({"kept", "old"});
    compiled_rule_s before;
    before.declarations = seed.declarations;
    before.custom_declarations = seed.custom_declarations;
    before.shorthand_declarations = seed.shorthand_declarations;
    assert(style_source_compile_inline(body.c_str(), seed.declarations, seed.custom_declarations,
           seed.shorthand_declarations, nullptr, nullptr, nullptr, nullptr, &budget) == AETHER_ERROR_INVALID_STATE);
    same(before.declarations, seed.declarations);
    same(before.custom_declarations, seed.custom_declarations);
    same(before.shorthand_declarations, seed.shorthand_declarations);
    assert(budget.source_bytes == 0 && budget.declarations == 0);
    int32_t next = 29;
    std::vector<compiled_rule_s> rules;
    rules.push_back(std::move(seed));
    assert(style_source_compile((".a{" + body + "}").c_str(), 7, 2, rules, next, nullptr, nullptr,
           nullptr, &budget) == AETHER_ERROR_INVALID_STATE);
    assert(next == 29 && rules.size() == 1 && budget.source_bytes == 0 && budget.declarations == 0);
    same(before.declarations, rules.front().declarations);
    same(before.custom_declarations, rules.front().custom_declarations);
    same(before.shorthand_declarations, rules.front().shorthand_declarations);
}
}

int main() {
    for (const char* name : {"color", "top", "left", "backdrop-filter", "-webkit-backdrop-filter"}) {
        registry.register_property(name, false, 0, "0",
            [](const char* source, std::string& value) { value = source; return true; },
            [](aether_computed_style_t*, const std::string&) {});
    }
    registry.register_shorthand("box", [](const char* value, style_shorthand_writer_s& writer) {
        writer.set("top", value);
        writer.set("left", value);
        return true;
    }, {"top", "left"});
    registry.seal();
    assert(registry.try_get_shorthand("box")->target_ids.size() == 2);
    orders();
    trimming();
    rollback(true);
    rollback(false);
    std::puts("PASS compile_declarations, inline, hoja y límites atómicos");
}
