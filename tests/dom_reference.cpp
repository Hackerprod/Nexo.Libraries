// Preparación manual y adaptador sobre las operaciones DOM originales.
#include "dom/checkable_input.h"
#include "codec.h"
#include <iostream>
#include <set>
#include <sstream>

namespace {
using Node = aether_node_t;
using Fields = std::vector<std::string>;

void require(bool ok, const std::string& why) {
    if (!ok) throw std::runtime_error(why);
}

std::string take(char* value) {
    if (!value) return "-";
    std::unique_ptr<char, decltype(&aether_string_free)> owned(value, aether_string_free);
    return encode(value);
}

const char* flag(bool value) { return value ? "b1" : "b0"; }

template<class T>
T number(const std::string& arg) {
    T value{};
    auto end = arg.data() + arg.size();
    auto [pos, error] = std::from_chars(arg.data(), end, value);
    require(error == std::errc{} && pos == end, "entero fuera del dominio");
    return value;
}

uint32_t state(Node n) { return std::bit_cast<uint32_t>(aether_element_get_state(n)); }

struct Forest {
    aether_doc_t doc = nullptr;
    std::map<std::string, Node> nodes;
    std::map<Node, std::string> labels;

    Forest() {
        require(aether_doc_create(&doc) == AETHER_OK && doc, "creación de documento");
        nodes.emplace("root", doc);
        labels.emplace(doc, "root");
    }
    Forest(const Forest&) = delete;
    ~Forest() {
        // Identificar primero los dueños. Destruir una raíz invalida también
        // todos sus descendientes, incluidos los de las ramas separadas.
        std::vector<Node> detached;
        for (auto [n, name] : labels)
            if (n != doc && !aether_node_get_parent(n)) detached.push_back(n);
        for (auto n : detached) aether_destroy_dom_subtree(n);
        aether_doc_destroy(doc);
    }

    Node create(const std::string& name, aether_node_type_t type, const std::string& value) {
        auto n = std::make_unique<aether_node_s>();
        n->type = type;
        n->style_node_id = doc->next_style_node_id++;
        if (type == AETHER_NODE_ELEMENT) n->tag_name = aether::ascii_lowercase(value.c_str());
        else n->text = value.c_str();
        require(nodes.emplace(name, n.get()).second, "etiqueta de creación repetida");
        labels.emplace(n.get(), name);
        return n.release();
    }

    std::string label(Node n) const { return n ? labels.at(n) : "-"; }

    bool connected(Node n) const {
        size_t steps = 0;
        while (n) {
            require(++steps <= nodes.size() && labels.contains(n), "ciclo o padre ajeno");
            if (n == doc) return true;
            n = aether_node_get_parent(n);
        }
        return false;
    }

    std::string index(Node n) const {
        auto p = aether_node_get_parent(n);
        if (!p) return "-";
        const int size = aether_node_get_child_count(p);
        require(size >= 0 && size_t(size) < nodes.size(), "cuenta de hermanos");
        for (int i = 0; i < size; ++i)
            if (aether_node_get_child(p, i) == n) return std::to_string(i);
        throw std::runtime_error("padre sin entrada recíproca");
    }

    void inspect(Node n) const {
        std::cout << aether_node_get_type(n) << ' ' << aether_node_get_style_node_id(n)
                  << ' ' << label(aether_node_get_parent(n)) << ' ' << index(n)
                  << ' ' << flag(connected(n)) << ' ' << take(aether_node_get_text_content(n))
                  << ' ' << take(aether_element_get_tag_name(n)) << ' ' << state(n)
                  << ' ' << flag(aether_element_is_required(n)) << ' ' << flag(aether_element_is_disabled(n))
                  << ' ' << flag(aether_element_is_focusable(n)) << ' ' << aether_checkable_kind_of(n);
        const int count = aether_node_get_child_count(n);
        require(count >= 0 && size_t(count) < nodes.size() && !aether_node_get_child(n, count), "cuenta de hijos");
        std::cout << ' ' << count;
        std::set<Node> children;
        for (int i = 0; i < count; ++i) {
            auto c = aether_node_get_child(n, i);
            require(c && children.insert(c).second && aether_node_get_parent(c) == n, "enlace no recíproco");
            std::cout << ' ' << label(c);
        }
        const int attrs = aether_element_get_attribute_count(n);
        std::cout << ' ' << attrs;
        for (int i = 0; i < attrs; ++i)
            std::cout << ' ' << take(aether_element_get_attribute_name(n, i))
                      << ' ' << take(aether_element_get_attribute_value(n, i));
    }

