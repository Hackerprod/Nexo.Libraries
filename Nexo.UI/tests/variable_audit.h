#pragma once
#include "variable_original.h"
#include "value_audit_internal.h"
#include "style_property_registry_internal.h"
#include "codec.h"
#include <algorithm>
#include <iostream>
#include <map>
#include <tuple>

namespace {
using namespace original;
using Values = std::map<Text, std::pair<Status, Text>>;
using Event = std::tuple<Text, Text, std::optional<Text>>;
struct Audit {
    std::array<aether_node_t, 2> nodes;
    std::array<Text, 2> markers;
    std::array<std::vector<Values>, 2> scopes;
    std::array<std::vector<Event>, 2> events;
    size_t other_scopes = 0;
    bool unexpected = false;
};
Values capture(const FrozenCustomPropertyScope* scope) {
    Values result;
    for (const auto& local : scope->local_entries())
        result.emplace(Text(local.name()), std::pair{local.status(), Text(local.value())});
    return result;
}
void on_scope(void* data, const FrozenCustomPropertyScope* scope) {
    auto& audit = *static_cast<Audit*>(data);
    for (int i : {0, 1}) {
        if (scope->find_local(audit.markers[i])) {
            audit.scopes[i].push_back(capture(scope));
            return;
        }
    }
    ++audit.other_scopes;
    if (scope->local_count()) audit.unexpected = true;
}
void on_value(void* data, aether_node_t node, const Text& destination, const Text& source,
              const Text* output) {
    auto& audit = *static_cast<Audit*>(data);
    for (int i : {0, 1}) {
        if (node == audit.nodes[i]) {
            audit.events[i].emplace_back(destination, source, output ? std::optional<Text>(*output) : std::nullopt);
            return;
        }
    }
    audit.unexpected = true;
}
}
