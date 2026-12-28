#pragma once
// El catálogo de pruebas transmite bits y bytes, nunca flotantes formateados.
// Antes de expandir una receta se comprueba el escenario entero.
#include "author_document.h"
#include "style_runtime_types.h"
#include <cmath>
#include <limits>

namespace media_test {
using Text = std::string;
using Env = aether_style_environment_t;

struct Query { Text source, recipe; int count; };
struct Link { Text op; int left, right, count; };
struct Rule { int root; Text line, selector, body; };
struct Catalog {
    Text id, mode, html;
    std::vector<Env> env;
    std::vector<Query> queries;
    std::vector<Link> links;
    std::vector<Rule> rules;
};

int integer(const Text& s) {
    int32_t n = number<int32_t>(s);
    require(std::to_string(n) == s, "decimal");
    return n;
}

int bounded(const Text& s, int low, int high) {
    int n = integer(s);
    require(n >= low && n <= high, "rango");
    return n;
}

float measure(const Text& word) {
    require(word.size() == 16 && word.find_first_not_of("0123456789abcdef") == Text::npos, "patrón");
    uint64_t raw{};
    const char* end = word.data() + word.size();
    auto parsed = std::from_chars(word.data(), end, raw, 16);
    require(parsed.ptr == end && parsed.ec == std::errc{}, "bits");
    double x = std::bit_cast<double>(raw);
    if (std::isnan(x)) {
        require(raw == 0x7ff8000000000000ULL, "NaN");
        return std::numeric_limits<float>::quiet_NaN();
    }
    require(std::isinf(x) || std::abs(x) <= std::numeric_limits<float>::max(), "rango F32");
    float value = float(x);
    require(bits(double(value)) == raw, "precisión F32");
    return value;
}

Text utf8(const Text& word) {
    require(word.size() <= 131074, "texto largo");
    auto value = decode(word);
    require(encode(value) == word, "hexadecimal");
    for (size_t i = 0; i < value.size();) {
        unsigned char c = value[i++];
        if (c <= 127) continue;
        size_t n = c < 224 ? 1 : (c < 240 ? 2 : 3);
        require(c >= 194 && c < 245 && n <= value.size() - i, "UTF-8");
        unsigned char second = value[i];
        require(!(c == 224 && second < 160) && !(c == 237 && second >= 160) &&
                !(c == 240 && second < 144) && !(c == 244 && second >= 144), "escalar");
        while (n--) require((value[i++] & 192) == 128, "continuación");
    }
    return value;
}

Fields split(const Text& line) {
    require(!line.empty() && line.size() <= 131200 && line.front() != ' ' && line.back() != ' ' &&
            line.find("  ") == Text::npos && line.find_first_of("\r\t\v\f") == Text::npos, "separador");
    Fields result;
    std::istringstream in(line);
    Text word;
    while (in >> word) result.push_back(word);
    require(result.size() >= 3, "campos");
    return result;
}

Fields row(const Text& id, const char* op, int index, size_t count) {
    Text line;
    require(bool(std::getline(std::cin, line)) && !std::cin.eof(), "fin");
    auto f = split(line);
    require((f.size() == count || (!count && (f.size() == 4 || f.size() == 5))) &&
            f[0] == id && f[1] == op && (index < 0 || integer(f[2]) == index), "fila");
    return f;
}

bool edge(const Text& name) {
    for (Text base : {"ascii", "multi"})
        for (Text tail : {"", "-first", "-middle", "-last"})
            if (name == base + tail) return true;
    return false;
}

bool allowed(const Text& name, int n) {
    if (edge(name)) return n >= 65535 && n <= 65537;
    if (name == "name" || name == "comment") return n == 1048577;
    if (name == "space" || name == "tail") return n == 16777217;
    if (name == "and" || name == "or") return n == 10000 || n == 20000;
    return n == 10000 && (name == "false" || name == "true" || name == "commas" ||
           name == "deep" || name == "wrong" || name == "open" || name == "fold" || name == "tiny");
}

Text repeat(const Text& text, int count) {
    Text out;
    out.reserve(text.size()*count);
    for (int i = 0; i < count; ++i) out += text;
    return out;
}

Text expand(const Query& q) {
    const Text& op = q.recipe;
    int n = q.count;
    if (op.empty()) return q.source;
    if (edge(op)) {
        Text s = "screen" + Text(n - 6, ' ');
        if (op.starts_with("multi")) {
            auto half = repeat("ñ", n/4 - 5);
            s = "screen/*" + half + Text(n - 10 - 2*half.size(), ' ') + half + "*/";
        }
        if (op.ends_with("-first")) s[0] = 0;
        if (op.ends_with("-middle")) s[n/2] = 0;
        if (op.ends_with("-last")) s[n-1] = 0;
        return s;
    }
    const Text test = "(min-width:640px)";
    if (op == "and") return repeat(test + " and ", n) + test;
    if (op == "or") return repeat(test + ",", n) + "(width:bad)";
    if (op == "false") return "print and " + repeat("(width:bad) and ", n) + test;
    if (op == "true") return "all," + repeat("(width:bad),", n) + test;
    if (op == "fold") return repeat(test + ",", n) + "all";
    if (op == "tiny") return "print and " + repeat(test + " and ", n) + test + "," + test;
    if (op == "commas") return Text(n, ',');
    if (op == "comment") return "screen/*" + Text(n, 'a') + "*/";
    if (op == "name") return "(" + Text(n, 'A') + ":bad)";
    if (op == "space") return "screen" + Text(n - 6, ' ');
    if (op == "tail") return Text("screen\0", 7) + Text(n, 'z');
    Text value = "(height:" + repeat("([{f(", n);
    if (op == "wrong") value += "],all";
    if (op != "open") value += repeat(")}])", n) + ")";
    return value;
}

Catalog read(const Text& line, std::set<Text>& seen) {
    auto h = split(line);
    require(h.size() == 6 && h[1] == "S", "cabecera");
    Catalog c;
    c.id = h[0];
    c.mode = h[5];
    require(c.id.starts_with("m-") && c.id.size() >= 3 && c.id.size() <= 48 &&
            c.id.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-") == Text::npos &&
            seen.insert(c.id).second, "identificador");
    int ne = bounded(h[2], 1, 96), nq = bounded(h[3], 1, 32), nl = bounded(h[4], 0, 48);
    require(c.mode == "Q" || c.mode == "F" || (c.mode == "V" && ne == 1 && nq == 2 && !nl) ||
            ((c.mode == "P1" || c.mode == "P2" || c.mode == "P3" || c.mode == "P4") &&
             ne == 3 && nq == 1 && !nl), "modalidad");
    for (int i = 0; i < ne; ++i) {
        auto f = row(c.id, "E", i, 10);
        c.env.push_back({measure(f[3]), measure(f[4]), measure(f[5]), measure(f[6]),
                         integer(f[7]), integer(f[8]), integer(f[9])});
    }
    int recipes = 0;
    for (int i = 0; i < nq; ++i) {
        auto f = row(c.id, "Q", i, 0);
        if (f.size() == 4) c.queries.push_back({utf8(f[3]), "", 0});
        else {
            auto n = integer(f[4]);
            require(++recipes == 1 && c.mode == "Q" && allowed(f[3], n), "receta");
            c.queries.push_back({"", f[3], n});
        }
    }
    for (int i = nq; i < nq + nl; ++i) {
        auto f = row(c.id, "L", i, 7);
        const auto& op = f[3];
        int n = integer(f[6]);
        bool binary = op == "and" || op == "or";
        require((n == 1 || (n == 10000 && nl == 1)) &&
                (binary || op == "not" || op == "share" || (op == "root" && n == 1)), "operación");
        require((op == "root") == (f[4] == "-") && (!binary) == (f[5] == "-"), "operandos");
        c.links.push_back({op, op == "root" ? -1 : bounded(f[4], 0, i - 1),
                           binary ? bounded(f[5], 0, i - 1) : -1, n});
    }
    if (c.mode == "F") {
        auto f = row(c.id, "H", -1, 4);
        c.html = utf8(f[2]);
        int nr = bounded(f[3], 1, 32);
        for (int i = 0; i < nr; ++i) {
            auto r = row(c.id, "R", i, 7);
            c.rules.push_back({bounded(r[3], 0, nq+nl-1), utf8(r[4]), utf8(r[5]), utf8(r[6])});
        }
    }
    return c;
}
}
