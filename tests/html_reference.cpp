// El análisis, las consultas y las ediciones se hacen sobre AetherUI.
// Solo la preparación manual necesita crear nodos en la estructura original.
#include "dom_codec.h"
#include "primitives/ascii_text.h"
#include <iostream>
#include <set>
#include <sstream>

namespace {
int64_t style(Node node) { return aether_node_get_style_node_id(node); }
std::string ref(Node node) { return node ? std::to_string(style(node)) : "-"; }

struct Document {
    aether_doc_t doc = nullptr;
    std::vector<Node> nodes;
    std::set<Node> detached;
    size_t limit = 1;

    Document() { require(aether_doc_create(&doc) == AETHER_OK && doc, "crear documento"); }
    Document(const Document&) = delete;

    void clear_refs() {
        nodes.clear();
        for (auto root : detached) aether_destroy_dom_subtree(root);
        detached.clear();
    }

    ~Document() {
        clear_refs();
        aether_doc_destroy(doc);
    }

    void parse(const std::string& source) {
        clear_refs();
        limit = 1 + std::strlen(source.c_str());
        require(aether_doc_parse_html(doc, source.c_str()) == AETHER_OK, "análisis HTML");
    }

    void create(Node parent, const std::string& op, const std::string& data) {
        auto child = std::make_unique<aether_node_s>();
        child->type = op == "element" ? AETHER_NODE_ELEMENT : op == "text" ? AETHER_NODE_TEXT : AETHER_NODE_COMMENT;
        if (op == "element") child->tag_name = aether::ascii_lowercase(data.c_str());
        else child->text = data.c_str();
        child->style_node_id = doc->next_style_node_id++;
        require(style(child.get()) == int64_t(nodes.size()), "secuencia de creación manual");
        require(aether_node_append_child(parent, child.get()) == AETHER_OK, "insertar nodo");
        nodes.push_back(child.release());
        ++limit;
    }

    void execute(const Fields& f, size_t end) {
        const auto& op = f.at(1);
        auto arity = [&](size_t n) { require(end == n + 2, "argumentos HTML"); };
        if (op == "new") {
            arity(0);
        } else if (op == "parse" || op == "replace") {
            arity(1);
            parse(decode(f.at(2)));
        } else {
            arity(op == "set" ? 3 : 2);
            Node n = nodes.at(number<size_t>(f.at(2)));
            if (op == "set") {
                require(aether_element_set_attribute(n, decode(f[3]).c_str(), decode(f[4]).c_str()) == AETHER_OK,
                        "cambiar atributo");
            } else if (op == "state") {
                aether_element_set_state(n, std::bit_cast<int32_t>(number<uint32_t>(f[3])));
            } else if (op == "append" || op == "detach") {
                Node child = nodes.at(number<size_t>(f[3]));
                require(child != doc, "raíz como hijo");
                if (op == "append") {
                    require(aether_node_append_child(n, child) == AETHER_OK, "reinsertar rama");
                    detached.erase(child);
                } else {
                    require(aether_node_remove_child(n, child) == AETHER_OK, "separar rama");
                    detached.insert(child);
                }
            } else {
                require(op == "element" || op == "text" || op == "comment", "operación HTML");
                create(n, op, decode(f[3]));
            }
        }
    }

    void write(const Fields& f, size_t queries) {
        std::cout << f[0] << ' ' << f[1] << ' ' << aether_doc_get_version(doc) << ' ' << style(doc)
                  << ' ' << ref(aether_doc_get_document_element(doc)) << ' ' << ref(aether_doc_get_body(doc));
        for (size_t i = queries; i < f.size(); ++i)
            std::cout << ' ' << f[i] << ' ' << ref(aether_doc_get_element_by_id(doc, decode(f[i]).c_str()));
        std::cout << '\n';

        const bool fresh = nodes.empty();
        struct Visit { Node node; Node parent; int index; };
        std::vector<Visit> pending{{doc, nullptr, -1}};
        std::set<Node> seen;
        while (!pending.empty()) {
            auto [node, parent, index] = pending.back();
            pending.pop_back();
            require(node && seen.insert(node).second && seen.size() <= limit
                    && aether_node_get_parent(node) == parent, "enlace HTML inválido");
            if (fresh) nodes.push_back(node);
            require(style(node) >= 0 && nodes.at(style(node)) == node, "número de estilo");
            const int count = aether_node_get_child_count(node);
            const int attrs = aether_element_get_attribute_count(node);
            require(count >= 0 && size_t(count) + pending.size() + seen.size() <= limit
                    && !aether_node_get_child(node, count) && attrs >= 0, "tamaño del árbol");
            std::cout << f[0] << " node " << aether_node_get_type(node) << ' ' << style(node)
                      << ' ' << ref(parent) << ' ' << (index < 0 ? "-" : std::to_string(index))
                      << ' ' << state(node) << ' ' << take(aether_element_get_tag_name(node))
                      << ' ' << take(aether_node_get_text_content(node)) << ' ' << count << ' ' << attrs;
            const auto base = pending.size();
            pending.resize(base + count);
            for (int i = 0; i < count; ++i) {
                auto child = aether_node_get_child(node, i);
                require(child != nullptr, "falta hijo");
                pending[base + count - i - 1] = {child, node, i};
                std::cout << ' ' << style(child);
            }
            for (int i = 0; i < attrs; ++i) {
                auto name = take(aether_element_get_attribute_name(node, i));
                auto value = take(aether_element_get_attribute_value(node, i));
                auto key = decode(name);
                require(value != "-" && aether_element_has_attribute(node, key.c_str())
                        && value == take(aether_element_get_attribute(node, key.c_str())), "atributo no recíproco");
                std::cout << ' ' << name << ' ' << value;
            }
            std::cout << '\n';
        }
        require(int64_t(nodes.size()) == doc->next_style_node_id, "identificador siguiente");
    }
};
} // namespace

int main() {
    std::unique_ptr<Document> current;
    std::set<std::string> seen;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream input(line);
        Fields fields;
        for (std::string token; input >> token;) fields.push_back(token);
        require(fields.size() >= 4 && seen.insert(fields[0]).second, "caso HTML inválido o repetido");
        auto end = std::find(fields.begin(), fields.end(), "?") - fields.begin();
        require(size_t(end + 1) < fields.size(), "faltan consultas");
        if (fields[1] == "new" || fields[1] == "parse") current = std::make_unique<Document>();
        require(current != nullptr, "falta el documento HTML");
        current->execute(fields, end);
        current->write(fields, end + 1);
    }
    require(current != nullptr, "catálogo HTML vacío");
}
