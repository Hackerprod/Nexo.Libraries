// Cobertura parcial deliberada. Las demás funciones utilizan el runtime de
// estilos completo, fuera del lector de declaraciones.
#define main variable_strings_original_main
#include "test_css_variable_strings.cpp"
#undef main

int main() {
    string_decoder();
    identifier_decoder();
    lexical();
    string_hex_spans();
    std::puts("PASS parcial string_decoder identifier_decoder lexical string_hex_spans");
}
