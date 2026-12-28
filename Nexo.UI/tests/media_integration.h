#pragma once
#include "media_catalog.h"
#include "media_condition_allocation_scope.h"
#include "variable_original.h"
#include "declaration_bridge.h"
#include "style_property_registry_internal.h"

static style_property_registry_s registry;
style_property_registry_s* style_property_registry_get_global() { return &registry; }

namespace media_test {
using NodePtr = media_condition_s*;
struct Diagnostic { Text code, property, value, message; };
using Diagnostics = std::vector<Diagnostic>;

void capture(const char* code, const char* name, const char* value, const char* message, void* data) {
    static_cast<Diagnostics*>(data)->push_back({code, name, value, message});
}

// El compilador entrega las raíces compartidas al llamador en caso de éxito.
struct Sheet {
    int32_t next = 1;
    std::vector<compiled_rule_s> rules;
    Diagnostics diagnostics;

    aether_status_t append(const Text& source) {
        diagnostics.clear();
        return style_source_compile(source.c_str(), 3, 2, rules, next, capture, &diagnostics);
    }
    void compile(const Text& source, size_t n) {
        require(append(source) == AETHER_OK && rules.size() == n && next == int(n)+1, "hoja");
        for (const auto& d : diagnostics)
            require(!d.code.starts_with("AUIMED"), "el callback de hoja recibió AUIMED");
        for (int i = 0; i < int(n); ++i) require(rules[i].rule_id == i+1, "orden");
    }
    ~Sheet() {
        for (auto* node : media_condition_allocation_scope_s::reachable_from(rules)) delete node;
    }
};

void check_sheets() {
    for (auto name : {"width", "height", "display", "background", "background-color", "flex-basis"}) {
        registry.register_property(name, false, 0, "0",
            [](const char* text, Text& value) { value = text; return true; },
            [](aether_computed_style_t*, const Text&) {});
    }
    registry.seal();
    Sheet sheet;
    sheet.compile("@media(min-width:1px){.a,.b{width:1px}@media(max-width:600px){.c{width:2px}}"
                  ".d{width:3px}}@media screen and{.e{width:4px}}@media(width:bad){.f{width:5px}}", 6);
    Env env{800, 600, 1, 16, 0, 0, 0};
    const int values[] = {1, 1, 2, 3, 4, 5};
    for (int i = 0; i < 6; ++i) {
        const auto& rule = sheet.rules[i];
        require(rule.declarations.at(0).value.typed_value == std::to_string(values[i])+"px" &&
                media_condition_matches(rule.condition, &env) == (i == 0 || i == 1 || i == 3), "hermanos");
    }
    media_condition_allocation_scope_s scope;
    Diagnostics messages;
    for (auto s : {"screen and", "(width:bad)"}) media_condition_parse(s, capture, &messages, 0, &scope);
    require(messages.size() == 2 && messages[0].code == "AUIMED006" &&
            messages[1].code == "AUIMED003", "callback directo");
    auto nested = [](int depth) {
        return repeat("@media(min-width:1px){", depth) + ".x{height:2px}" + Text(depth, '}');
    };
    Sheet boundary;
    boundary.compile(nested(32), 1);
    auto* first = boundary.rules[0].condition;
    require(media_condition_matches(first, &env), "32 antecesores");
    require(boundary.append(nested(33)) == AETHER_ERROR_INVALID_STATE && boundary.next == 2 &&
            boundary.rules.size() == 1 && boundary.rules.front().condition == first &&
            boundary.rules.front().rule_id == 1 && boundary.rules.front().declarations.at(0).value.typed_value == "2px" &&
            media_condition_matches(first, &env) && boundary.diagnostics.size() == 1 &&
            boundary.diagnostics[0].code == "AETHER-CSS-LIMIT" &&
            boundary.diagnostics[0].message == "Conditional nesting exceeds 32.", "33 antecesores");
}

void fixture(const Catalog& c, const std::vector<NodePtr>& nodes) {
    AuthorDocument doc;
    doc.parse(c.html);
    Text css;
    for (const auto& r : c.rules) css += r.line + "\n";
    Sheet sheet;
    sheet.compile(css, c.rules.size());
    for (size_t i = 0; i < c.rules.size(); ++i) {
        const auto& r = c.rules[i];
        const auto& compiled = sheet.rules[i];
        std::vector<compiled_selector_s> selectors;
        bool discarded = false;
        require(selector_parse_rule_prelude(r.selector.c_str(), selectors, &discarded) &&
                !discarded && selectors.size() == 1, "selector");
        std::vector<Node> stack{doc.doc};
        Text hits;
        int count = 0;
        while (!stack.empty()) {
            auto node = stack.back();
            stack.pop_back();
            bool hit = selector_match(selectors.front(), node);
            require(hit == selector_match(compiled.selector, node), "proyección de anfitriones");
            if (hit) {
                hits += " " + std::to_string(style(node));
                ++count;
            }
            stack.insert(stack.end(), node->children.rbegin(), node->children.rend());
        }
        auto block = read_declarations(r.body);
        require(block.error.empty() && block.items.size() == compiled.declarations.size(), "declaraciones");
        std::cout << c.id << " R " << i << ' ' << r.root << ' ' << block.items.size() << ' ' << count << hits << '\n';
        for (size_t j = 0; j < block.items.size(); ++j) {
            const auto& item = block.items[j];
            const auto& d = compiled.declarations[j];
            auto* def = registry.try_get(item.name.c_str());
            require(def && def->id == d.property_id && d.value.typed_value == item.value, "valor de hoja");
            std::cout << c.id << " B " << i << ' ' << j << ' ' << encode(item.name) << ' ' << encode(item.value) << '\n';
        }
        for (size_t e = 0; e < c.env.size(); ++e) {
            bool active = media_condition_matches(compiled.condition, &c.env[e]);
            require(active == media_condition_matches(nodes.at(r.root), &c.env[e]), "activación");
            std::cout << c.id << " A " << i << ' ' << e << ' ' << active << ' ' << (active ? count : 0)
                      << (active ? hits : "") << '\n';
        }
    }
}

void no_substitution(const Catalog& c, const std::vector<NodePtr>& nodes) {
    Sheet sheet;
    sheet.compile("#parent{--p:800px}@media(width:var(--p,800px)){.x{width:1px}}"
                  "@media not (width:var(--p,800px)){.y{width:2px}}", 3);
    original::Names names;
    auto src = original::classify(sheet.rules.front().custom_declarations, names);
    auto scope = original::compute({}, src[0]);
    require(original::lookup(scope, "--p", true).value().value == "800px", "ámbito de control");
    for (int i = 0; i < 2; ++i) {
        bool active = media_condition_matches(sheet.rules[i+1].condition, &c.env.front());
        require(!active && !media_condition_matches(nodes.at(i), &c.env.front()), "sustitución en medios");
        std::cout << c.id << " A " << i << " 0 " << active << " 0\n";
    }
}

void print_result(const Text& tag, const std::optional<original::Result>& result) {
    std::cout << tag;
    if (!result) {
        std::cout << " 0 - _ -\n";
        return;
    }
    char code = result->status == original::Status::valid ? 'V' :
                result->status == original::Status::invalid ? 'I' : 'W';
    std::cout << " 1 " << code << ' ' << encode(result->value) << ' ' << result->left << '\n';
}

void inheritance(const Catalog& c, NodePtr node) {
    const Text blocks[] = {"--p:A/**/B", "--p:", "--p:initial", "--p:A/**/B"};
    int index = c.mode[1] - '1';
    Sheet sheet;
    sheet.compile("@media (min-width:700px){#parent{" + blocks[index] + "}}", 1);
    AuthorDocument doc;
    doc.parse("<div id='parent'><span id='child'></span></div>");
    const auto& rule = sheet.rules.front();
    require(selector_match(rule.selector, aether_doc_get_element_by_id(doc.doc, "parent")) &&
            !selector_match(rule.selector, aether_doc_get_element_by_id(doc.doc, "child")), "selector del padre");
    auto child = compile_direct("--p:inherit;--alias:var(--p,7px)", registry);
    original::Names pn, cn;
    auto parent_source = original::classify(rule.custom_declarations, pn);
    auto child_source = original::classify(child.custom_declarations, cn);
    original::Limits limits;
    if (index == 3) limits.work = 0;
    original::Scope empty;
    original::SourceMap absent;
    original::Version parents[3], children[3];
    for (int step = 0; step < 4; ++step) {
        int version = step == 3 ? 1 : step;
        const auto& env = c.env.at(version);
        bool active = media_condition_matches(rule.condition, &env);
        require(active == media_condition_matches(node, &env), "condición del padre");
        for (int ch = 0; ch < 2; ++ch) {
            auto& p = parents[version][ch];
            auto& d = children[version][ch];
            auto& source = active ? parent_source[ch] : absent;
            if (step < 3) {
                p = original::compute(empty, source, limits);
                d = original::compute(p, child_source[ch]);
            }
            const Text tag = std::to_string(step) + " " + std::to_string(version) + (ch ? " B " : " N ");
            std::cout << c.id << " V " << tag << active << ' ' << p.computed->local.size()
                      << ' ' << d.computed->local.size() << '\n';
            const Text key = c.id + " I " + tag;
            print_result(key+"pr", original::root(empty, source, "--p", limits));
            print_result(key+"pl", original::lookup(p, "--p", true));
            print_result(key+"pv", original::lookup(p, "--p", false));
            print_result(key+"cr", original::root(p, child_source[ch], "--p", {}));
            print_result(key+"cl", original::lookup(d, "--p", true));
            print_result(key+"cv", original::lookup(d, "--p", false));
            print_result(key+"ar", original::root(p, child_source[ch], "--alias", {}));
            print_result(key+"al", original::lookup(d, "--alias", true));
            print_result(key+"av", original::lookup(d, "--alias", false));
            print_result(key+"rp", original::resolve(d, "var(--p,7px)"));
            print_result(key+"ra", original::resolve(d, "var(--alias,3px)"));
        }
    }
}
}
