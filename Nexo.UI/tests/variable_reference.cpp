// Referencia externa para el catálogo, sin reproducir el lexer, resolución,
// clasificación de bordes ni cargos. El oráculo de secuencias normalizadas
// procede del original de fronteras y se aplica a los bytes ya calculados.
#include "variable_original.h"
#include "declaration_bridge.h"
#include "style_property_registry_internal.h"
#include "codec.h"
#include <clocale>
#include <iostream>
#include <set>
#include <sstream>
#define main variable_boundaries_original
#include "test_css_variable_boundaries.cpp"
#undef main

// El compilador siempre publica las propiedades personalizadas. No registrar
// gramáticas ordinarias en este adaptador. El observador usa el registro real.
static style_property_registry_s registry;
style_property_registry_s* style_property_registry_get_global() { return &registry; }

namespace differential {
using namespace original;
using Fields = std::vector<Text>;

template<class T> T decimal(const Text& word) {
    T out{};
    auto end = word.data() + word.size();
    auto [p, error] = std::from_chars(word.data(), end, out);
    verify(error == std::errc{} && p == end && std::to_string(out) == word, "decimal no canónico");
    return out;
}
size_t bounded(const Text& word, size_t maximum) {
    auto value = decimal<size_t>(word);
    verify(value <= maximum, "número fuera de rango");
    return value;
}

Text data(const Text& text) {
    Text value = decode(text);
    verify(encode(value) == text, "hexadecimal no canónico");
    for (size_t i = 0; i < value.size();) {
        unsigned char c = value[i++];
        if (c < 128) continue;
        verify(c >= 194 && c <= 244, "inicio UTF-8");
        const size_t trailing = c < 224 ? 1 : c < 240 ? 2 : 3;
        verify(trailing <= value.size() - i, "UTF-8 incompleto");
        unsigned char b = value[i];
        verify(!(c == 224 && b < 160) && !(c == 237 && b >= 160) &&
               !(c == 240 && b < 144) && !(c == 244 && b >= 144), "escalar UTF-8");
        for (size_t n = 0; n < trailing; ++n)
            verify((value[i++] & 192) == 128, "continuación UTF-8");
    }
    return value;
}

Fields split(const Text& line) {
    verify(!line.empty() && line.size() <= 2097152 && line[0] != ' ' && line.back() != ' ' &&
           line.find("  ") == Text::npos && line.find_first_of("\t\r\v\f") == Text::npos, "separador");
    std::istringstream in(line);
    Fields result;
    Text word;
    while (in >> word) result.push_back(std::move(word));
    verify(result.size() >= 3, "faltan campos");
    return result;
}

void report(const Text& id, char role, const Text& version, int ch, const Text& key,
            const Text& work, const std::optional<Result>& answer) {
    std::cout << id << ' ' << role << ' ' << version << ' ' << (ch ? "B " : "N ") << key << ' ' << work;
    if (!answer) {
        std::cout << " 0 - - - -\n";
        return;
    }
    const auto& r = *answer;
    std::cout << " 1 " << (r.status == Status::valid ? "V" : r.status == Status::invalid ? "I" : "W")
              << ' ' << encode(r.value) << ' ' << (r.status == Status::work_exhausted)
              << ' ' << r.left << '\n';
}

Text repeated(const Text& s, size_t n) {
    Text out;
    for (size_t i = 0; i < n; ++i) out += s;
    return out;
}

// Las recetas tienen tamaños cerrados e independientes del campo Work.
Text consumer(const Text& kind, size_t n) {
    if (kind == "blocks" || kind == "broken") {
        verify(n == 20000, "bloques");
        return Text(n, '(') + Text(n - 1, ')') + (kind == "blocks" ? ")" : "]");
    }
    if (kind == "fallback" && n == 10000) return repeated("var(--absent,", n) + "x" + Text(n, ')');
    if (kind == "early" && n == 16777216) return Text("ok\0", 3) + Text(n, 'x');
    if (kind == "token" && n == 1048576) return Text(n, 'a');
    if (kind == "plain" && n == 200000) return "var(--" + Text(n, 'j') + ",outer)";
    if (n == 45000 && (kind == "escape1" || kind == "escape3" || kind == "escape4"))
        return "var(--" + repeated(kind == "escape1" ? "\\00006a" :
                                   kind == "escape3" ? "\\00fffd" : "\\01f642", n) + ",outer)";
    verify(n >= 65535 && n <= 65537, "tamaño de expansión");
    if (kind == "ascii") return Text(n, 'x');
    if (kind == "multibyte") return repeated("🙂", n / 4) + Text(n % 4, 'x');
    if (kind == "barrier") return "var(--a)" + Text(n - 5, 'x');
    if (kind == "hex") return Text(n - 4, 'x') + "\\61";
    if (kind == "cr") return Text(n - 4, 'x') + "\\61\r";
    if (kind == "slash") return Text(n - 3, 'x') + "\\";
    throw std::runtime_error("receta de texto");
}

struct Scenario {
    Sources sources;
    Names names;
    bool prepared = false, single = false;
    Text recipe;
    std::vector<std::optional<Version>> versions{Version{}};

