#pragma once
// Puente de declaraciones y ofertas originales. La compilación directa
// precede al cargo por expansión y conserva el ordinal dentro de cada vector.
#include "declaration_vectors.h"
#include "media_catalog.h"
#include "media_condition_allocation_scope.h"
#include "selector_match_context.h"
#include "primitives/html_space_tokens.h"
#include "style_property_registry_internal.h"
#include "variable_original.h"
#include <algorithm>
#include <map>

namespace cascade_test {
using namespace original;
using media_test::Env;
using media_test::integer;
using media_test::bounded;
using media_test::measure;
using media_test::utf8;
using media_test::repeat;
using media_test::split;
using Priority = cascade_priority_t;
using Layer = style_sheet_layer;
using Target = aether_pseudo_element_t;
using Arena = media_condition_allocation_scope_s;
using std::to_string;

static style_property_registry_s registry;

void setup() {
    for (const char* name : {"color", "top", "left", "backdrop-filter", "-webkit-backdrop-filter", "opacity"}) {
        registry.register_property(name, false, 0, "0",
            [](const char* source, Text& value) { value = source; return true; },
            [](aether_computed_style_t*, const Text&) {});
    }
    registry.register_shorthand("box", [](const char* text, style_shorthand_writer_s& writer) {
        writer.set("top", text);
        writer.set("left", text);
        return true;
    }, {"top", "left"});
    registry.seal();
    require(registry.try_get_shorthand("box")->target_ids.size() == 2, "registro");
}

struct Diagnostics {
    std::vector<std::pair<Text, Text>> entries;
    static void collect(const char* code, const char*, const char*, const char* message, void* data) {
        static_cast<Diagnostics*>(data)->entries.emplace_back(code, message);
    }
};

auto accounting(const style_source_accounting_s& s) {
    return std::tie(s.source_bytes, s.declarations, s.rules, s.compiled_rules, s.expanded_declarations,
                    s.compiled_bytes, s.losses, s.inputs_accounted, s.external_pending, s.b0_subset,
                    s.b0_diagnostics_clean, s.attribution);
}

// No comparar jamás el centinela de una salida rechazada con las ofertas.
void inlined(const Text& source, const compiled_rule_s* direct, bool expanded = false) {
    for (bool raised : {false, true}) {
        if (raised && !expanded) break;
        style_source_budget_s budget;
        if (raised) {
            budget.compiled_bytes_limit = 67108864;
            budget.declarations_limit = budget.expanded_declarations_limit = 131072;
        }
        compiled_rule_s test;
        test.declarations.resize(1);
        test.declarations[0].property_id = -73;
        test.custom_declarations.push_back({"--keep", "old"});
        test.shorthand_declarations.push_back({"old", "keep"});
        compiled_rule_s before;
        before.declarations = test.declarations;
        before.custom_declarations = test.custom_declarations;
        before.shorthand_declarations = test.shorthand_declarations;
        auto counts = style_source_accounting_s::tracked();
        counts.source_bytes = 55;
        counts.declarations = 8;
        counts.b0_subset = false;
        const auto previous = counts;
        bool discarded = true, lost = true;
        Diagnostics diagnostics;
        auto code = style_source_compile_inline(source.c_str(), test.declarations, test.custom_declarations,
            test.shorthand_declarations, Diagnostics::collect, &diagnostics, &discarded, &counts,
            &budget, nullptr, &lost);
        if (!direct || (expanded && !raised)) {
            require(code == AETHER_ERROR_INVALID_STATE && code == -2 && diagnostics.entries.size() == 1 &&
                diagnostics.entries[0].first == "AETHER-CSS-LIMIT" &&
                diagnostics.entries[0].second == "The cumulative inline input budget is exhausted.",
                "rechazo de atributo");
            require(!budget.source_bytes && !budget.declarations && !budget.rules && !budget.compiled_rules &&
                    !budget.expanded_declarations && !budget.compiled_bytes && discarded && lost &&
                    accounting(previous) == accounting(counts), "publicación parcial de atributo");
            same(test.declarations, before.declarations);
            same(test.custom_declarations, before.custom_declarations);
            same(test.shorthand_declarations, before.shorthand_declarations);
            continue;
        }
        require(code == AETHER_OK, "compilación inline inesperada");
        same(test.declarations, direct->declarations);
        same(test.custom_declarations, direct->custom_declarations);
        same(test.shorthand_declarations, direct->shorthand_declarations);
        if (raised) {
            const bool bytes = source.size() == 16777216;
            require(diagnostics.entries.empty() && budget.source_bytes == source.size() &&
                    budget.declarations == (bytes ? 1 : 32769) &&
                    budget.expanded_declarations == (bytes ? 1 : 65537) &&
                    budget.compiled_bytes == (bytes ? 33554542 : 8126582) &&
                    test.declarations.size() == (bytes ? 0 : 65536) &&
                    test.custom_declarations.size() == 1 && test.shorthand_declarations.empty(),
                    "cuentas elevadas de atributo");
            std::cerr << "Atributo " << source.size() << " lectura " << budget.declarations
                      << " rechazo -2 admisión ampliada " << budget.expanded_declarations << " entradas "
                      << budget.compiled_bytes << " bytes sizeof(custom,property) "
                      << sizeof(custom_property_declaration_s) << ' ' << sizeof(compiled_property_declaration_s) << '\n';
        }
    }
}

struct Projection {
    ReadBlock read;
    compiled_rule_s compiled;
    std::vector<size_t> custom, content;
    void init(const Text& body, bool attr = false, bool expanded = false) {
        read = read_declarations(body);
        if (!read.error.empty()) {
            require(attr && !expanded, "bloque no leído");
            inlined(body, nullptr);
            return;
        }
        compiled = compile_direct(body, registry);
        if (attr) inlined(body, &compiled, expanded);
        int last_custom = -1, last_content = -1;
        for (size_t i = 0; i < read.items.size(); ++i) {
            const auto& item = read.items[i];
            if (item.custom) {
                const auto& d = compiled.custom_declarations.at(custom.size());
                require(item.name == d.name && item.value == d.source && item.original == d.original_source &&
                        item.important == d.important && d.declaration_order > last_custom, "personalizada");
                last_custom = d.declaration_order;
                custom.push_back(i);
            } else if (item.name == "content") {
                const auto& d = compiled.content_declarations.at(content.size());
                require(item.value == d.source && !item.original && item.important == d.important &&
                        d.declaration_order > last_content, "contenido");
                last_content = d.declaration_order;
                content.push_back(i);
            }
        }
        require(custom.size() == compiled.custom_declarations.size() &&
                content.size() == compiled.content_declarations.size(), "vectores del compilador");
    }
};

struct Group {
    Layer layer;
    int order, flip;
    Text selector, body;
    Fields queries;
    std::vector<compiled_selector_s> branches;
    media_condition_s* condition = media_condition_always();
    Projection data;

