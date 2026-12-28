#pragma once
#include "cascade_original.h"

namespace cascade_test {
namespace {
struct Fixture {
    AuthorDocument doc;
    Arena owner;
    Groups groups;
    Node node;
    Indices ids;

    Fixture() {
        doc.parse("<p id='id' class='a a'></p>");
        node = aether_doc_get_element_by_id(doc.doc, "id");
        require(node, "anfitrión");
    }
    Group& add(Text selectors, Text body, Fields queries = {}) {
        ids.push_back(int(groups.size()));
        Group& g = groups.emplace_back();
        g.layer = Layer::author;
        g.order = int(groups.size());
        g.flip = -1;
        g.selector = std::move(selectors);
        g.body = std::move(body);
        g.queries = std::move(queries);
        g.init(owner);
        return g;
    }
    Selection query(float width = 800, bool expanded = false, bool split_large = false,
                    Target element = Target::none) {
        return select(node, element, groups, ids, {width, 600, 1, 16, 0, 0, 0}, expanded, split_large);
    }
    void style(const Text& input) {
        require(aether_element_set_attribute(node, "style", input.c_str()) == AETHER_OK &&
                node->attributes.at("style") == input.c_str(), "atributo de carga");
    }
};
}

void single(const Selection& w, const Text& name, const Text& value) {
    require(w.state == "ok" && w.custom.size() == 1 && !w.content && w.custom[0].item.name == name &&
            w.custom[0].item.value == value && w.custom[0].item.custom, "ganador de carga");
}

Text many_groups(int n) {
    Fixture f;
    for (int i = 0; i < n; ++i) {
        bool edge = !i || i == n-1;
        auto& g = f.add(edge ? ".a.a" : i%2 ? "p" : ".a", "--x:" + to_string(i) +
                        (edge ? "!important" : ""), !edge && i%3 == 0 ? Fields{"print"} : Fields{});
        g.order = i == n-1 ? INT32_MAX-1 : i;
    }
    for (int j : {0, 1}) {
        auto q = f.query();
        single(q, "--x", to_string(n-1));
        auto p = q.custom[0].priority;
        require(p.source_order == INT32_MAX-1 && p.specificity == specificity_s{0, 2, 0} &&
                !p.inline_ && p.important, "máximo temprano y tardío");
        std::reverse(f.ids.begin(), f.ids.end());
    }
    return to_string(n) + " " + to_string(n-1) + " 2147483646";
}

Text many_names(int n, int big) {
    Fixture f;
    Text long_name = "--" + Text(1048574, 'j');
    auto key = [&](int i) { return i == big ? long_name : "--k" + to_string(i); };
    Text body;
    for (const Text text : {"old", "second", "A/**/B"})
        for (int i = 0; i < n; ++i) body += key(i) + ":" + text + ";";
    f.add("p", body);
    auto q = f.query();
    require(q.custom.size() == size_t(n), "claves distintas");
    for (int i = 0; i < n; ++i) {
        const auto& item = q.custom[i];
        require(item.item.name == key(i) && item.index == size_t(n*2+i) && item.item.segment == item.index &&
                item.item.original == "A/**/B" && item.item.value == "A    B", "índice y vistas");
    }
    return to_string(n) + " " + to_string(big) + " " + to_string(q.custom[big].index);
}

Text many_conditions(const Text& name, int n) {
    Fixture f;
    Fields conditions(n-1, "(min-width:400px)");
    conditions.push_back(name == "true" ? "(min-width:700px)" : name == "false" ? "print" : "(width:50%)");
    auto& g = f.add("p", "--x:a", std::move(conditions));
    auto* inverse = media_condition_not(g.condition, &f.owner);
    Text answers;
    for (float width : {320.f, 600.f, 800.f, 320.f}) {
        Env env{width, 600, 1, 16, 0, 0, 0};
        auto q = f.query(width);
        bool yes = media_condition_matches(g.condition, &env);
        bool no = media_condition_matches(inverse, &env);
        require(!(yes && no) && q.custom.size() == size_t(yes), "conjunción");
        if (yes) single(q, "--x", "a");
        answers += yes ? 'T' : no ? 'F' : 'U';
    }
    return to_string(n) + " " + answers;
}

// Propiedad plana para que tampoco la prueba nativa destruya el DOM de
// forma recursiva. Solo se usan cotejos simples, sin prepare_tree.
Text chain(int n) {
    Fixture f;
    f.add("p", "--far:old");
    std::vector<std::unique_ptr<aether_node_s>> nodes;
    for (int i = 0; i <= n; ++i) {
        auto& node = nodes.emplace_back(std::make_unique<aether_node_s>());
        node->type = AETHER_NODE_ELEMENT;
        node->tag_name = !i ? "p" : "i";
        if (i) {
            auto* parent = nodes[i == n ? 0 : i-1].get();
            parent->children.push_back(node.get());
            node->parent = parent;
        }
    }
    Text summary = to_string(n);
    Version sibling;
    for (const Text expected : {"old", "new"}) {
        f.node = nodes[0].get();
        if (expected == "new") f.style("--far:new");
        std::vector<Version> live;
        live.reserve(n);
        for (int i = 0; i < n; ++i) {
            f.node = nodes[i].get();
            auto w = f.query();
            require(w.custom.size() == size_t(!i), "nivel de cadena");
            live.push_back(w.compute(i ? live.back() : Version{}, {}));
            for (int ch : {0, 1}) require(live.back()[ch].frozen->local_count() == size_t(!i), "nivel vacío");
        }
        if (expected == "old") {
            f.node = nodes.back().get();
            sibling = f.query().compute(live[0], {});
        }
        for (int ch : {0, 1}) {
            auto far = lookup(live.back()[ch], "--far", false).value();
            auto retained = lookup(sibling[ch], "--far", false).value();
            auto result = resolve(live.back()[ch], "var(--far)");
            require(far.value == expected && result.value == expected && retained.value == "old" &&
                    far.status == Status::valid && result.status == Status::valid, "valor lejano");
            summary += " " + encode(far.value) + " " + to_string(far.left) + " " + to_string(result.left)
                       + " " + to_string(retained.left);
        }
        while (!live.empty()) live.pop_back();
    }
    return summary;
}

Text attribute(const Text& name, int n) {
    Fixture f;
    f.add("p", "--x:old");
    f.add("[style]::before", "--pseudo:yes;content:'yes'");
    Text body, key = "--x", value = "a";
    std::optional<Text> alt;
    size_t idx = 0, begin = 0, end = 5, count = 1;
    bool expanded = name.starts_with("expanded-");
    if (name == "bytes") body = "--x:a;" + Text(n-6, ' ');
    if (name == "segments" || name == "both") {
        count = name == "both" ? 65537 : n;
        body = repeat("--x:a;", count);
        if (name == "both") body.resize(n, ' ');
        idx = count - 1;
        begin = idx*6;
        end = begin+5;
    }
    if (name == "expanded-bytes") {
        value = "A    B" + Text(n-10, 'b');
        alt = "A/**/B" + Text(n-10, 'b');
        body = "--x:" + *alt;
        end = n;
    }
    if (name == "expanded-box") {
        body = "--x:A;" + repeat("box:b;", n);
        value = "A";
        count = n+1;
    }
    if (name == "nul") body = Text("--x:a;\0--x:ignored", 18);
    if (name == "retained") {
        key = "--" + Text(28, 'j');
        value = "A    B" + Text(30, 'x');
        alt = "A/**/B" + Text(30, 'x');
        body = key + ":" + Text(1048576, 'l') + ";";
        begin = body.size();
        body += key + ":" + *alt;
        end = body.size();
        body += ";";
        body.resize(n, ' ');
        idx = 1;
        count = 2;
        f.groups.clear();
        f.ids.clear();
        f.add("p", body);
        auto sheet = f.query();
        single(sheet, key, value);
        require(sheet.custom[0].index == idx && sheet.custom[0].item.original == alt &&
                !sheet.custom[0].priority.inline_, "hoja extensa");
        inlined(body, &f.groups.front().data.compiled);
        f.groups.clear();
        f.ids.clear();
    }
    f.style(body);
    auto w = f.query(800, expanded);
    if (w.state != "ok") {
        require((name == "both" || (name == "bytes" && n == 16777217)) ? w.state == "SourceTooLong" :
                name == "segments" && n == 65537 && w.state == "TooManyDeclarations", "error de lectura");
        auto pseudo = f.query(800, false, false, Target::before);
        require(pseudo.content && pseudo.content->item.value == "'yes'" && pseudo.custom.size() == 1 &&
                pseudo.custom[0].item.name == "--pseudo", "pseudo sobre atributo excesivo");
        f.style("--x:fixed");
        single(f.query(), "--x", "fixed");
        return to_string(n) + " " + w.state + " 0 1 fixed";
    }
    single(w, key, value);
    const auto& winner = w.custom[0];
    const auto& d = winner.item;
    const auto& p = winner.priority;
    require(winner.index == idx && d.segment == idx && d.begin == begin && d.end == end &&
            d.colon == begin + key.size() && d.original == alt && !d.important && !d.variable && d.valid &&
            p.inline_ && p.layer == Layer::author && p.specificity == specificity_s{1,0,0} &&
            p.source_order == INT32_MAX && !p.important, "declaración de atributo");
    if (expanded) {
        auto block = read_declarations(body);
        require(block.error.empty() && block.items.size() == count && block.segments == count &&
                block.bytes == (name == "expanded-bytes" ? 16777216 : 196614) &&
                block.items.front().value == value && block.items.front().original == alt, "lectura completa");
        for (size_t i = 1; i < block.items.size(); ++i)
            require(block.items[i].name == "box" && block.items[i].value == "b" &&
                    !block.items[i].custom && block.items[i].segment == i, "abreviadas");
    }
    if (name == "retained") {
        Version scope = w.compute({}, {});
        for (int ch : {0, 1})
            require(lookup(scope[ch], key, true).value().value == (ch ? *alt : value), "ámbito extenso");
    }
    return to_string(n) + " ok " + to_string(count) + " " + to_string(idx) + " " + to_string(begin)
        + " " + to_string(d.colon) + " " + to_string(end) + " " + to_string(value.size())
        + " " + (alt ? to_string(alt->size()) : "-");
}

Text load(const Text& name, int n) {
    if (name == "groups" && (n == 10000 || n == 20000)) return many_groups(n);
    if ((name == "cross" && n == 32) || (name == "branches" && n == 10000)) {
        Fixture f;
        f.add(repeat("p,", n-1) + "p", repeat("--x:a;", n));
        auto w = f.query(800, false, n == 10000);
        single(w, "--x", "a");
        require(w.custom[0].index == size_t(n-1), "última repetida");
        return to_string(n) + " " + to_string(n-1);
    }
    if (n == 5000 && (name == "first" || name == "last")) return many_names(n, name == "first" ? 0 : n-1);
    if (n == 10000 && (name == "true" || name == "false" || name == "unknown")) return many_conditions(name,n);
    if (n == 10000 && name == "chain") return chain(n);
    require((name == "bytes" && n >= 16777215 && n <= 16777217) ||
            (name == "segments" && n >= 65535 && n <= 65537) ||
            (name == "both" && n == 16777217) || (name == "retained" && n == 16777216) ||
            (name == "expanded-bytes" && n == 16777216) ||
            (name == "expanded-box" && n == 32768) || (name == "nul" && n == 1), "receta");
    return attribute(name, n);
}
} // namespace cascade_test