    const Version& version(const Text& field) const {
        return versions.at(decimal<size_t>(field)).value();
    }
    void insert(const Text& name, const Text& value, bool initial = false,
                std::optional<Text> alt = {}) {
        names.push_back(name);
        add(sources, name, value, initial, alt);
    }

    void generate(size_t n) {
        if (recipe == "many" && n == 5000) {
            for (size_t i = 0; i < n; ++i) insert("--independent" + std::to_string(i), Text(32, 'x'));
            insert("--over", Text(1048577, 'x'));
        } else if (recipe == "keys" && n <= 3) {
            for (int i = 0; i < 4096; ++i) {
                bool huge = i == ((n % 2) ? 4095 : 0);
                insert(huge ? "--" + Text(1048574, 'j') : "--short" + std::to_string(i), "x");
            }
        } else if (recipe == "portion" && n == 24) {
            insert(("--" + Text(16777214, 'p')).substr(0, n), "short");
        } else if (recipe == "linear" && n == 10000) {
            single = true;
            insert("--deep0", "end");
            for (size_t i = 1; i < n; ++i)
                insert("--deep" + std::to_string(i), "var(--deep" + std::to_string(i - 1) + ")");
        } else if (recipe == "repeat" && (n == 2048 || n == 4096 || n == 8192)) {
            single = true;
            for (int i = 0; i < 4095; ++i)
                insert("--k" + std::to_string(i), "var(--k" + std::to_string(i + 1) + ")");
            insert("--k4095", repeated("var(--empty)", n));
            insert("--empty", "");
        } else if (recipe == "serial" && (n == 1 || n == 2)) {
            single = true;
            Text value;
            for (int i = 0; i < 4096; ++i) {
                Text key = "--s" + std::to_string(n) + "-" + std::to_string(i);
                insert(key, "");
                value += "var(" + key + ")";
            }
            insert("--r" + std::to_string(n), value);
        } else throw std::runtime_error("receta de fuentes");
    }

    void prepare(const Fields& f) {
        sources = {};
        names.clear();
        prepared = true;
        single = false;
        recipe.clear();
        if (f[2] == "G") {
            verify(f.size() == 5, "campos de receta");
            recipe = f[3];
            generate(decimal<size_t>(f[4]));
        } else if (f[2] == "P") {
            verify(f.size() == 4 + 4 * bounded(f.at(3), 512), "campos de fuentes");
            for (size_t i = 4; i < f.size(); i += 4)
                insert(data(f[i]), data(f[i + 1]), bounded(f[i + 2], 1),
                       f[i + 3] == "-" ? std::nullopt : std::optional<Text>(data(f[i + 3])));
        } else {
            verify(f.size() == 6 + bounded(f.at(5), 512), "campos de declaraciones");
            compiled_rule_s rule;
            const auto body = data(f[3]);
            if (f[2] == "D") rule = compile_direct(body, registry);
            else verify(style_source_compile_inline(body.c_str(), rule.declarations, rule.custom_declarations,
                        rule.shorthand_declarations, nullptr, nullptr) == AETHER_OK, "atributo");
            sources = classify(rule.custom_declarations, names, decimal<int32_t>(f[4]));
            verify(names.size() == f.size() - 6, "número local anunciado");
            for (size_t i = 0; i < names.size(); ++i)
                verify(names[i] == data(f[6 + i]), "identidad de ganador");
        }
        verify(!sources[0].contains("--absent-test"), "clave de control");
    }

    void create(const Text& id, const Text& line, const Fields& f) {
        verify(f.size() >= 5 && decimal<size_t>(f[3]) == versions.size(), "ordinal de versión");
        const auto& parent = version(f[4]);
        Version next;
        if (f[2] == "H") {
            verify(f.size() == 6 && f[5] == "50000", "niveles vacíos");
            next = parent;
            for (int i = 0; i < 50000; ++i)
                for (auto& view : next) view = compute(view, {});
            std::cout << line << " 0\n";
        } else {
            verify(f.size() == 8 && prepared && !single, "publicación");
            Limits l{decimal<int32_t>(f[5]), decimal<int32_t>(f[6]), decimal<size_t>(f[7])};
            for (int ch : {0, 1}) next[ch] = compute(parent[ch], sources[ch], l);
            std::cout << line << ' ' << next[0].frozen->local_count() << '\n';
            for (size_t i = 0; i <= names.size(); ++i) {
                const auto key = i == names.size() ? "--absent-test" : names[i];
                const auto field = encode(key);
                for (int ch : {0, 1}) {
                    auto measured = root(parent[ch], sources[ch], key, l);
                    auto here = lookup(next[ch], key, true);
                    auto effective = lookup(next[ch], key, false);
                    verify(measured == here && here == effective && bool(here) == (i < names.size()),
                           "raíz y terminal publicado");
                    report(id, 'R', f[3], ch, field, "-", measured);
                    report(id, 'L', f[3], ch, field, "-", here);
                    report(id, 'K', f[3], ch, field, "-", effective);
                }
            }
        }
        versions.push_back(std::move(next));
    }