    void init(Arena& owner) {
        bool discarded = false;
        require(selector_parse_rule_prelude(selector.c_str(), branches, &discarded), "preámbulo");
        for (const auto& text : queries) {
            auto* term = media_condition_parse(text.c_str(), nullptr, nullptr, 0, &owner);
            condition = media_condition_and(condition, term, &owner);
        }
        data.init(body);
        require(flip >= -1 && flip < int(data.read.items.size()), "índice de alteración");
    }
    Text css() const {
        Text sheet = selector + "{" + body + "}";
        for (auto i = queries.rbegin(); i != queries.rend(); ++i)
            sheet = "@media " + *i + "{" + sheet + "}";
        return sheet;
    }
};

// El texto y la identidad viajan por dos entradas nativas independientes.
// La marca representa posición de fuente y posición de Items, sin deducir
// el ganador a partir del propio texto.
struct Winner {
    Priority priority;
    size_t index;
    ReadDeclaration item;
    int ordinal;
};
struct Offers {
    struct Slot {
        cascade_entry_custom_s identity, value;
        const ReadDeclaration* item = nullptr;
        size_t index = 0;
        void offer(const Priority& p, const ReadDeclaration& d, size_t i) {
            const auto tag = to_string(p.source_order) + "/" + to_string(i);
            identity.offer(p, tag);
            value.offer(p, d.value);
            if (identity.source == tag) {
                item = &d;
                index = i;
            }
        }
        Winner winner() const {
            const auto& p = identity.priority;
            require(identity.is_set && value.is_set && item && value.source == item->value &&
                    identity.source == to_string(p.source_order) + "/" + to_string(index) &&
                    !cascade_priority_compare(&p, &value.priority) && item->important == p.important,
                    "procedencia de la oferta");
            return {p, index, *item, p.decl_order};
        }
    };
    std::vector<Slot> slots;
    std::unordered_map<Text, size_t> positions;
    Slot content;

