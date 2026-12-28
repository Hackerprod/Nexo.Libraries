#pragma once
#include "style_runtime_types.h"

// El puente devuelve datos propios. Ningún puntero del lector sobrevive
// al texto que lo originó.
struct ReadDeclaration {
    size_t segment, begin, colon, end;
    std::string name, value;
    std::optional<std::string> original;
    bool important, custom, variable, valid;
};

struct ReadBlock {
    std::string error;
    size_t bytes = 0, segments = 0, malformed = 0, empty = 0;
    bool lexical_error = false;
    std::vector<ReadDeclaration> items;
};

ReadBlock read_declarations(const std::string& source);
compiled_rule_s compile_direct(const std::string& source, style_property_registry_s& registry);
