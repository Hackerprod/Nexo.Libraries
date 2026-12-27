#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ref=${AETHER:-../AetherUI}
native="$ref/native"
build=$(mktemp -d "$PWD/.parity.XXXXXX")
trap 'rm -rf "$build"' EXIT
echo "AetherUI $(git -C "$ref" rev-parse HEAD)"
nexo check
(
    cd tests
    nexo lock --check
    nexo run > "$build/run"
    nexo build -o "$build/compiled"
    "$build/compiled" > "$build/build"
)
"${CXX:-g++}" -std=c++20 -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -I"$native/include" -I"$native/src" tests/reference.cpp \
    "$native/src"/{layout/box_model,css/css_length,primitives/geometry}.cpp -o "$build/reference"
"$build/reference" > "$build/expected"
python3 scripts/compare.py "$build"

# La copia temporal debe fallar al invertir únicamente el signo de un cero.
sed -i '2s/ 0/ -0/' "$build/run"
if python3 scripts/compare.py "$build" 2>"$build/error"; then
    echo "El comparador aceptó la fila alterada" >&2
    exit 1
fi
grep -F 'run, fila 2:' "$build/error" >/dev/null || { cat "$build/error" >&2; exit 1; }
echo "Control negativo correcto, se rechazó la fila 2"
