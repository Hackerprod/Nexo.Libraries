#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ref=${AETHER:-../AetherUI}
native="$ref/native"
build=$(mktemp -d "$PWD/.parity.XXXXXX")
trap 'rm -rf "$build"' EXIT
echo "AetherUI $(git -C "$ref" rev-parse HEAD)"
nexo version
nexo check
nexo fmt css.n css/*.n tests/{main,flexcases,lengthcases}.n --check
python3 scripts/flex_cases.py "$@" > "$build/flex-input"
python3 scripts/length_cases.py "$@" > "$build/lengths-input"
{
    cat "$build/flex-input"
    echo "@lengths"
    cat "$build/lengths-input"
} > "$build/input"
(
    cd tests
    nexo lock --check
    nexo check
    nexo run --no-hot < "$build/input" > "$build/run"
    nexo build -o "$build/compiled"
    "$build/compiled" < "$build/input" > "$build/build"
)

cxx=("${CXX:-g++}" -std=c++20 -I"$native/include" -I"$native/src")
"${cxx[@]}" -ffunction-sections -fdata-sections -c "$native/src/css/css_length.cpp" -o "$build/css_length.o"
"${cxx[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections tests/reference.cpp \
    "$native/src"/{layout/box_model,primitives/geometry}.cpp "$build/css_length.o" -o "$build/geometry"
"${cxx[@]}" -c "$native/src/layout/flex_resolver.cpp" -o "$build/flex.o"
"${cxx[@]}" "$native/tests/test_flex_resolver.cpp" "$build/flex.o" -o "$build/test-flex"
"$build/test-flex"
echo "test_flex_resolver.cpp original superado"
"${cxx[@]}" tests/flex_reference.cpp "$build/flex.o" -o "$build/flex"
"${cxx[@]}" "$native/tests/test_css_calc_trivia.cpp" "$build/css_length.o" -o "$build/test-trivia"
"$build/test-trivia"
echo "test_css_calc_trivia.cpp original superado"
"${cxx[@]}" "$native/tests/test_css_numeric_conversion.cpp" "$build/css_length.o" \
    "$native/src"/{css/color_rgba,style_runtime/css_variable_tokens}.cpp -o "$build/test-conversion"
"$build/test-conversion"
"${cxx[@]}" tests/length_reference.cpp "$build/css_length.o" -o "$build/lengths"
{
    echo "@geometry"
    "$build/geometry"
    echo "@flex"
    "$build/flex" < "$build/flex-input"
    echo "@lengths"
    "$build/lengths" < "$build/lengths-input"
} > "$build/expected"
python3 scripts/compare.py "$build"

# Cada control altera una sola columna en una copia temporal independiente.
cp "$build/run" "$build/valid"
reject_change() {
    local field=$1 mutation=$2 message=$3
    awk "$mutation {print}" "$build/valid" > "$build/run"
    if python3 scripts/compare.py "$build" >/dev/null 2>"$build/error"; then
        echo "El comparador aceptó el cambio en $field" >&2
        exit 1
    fi
    grep -F "$message" "$build/error" >/dev/null || { cat "$build/error" >&2; exit 1; }
    echo "Control negativo correcto ($field), $(cat "$build/error")"
}
reject_change "cero con signo" 'NR == 3 { $3 = "-0" }' 'etapa 1, run, caso geometría, fila 2:'
reject_change "congelado" '$1 == "grow" && $2 == "item" && $3 == 0 { $7 = "b0" }' 'etapa 2, run, caso grow, fila'
reject_change "objetivo" '$1 == "grow" && $2 == "item" && $3 == 0 { $6 = "101" }' 'etapa 2, run, caso grow, fila'
reject_change "unidad" '$1 == "unit-px" { $6 = "em" }' 'etapa 3, run, caso unit-px, fila'
reject_change "bit de Original" '$1 == "round-literal" { $5 = "4607182419068452865" }' 'etapa 3, run, caso round-literal, fila'
reject_change "coeficiente px" '$1 == "half-calc0" { $7 = "4620693217682128896" }' 'etapa 3, run, caso half-calc0, fila'

python3 scripts/examples.py