    void offer(const Projection& projection, const compiled_rule_s& rule, bool attr, Layer layer,
               specificity_s spec, int order, bool pseudo) {
        for (size_t i = 0; i < rule.custom_declarations.size(); ++i) {
            const auto& d = rule.custom_declarations[i];
            auto [it, added] = positions.emplace(d.name, slots.size());
            if (added) slots.emplace_back();
            const auto item = projection.custom.at(i);
            slots[it->second].offer({d.important, attr, layer, spec, order, d.declaration_order},
                                    projection.read.items[item], item);
        }
        if (pseudo)
            for (size_t i = 0; i < rule.content_declarations.size(); ++i) {
                const auto& d = rule.content_declarations[i];
                const auto item = projection.content.at(i);
                content.offer({d.important, false, layer, spec, order, d.declaration_order},
                              projection.read.items[item], item);
            }
    }
};

struct Selection {
    Target target{};
    Text state = "ok";
    std::vector<Winner> custom;
    std::optional<Winner> content;
    void retain(const Offers& all) {
        for (const auto& item : all.slots) custom.push_back(item.winner());
        if (all.content.item) content = all.content.winner();
    }
    Version compute(const Version& parent, Limits limits) const {
        require(state == "ok", "selección inválida");
        std::vector<custom_property_declaration_s> winners;
        for (const auto& w : custom) {
            custom_property_declaration_s item;
            item.name = w.item.name;
            item.source = w.item.value;
            item.original_source = w.item.original;
            item.important = w.item.important;
            item.declaration_order = w.ordinal;
            winners.push_back(std::move(item));
        }
        Names names;
        auto sources = classify(winners, names);
        require(names.size() <= custom.size(), "tamaño de la proyección");
        Version output;
        for (int i : {0, 1}) output[i] = original::compute(parent[i], sources[i], limits);
        return output;
    }
};

bool matches(const compiled_selector_s& branch, Node host, selector_match_context_s& ctx) {
    bool yes = selector_match(branch, host);
    require(yes == selector_match(branch, host, ctx), "contexto de cotejo");
    return yes;
}

using Groups = std::vector<Group>;
using Indices = std::vector<int>;
Selection select(Node host, Target target, const Groups& groups, const Indices& version, const Env& env,
                 bool expanded = false, bool split_large = false) {
    Selection result;
    result.target = target;
    if (host->type != AETHER_NODE_ELEMENT) {
        result.state = "none";
        return result;
    }
    Offers all;
    selector_match_context_s context(true);
    for (int g : version) {
        const auto& group = groups.at(g);
        if (!media_condition_matches(group.condition, &env)) continue;
        size_t hits = 0;
        for (const auto& branch : group.branches)
            if (branch.pseudo_element == target && matches(branch, host, context)) {
                if (split_large) {
                    require(branch.specificity == specificity_s{0, 0, 1}, "ramas iguales");
                    ++hits;
                    if (hits > 1) continue;
                }
                all.offer(group.data, group.data.compiled, false, group.layer, branch.specificity,
                          group.order, target != Target::none);
            }
        if (split_large) require(hits == 10000, "ramas cotejadas");
    }
    Projection attr;
    if (target == Target::none && host->attributes.contains("style")) {
        attr.init(host->attributes.at("style"), true, expanded);
        if (!attr.read.error.empty()) {
            result.state = attr.read.error;
            return result;
        }
        all.offer(attr, attr.compiled, true, Layer::author, {1, 0, 0}, INT32_MAX, false);
    }
    result.retain(all);
    return result;
}

// Compilar hojas enteras conservando el salto por lista. Las condiciones
// dinámicas de cada hoja tienen un solo dueño hasta el último cotejo.
struct Sheets {
    std::vector<compiled_style_sheet_s> sheets;
    rule_index_s index;
    ~Sheets() {
        for (auto& sheet : sheets)
            for (auto* ptr : Arena::reachable_from(sheet.rules)) delete ptr;
    }
    void prepare(const Groups& groups) {
        require(sheets.empty() && !groups.empty(), "hojas duplicadas");
        int32_t next = groups[0].order;
        for (size_t first = 0; first < groups.size();) {
            auto last = first + 1;
            if (first == 0 && groups[0].order == 41 && groups.size() == 4) last = 3;
            if (groups.size() <= 3) last = groups.size();
            auto& sheet = sheets.emplace_back();
            sheet.layer = groups[first].layer;
            sheet.handle = sheets.size();
            Text css;
            for (size_t i = first; i < last; ++i) css += groups[i].css();
            if (groups.size() == 2)
                css = "@media(min-width:600px){" + groups[0].selector + "{" + groups[0].body +
                      "}@media(max-width:900px){" + groups[1].selector + "{" + groups[1].body + "}}}";
            if (groups.size() == 3)
                css = "@media(min-width:600px){.a{" + groups[0].body + "}@media print{.b{" +
                      groups[1].body + "}}.c{" + groups[2].body + "}}";
            auto start = next;
            require(style_source_compile(css.c_str(), sheet.handle, int(sheet.layer), sheet.rules, next,
                    nullptr, nullptr) == AETHER_OK, "compilar hoja");
            size_t j = 0;
            for (size_t i = first; i < last; ++i) {
                const Group& group = groups[i];
                for (const auto& branch : group.branches) {
                    const auto& r = sheet.rules.at(j++);
                    require(r.rule_id == start++ && r.source_order == group.order && r.layer == group.layer &&
                            r.selector.specificity == branch.specificity &&
                            r.selector.pseudo_element == branch.pseudo_element, "metadatos de hoja");
                    same(r.custom_declarations, group.data.compiled.custom_declarations);
                    same(r.content_declarations, group.data.compiled.content_declarations);
                }
            }
            require(j == sheet.rules.size() && next == start, "posiciones de hoja");
            first = last;
        }
        std::vector<const compiled_style_sheet_s*> order;
        for (auto& sheet : sheets) order.push_back(&sheet);
        std::reverse(order.begin(), order.end());
        rule_index_rebuild(&index, order);
    }
    void check(Node node, const Groups& groups, const Env& env, const Selection& reference) {
        node_style_info_s info;
        info.type_name = node->tag_name;
        info.id = node->attributes.at("id");
        aether::html_space_token_scanner scanner(node->attributes.at("class"));
        std::string_view word;
        while (scanner.next(word)) info.classes.emplace_back(word);
        std::vector<const compiled_rule_s*> candidates;
        rule_index_get_candidates(&index, &info, candidates);
        selector_match_context_s ctx(true);
        Offers offered;
        for (auto* r : candidates) {
            auto g = std::find_if(groups.begin(), groups.end(),
                                  [&](const Group& x) { return x.order == r->source_order; });
            require(g != groups.end() && media_condition_matches(r->condition, &env) ==
                    media_condition_matches(g->condition, &env), "medios de hoja");
            if (r->selector.pseudo_element == reference.target && media_condition_matches(r->condition, &env)
                && matches(r->selector, node, ctx))
                offered.offer(g->data, *r, false, r->layer, r->selector.specificity, r->source_order,
                              reference.target != Target::none);
        }
        auto check = [](const Winner& a, const Winner& b) {
            require(!cascade_priority_compare(&a.priority, &b.priority) && a.index == b.index &&
                    a.item.value == b.item.value && a.item.original == b.item.original, "ganador de índice");
        };
        require(offered.slots.size() == reference.custom.size() &&
                bool(offered.content.item) == bool(reference.content), "cantidad del índice");
        for (const auto& w : reference.custom)
            check(w, offered.slots.at(offered.positions.at(w.item.name)).winner());
        if (reference.content) check(*reference.content, offered.content.winner());
    }
};
} // namespace cascade_test

style_property_registry_s* style_property_registry_get_global() { return &cascade_test::registry; }
