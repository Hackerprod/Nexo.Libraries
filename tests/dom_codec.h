#pragma once
#include "dom/dom_types.h"
#include "codec.h"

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

template<class T>
T number(const std::string& arg) {
    T value{};
    auto end = arg.data() + arg.size();
    auto [pos, error] = std::from_chars(arg.data(), end, value);
    require(error == std::errc{} && pos == end, "entero fuera del dominio");
    return value;
}

uint32_t state(Node n) { return std::bit_cast<uint32_t>(aether_element_get_state(n)); }

} // namespace
