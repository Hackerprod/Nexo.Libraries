// Adaptador de los lectores de AetherUI. Los únicos recortes de NUL aquí son
// los de las interfaces const char* de DOM y del compilador de declaraciones.
#include "author_document.h"
#include "declaration_bridge.h"
#include "css_component_values.h"
#include "css_important.h"
#include "css_single_identifier.h"
#include <clocale>

namespace {
using Kind = css_variable_token_kind;
using Token = css_variable_token;

void token(const Token& t) {
    static const char* kinds[]{"Other", "Whitespace", "Comment", "Ident", "Function", "Open", "Close",
                               "Comma", "End", "Error"};
    static const char* categories[]{"Other", "Ident", "Function", "AtKeyword", "Hash", "Number", "Percentage",
        "Dimension", "Url", "BadUrl", "String", "BadString", "Delimiter", "OpenParenthesis", "Cdo", "Cdc",
        "Whitespace", "Comment", "End", "Error"};
    static const char* tails[]{"None", "Backslash", "Hex", "HexCr"};
    std::cout << " Kind." << kinds[int(t.kind)] << " Serialization." << categories[int(t.serialization)]
              << ' ' << t.begin << ' ' << t.end << ' ' << t.numeric_end << ' '
              << int(static_cast<unsigned char>(t.delimiter)) << ' ' << t.is_var << ' ' << t.dashed << ' '
              << t.eof_recoverable << " EscapeTail." << tails[int(t.escape_tail)] << ' '
              << t.starts_double_hyphen << ' ' << t.exact_double_hyphen;
}

void tokens(const std::string& id, const std::string& s) {
    size_t at = 0, index = 0;
    std::string restored;
    css_variable_lexer lexer(s.data(), s.size());
    for (;;) {
        const auto t = lexer.next();
        require(t.begin == at && t.end <= s.size(), id + " intervalo");
        std::cout << id << " T " << index++;
        token(t);
        std::cout << '\n';
        if (t.kind == Kind::end) break;
        require(t.end > at, id + " avance");
        restored.append(s, at, t.end - at);
        at = t.end;
    }
    require(at == s.size() && restored == s, id + " reconstrucción");
}

void components(const std::string& id, const std::string& s) {
    bool valid = false;
    const auto parts = css_split_components(s, &valid);
    css_component_cursor cursor(s);
    css_component_value value;
    std::cout << id << " components " << valid << ' ' << parts.size() << '\n';
    size_t i = 0;
    while (cursor.next(value)) {
        if (!valid) continue;
        require(value.begin == value.token.begin && parts.at(i) == s.substr(value.begin, value.end - value.begin),
                id + " porción exterior");
        std::cout << id << " C " << i;
        token(value.token);
        std::cout << ' ' << value.end << ' ' << value.whitespace_before << ' ' << encode(parts[i]) << '\n';
        ++i;
    }
    require(cursor.valid() == valid && parts.size() == i, id + " cursor");
}

void delimited(const std::string& id, const std::string& s, bool split, bool first) {
    for (char delimiter : {',', '/'}) {
        const char* name = delimiter == ',' ? "comma" : "slash";
        if (split) {
            bool valid = false;
            const auto parts = css_split_component_delimited(s, delimiter, &valid);
            std::cout << id << " split " << name << ' ' << valid << ' ' << parts.size() << '\n';
            for (size_t i = 0; i < parts.size(); ++i)
                std::cout << id << " part " << name << ' ' << i << ' ' << encode(parts[i]) << '\n';
        }
        if (first) {
            const auto at = css_find_component_delimiter(s, delimiter);
            std::cout << id << " first " << name << ' ' << (at < 0 ? "-" : std::to_string(at)) << '\n';
        }
    }
}

void decode_all(const std::string& id, const std::string& s) {
    std::string ident, single, quoted, url;
    const auto accepts = css_variable_lexer(s.data(), s.size()).decode_identifier(
        [](void* p, const char* data, size_t n) {
            static_cast<std::string*>(p)->append(data, n);
            return true;
        }, &ident);
    std::cout << id << " decode " << (accepts ? encode(ident) : "-")
              << ' ' << (css_single_identifier(s, single) ? encode(single) : "-")
              << ' ' << (css_variable_lexer(s.data(), s.size()).decode_string(quoted) ? encode(quoted) : "-")
              << ' ' << (css_variable_lexer(s.data(), s.size()).decode_url(url) ? encode(url) : "-") << '\n';
}

void print_block(const std::string& id, const ReadBlock& b, bool summary = false) {
    if (!b.error.empty()) {
        require(b.items.empty(), id + " publicación parcial");
        std::cout << id << " block err " << b.error << '\n';
        return;
    }
    require(b.segments == b.items.size() + b.malformed + b.empty, id + " recuentos");
    std::cout << id << " block ok 1 " << b.bytes << ' ' << b.segments << ' ' << b.malformed << ' '
              << b.empty << ' ' << b.lexical_error << ' ' << b.items.size() << '\n';
    for (size_t i = 0; i < b.items.size(); ++i) {
        const auto& d = b.items[i];
        if (summary) {
            require(d.segment == i && d.begin == 4 * i && d.colon == d.begin + 1 && d.end == d.begin + 3 &&
                    d.name == "x" && d.value == "1" && !d.original && !d.important &&
                    !d.custom && !d.variable && d.valid, id + " declaración de límite");
        } else {
            std::cout << id << " D " << i << ' ' << d.segment << ' ' << d.begin << ' ' << d.colon << ' '
                      << d.end << ' ' << encode(d.name) << ' ' << encode(d.value) << ' '
                      << (d.original ? encode(*d.original) : "-") << ' ' << d.important << ' ' << d.custom
                      << ' ' << d.variable << ' ' << d.valid << '\n';
        }
    }
}

std::string recipe(const std::string& name, size_t n) {
    require(n >= 4 && n <= 16777217, "tamaño de receta");
    require(name == "bytes" || name == "nul" || name == "early" || name == "both" ||
            name == "valid" || name == "malformed" || name == "empty" || name == "trivia", "receta");
    if (name == "early") return std::string("x:1\0", 4) + std::string(n, 'x');
    if (name == "bytes") return "x:1;" + std::string(n - 4, ' ');
    if (name == "nul") return "x:1;" + std::string(n - 4, ' ') + '\0' + "y:2";
    std::string s = "x:1;";
    const auto count = name == "both" ? 65537 : n;
    for (size_t i = 1; i < count; ++i)
        s += name == "malformed" ? "x;" : name == "empty" ? "x:;" : "x:1;";
    if (name == "both") s.resize(n, ' ');
    if (name == "trivia") for (size_t i = 0; i < n; ++i) s += " ;/**/;";
    return s;
}

void inlined(const Fields& f) {
    const auto& id = f[0];
    AuthorDocument d;
    Node node = nullptr;
    if (f[1] == "html") {
        d.parse(decode(f[2]));
        node = aether_doc_get_element_by_id(d.doc, "m");
    } else {
        d.nodes.push_back(d.doc);
        d.create(d.doc, "element", "p");
        node = d.nodes.back();
        if (f[2] != "-") require(aether_element_set_attribute(node, "STYLE", decode(f[2]).c_str()) == AETHER_OK, id);
    }
    require(node != nullptr, id + " falta el elemento");
    std::unique_ptr<char, decltype(&aether_string_free)> text(aether_element_get_attribute(node, "style"),
                                                             aether_string_free);
    std::cout << id << " inline " << (text ? encode(text.get()) : "-") << '\n';
    if (text) print_block(id, read_declarations(text.get()));
    else std::cout << id << " block ok 0\n";
}

void hosts(const Fields& f) {
    AuthorDocument d;
    d.parse(decode(f[4]));
    std::vector<compiled_selector_s> selectors;
    bool discarded = false;
    require(selector_parse_rule_prelude(decode(f[3]).c_str(), selectors, &discarded) && !discarded,
            f[0] + " preámbulo");
    std::vector<Node> stack{d.doc}, hits;
    while (!stack.empty()) {
        const auto n = stack.back();
        stack.pop_back();
        if (std::any_of(selectors.begin(), selectors.end(), [&](const auto& s) { return selector_match(s, n); }))
            hits.push_back(n);
        stack.insert(stack.end(), n->children.rbegin(), n->children.rend());
    }
    std::cout << f[0] << " hosts " << hits.size();
    for (auto node : hits) std::cout << ' ' << style(node);
    std::cout << '\n';
}

void project(const Fields& f) {
    const auto& id = f[0];
    const auto& op = f[1];
    static const std::set<std::string> operations{
        "block", "inline", "html", "rule", "priority", "syntax", "decode", "tokens", "at",
        "components", "split", "first", "lex", "all", "inspect", "parts", "nest", "limit"};
    const auto arity = op == "at" || op == "limit" ? 4u : op == "rule" ? 5u : 3u;
    require(operations.contains(op) && f.size() == arity, id + " operación");
    if (op == "inline" || op == "html") return inlined(f);
    if (op == "limit") return print_block(id, read_declarations(recipe(f[2], number<size_t>(f.at(3)))), true);
    const auto s = decode(f[2]);
    if (op == "at") {
        const auto at = number<size_t>(f.at(3));
        require(at <= s.size() && (at == s.size() || (s[at] & 192) != 128), id + " índice de consulta");
        std::cout << id << " at 0";
        token(css_variable_lexer(s.data(), s.size(), at).next());
        std::cout << '\n';
        return;
    }
    const bool all = op == "all";
    const bool inspect = all || op == "inspect";
    if (op == "rule") hosts(f);
    if (all || op == "block" || op == "rule") print_block(id, read_declarations(s));
    if (all || op == "priority" || op == "nest") {
        auto value = s;
        const bool important = css_strip_important(value);
        std::cout << id << " priority " << encode(value) << ' ' << important << '\n';
    }
    if (inspect || op == "syntax" || op == "nest")
        std::cout << id << " syntax " << variable_has_reference(s) << ' '
                  << validate_pending_declaration_value(s) << '\n';
    if (inspect || op == "decode") decode_all(id, s);
    if (inspect || op == "tokens" || op == "lex") tokens(id, s);
    if (inspect || op == "components" || op == "lex" || op == "nest" || op == "parts") components(id, s);
    delimited(id, s, all || op == "parts" || op == "split", all || op == "parts" || op == "first");
}
}

int main() {
    require(std::setlocale(LC_ALL, "C") != nullptr, "localidad");
    std::set<std::string> seen;
    for (std::string line; std::getline(std::cin, line);) {
        std::istringstream in(line);
        Fields f;
        for (std::string field; in >> field;) f.push_back(field);
        require(f.size() >= 3 && seen.insert(f[0]).second, "operación inválida o repetida");
        project(f);
    }
    require(!seen.empty(), "faltan casos de declaraciones");
}
