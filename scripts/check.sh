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
python3 scripts/flex_cases.py "$@" > "$build/flex-input"
(
    cd tests
    nexo lock --check
    nexo check
    nexo run --no-hot < "$build/flex-input" > "$build/run"
    nexo build -o "$build/compiled"
    "$build/compiled" < "$build/flex-input" > "$build/build"
)

cxx=("${CXX:-g++}" -std=c++20 -I"$native/include" -I"$native/src")
"${cxx[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections tests/reference.cpp \
    "$native/src"/{layout/box_model,css/css_length,primitives/geometry}.cpp -o "$build/geometry"
"${cxx[@]}" -c "$native/src/layout/flex_resolver.cpp" -o "$build/flex.o"
"${cxx[@]}" "$native/tests/test_flex_resolver.cpp" "$build/flex.o" -o "$build/test-flex"
"$build/test-flex"
echo "test_flex_resolver.cpp original superado"
"${cxx[@]}" tests/flex_reference.cpp "$build/flex.o" -o "$build/flex"
{
    echo "@geometry"
    "$build/geometry"
    echo "@flex"
    "$build/flex" < "$build/flex-input"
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

python3 scripts/examples.py
