// Única unidad de compilación de este original. Sus cinco auxiliares de enlace
// interno se usan aquí directamente, sin cambiar el código de AetherUI.
#include "style_source_compiler.cpp"
#include "declaration_bridge.h"

ReadBlock read_declarations(const std::string& source) {
    ReadBlock out;
    style_source_budget_s budget;
    try {
        out.bytes = source_charge_bytes(source.c_str(), budget);
    } catch (const source_budget_exhausted&) {
        return {"SourceTooLong"};
    }
    const auto original = source.substr(0, out.bytes);
    auto accounting = style_source_accounting_s::tracked();
    const auto clean = remove_comments_accounted(original, &accounting);
    out.lexical_error = (accounting.losses & uint32_t(style_source_loss::incomplete_parse)) != 0;
    std::vector<declaration_span> spans;
    try {
        spans = declaration_spans(clean, budget, nullptr);
    } catch (const source_budget_exhausted&) {
        return {"TooManyDeclarations"};
    }
    // Proyección del intervalo de compile_declarations anterior al registro.
    out.segments = spans.size();
    for (size_t i = 0; i < spans.size(); ++i) {
        const auto& span = spans[i];
        std::string name;
        if (!span.valid || span.colon == std::string::npos ||
            !declaration_name(clean, span, name) || name.empty()) {
            ++out.malformed;
            continue;
        }
        auto value = clean.substr(span.colon + 1, span.end - span.colon - 1);
        const bool important = css_strip_important(value);
        const bool custom = name.size() > 2 && name.starts_with("--");
        if (!custom && value.empty()) {
            ++out.empty;
            continue;
        }
        if (!custom) name = str_to_lower(name);
        std::optional<std::string> alternative;
        if (custom || name == "backdrop-filter" || name == "-webkit-backdrop-filter") {
            auto raw = original.substr(span.colon + 1, span.end - span.colon - 1);
            css_strip_important(raw);
            if (!custom) value = std::move(raw);
            else if (raw != value) alternative = std::move(raw);
        }
        out.items.push_back({i, span.begin, span.colon, span.end, name, value, alternative,
                             important, custom, variable_has_reference(value),
                             validate_pending_declaration_value(value)});
    }
    return out;
}

compiled_rule_s compile_direct(const std::string& source, style_property_registry_s& registry) {
    style_source_budget_s budget;
    auto accounting = style_source_accounting_s::tracked();
    const auto original = source.substr(0, source_charge_bytes(source.c_str(), budget));
    const auto clean = remove_comments_accounted(original, &accounting);
    auto compiled = compile_declarations(clean, original, &registry, nullptr, nullptr, accounting, budget, nullptr);
    compiled_rule_s rule;
    rule.declarations = std::move(compiled.properties);
    rule.custom_declarations = std::move(compiled.custom);
    rule.shorthand_declarations = std::move(compiled.shorthands);
    rule.content_declarations = std::move(compiled.content);
    return rule;
}
