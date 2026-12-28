// Unidad exclusiva de la prueba para acceder a las dos funciones estáticas.
// El enlazador descarta los consumidores de estilos ajenos a esta consulta.
#include "style_runtime/builtin_properties.cpp"
#include "style_runtime/style_runtime_core.cpp"
#include "css/color_rgba_internal.h"
#include "codec.h"
#include <iostream>
#include <sstream>

namespace {
using Rgba = aether_color_rgba;

void channels(Rgba c) {
    for (float x : {c.r, c.g, c.b, c.a}) std::cout << ' ' << bits(x);
}

bool same(Rgba a, Rgba b) {
    return bits(a.r) == bits(b.r) && bits(a.g) == bits(b.g)
        && bits(a.b) == bits(b.b) && bits(a.a) == bits(b.a);
}

Rgba concrete(const char* value) {
    Rgba c{};
    if (!aether_color_rgba_try_parse(value, &c)) throw std::invalid_argument(value);
    return c;
}

void style_color(const std::string& text) {
    std::string canonical;
    if (!bi_try_color(text.c_str(), canonical)) {
        std::cout << "err";
        return;
    }
    color_resolution_state_s references;
    references.background_uses_current_color = canonical == "currentColor";
    aether_computed_style_t style{};
    if (references.background_uses_current_color) {
        std::cout << "ok current";
    } else {
        style.background_color = concrete(canonical.c_str());
        std::cout << "ok concrete";
        channels(style.background_color);
    }
    static const Rgba contexts[] = {concrete("#12345680"), concrete("#fe437600")};
    for (auto current : contexts) {
        style.color = current;
        resolve_symbolic_colors(style, references);
        channels(style.background_color);
    }
}

void execute(const std::string& op, const std::string& text) {
    if (op == "color") return style_color(text);
    constexpr Rgba sentinel{7, 8, 9, 10};
    Rgba output = sentinel;
    bool ok;
    if (op == "strict") {
        ok = aether::css::parse_legacy_rgba_strict(text, output);
        if (!ok && !same(output, sentinel)) throw std::runtime_error("fallo estricto modificó la salida");
    } else if (op == "rgba" || op == "bytes") {
        ok = aether_color_rgba_try_parse(text.c_str(), &output);
        if (!ok && !same(output, {})) throw std::runtime_error("fallo público sin ceros");
        if (!ok && op == "bytes") throw std::invalid_argument(text);
    } else {
        throw std::invalid_argument(op);
    }
    if (!ok) {
        std::cout << "err";
        return;
    }
    std::cout << "ok concrete";
    channels(output);
}
} // namespace

int main() {
    for (std::string row; std::getline(std::cin, row);) {
        std::istringstream input(row);
        std::string id, op, hex, extra;
        if (!(input >> id >> op >> hex) || (input >> extra)) throw std::invalid_argument(row);
        std::cout << id << ' ' << op << ' ';
        execute(op, decode(hex));
        std::cout << '\n';
    }
}
