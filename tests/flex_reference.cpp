// Adaptador de pruebas. Cada operación delega en el flex_resolver.cpp original.
#include "layout/flex_resolver.h"
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>

namespace {

struct Input {
    std::istringstream stream;

    std::string token() {
        std::string value;
        if (!(stream >> value)) throw std::invalid_argument("Falta un campo");
        return value;
    }

    float number() {
        auto value = token();
        if (value == "_") return NAN;
        char* end = nullptr;
        float result = std::strtof(value.c_str(), &end);
        if (*end) throw std::invalid_argument(value);
        return result;
    }

    aether_flex_basis_resolution_input_s basis() {
        auto kind = token();
        int32_t code = kind == "length" ? AETHER_FLEX_BASIS_LENGTH
                     : kind == "content" ? AETHER_FLEX_BASIS_CONTENT
                     : kind == "auto" ? AETHER_FLEX_BASIS_AUTO : -1;
        return {code, number(), number(), number(), token() == "1"};
    }

    aether_flex_automatic_minimum_input_s minimum() {
        return {token() == "1", number(), number(), number(), number()};
    }

    aether_flex_item_input_s item() {
        return {basis(), number(), minimum(), number(), number(), number(), number(), number()};
    }
};

const char* flag(bool value) { return value ? "b1" : "b0"; }

void defaults(const std::string& id, const aether_flex_basis_resolution_input_s& basis) {
    aether_flex_item_input_s item{};
    item.basis = basis;
    const auto& m = item.automatic_minimum;
    auto kind = basis.kind == AETHER_FLEX_BASIS_CONTENT ? "content"
              : basis.kind == AETHER_FLEX_BASIS_LENGTH ? "length" : "auto";
    float preferred = basis.kind == AETHER_FLEX_BASIS_CONTENT ? NAN
                    : basis.kind == AETHER_FLEX_BASIS_LENGTH
                    ? (basis.length_is_definite ? basis.resolved_length : NAN)
                    : basis.specified_main_size;
    std::cout << id << " new " << kind << ' ' << flag(!std::isnan(preferred)) << ' '
              << (std::isnan(preferred) ? 0.f : preferred) << ' ' << basis.content_main_size
              << ' ' << flag(!std::isnan(item.min_main_size)) << ' ' << flag(m.is_scroll_container)
              << ' ' << m.content_size_suggestion << ' ' << flag(!std::isnan(m.specified_size_suggestion))
              << ' ' << flag(!std::isnan(m.transferred_size_suggestion)) << ' ' << flag(!std::isnan(m.max_main_size))
              << ' ' << flag(!std::isnan(item.max_main_size)) << ' ' << item.outer_main_size
              << ' ' << item.flex_grow << ' ' << item.flex_shrink << ' ' << item.main_decoration_size << '\n';
}

void dump(const std::string& id, const aether_flex_resolve_result_s& output) {
    std::cout << id << " resolve ok " << output.items.size() << ' ' << output.lines.size() << '\n';
    for (size_t i = 0; i < output.items.size(); ++i) {
        const auto& item = output.items[i];
        std::cout << id << " item " << i << ' ' << item.flex_base_size << ' '
                  << item.hypothetical_main_size << ' ' << item.target_main_size << ' '
                  << flag(item.frozen) << ' ' << item.inner_flex_base_size << '\n';
    }
    for (size_t i = 0; i < output.lines.size(); ++i) {
        const auto& line = output.lines[i];
        std::cout << id << " line " << i << ' ' << line.hypothetical_outer_main_size
                  << ' ' << line.item_indices.size();
        for (size_t index : line.item_indices) std::cout << ' ' << index;
        std::cout << '\n';
    }
}

} // namespace

int main() {
    std::cout << std::setprecision(std::numeric_limits<float>::max_digits10);
    std::vector<aether_flex_item_input_s> items;
    for (std::string row; std::getline(std::cin, row);) {
        Input input{std::istringstream(row)};
        auto op = input.token();
        if (op == "items") {
            items.clear();
        } else if (op == "item") {
            items.push_back(input.item());
        } else {
            auto id = input.token();
            bool null = op == "null";
            if (null) op = "resolve";
            try {
                if (op == "new") {
                    defaults(id, input.basis());
                } else if (op == "resolve") {
                    dump(id, aether_resolve_flexible_lengths(
                        {null ? nullptr : &items, input.number(), input.number(), input.token() == "1"}));
                } else {
                    float size;
                    if (op == "base") {
                        size = aether_flex_resolve_base_size(input.basis());
                    } else if (op == "minimum") {
                        size = aether_flex_resolve_automatic_minimum(input.minimum());
                    } else if (op == "hypothetical") {
                        float base = input.number();
                        size = aether_flex_resolve_hypothetical_size(base, input.item());
                    } else {
                        throw std::invalid_argument(op);
                    }
                    std::cout << id << ' ' << op << " ok " << size << '\n';
                }
            } catch (const std::overflow_error&) {
                std::cout << id << ' ' << op << " err NonFiniteHypothetical\n";
            }
        }
        std::string extra;
        if (input.stream >> extra) throw std::invalid_argument(extra);
    }
}
