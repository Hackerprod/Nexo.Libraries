#!/usr/bin/env bash
# Estas tres pruebas usan la ABI del núcleo completo. Las de preámbulos
# en check.sh enlazan solo los objetos originales necesarios.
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
build=$(mktemp -d "$tmp/.media.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
cmake -S "$ref/native" -B "$build" -G 'Unix Makefiles' -DCMAKE_BUILD_TYPE= \
    -DBUILD_TESTING=ON -DAETHERUI_BUILD_TESTS=ON '-DCMAKE_CXX_FLAGS=-UNDEBUG -ffp-contract=off'
grep -E '^(AETHERUI_BUILD_TESTS|BUILD_TESTING|CMAKE_BUILD_TYPE|CMAKE_CXX_COMPILER|CMAKE_CXX_FLAGS):' \
    "$build/CMakeCache.txt"
for option in AETHERUI_BUILD_TESTS:BOOL=ON BUILD_TESTING:BOOL=ON CMAKE_BUILD_TYPE:STRING=; do
    grep -Fqx "$option" "$build/CMakeCache.txt"
done
tests=(aether_media_percentage_lengths_test aether_media_typed_values_test aether_media_dpi_test)
cmake --build "$build" --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-2}" --target "${tests[@]}"
for target in aether_core "${tests[@]}"; do
    flags="$build/CMakeFiles/$target.dir/flags.make"
    grep -F -- '-UNDEBUG' "$flags"
    grep -Fq -- '-ffp-contract=off' "$flags"
    if grep -Eq -- '-D[[:space:]]*NDEBUG' "$flags"; then
        echo "NDEBUG activo en $target" >&2
        exit 1
    fi
done
for target in "${tests[@]}"; do
    exe="$build/$target"
    test -x "$exe"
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
    "$exe" 2>&1 | tee "$exe.log"
    case $target in
        aether_media_percentage_lengths_test)
            summary='MEDIA B observations=12 failures=0 C observations=4 failures=0 TOTAL observations=16 failures=0' ;;
        aether_media_typed_values_test) summary='MEDIA V3 ABI observations=10583 failures=0' ;;
        aether_media_dpi_test) summary='fails=0' ;;
    esac
    grep -Fqx "$summary" "$exe.log"
done
python3 -B "$scripts/ui_paths.py" verify "$ref" >/dev/null
