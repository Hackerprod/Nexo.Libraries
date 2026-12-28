#!/usr/bin/env bash
# Integración del motor completo. Independiente del consumidor y su compilación.
set -euo pipefail
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
scripts=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit "$?"
ref=$(python3 -B "$scripts/ui_paths.py" aether) || exit "$?"
rev=$(python3 -B "$scripts/ui_paths.py" verify "$ref") || exit "$?"
CDPATH= cd -- "$scripts/.."
echo "AetherUI $rev"
native=$ref/native
build=$(mktemp -d "${TMPDIR:-$PWD}/.parity.XXXXXX")
trap 'rm -rf "$build"' EXIT
export CXX=${CXX:-g++}
cmake -S "$native" -B "$build" -G 'Unix Makefiles' -DCMAKE_BUILD_TYPE= \
    -DBUILD_TESTING=ON -DAETHERUI_BUILD_TESTS=ON -DCMAKE_CXX_FLAGS=-UNDEBUG
grep -E '^(AETHERUI_BUILD_TESTS|BUILD_TESTING|CMAKE_BUILD_TYPE|CMAKE_CXX_COMPILER|CMAKE_CXX_FLAGS):' \
    "$build/CMakeCache.txt"
tests=(computed_custom_property_scope css_variable_boundaries css_variable_strings custom_property_case
       inherited_custom_properties shorthand_var tailwind_var_chains backdrop_blur_semantics)
targets=(aether_core)
for name in "${tests[@]}"; do targets+=("aether_${name}_test"); done
cmake --build "$build" --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-2}" --target "${targets[@]}"
for target in "${targets[@]}"; do
    flags="$build/CMakeFiles/$target.dir/flags.make"
    grep -q -- '-UNDEBUG' "$flags"
    if grep -q -- '-DNDEBUG' "$flags"; then
        echo "NDEBUG activo en $target" >&2
        exit 1
    fi
done
for name in "${tests[@]}"; do
    exe="$build/aether_${name}_test"
    "$exe" >"$exe.log" 2>&1 || { cat "$exe.log"; exit 1; }
    case $name in
        computed_custom_property_scope) expected='computed custom property scope: 7937 checks passed' ;;
        css_variable_boundaries) expected='PASS variable boundaries: 57991 checks' ;;
        css_variable_strings) expected='PASS CSS variable strings G1-G12, decoded identifiers and measured5' ;;
        custom_property_case) expected='OK: custom property decoded case-sensitive identity (3312 checks)' ;;
        inherited_custom_properties)
            grep -Fx 'SUMMARY 18 checks, 0 failures' "$exe.log"
            expected='SUMMARY inherited custom properties: 183 checks, 0 failures' ;;
        shorthand_var) expected='PASS  shorthand-with-var resolves to gradient' ;;
        tailwind_var_chains) expected='tailwind var chains: 98 cases, 1692 checks passed' ;;
        backdrop_blur_semantics) expected='PASS blur semantics: 208 cases, 8071 active checks' ;;
    esac
    grep -Fx "$expected" "$exe.log" || { cat "$exe.log"; exit 1; }
done

# Con visibilidad oculta el símbolo del observador solo está en los objetos.
# La carpeta nueva contiene exclusivamente objetos del objetivo indicado.
mapfile -d '' objects < <(find "$build/CMakeFiles/aether_core.dir" -type f -name '*.o' -print0 | sort -z)
test "${#objects[@]}" -gt 0
echo "aether_core, ${#objects[@]} objetos"
cat "$build/CMakeFiles/aether_core.dir/flags.make"
"$CXX" -std=c++20 -pthread -UNDEBUG -ffp-contract=off -I"$native/include" -I"$native/src" \
    -I"$native/src/style_runtime" tests/variable_runtime.cpp "${objects[@]}" -o "$build/audit"
ldd "$build/audit"
python3 -B scripts/variable_events.py | "$build/audit" | tee "$build/audit.log"
grep -Fqx 'PASS auditoría 14 casos, 28 ámbitos, 21 valores, 5 backdrop, 4 distintos' "$build/audit.log"
python3 -B "$scripts/ui_paths.py" verify "$ref" >/dev/null
