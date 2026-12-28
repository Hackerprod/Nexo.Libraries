#pragma once
#include "declaration_bridge.h"
#include <cassert>
#include <tuple>

namespace {
auto key(const compiled_property_declaration_s& d) {
    return std::tie(d.property_id, d.important, d.declaration_order, d.value.mode,
                    d.value.typed_value, d.value.deferred_source, d.value.typography_source);
}
auto key(const custom_property_declaration_s& d) {
    return std::tie(d.name, d.important, d.declaration_order, d.source, d.original_source);
}
auto key(const compiled_shorthand_declaration_s& d) {
    return std::tie(d.name, d.important, d.declaration_order, d.source);
}
auto key(const compiled_content_declaration_s& d) {
    return std::tie(d.important, d.declaration_order, d.source);
}
template<class T>
void same(const std::vector<T>& a, const std::vector<T>& b) {
    assert(a.size() == b.size());
    for (size_t i = 0; i < a.size(); ++i) assert(key(a[i]) == key(b[i]));
}
}
