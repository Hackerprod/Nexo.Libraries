// Proyección del árbol nativo. El parser real decide qué ramas sobreviven.
#include "codec.h"
#include "style_runtime_types.h"
#include "h5_parser_profile.h"
#include <cassert>
#include <iostream>
#include <set>
#include <sstream>

namespace {
using Selector = compiled_selector_s;
using List = std::vector<Selector>;

std::string text(const std::string& value) { return value.empty() ? "-" : encode(value); }

void publication() {
    // Una salida no vacía distingue añadir, reemplazar y fallar sin publicar.
    auto seed = [] {
        List out(1);
        assert(selector_parse("#sentinel", out[0]));
        return out;
    };
    auto intact = [](const List& out) {
        return out.size() == 1 && out[0].source == "#sentinel" &&
               out[0].anchor.id == "sentinel" && out[0].steps.size() == 1;
    };
    List out = seed();
    assert(!selector_parse("a,?", out[0]) && intact(out));
    for (auto parse : {selector_parse_list, selector_parse_rule_prelude}) {
        out = seed();
        bool discarded = true;
        assert(!parse("", out, &discarded) && !discarded && intact(out));
        assert(!parse("?", out, &discarded) && discarded && intact(out));
        if (parse == selector_parse_rule_prelude) {
            assert(!parse("a,?", out, &discarded) && discarded && intact(out));
            assert(parse("::placeholder", out, &discarded) && discarded && intact(out));
        }
        assert(parse("a,b", out, &discarded) && !discarded);
        assert(out.size() == 3 && out[0].source == "#sentinel" && out[0].anchor.id == "sentinel");
        assert(out[1].anchor.type_name == "a" && out[2].anchor.type_name == "b");
    }
    out = seed();
    assert(!selector_parse_list_strict_profile("a,?", out) && intact(out));
    assert(selector_parse_list_strict_profile("a,b", out) && out.size() == 2);
    assert(out[0].anchor.type_name == "a" && out[1].anchor.type_name == "b");
}

struct Visit {
    const Selector* selector;
    size_t index;
    int order;
};

void queue(const List& group, std::vector<Visit>& pending) {
    for (size_t i = 0; i < group.size(); ++i) {
        const auto& sel = group[i];
        const auto& previous = group[i == 0 ? i : i - 1];
        pending.push_back({&sel, i, sel.specificity.compare_to(previous.specificity)});
    }
}

void write_step(const selector_step_s& step, size_t index, std::vector<Visit>& pending) {
    const auto& c = step.compound;
    std::cout << "T " << index << ' ' << unsigned(step.relation_to_next) << ' ' << text(c.type_name)
              << ' ' << c.ids.size() << ' ' << c.classes.size() << ' ' << c.attributes.size()
              << ' ' << c.pseudos.size();
    for (const auto& id : c.ids) std::cout << ' ' << encode(id);
    for (const auto& name : c.classes) std::cout << ' ' << encode(name);
    std::cout << '\n';
    size_t i = 0;
    for (const auto& a : c.attributes) {
        assert(a.has_value == (a.op != ATTR_EXISTS));
        assert(a.has_value || (a.value.empty() && a.case_mode == attribute_value_case_mode::default_html));
        std::cout << "A " << i++ << ' ' << encode(a.name) << ' ' << unsigned(a.op)
                  << ' ' << (a.has_value ? encode(a.value) : "-") << ' ' << unsigned(a.case_mode)
                  << ' ' << a.html_default_ascii_insensitive << '\n';
    }
    i = 0;
    for (const auto& p : c.pseudos) {
        const bool state = p.kind == PSEUDO_REQUIRED_STATE || p.kind == PSEUDO_FORBIDDEN_STATE;
        const bool nth = p.kind == PSEUDO_NTH_CHILD;
        const bool logical = p.kind >= PSEUDO_IS && p.kind <= PSEUDO_HAS;
        assert(state == (p.state != PSEUDO_STATE_NONE));
        assert(nth || (p.nth.step == 0 && p.nth.offset == 0));
        assert(logical == bool(p.nested));
        std::cout << "P " << i++ << ' ' << unsigned(p.kind) << ' '
                  << (state ? std::to_string(p.state) : "-") << ' '
                  << (nth ? std::to_string(p.nth.step) : "-") << ' '
                  << (nth ? std::to_string(p.nth.offset) : "-") << ' '
                  << (logical ? std::to_string(p.nested->size()) : "-") << '\n';
        if (logical) queue(*p.nested, pending);
    }
}

// Preorden por selector. Todas sus filas locales preceden a sus argumentos.
void tree(const List& roots, bool single, const std::string& source) {
    std::vector<Visit> pending;
    queue(roots, pending);
    std::reverse(pending.begin(), pending.end());
    bool first = true;
    while (!pending.empty()) {
        const auto [current, index, order] = pending.back();
        pending.pop_back();
        const auto& sel = *current;
        const auto& a = sel.anchor;
        const auto& spec = sel.specificity;
        assert(!sel.steps.empty());
        assert(single && first ? sel.source == source.c_str() : sel.source.empty());
        assert(sel.pseudo_element == aether_pseudo_element_t::webkit_scrollbar || !sel.pseudo_qualifier);
        first = false;
        std::cout << "S " << index << ' ' << sel.steps.size() << ' ' << text(sel.source)
                  << ' ' << spec.id_count << ' ' << spec.class_count << ' ' << spec.type_count
                  << ' ' << unsigned(sel.dependencies) << ' ' << text(a.id) << ' ' << text(a.class_name)
                  << ' ' << text(a.type_name) << ' ' << unsigned(sel.pseudo_element)
                  << ' ' << unsigned(sel.pseudo_qualifier) << ' ' << a.is_universal() << ' ' << order << '\n';
        const auto base = pending.size();
        for (size_t i = 0; i < sel.steps.size(); ++i) write_step(sel.steps[i], i, pending);
        std::reverse(pending.begin() + base, pending.end());
    }
}

void run(const std::string& id, const std::string& source) {
    const std::string_view whole(source.data(), source.size());
    List result(1);
    bool ok = selector_parse(source.c_str(), result[0]);
    std::cout << id << " single " << ok << " - - " << ok << '\n';
    if (ok) tree(result, true, source);
    for (auto parse : {selector_parse_list, selector_parse_rule_prelude}) {
        bool discarded = true;
        result.clear();
        ok = parse(source.c_str(), result, &discarded);
        assert(ok || result.empty());
        std::cout << id << (parse == selector_parse_list ? " list " : " prelude ") << ok << ' '
                  << discarded << " - " << result.size() << '\n';
        tree(result, false, source);
    }
    result.clear();
    ok = selector_parse_list_strict_profile(whole, result);
    const bool supported = selector_profile_supported(whole);
    assert(ok == supported && ok == !result.empty());
    std::cout << id << " strict " << ok << " - " << supported << ' ' << result.size() << '\n';
    tree(result, false, source);
}
} // namespace

int main() {
    publication();
    std::set<std::string> seen;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream input(line);
        std::string id, hex, extra;
        assert((input >> id >> hex) && !(input >> extra));
        assert(seen.insert(id).second);
        const auto source = decode(hex);
        assert(encode(source) == hex);
        run(id, source);
    }
    assert(!seen.empty());
}
