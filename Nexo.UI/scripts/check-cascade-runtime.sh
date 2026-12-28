#!/usr/bin/env bash
# Auditoría del motor y límites posteriores al registro. Uso exclusivo de verificación.
set -euo pipefail
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
scripts=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit "$?"
ref=$(python3 -B "$scripts/ui_paths.py" aether) || exit "$?"
rev=$(python3 -B "$scripts/ui_paths.py" verify "$ref") || exit "$?"
CDPATH= cd -- "$scripts/.."
echo "AetherUI $rev"
export CXX=${CXX:-g++}
tmp=${TMPDIR:-/tmp}
[[ $tmp == /* ]] || { echo 'TMPDIR debe ser absoluto' >&2; exit 2; }
build=$(mktemp -d "$tmp/.cascade.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
native="$ref/native"
cmake -S "$ref/native" -B "$build" -G 'Unix Makefiles' -DCMAKE_BUILD_TYPE= \
    -DBUILD_TESTING=ON -DAETHERUI_BUILD_TESTS=ON '-DCMAKE_CXX_FLAGS=-UNDEBUG -ffp-contract=off'
grep -E '^(AETHERUI_BUILD_TESTS|BUILD_TESTING|CMAKE_BUILD_TYPE|CMAKE_CXX_COMPILER|CMAKE_CXX_FLAGS):' \
    "$build/CMakeCache.txt"
for option in AETHERUI_BUILD_TESTS:BOOL=ON BUILD_TESTING:BOOL=ON CMAKE_BUILD_TYPE:STRING=; do
    grep -Fqx "$option" "$build/CMakeCache.txt"
done
private=aether_stylesheet_source_order_runtime_test
public=(aether_stylesheet_source_order_test aether_important_test)
tests=(aether_core "$private" "${public[@]}")
cmake --build "$build" --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-2}" --target "${tests[@]}"
for target in "${tests[@]}"; do
    flags="$build/CMakeFiles/$target.dir/flags.make"
    cat "$flags" "$build/CMakeFiles/$target.dir/link.txt"
    grep -F -- '-UNDEBUG' "$flags"
    grep -Fq -- '-ffp-contract=off' "$flags"
    if grep -Eq -- '-D[[:space:]]*NDEBUG' "$flags"; then
        echo "NDEBUG activo en $target" >&2
        exit 1
    fi
done
verify_library() {
    local exe=$1
    ldd "$exe" | tee "$exe.ldd"
    python3 -B - "$exe.ldd" "$build/libaether_core.so" <<'PY'
import re
import sys
from pathlib import Path
loaded, = re.findall(r"^\s*libaether_core\.so[.0-9]* => (.+) \(0x[0-9a-f]+\)$",
                     Path(sys.argv[1]).read_text(), re.M)
if not Path(loaded).samefile(sys.argv[2]):
    raise SystemExit(f"Core ajeno a esta compilación en {loaded}")
PY
}
for target in "${public[@]}"; do
    exe="$build/$target"
    verify_library "$exe"
    "$exe" 2>&1 | tee "$exe.log"
    case $target in
        aether_stylesheet_source_order_test) expected='stylesheet source order: 228 checks, 0 failures' ;;
        aether_important_test) expected='PASS: important public ABI (5063 checks, including original 96 observations)' ;;
    esac
    grep -Fqx "$expected" "$exe.log"
done

# Única discrepancia del original privado de esta revisión. Ninguna otra
# salida o estado queda cubierto por esta comprobación.
ldd "$build/$private"
state=0
"$build/$private" >"$build/private.out" 2>"$build/private.err" || state=$?
echo "Original privado $private, estado $state"
cat "$build/private.out" "$build/private.err"
test "$state" -eq 1
test ! -s "$build/private.out"
printf '%s\n' 'FAIL source order runtime: controlled add rejection' | cmp - "$build/private.err"
python3 -B scripts/cascade_partial.py "$build" "$native"
ldd "$build/partial"
"$build/partial" | tee "$build/partial.log"
grep -Fqx 'Séptimo reject tras 78 comprobaciones, 170 bytes admitidos, hoja 2' "$build/partial.log"
grep -Fqx 'Subconjunto privado 225 comprobaciones' "$build/partial.log"

cxx=("$CXX" -std=c++20 -I"$native/include" -I"$native/src" -I"$native/src/style_runtime" -I"$native/tests"
     -pthread -ffunction-sections -fdata-sections -UNDEBUG -ffp-contract=off)
"${cxx[@]}" tests/cascade_content.cpp -L"$build" -laether_core -Wl,-rpath,"$build" -o "$build/content"
verify_library "$build/content"
"$build/content" | tee "$build/content.log"
grep -Fqx 'PASS 16 textos públicos de before y after' "$build/content.log"

# El registro privado del oráculo se enlaza aparte del registro del motor.
# Se reciben los mismos 16 escenarios incluidos en la serie habitual.
sources=(style_runtime/{css_variable_tokens,variable_resolver,custom_property_scope,frozen_runtime_metadata}
         style_runtime/{selector_parser,selector_matcher,rule_index,media_condition,cascade}
         css/{frozen_c_string,color_rgba,css_length,linear_gradient} abi/aether_abi
         dom/{document_node,element_node,node,html_parser})
bridge=()
for source in "${sources[@]}"; do
    obj="$build/${source##*/}.o"
    options=()
    if [[ $source == style_runtime/selector_matcher ]]; then options=(-O1); fi
    "${cxx[@]}" "${options[@]}" -c "$native/src/$source.cpp" -o "$obj"
    bridge+=("$obj")
done
echo "Enlace adaptador declaration_bridge.cpp ${bridge[*]##*/}"
"${cxx[@]}" -Wl,--gc-sections tests/cascade_reference.cpp tests/declaration_bridge.cpp "${bridge[@]}" \
    -o "$build/reference"
python3 -B scripts/cascade_cases.py --aether "$ref" --audit >"$build/audit-input"
python3 -B scripts/cascade_transport.py audit "$build/audit-input"
"$build/reference" <"$build/audit-input" >"$build/results"
python3 -B scripts/cascade_transport.py output "$build/results"
python3 -B scripts/cascade_events.py "$build/results" >"$build/events"

# El observador tiene visibilidad interna. Solo enlazar objetos de Core.
find "$build/CMakeFiles/aether_core.dir" -type f -name '*.o' -print0 | sort -z >"$build/objects"
mapfile -d '' objects <"$build/objects"
test "${#objects[@]}" -gt 0
echo "aether_core, ${#objects[@]} objetos"
"${cxx[@]}" tests/cascade_runtime.cpp "${objects[@]}" -o "$build/observe"
ldd "$build/observe"
"$build/observe" <"$build/events" | tee "$build/observe.log"
grep -Fqx 'PASS presupuestos 170 y 166 bytes, 1 regla y 6 propiedades, 2 rechazos con 128' "$build/observe.log"
grep -Fqx 'PASS 16 escenarios, 64 ámbitos, 128 valores, 64 backdrop distintos' "$build/observe.log"
python3 -B "$scripts/ui_paths.py" verify "$ref" >/dev/null