    void execute(const Fields& f) {
        const auto& op = f.at(1);
        auto arity = [&](size_t count) { require(f.size() == count + 2, "número de argumentos"); };
        if (op == "new" || op == "document") {
            arity(0);
            std::cout << aether_doc_get_version(doc) << ' ' << label(aether_doc_get_document_element(doc))
                      << ' ' << label(aether_doc_get_body(doc));
        } else if (op == "element" || op == "text" || op == "comment") {
            arity(2);
            auto type = op == "element" ? AETHER_NODE_ELEMENT : op == "text" ? AETHER_NODE_TEXT : AETHER_NODE_COMMENT;
            inspect(create(f[2], type, decode(f[3])));
        } else if (op == "find") {
            arity(1);
            std::cout << label(aether_doc_get_element_by_id(doc, decode(f[2]).c_str()));
        } else {
            auto n = nodes.at(f.at(2));
            if (op == "inspect") {
                arity(1);
                inspect(n);
            } else if (op == "append" || op == "remove") {
                arity(2);
                auto child = nodes.at(f[3]);
                require(child != doc, "raíz como hijo fuera de la comparación");
                auto result = op == "append" ? aether_node_append_child(n, child) : aether_node_remove_child(n, child);
                require(result == AETHER_OK || result == AETHER_ERROR_INVALID_STATE, "estado de mutación");
                std::cout << (result == AETHER_OK ? "ok" : op == "append" ? "cycle" : "not-child");
            } else if (op == "at") {
                arity(2);
                const auto i = number<int32_t>(f[3]);
                std::cout << label(aether_node_get_child(n, i)) << ' ' << take(aether_element_get_attribute_name(n, i))
                          << ' ' << take(aether_element_get_attribute_value(n, i));
            } else if (op == "state") {
                arity(2);
                const uint32_t old = state(n);
                aether_element_set_state(n, std::bit_cast<int32_t>(number<uint32_t>(f[3])));
                std::cout << flag(old != state(n)) << ' ' << state(n);
            } else if (op == "set") {
                arity(3);
                auto result = aether_element_set_attribute(n, decode(f[3]).c_str(), decode(f[4]).c_str());
                require(result == AETHER_OK || result == AETHER_ERROR_NULL_ARG, "estado de atributo");
                std::cout << (result == AETHER_OK ? "ok" : "not-element");
            } else if (op == "attribute") {
                arity(2);
                auto key = decode(f[3]);
                std::cout << flag(aether_element_has_attribute(n, key.c_str())) << ' '
                          << take(aether_element_get_attribute(n, key.c_str()));
            } else if (op == "class") {
                arity(2);
                std::cout << flag(aether_element_has_class(n, decode(f[3]).c_str()));
            } else {
                throw std::invalid_argument(op);
            }
        }
    }
};

// La primera comparación contrasta la preparación manual con una fuente
// independiente. El análisis solo se hace en este documento de prueba.
void check_preparation() {
    Forest manual, parsed;
    auto body = manual.create("body", AETHER_NODE_ELEMENT, "BoDy");
    auto text = manual.create("text", AETHER_NODE_TEXT, "texto");
    auto comment = manual.create("note", AETHER_NODE_COMMENT, " comentario ");
    auto span = manual.create("span", AETHER_NODE_ELEMENT, "SpAn");
    auto leaf = manual.create("leaf", AETHER_NODE_TEXT, "ñ");
    for (auto [parent, child] : std::vector<std::pair<Node, Node>>{
             {manual.doc, body}, {body, text}, {body, comment}, {body, span}, {span, leaf}})
        require(aether_node_append_child(parent, child) == AETHER_OK, "construcción manual");
    require(aether_doc_parse_html(parsed.doc, "<BoDy>texto<!-- comentario --><SpAn>ñ</SpAn></BoDy>") == AETHER_OK,
            "análisis de control");
    require(aether_doc_get_version(manual.doc) == 0 && aether_doc_get_version(parsed.doc) == 1, "versiones");
    std::vector<std::pair<Node, Node>> queue{{manual.doc, parsed.doc}};
    for (size_t i = 0; i < queue.size(); ++i) {
        auto [a, b] = queue[i];
        require(queue.size() <= manual.nodes.size() && a && b
                && aether_node_get_type(a) == aether_node_get_type(b)
                && aether_node_get_style_node_id(a) == aether_node_get_style_node_id(b)
                && take(aether_node_get_text_content(a)) == take(aether_node_get_text_content(b))
                && take(aether_element_get_tag_name(a)) == take(aether_element_get_tag_name(b))
                && aether_node_get_child_count(a) == aether_node_get_child_count(b), "preparación manual");
        for (int j = 0; j < aether_node_get_child_count(a); ++j)
            queue.emplace_back(aether_node_get_child(a, j), aether_node_get_child(b, j));
    }
    require(queue.size() == manual.nodes.size(), "árbol de control completo");
}
} // namespace

int main() {
    check_preparation();
    std::unique_ptr<Forest> forest;
    std::set<std::string> seen;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream input(line);
        Fields fields;
        for (std::string token; input >> token;) fields.push_back(token);
        require(fields.size() >= 2 && seen.insert(fields[0]).second, "paso inválido o repetido");
        if (fields[1] == "new") forest = std::make_unique<Forest>();
        require(forest != nullptr, "falta crear el documento");
        std::cout << line << ' ';
        forest->execute(fields);
        std::cout << '\n';
    }
    require(forest != nullptr, "catálogo DOM vacío");
}
