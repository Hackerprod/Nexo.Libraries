#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ref=${AETHER:-../AetherUI}
native="$ref/native"
build=$(mktemp -d "${TMPDIR:-$PWD}/.parity.XXXXXX")
trap 'rm -rf "$build"' EXIT
echo "AetherUI $(git -C "$ref" rev-parse HEAD)"
nexo version
nexo check
nexo test | tee "$build/nexo-tests"
grep -Eq 'bien[[:space:]]+css[.]tokens[.]TestBoundedNumber' "$build/nexo-tests"
for test in TestOwnerAndBounds TestNonreciprocalRemove; do
    grep -Eq "bien[[:space:]]+dom[.]$test" "$build/nexo-tests"
done
for test in TestKeyCollision entities.TestReferenceBounds tokens.TestTokenLimits; do
    grep -F 'bien' "$build/nexo-tests" | grep -Fq "dom.html.$test"
done
nexo fmt ui.n css.n css/*.n dom.n dom/*.n dom/html/*.n \
    tests/{main,flexcases,lengthcases,codec,colorcases,domcases,domchecks,htmlcases,htmlchecks}.n --check
python3 scripts/flex_cases.py "$@" > "$build/flex-input"
python3 scripts/length_cases.py "$@" > "$build/lengths-input"
python3 scripts/color_cases.py "$@" > "$build/colors-input"
python3 scripts/dom_cases.py "$@" > "$build/dom-input"
python3 scripts/html_cases.py --aether "$ref" "$@" > "$build/html-input"
{
    cat "$build/flex-input"
    echo "@lengths"
    cat "$build/lengths-input"
    echo "@colors"
    cat "$build/colors-input"
    echo "@dom"
    cat "$build/dom-input"
    echo "@html"
    cat "$build/html-input"
} > "$build/input"
(
    cd tests
    nexo lock --check
    nexo check
    nexo run --no-hot main.n -- "$@" < "$build/input" > "$build/run"
    nexo build -o "$build/compiled"
    "$build/compiled" "$@" < "$build/input" > "$build/build"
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
# Los cuatro originales y el adaptador enlazan exactamente los mismos objetos.
color_objects=("$build/color_rgba.o" "$build/css_variable_tokens.o")
"${cxx[@]}" -c "$native/src/css/color_rgba.cpp" -o "${color_objects[0]}"
"${cxx[@]}" -c "$native/src/style_runtime/css_variable_tokens.cpp" -o "${color_objects[1]}"
"${cxx[@]}" "$native/tests/test_css_numeric_conversion.cpp" "$build/css_length.o" \
    "${color_objects[@]}" -o "$build/test-conversion"
"$build/test-conversion"
for test in named_colors rgb_tokens color_modern; do
    "${cxx[@]}" "$native/tests/test_$test.cpp" "${color_objects[@]}" -o "$build/test-$test"
    "$build/test-$test"
done
"${cxx[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections tests/color_reference.cpp \
    "${color_objects[@]}" -o "$build/colors"
"${cxx[@]}" tests/length_reference.cpp "$build/css_length.o" -o "$build/lengths"
# Compartir las cinco unidades de DOM entre los originales y ambos adaptadores.
dom_objects=()
for source in abi/aether_abi dom/document_node dom/element_node dom/node dom/html_parser; do
    object="$build/${source##*/}.o"
    "${cxx[@]}" -ffunction-sections -fdata-sections -c "$native/src/$source.cpp" -o "$object"
    dom_objects+=("$object")
done
for test in dom_mutation_boundary dom_id_order html_attribute_case html_space_tokens \
    html_{comments,end_tag_suffix,numeric_references,pre_leading_lf,raw_text,rcdata,source_newlines,start_tag_eof,tag_names}; do
    "${cxx[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections "$native/tests/test_$test.cpp" \
        "${dom_objects[@]}" -o "$build/test-$test"
    if [[ $test == html_* && $test != html_attribute_case && $test != html_space_tokens ]]; then
        "$build/test-$test" | tee "$build/$test.log"
        grep -Eq '([1-9][0-9]* checks[,;] 0 failures|checks=[1-9][0-9]* failures=0)' "$build/$test.log"
    else
        "$build/test-$test"
    fi
done
for stage in dom html; do
    "${cxx[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections "tests/${stage}_reference.cpp" \
        "${dom_objects[@]}" -o "$build/$stage"
done
{
    echo "@geometry"
    "$build/geometry"
    echo "@flex"
    "$build/flex" < "$build/flex-input"
    echo "@lengths"
    "$build/lengths" < "$build/lengths-input"
    echo "@colors"
    "$build/colors" < "$build/colors-input"
    echo "@dom"
    "$build/dom" < "$build/dom-input"
    echo "@html"
    "$build/html" < "$build/html-input"
} > "$build/expected"

# Exigir los recuentos acumulados por serie además de comprobar cada fila.
flex_rows=4369
length_rows=3415
color_rows=7360
dom_rows=4585
html_cases=2522
html_rows=13092
if [[ ${1:-} == --stress ]]; then
    flex_rows=89795
    length_rows=21415
    color_rows=34351
    dom_rows=13674
    html_cases=5532
    html_rows=42468
fi
test "$(wc -l < "$build/html-input")" -eq "$html_cases"
awk -v html="$html_rows" -v flex="$flex_rows" -v lengths="$length_rows" -v colors="$color_rows" -v dom="$dom_rows" '
    /^@/ { section = $1; next }
    { count[section]++ }
    END {
        if (count["@geometry"] != 8390 || count["@flex"] != flex || count["@lengths"] != lengths ||
            count["@colors"] != colors || count["@dom"] != dom || count["@html"] != html) {
            print "Revisar recuentos de geometría, Flex, longitudes, colores, DOM y HTML" > "/dev/stderr"
            exit 1
        }
    }
' "$build/expected"
python3 scripts/compare.py "$build" --controls
python3 scripts/examples.py
