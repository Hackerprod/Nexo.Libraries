// El adaptador solo decodifica entradas y serializa resultados de AetherUI.
#include "css/css_length_internal.h"
#include "codec.h"
#include <cmath>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

namespace {
using namespace aether::css;

void resolve(aether_css_length length, float reference, float font, float root,
             float width, float height, uint32_t quarters) {
    float x = aether_css_length_resolve_scaled(length, reference, font, root, width, height, quarters);
    if (std::isfinite(x)) std::cout << ' ' << bits(x);
    else std::cout << " none";
}

void dimension(aether_css_length length) {
    static const char* units[] = {"auto", "px", "%", "em", "rem", "vw", "vh", "linear", "vmin", "vmax"};
    std::cout << "dimension " << units[length.unit];
    if (length.unit != AETHER_CSS_UNIT_AUTO) std::cout << ' ' << bits(length.value);
    if (length.unit == AETHER_CSS_UNIT_LINEAR) {
        for (float x : {length.linear_percent, length.linear_em, length.linear_rem,
                        length.linear_vw, length.linear_vh}) std::cout << ' ' << bits(x);
    }
    resolve(length, 400, 16, 16, 1280, 720, 4);
    resolve(length, 0, 5, 15, 400, 900, 8);
    resolve(length, 300, 21, 12, 800, 600, 0);
}

void execute(const std::string& op, bool nested, float value, const std::string& text) {
    if (op == "literal" || op == "calc") {
        calc_value_s result{};
        double original;
        const bool ok = op == "literal" ? try_parse_numeric_literal(text, result, &original)
                                        : try_parse_calc(text, result, nested);
        if (!ok) {
            std::cout << "err";
            return;
        }
        std::cout << "ok ";
        if (op == "literal") std::cout << bits(original) << ' ';
        if (result.kind == calc_value_kind_e::number) std::cout << "number " << bits(result.number);
        else dimension(result.length);
        return;
    }
    aether_css_length length{};
    bool ok;
    if (op == "unit") {
        ok = css_unit_from_ident(text, length.unit);
        length.value = value;
    } else if (op == "length") {
        ok = aether_css_length_try_parse(text.c_str(), &length) == AETHER_TRUE;
    } else if (op == "with") {
        ok = try_parse_length(text.c_str(), &length, nested);
    } else {
        throw std::invalid_argument(op);
    }
    if (ok) {
        std::cout << "ok ";
        dimension(length);
    } else {
        std::cout << "err";
    }
}
} // namespace

int main() {
    for (std::string row; std::getline(std::cin, row);) {
        std::istringstream input(row);
        std::string id, op, hex, extra;
        int nested;
        float value;
        if (!(input >> id >> op >> nested >> value >> hex) || (input >> extra))
            throw std::invalid_argument(row);
        std::cout << id << ' ' << op << ' ' << nested << ' ';
        execute(op, nested, value, decode(hex));
        std::cout << '\n';
    }
}
