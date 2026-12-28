// Cada escenario se interpreta sobre las fuentes originales. No se conserva
// ningún puntero del documento o bloque en las observaciones retenidas.
#include "cascade_original.h"
#include "cascade_loads.h"

namespace cascade_test {
void report(const std::optional<Result>& r) {
    if (r) std::cout << ' ' << int(r->status) << ' ' << encode(r->value) << ' ' << r->left;
    else std::cout << " - - -";
}

void winner(const Text& prefix, int slot, const Winner& w) {
    const auto& d = w.item;
    const auto& p = w.priority;
    auto s = p.specificity;
    std::cout << prefix << " W " << slot << ' ' << encode(d.name) << ' ' << w.index << ' '
              << d.important << ' ' << d.custom << ' ' << d.variable << ' ' << d.valid << ' '
              << d.segment << ' ' << d.begin << ' ' << d.colon << ' ' << d.end << ' '
              << encode(d.value) << ' ' << (d.original ? encode(*d.original) : "-") << ' '
              << p.inline_ << ' ' << int(p.layer) << ' ' << s.id_count << ' ' << s.class_count << ' '
              << s.type_count << ' ' << p.source_order << '\n';
}

void write_selection(const Text& prefix, const Text& op, const Selection& w) {
    std::cout << prefix << ' ' << op << ' ' << w.state << ' ' << int(w.target) << ' '
              << w.custom.size() << ' ' << bool(w.content) << '\n';
    for (int i = 0; i < int(w.custom.size()); ++i) winner(prefix, i, w.custom[i]);
    if (w.content) winner(prefix, -1, *w.content);
}

int sign(const Priority& x, const Priority& y) {
    int s = cascade_priority_compare(&x, &y);
    require(s >= -1 && s <= 1 && s == -cascade_priority_compare(&y, &x), "antisimetría");
    return s;
}

void same_priority(const Priority& p, const Priority& q) {
    require(p.important == q.important && p.inline_ == q.inline_ && p.layer == q.layer &&
            p.specificity == q.specificity && p.source_order == q.source_order &&
            p.decl_order == q.decl_order, "prioridad");
}

struct Sequence {
    cascade_entry_s typed;
    cascade_entry_custom_s text, literal;
    Text prefixes;
    int index = -1;
    void append(const Priority& p, int i, const std::vector<Priority>& all) {
        compiled_style_value_s v;
        v.typed_value = to_string(i);
        typed.offer(p, v);
        text.offer(p, v.typed_value);
        literal.offer(p, i % 3 ? "igual" : "");
        require(typed.is_set && text.is_set && literal.is_set && text.source == typed.value.typed_value,
                "identidad del máximo");
        index = bounded(text.source, 0, i);
        same_priority(typed.priority, text.priority);
        same_priority(literal.priority, all.at(index));
        same_priority(text.priority, literal.priority);
        require(literal.source == (index % 3 ? "igual" : ""), "literal de oferta");
        prefixes += "0123456789abcdefghijklmnopqrstuv"[index];
    }
    void finish() const {
        require((index >= 0) == typed.is_set && typed.is_set == text.is_set && text.is_set == literal.is_set,
                "presencia de la secuencia");
        std::cout << ' ' << text.is_set << ' ' << index << '\n';
    }
};

void choose(const Text& prefix, const std::vector<Priority>& all) {
    Sequence acc;
    Text signs;
    for (int i = 0; i < int(all.size()); ++i) {
        acc.append(all[i], i, all);
        if (i) signs += "-0+"[sign(all[i-1], all[i])+1];
        if (i > 1 && sign(all[i-2], all[i-1]) <= 0 && sign(all[i-1], all[i]) <= 0)
            require(sign(all[i-2], all[i]) <= 0, "transitividad");
    }
    std::cout << prefix << " F " << all.size() << ' ' << (signs.empty() ? "_" : signs)
              << ' ' << (acc.prefixes.empty() ? "_" : acc.prefixes);
    acc.finish();
}

void matrix(const Text& prefix, const std::vector<Priority>& pool) {
    require(pool.size() == 192, "matriz");
    for (int i = 0; i < 192; ++i)
        for (int j = 0; j < 192; ++j) {
            Sequence acc;
            const std::vector<Priority> pair{pool[i], pool[j]};
            acc.append(pair[0], 0, pair);
            acc.append(pair[1], 1, pair);
            std::cout << prefix << " M " << i << ' ' << j << ' ' << sign(pair[0], pair[1]);
            acc.finish();
        }
}

size_t work(const Text& text) {
    auto n = number<size_t>(text);
    require(to_string(n) == text, "presupuesto");
    return n;
}

struct Case {
    AuthorDocument doc;
    Arena arena;
    Sheets sheets;
    int gen = -1, expired = 0;
    Groups groups;
    std::vector<Priority> pool;
    std::vector<Env> environments;
    std::vector<std::optional<Indices>> versions;
    std::vector<Selection> results;
    std::vector<Version> scopes;

