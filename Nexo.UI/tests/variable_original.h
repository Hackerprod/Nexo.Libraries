#pragma once
// Dos familias de funciones reales del motor. Esta capa solo proyecta
// ganadores, conserva los saldos externos y contrasta las dos observaciones.
#include "css_variable_tokens.h"
#include "frozen_runtime_metadata.h"
#include "style_runtime_types.h"
#include "style_string_utils_internal.h"
#include <array>
#include <limits>
#include <optional>
#include <stdexcept>

#ifdef NDEBUG
#error Esta comparación requiere aserciones activas
#endif

namespace original {
using namespace aether::style;
using Text = std::string;
using Status = custom_property_status;
using SourceMap = custom_property_sources_s;
using Sources = std::array<SourceMap, 2>;
using Terminal = computed_custom_property_s;
using Names = std::vector<Text>;
constexpr size_t normal_work = 1048576;
static_assert(std::numeric_limits<size_t>::digits == 64);

inline void verify(bool ok, const Text& reason) {
    if (!ok) throw std::runtime_error(reason);
}

struct Limits {
    int32_t depth = 32, bytes = 65536;
    size_t work = normal_work;
};

struct Result {
    Status status;
    Text value;
    size_t left;
    bool operator==(const Result&) const = default;
};

inline void add(Sources& sources, const Text& key, const Text& text, bool initial,
                const std::optional<Text>& alt = {}) {
    for (int channel : {0, 1}) {
        const Text& value = channel && !initial && alt ? *alt : text;
        verify(sources[channel].emplace(key, custom_property_source_s{value, initial}).second,
               "clave de fuente duplicada");
    }
}

inline Sources classify(const std::vector<custom_property_declaration_s>& declarations,
                        Names& local, int drop = -1) {
    Sources sources;
    std::unordered_map<Text, int> winners;
    verify(drop >= -1 && drop < int(declarations.size()), "posición descartada");
    for (int i = 0; i < int(declarations.size()); ++i) {
        if (i == drop) continue;
        const auto& d = declarations[i];
        verify(winners.emplace(d.name, i).second, "clave decodificada duplicada");
        auto trimmed = str_trim(d.source);
        if (str_iequals(trimmed, "inherit") || str_iequals(trimmed, "unset")) continue;
        const bool initial = str_iequals(trimmed, "initial") || str_iequals(trimmed, "revert");
        local.push_back(d.name);
        add(sources, d.name, d.source, initial, d.original_source);
    }
    if (drop != -1) {
        const auto& name = declarations[drop].name;
        verify((name == "--Brand" || name == "--j") && winners.contains(name) &&
               declarations[winners.at(name)].source == "37px", "proyección de duplicados");
    }
    return sources;
}

struct Memo {
    std::unordered_map<Text, size_t> remaining;
    std::shared_ptr<const Memo> parent;
};
struct Scope {
    FrozenScopeRef frozen;
    computed_custom_property_scope_ptr computed;
    std::shared_ptr<const Memo> memo;
};
using Version = std::array<Scope, 2>;

inline std::optional<Result> root(const Scope& parent, const SourceMap& sources,
                                  const Text& name, Limits limits) {
    if (!sources.contains(name)) return {};
    css_variable_budget a{limits.work, false}, b{limits.work, false};
    const auto x = resolve_frozen_custom_property_root_with_budget(
        name, sources, parent.frozen.get(), limits.depth, limits.bytes, a);
    const auto y = resolve_custom_property_root_with_budget(
        name, sources, parent.computed.get(), limits.depth, limits.bytes, b);
    verify(x.status == y.status && x.value == y.value && a.remaining == b.remaining &&
           a.exhausted == b.exhausted && a.exhausted == (x.status == Status::work_exhausted) &&
           (x.status == Status::valid || x.value.empty()), "raíces congelada y calculada");
    return Result{x.status, x.value, a.remaining};
}

inline Result resolve(const Scope& scope, const Text& text, Limits limits = {}) {
    css_variable_budget a{limits.work, false}, b{limits.work, false};
    Text x = "viejo", y = "otro";
    bool first = resolve_frozen_computed_value(text.c_str(), scope.frozen.get(),
                                               limits.depth, limits.bytes, x, &a);
    bool second = resolve_computed_value_with_budget(text.c_str(), scope.computed.get(),
                                                     limits.depth, limits.bytes, b, y);
    verify(first == second && x == y && a.remaining == b.remaining && a.exhausted == b.exhausted &&
           (first ? !a.exhausted : x.empty()), "consumidores congelado y calculado");
    if (limits.work == normal_work) {
        Text plain = "anterior";
        verify(resolve_computed_value(text.c_str(), scope.computed.get(),
               limits.depth, limits.bytes, plain) == first && x == plain, "consumidor predeterminado");
    }
    return {first ? Status::valid : a.exhausted ? Status::work_exhausted : Status::invalid, x, a.remaining};
}

inline void agree(const FrozenCustomPropertyScope* frozen,
                  const computed_custom_property_scope_s* computed, const CustomPropertyInput& input) {
    verify(frozen && computed && frozen->local_count() == input.size() &&
           computed->local.size() == input.size(), "tamaño del ámbito");
    for (const auto& [name, value] : input) {
        auto* x = frozen->find_local(name);
        const auto& y = computed->local.at(name);
        verify(x && x->status() == value.status && x->value() == value.value &&
               y.status == value.status && y.value == value.value, "terminal publicado");
    }
}

inline Scope publish(const Scope& parent, CustomPropertyInput local, std::shared_ptr<const Memo> memo) {
    Scope result;
    verify(freeze_custom_scope(local, parent.frozen, result.frozen) == AETHER_OK, "freeze_custom_scope");
    auto computed = std::make_shared<computed_custom_property_scope_s>(parent.computed);
    computed->local = std::move(local);
    result.computed = computed;
    result.memo = std::move(memo);
    agree(result.frozen.get(), result.computed.get(), computed->local);
    return result;
}

inline Scope compute(const Scope& parent, const SourceMap& sources, Limits limits = {}) {
    CustomPropertyInput local;
    auto memo = std::make_shared<Memo>();
    memo->parent = parent.memo;
    for (const auto& [name, source] : sources) {
        auto value = root(parent, sources, name, limits).value();
        memo->remaining.emplace(name, value.left);
        local.emplace(name, Terminal{value.status, std::move(value.value)});
    }
    if (limits.work == normal_work) {
        auto x = compute_frozen_custom_property_scope(sources, parent.frozen, limits.depth, limits.bytes, nullptr);
        auto y = compute_custom_property_scope(sources, parent.computed, limits.depth, limits.bytes);
        agree(x.get(), y.get(), local);
    }
    // No encadenar metadatos vacíos. Los niveles reales los conserva AetherUI.
    return publish(parent, std::move(local), sources.empty() ? parent.memo : memo);
}

inline std::optional<Result> lookup(const Scope& scope, const Text& name, bool local) {
    auto* frozen = scope.frozen.get();
    auto* computed = scope.computed.get();
    while (frozen && computed) {
        auto* x = frozen->find_local(name);
        auto y = computed->local.find(name);
        verify(bool(x) == (y != computed->local.end()), "presencia del terminal");
        if (x) {
            verify(x->status() == y->second.status && x->value() == y->second.value, "lectura del terminal");
            for (auto* p = scope.memo.get(); p; p = p->parent.get())
                if (auto it = p->remaining.find(name); it != p->remaining.end())
                    return Result{x->status(), Text(x->value()), it->second};
            throw std::runtime_error("falta saldo de la raíz");
        }
        if (local) return {};
        frozen = frozen->parent();
        computed = computed->parent();
    }
    verify(!frozen && !computed, "fin de la cadena de ámbitos");
    return {};
}
} // namespace original