    void operation(const Text& line, const Fields& f) {
        const auto& op = f[2];
        const auto id = f[0] + " " + f[1];
        if (op == "P" || op == "D" || op == "I" || op == "G") {
            prepare(f);
            std::cout << line << '\n';
            return;
        }
        if (op == "C" || op == "H") return create(id, line, f);
        if (op == "F") {
            verify(f.size() == 4 && f[3] != "0", "liberación");
            version(f[3]);
            versions.at(decimal<size_t>(f[3])).reset();
            std::cout << line << '\n';
            return;
        }
        verify(f.size() >= 6 && (f[4] == "N" || f[4] == "B"), "canal");
        int ch = f[4] == "B";
        const auto& scope = version(f[3])[ch];
        if (op == "L" || op == "K") {
            verify(f.size() == 6, "consulta");
            std::cout << line << '\n';
            report(id, op[0], f[3], ch, f[5], "-", lookup(scope, data(f[5]), op == "L"));
            return;
        }
        bool named = op == "R" || op == "Y";
        bool sweep = op == "Y" || op == "Z";
        verify((named && prepared) || op == "Q" || op == "E" || op == "M" || op == "X" ||
               op == "Z" || op == "T", "operación no admitida");
        verify(op == "M" ? f.size() == 11 || f.size() == 12 :
               f.size() == size_t(sweep || op == "E" || op == "T" ? 10 : 9), "campos de operación");
        const Text input = op == "T" ? consumer(f[5], decimal<size_t>(f[6])) : data(f[5]);
        const size_t i = op == "T" ? 7 : 6;
        Limits l{decimal<int32_t>(f[i]), decimal<int32_t>(f[i+1]), decimal<size_t>(f[i+2])};
        const auto cap = sweep ? bounded(f[9], 8192) : 0;
        verify(!sweep || (l.work == normal_work && cap > 0), "barrido no acotado");
        auto query = [&]() -> std::optional<Result> {
            if (named) return root(scope, sources[ch], input, l);
            return original::resolve(scope, input, l);
        };
        auto r = query();
        const Text key = named ? f[5] : "-";
        std::cout << line;
        size_t cost = 0;
        if (sweep) {
            verify(r && r->status != Status::work_exhausted && r->left <= l.work, "medición agotada");
            cost = l.work - r->left;
            verify(cost <= cap && cost <= std::numeric_limits<size_t>::max() - 2, "coste fuera de cota");
            std::cout << ' ' << cost;
        } else if (op == "X") {
            std::cout << ' ' << variable_has_reference(input) << ' ' << validate_pending_declaration_value(input);
        } else if (op == "E") {
            verify(r && r->status == Status::valid && r->value == data(f[9]), "resultado explícito");
        } else if (op == "M") {
            sequence expected;
            for (size_t j = 9; j < f.size(); ++j) append_tokens(expected, data(f[j]));
            verify(r && r->status == Status::valid && tokens(r->value) == expected, "secuencia de tokens");
        }
        std::cout << '\n';
        report(id, op[0], f[3], ch, key, f[i + 2], r);
        if (sweep) {
            for (l.work = 0; l.work < cost + 2; ++l.work)
                report(id, op[0], f[3], ch, key, std::to_string(l.work), query());
        }
    }
};

void private_terminal() {
    const Text text = "var(--missing,ok)";
    auto scope = publish({}, {{"--x", {Status::valid, text}}}, {});
    const auto result = original::resolve(scope, "var(--x)");
    verify(result.status == Status::valid && result.value == text &&
           original::resolve(scope, text).value == "ok", "terminal sin reinterpretar");
}

int run() {
    std::setlocale(LC_ALL, "C");
    Text line, label;
    std::set<Text> seen;
    try {
        private_terminal();
        while (std::getline(std::cin, line)) {
            auto f = split(line);
            label = f[0];
            verify(!std::cin.eof() && f.size() == 4 && f[1] == "0" && f[2] == "B" &&
                   !label.empty() && label.size() <= 64 && seen.insert(label).second &&
                   label.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-")
                       == Text::npos, "cabecera de escenario");
            auto count = bounded(f[3], 2048);
            verify(count, "escenario vacío");
            std::cout << line << '\n';
            Scenario test;
            for (size_t i = 1; i <= count; ++i) {
                verify(std::getline(std::cin, line) && !std::cin.eof(), "catálogo truncado");
                auto fields = split(line);
                verify(fields[0] == label && fields[1] == std::to_string(i), "orden de operaciones");
                test.operation(line, fields);
            }
        }
        verify(std::cin.eof() && !seen.empty(), "sección vacía");
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "variables " << label << " [" << line.substr(0, 240) << "] " << e.what() << '\n';
        return 1;
    }
}
} // namespace differential

int main() { return differential::run(); }
