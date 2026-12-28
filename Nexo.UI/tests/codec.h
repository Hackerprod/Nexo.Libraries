#pragma once
#include <bit>
#include <charconv>
#include <cstdint>
#include <stdexcept>
#include <string>

namespace {
std::string decode(const std::string& hex) {
    if (hex == "_") return {};
    if (hex.size() % 2 != 0) throw std::invalid_argument(hex);
    std::string text;
    text.reserve(hex.size() / 2);
    for (size_t i = 0; i < hex.size(); i += 2) {
        unsigned byte;
        auto p = hex.data() + i;
        auto [end, error] = std::from_chars(p, p + 2, byte, 16);
        if (error != std::errc{} || end != p + 2) throw std::invalid_argument(hex);
        text.push_back(static_cast<char>(byte));
    }
    return text;
}

std::string encode(const std::string& text) {
    if (text.empty()) return "_";
    constexpr char digits[] = "0123456789abcdef";
    std::string out;
    out.reserve(2 * text.size());
    for (unsigned char byte : text) {
        out += digits[byte >> 4];
        out += digits[byte & 15];
    }
    return out;
}

uint64_t bits(double x) { return std::bit_cast<uint64_t>(x); }
} // namespace