    void version(const Fields& row, const Text& prefix) {
        require(row.size() >= 4 && row.size() <= 260 && row[3] == to_string(versions.size()), "versión");
        Indices numbers;
        for (size_t i = 4; i < row.size(); ++i) numbers.push_back(bounded(row[i], 0, int(groups.size())-1));
        std::set<int> orders;
        std::cout << prefix << " V ";
        versions.emplace_back();
        for (size_t j = 0; j < numbers.size(); ++j) {
            const Group& group = groups.at(numbers[j]);
            if (group.order < 0 || group.order == INT32_MAX) {
                std::cout << "order " << j << " -\n";
                return;
            }
            if (!orders.insert(group.order).second) {
                std::cout << "repeat " << j << " -\n";
                return;
            }
            if (group.flip >= 0) {
                std::cout << "custom " << j << ' ' << group.flip << '\n';
                return;
            }
        }
        versions.back() = std::move(numbers);
        std::cout << "ok - -\n";
    }

    void step(const Fields& f, const Text& prefix) {
        const auto& op = f.at(2);
        auto size = [&](size_t n) { require(f.size() == n, "campos"); };
        auto index = [&](size_t i, const auto& xs) { return bounded(f.at(i), 0, int(xs.size())-1); };
        auto node = [&](size_t i) {
            require(gen >= 0 && f[3] == to_string(gen), "generación");
            return doc.nodes.at(index(i, doc.nodes));
        };
        auto limits = [&](int i) { return Limits{integer(f[i]), integer(f[i+1]), work(f[i+2])}; };
        if (op == "P") {
            size(12);
            require(f[3] == to_string(pool.size()) && pool.size() < 256, "prioridad");
            pool.push_back({bool(bounded(f[4], 0, 1)), bool(bounded(f[5], 0, 1)), Layer(bounded(f[6], 0, 2)),
                            {integer(f[7]), integer(f[8]), integer(f[9])}, integer(f[10]), integer(f[11])});
        } else if (op == "M") {
            size(3);
            matrix(prefix, pool);
            return;
        } else if (op == "F") {
            require(f.size() <= 35, "secuencia");
            std::vector<Priority> priorities;
            for (size_t i = 3; i < f.size(); ++i) priorities.push_back(pool[index(i, pool)]);
            choose(prefix, priorities);
            return;
        } else if (op == "D") {
            size(5);
            require(f[3] == to_string(++gen), "generación de documento");
            expired = int(doc.nodes.size());
            doc.parse(utf8(f[4]));
        } else if (op == "B") {
            size(6);
            require(gen >= 0 && f[3] == to_string(gen) && f[4] == to_string(doc.nodes.size()), "nodo");
            auto id = utf8(f[5]);
            Node host = id.empty() ? static_cast<Node>(doc.doc) : aether_doc_get_element_by_id(doc.doc, id.c_str());
            require(host, "id de elemento");
            doc.nodes.push_back(host);
            auto it = host->attributes.find("style");
            std::cout << prefix << " B " << (it == host->attributes.end() ? "-" : encode(it->second)) << '\n';
            return;
        } else if (op == "Z") {
            size(5);
            require(gen > 0 && f[3] == to_string(gen-1), "caducado");
            bounded(f[4], 0, expired-1); // no desreferenciar un puntero caducado
        } else if (op == "A") {
            size(7);
            require(aether_element_set_attribute(node(4), utf8(f[5]).c_str(), utf8(f[6]).c_str()) == AETHER_OK,
                    "atributo");
        } else if (op == "J") {
            size(7);
            Node parent = node(4), child = node(5);
            require(child != doc.doc && child != parent, "enlace");
            if (bounded(f[6], 0, 1)) {
                require(aether_node_append_child(parent, child) == AETHER_OK, "reinsertar");
                doc.detached.erase(child);
            } else {
                require(aether_node_remove_child(parent, child) == AETHER_OK, "separar");
                doc.detached.insert(child);
            }
        } else if (op == "S") {
            size(6);
            aether_element_set_state(node(4), bounded(f[5], 0, 1));
        } else if (op == "E") {
            size(11);
            require(f[3] == to_string(environments.size()), "entorno");
            environments.push_back({measure(f[4]), measure(f[5]), measure(f[6]), measure(f[7]),
                                    integer(f[8]), integer(f[9]), integer(f[10])});
        } else if (op == "X") {
            size(4);
            std::vector<compiled_selector_s> list;
            require(!selector_parse_rule_prelude(utf8(f[3]).c_str(), list), "selector rechazado");
        } else if (op == "G") {
            require(f.size() >= 9 && f.size() <= 17 && groups.size() < 256 &&
                    f[3] == to_string(groups.size()), "grupo");
            auto& g = groups.emplace_back();
            g.layer = Layer(bounded(f[4], 0, 2));
            g.order = integer(f[5]);
            g.flip = integer(f[6]);
            g.selector = utf8(f[7]);
            g.body = utf8(f[8]);
            for (size_t i = 9; i < f.size(); ++i) g.queries.push_back(utf8(f[i]));
            g.init(arena);
            std::cout << prefix << " G " << g.branches.size() << ' ' << g.data.read.items.size()
                      << ' ' << g.data.read.segments << '\n';
            return;
        } else if (op == "I") {
            size(3);
            sheets.prepare(groups);
        } else if (op == "Y") {
            size(5);
            auto* ptr = groups.at(index(3, groups)).condition;
            const auto& env = environments.at(index(4, environments));
            bool yes = media_condition_matches(ptr, &env);
            bool no = media_condition_matches(media_condition_not(ptr, &arena), &env);
            require(!(yes && no), "verdad de condición");
            std::cout << prefix << " Y " << (yes ? 'T' : no ? 'F' : 'U') << '\n';
            return;
        } else if (op == "V") {
            version(f, prefix);
            return;
        } else if (op == "Q") {
            size(9);
            require(f[3] == to_string(results.size()) && gen >= 0 && f[5] == to_string(gen), "consulta");
            Node host = doc.nodes.at(index(6, doc.nodes));
            auto target = Target(bounded(f[7], 0, 2));
            const auto& env = environments.at(index(8, environments));
            const auto& version = versions.at(index(4, versions));
            require(version.has_value(), "versión inválida");
            auto& result = results.emplace_back(select(host, target, groups, *version, env));
            if (!sheets.sheets.empty()) sheets.check(host, groups, env, result);
            write_selection(prefix, op, result);
            return;
        } else if (op == "R") {
            size(4);
            write_selection(prefix, op, results.at(index(3, results)));
            return;
        } else if (op == "K") {
            size(9);
            require(f[3] == to_string(scopes.size()), "ámbito");
            const auto& w = results.at(index(4, results));
            int parent = bounded(f[5], -1, int(scopes.size())-1);
            auto scope = w.compute(parent == -1 ? Version{} : scopes[parent], limits(6));
            std::cout << prefix << " K " << scope.front().frozen->local_count();
            if (w.content) {
                const auto& d = w.content->item;
                std::cout << (d.variable ? " V" : " L");
                if (d.variable) report(resolve(scope[0], d.value));
                else report(Result{Status::valid, d.value, normal_work});
            } else std::cout << " - - - -";
            std::cout << '\n';
            scopes.push_back(std::move(scope));
            return;
        } else if (op == "T") {
            size(9);
            const auto& version = scopes.at(index(3, scopes));
            auto name = utf8(f[4]), source = utf8(f[5]);
            for (int channel : {0, 1}) {
                const auto& scope = version[channel];
                std::cout << prefix << " T " << channel;
                report(lookup(scope, name, true));
                report(lookup(scope, name, false));
                report(resolve(scope, source, limits(6)));
                std::cout << '\n';
            }
            return;
        } else if (op == "L") {
            size(5);
            auto summary = load(f[3], integer(f[4]));
            std::cout << prefix << " L " << f[3] << ' ' << summary << '\n';
            return;
        } else throw std::runtime_error("operación");
        std::cout << prefix << ' ' << op << '\n';
    }
};
} // namespace cascade_test

int main() {
    using namespace cascade_test;
    std::setlocale(LC_ALL, "C");
    int id = 0, op = 0;
    try {
        setup();
        Text line;
        while (std::getline(std::cin, line)) {
            op = 0;
            auto f = split(line);
            require(!std::cin.eof() && f.size() == 5 && f[0] == to_string(id) && f[1] == "0" &&
                    f[2] == "C" && f[3].size() <= 64 &&
                    f[3].find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-") == Text::npos, "cabecera");
            int count = bounded(f[4], 1, 12000);
            std::cout << line << '\n';
            Case scenario;
            for (op = 1; op <= count; ++op) {
                require(bool(std::getline(std::cin, line)) && !std::cin.eof(), "fin");
                f = split(line);
                require(f[0] == to_string(id) && f[1] == to_string(op), "orden");
                scenario.step(f, f[0] + " " + f[1]);
            }
            ++id;
        }
        require(std::cin.eof() && id > 0, "vacío");
    } catch (const std::exception& error) {
        std::cerr << "Cascada " << id << ' ' << op << ": " << error.what() << '\n';
        return 1;
    }
}
