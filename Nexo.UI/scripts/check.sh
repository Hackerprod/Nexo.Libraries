#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
if (( $# > 1 )) || [[ $# == 1 && $1 != --stress && $1 != --both ]]; then
    echo "Uso: bash scripts/check.sh [--stress | --both]" >&2
    exit 2
fi
scripts=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit "$?"
ref=$(python3 -B "$scripts/ui_paths.py" aether) || exit "$?"
rev=$(python3 -B "$scripts/ui_paths.py" verify "$ref") || exit "$?"
CDPATH= cd -- "$scripts/.."
echo "AetherUI $rev"
native="$ref/native"
export TMPDIR=${TMPDIR:-/tmp}
[[ $TMPDIR == /* ]] || { echo 'TMPDIR debe ser absoluto' >&2; exit 2; }
build=$(mktemp -d "$TMPDIR/.parity.XXXXXX")
if [[ ${NEXO_UI_KEEP_TESTS:-0} == 1 ]]; then
    echo "Directorio de pruebas conservado $build"
else
    trap 'rm -rf "$build"' EXIT
fi
nexo version
nexo lock --check
nexo check
nexo test --timeout 240 --json > "$build/tests.json" || { cat "$build/tests.json"; exit 1; }
nexo check --costs --json > "$build/costs.json"
nexo check --trust --json > "$build/trust.json"
python3 scripts/internal.py "$build"
nexo fmt . --check
(
    cd tests
    nexo lock --check
    nexo check
    nexo build --no-hot -o "$build/compiled"
    nexo run --no-hot variablememory.n | tee "$build/memory-run"
    nexo build --no-hot --emit-c variablememory.n -o "$build/memory.c"
)
# Los bytes del resultado no muestran si una clave retiene una reserva grande.
# Instrumentar solo la copia temporal del consumidor de memoria y su runtime.
python3 scripts/variable_memory.py "$build/memory.c" "$build/observed.c"
"${CC:-gcc}" -std=gnu11 -O2 -fno-strict-aliasing -ffp-contract=off -pthread \
    "$build/observed.c" -lm -ldl -o "$build/memory"
"$build/memory" 2>&1 | tee "$build/memory-build"
for mode in run build; do
    grep -Fqx "PASS conservación de claves y resultados" "$build/memory-$mode"
done
grep -Fqx "PASS 12 orígenes liberados y 36 resultados compactos" "$build/memory-build"

# No se necesita el historial ni otra revisión para este control.
python3 scripts/text_memory.py "$build/text-memory"
python3 -B scripts/media_memory.py "$build/media-memory"
python3 -B scripts/cascade_memory.py "$build/cascade-memory"

cxx=("${CXX:-g++}" -std=c++20 -I"$native/include" -I"$native/src" -I"$native/src/style_runtime"
     -pthread -ffunction-sections -fdata-sections -UNDEBUG -ffp-contract=off)
"${cxx[@]}" -c "$native/src/css/css_length.cpp" -o "$build/css_length.o"
"${cxx[@]}" -Wl,--gc-sections tests/reference.cpp \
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
"${cxx[@]}" -Wl,--gc-sections tests/color_reference.cpp \
    "${color_objects[@]}" -o "$build/colors"
"${cxx[@]}" tests/length_reference.cpp "$build/css_length.o" -o "$build/lengths"
# Compartir las cinco unidades de DOM entre los originales y los tres adaptadores.
dom_objects=()
for source in abi/aether_abi dom/document_node dom/element_node dom/node dom/html_parser; do
    object="$build/${source##*/}.o"
    "${cxx[@]}" -c "$native/src/$source.cpp" -o "$object"
    dom_objects+=("$object")
done
for test in dom_mutation_boundary dom_id_order html_attribute_case html_space_tokens \
    html_{comments,end_tag_suffix,numeric_references,pre_leading_lf,raw_text,rcdata,source_newlines,start_tag_eof,tag_names}; do
    "${cxx[@]}" -Wl,--gc-sections "$native/tests/test_$test.cpp" \
        "${dom_objects[@]}" -o "$build/test-$test"
    if [[ $test == html_* && $test != html_attribute_case && $test != html_space_tokens ]]; then
        "$build/test-$test" | tee "$build/$test.log"
        grep -Eq '([1-9][0-9]* checks[,;] 0 failures|checks=[1-9][0-9]* failures=0)' "$build/$test.log"
    else
        "$build/test-$test"
    fi
done
for stage in dom html; do
    "${cxx[@]}" -Wl,--gc-sections "tests/${stage}_reference.cpp" \
        "${dom_objects[@]}" -o "$build/$stage"
done
# Un solo analizador y evaluador para los dos adaptadores y los originales.
# Los de preámbulos y H5 reutilizan unidades de CSS, color y DOM.
for source in style_runtime/{selector_parser,selector_matcher,rule_index,media_condition,cascade} css/linear_gradient; do
    options=()
    if [[ $source == style_runtime/selector_matcher ]]; then options=(-O1); fi
    "${cxx[@]}" "${options[@]}" -c "$native/src/$source.cpp" -o "$build/${source##*/}.o"
done
"${cxx[@]}" -c tests/declaration_bridge.cpp -o "$build/style_source_compiler.o"
parser="$build/selector_parser.o"
"${cxx[@]}" -Wl,--gc-sections tests/selector_reference.cpp "$parser" -o "$build/selectors"

check_selector_original() {
    local source=$1 checks=$2 test
    test=$(basename "$source" .cpp)
    shift 2
    "${cxx[@]}" -Wl,--gc-sections "$source" "$parser" "$@" -o "$build/$test"
    "$build/$test" | tee "$build/$test.log"
    if [[ $test == h5_core_tests ]]; then
        grep -Eq "^H5 core checks=$checks selector OOM=[1-9][0-9]* media OOM=[1-9][0-9]*$" "$build/$test.log"
    else
        grep -Eq "(CHECKS=$checks FAILURES=0| $checks checks, 0 failures)([ ;]|$)" "$build/$test.log"
    fi
    if [[ $test == test_pseudo_name_parser ]]; then
        grep -Eq 'MODE=full$' "$build/$test.log"
    fi
}

check_selector_original "$native/tests/test_has_strict_list_parser.cpp" 7949
check_selector_original "$native/tests/test_has_pseudo_element_parser.cpp" 199273
check_selector_original "$native/tests/test_pseudo_name_parser.cpp" 13896
check_selector_original "$native/tests/test_selector_comments_parser.cpp" 10915
check_selector_original "$native/tests/test_selector_escape_parser.cpp" 337
check_selector_original "$native/tests/test_selector_identifier_start_parser.cpp" 2670
check_selector_original "$native/tests/test_selector_multiple_ids_parser.cpp" 559
check_selector_original "$native/tests/test_forgiving_empty_list_parser.cpp" 5645 "$build/selector_matcher.o"
shared=("$build"/{media_condition,css_variable_tokens,css_length}.o)
check_selector_original "$native/tests/test_selector_list_rule.cpp" 962 "${shared[@]}" \
    "$build"/{style_source_compiler,rule_index,linear_gradient,color_rgba,aether_abi}.o
check_selector_original "$ref/tests/isolated_capture/h5_core_tests.cpp" 48 "${shared[@]}"

matcher="$build/selector_matcher.o"
"${cxx[@]}" -Wl,--gc-sections tests/match_reference.cpp "$parser" "$matcher" \
    "${dom_objects[@]}" -o "$build/matches"
check_selector_original "$native/tests/test_selector_attribute_case.cpp" 9305 "$matcher"
check_selector_original "$native/tests/test_selector_attribute_values.cpp" 68906 "$matcher"
check_selector_original "$native/tests/test_selector_dom_boundary.cpp" 50 "$matcher"
check_selector_original "$native/tests/test_selector_ancestor_ids.cpp" 474 "$matcher"
for test in selector_adjacent_cache selector_nth_cache; do
    check_selector_original "$native/tests/test_$test.cpp" '[1-9][0-9]*' -O1 "$matcher"
done
check_selector_original "$native/tests/test_class_token_consumers.cpp" '[1-9][0-9]*' \
    "$matcher" "$build/element_node.o"
grep -Eq '[1-9][0-9]* locale pairs' "$build/test_class_token_consumers.log"
# El puente es la única unidad que contiene style_source_compiler.cpp.
# Reutilizar el resolutor en las pruebas originales y el adaptador de variables.
for source in style_runtime/{variable_resolver,custom_property_scope,frozen_runtime_metadata} css/{background_layers,frozen_c_string}; do
    "${cxx[@]}" -c "$native/src/$source.cpp" -o "$build/${source##*/}.o"
done
link_declaration() {
    local target=$1 source=$2
    shift 2
    echo "Enlace $target ${source##*/} ${@##*/}"
    "${cxx[@]}" -I"$native/tests" -Wl,--gc-sections "$source" "$@" -o "$build/$target"
}
test_declaration() {
    local target=$1 source=$2 expected=$3
    shift 3
    link_declaration "$target" "$source" "$@"
    "$build/$target" | tee "$build/$target.log"
    if [[ -n $expected ]]; then
        grep -Fqx "$expected" "$build/$target.log"
    else
        echo "$target original superado"
    fi
}
resolver=("$build"/{css_variable_tokens,variable_resolver,custom_property_scope,frozen_runtime_metadata,frozen_c_string}.o)
compiler=("$build"/{style_source_compiler,selector_parser,rule_index,media_condition,css_variable_tokens,css_length,linear_gradient,color_rgba,aether_abi}.o)
test_declaration stylesheet_source_order_compiler "$native/tests/test_stylesheet_source_order_compiler.cpp" \
    "stylesheet source order compiler: 7484 checks passed" "${compiler[@]}" "$build/cascade.o"
test_declaration media_condition_parser "$native/tests/test_media_condition_parser.cpp" \
    "MEDIA V3 AST observations=10580 failures=0" "${shared[@]}"
test_declaration media_condition_iterative "$native/tests/test_media_condition_iterative.cpp" \
    "MEDIA iterative checks=44 failures=0" "${shared[@]}"
test_declaration important_tokens "$native/tests/test_important_tokens.cpp" \
    "CSS important tokens: 456 checks passed" "$build/css_variable_tokens.o"
test_declaration pending_declaration_syntax "$native/tests/test_pending_declaration_syntax.cpp" \
    "PASS pending declaration syntax: 91 cases, deep nesting and legacy EOF contract" "$build/css_variable_tokens.o"
test_declaration shorthand_compiler "$native/tests/test_shorthand_compiler.cpp" \
    "PASS 125 shorthand compiler checks" "${compiler[@]}"
test_declaration background_layers "$native/tests/test_background_layers.cpp" "" \
    "$build"/{background_layers,linear_gradient,color_rgba,css_variable_tokens,css_length,aether_abi}.o
test_declaration css_variable_boundaries "$native/tests/test_css_variable_boundaries.cpp" \
    "PASS variable boundaries: 57991 checks" "${resolver[@]}"
test_declaration computed_custom_property_scope "$native/tests/test_computed_custom_property_scope.cpp" \
    "computed custom property scope: 7937 checks passed" "${resolver[@]}"
test_declaration declaration_strings tests/declaration_strings.cpp \
    "PASS parcial string_decoder identifier_decoder lexical string_hex_spans" "${resolver[@]}"
test_declaration declaration_compiler tests/declaration_compiler.cpp \
    "PASS compile_declarations, inline, hoja y límites atómicos" "${compiler[@]}"
link_declaration declarations tests/declaration_reference.cpp \
    "$build"/{style_source_compiler,css_variable_tokens,selector_parser,selector_matcher}.o "${dom_objects[@]}"
link_declaration variables tests/variable_reference.cpp "${compiler[@]}" \
    "$build"/{variable_resolver,custom_property_scope,frozen_runtime_metadata,frozen_c_string}.o
link_declaration media tests/media_reference.cpp "${compiler[@]}" "$matcher" \
    "${dom_objects[@]:1}" "${resolver[@]:1}"
link_declaration cascade tests/cascade_reference.cpp "${compiler[@]}" "$matcher" \
    "${dom_objects[@]:1}" "${resolver[@]:1}" "$build/cascade.o"
"${cxx[@]}" -O2 tests/textmeasure.cpp -o "$build/launch"
"${cxx[@]}" -O2 tests/variable_measure.cpp -o "$build/measure"
python3 scripts/examples.py
python3 scripts/variable_negative.py --readers "$build/variables" "$build/compiled" | tee "$build/readers"
for mode in original run build; do
    grep -Fqx "Etapa 10, lector $mode, 19 presupuestos y 13 recetas inválidas rechazadas" "$build/readers"
done

python3 -B scripts/media_negative.py --readers "$build/media" "$build/compiled" | tee "$build/media-readers"
for mode in original run build; do
    grep -Fqx "Etapa 11, lector $mode, 62 catálogos inválidos rechazados" "$build/media-readers"
done
for mode in run build; do
    grep -Fqx "Etapa 11, lector $mode, 2 empalmes correctos y 12 inválidos rechazados" "$build/media-readers"
done

python3 -B scripts/cascade_negative.py --readers "$build/cascade" "$build/compiled" | tee "$build/cascade-readers"
for mode in original run build; do
    grep -Fqx "Etapa 12, lector $mode, 90 catálogos inválidos rechazados" "$build/cascade-readers"
done
for mode in run build; do
    grep -Fqx "Etapa 12, lector $mode, 1 empalme correcto y 13 inválidos rechazados" "$build/cascade-readers"
done

# Incluir el arranque y la E/S del consumidor. Tras el exec del lanzador,
# wait4 ya no hereda el pico residente del controlador ni del generador.
measure_consumer() {
    local label=$1
    shift
    "$build/launch" 3 "$@" 3>"$build/consumer.stats"
    awk -v label="$label" '
        NR == 1 && NF == 1 && $1 > 0 { pid = $1 }
        NR == 2 && NF == 5 && $1 == pid && $2 == 0 && $3 > 0 && $4 >= 0 && $5 >= 0 {
            printf "Consumidor %s %.6f s de pared, %.6f s de CPU, %d KiB\n", label, $3/1e9, $4/1e9, $5
            ok = 1
        }
        END { if (!ok || NR != 2) exit 1 }
    ' "$build/consumer.stats" >&2
}

run_series() {
    local name=$1 dir="$build/$1" part mode stage
    shift
    echo "Serie $name"
    mkdir "$dir"
    python3 scripts/flex_cases.py "$@" > "$dir/flex-input"
    python3 scripts/length_cases.py "$@" > "$dir/lengths-input"
    python3 scripts/color_cases.py "$@" > "$dir/colors-input"
    python3 scripts/dom_cases.py "$@" > "$dir/dom-input"
    python3 scripts/html_cases.py --aether "$ref" "$@" > "$dir/html-input"
    python3 scripts/selector_cases.py --aether "$ref" "$@" > "$dir/selectors-input"
    python3 scripts/match_cases.py --aether "$ref" "$@" > "$dir/matches-input"
    python3 scripts/declaration_cases.py --aether "$ref" "$@" > "$dir/declarations-input"
    python3 scripts/variable_cases.py --aether "$ref" "$@" > "$dir/variables-input"
    python3 -B scripts/media_cases.py --aether "$ref" "$@" > "$dir/media-input"
    python3 -B scripts/cascade_cases.py --aether "$ref" "$@" > "$dir/cascade-input"
    {
        cat "$dir/flex-input"
        for part in lengths colors dom html selectors matches declarations variables media cascade; do
            echo "@$part"
            cat "$dir/$part-input"
        done
    } > "$dir/input"
    python3 -B scripts/cascade_transport.py input "$dir"
    {
        echo "@geometry"
        "$build/geometry"
        for part in flex lengths colors dom html selectors matches declarations variables media cascade; do
            echo "@$part"
            "$build/$part" < "$dir/$part-input"
        done
    } > "$dir/expected"
    (
        cd tests
        measure_consumer "$name run" nexo run --no-hot main.n -- "$@" < "$dir/input" > "$dir/run"
        measure_consumer "$name build" "$build/compiled" "$@" < "$dir/input" > "$dir/build"
    )
    python3 -B scripts/cascade_transport.py full "$dir"/{expected,run,build}
    python3 scripts/compare.py "$dir" --controls | tee "$dir/comparison"
    test "$(grep -c '^Control negativo correcto ' "$dir/comparison")" -eq 138
    python3 -B scripts/match_negative.py "$dir" | tee "$dir/match-negative"
    grep -Fqx "Etapa 8, 40 copias inválidas rechazadas" "$dir/match-negative"
    python3 -B scripts/declaration_negative.py "$dir" | tee "$dir/declaration-negative"
    grep -Fqx "Etapa 9, 80 copias inválidas rechazadas" "$dir/declaration-negative"

    python3 scripts/variable_negative.py "$dir" | tee "$dir/variable-negative"
    grep -Fqx "Etapa 10, 171 copias inválidas rechazadas" "$dir/variable-negative"

    python3 -B scripts/media_negative.py "$dir" | tee "$dir/media-negative"
    grep -Fqx "Etapa 11, 190 copias inválidas rechazadas" "$dir/media-negative"

    python3 -B scripts/cascade_negative.py "$dir" | tee "$dir/cascade-negative"
    grep -Fqx "Etapa 12, 241 copias inválidas rechazadas" "$dir/cascade-negative"

    # El comparador ya ha leído cada fila. Exigir sus recuentos por modo.
    local rows=(0 8390 4369 3415 7360 4585 13092 88784 10368 32142 116628 45672 47679)
    local cascade_cases=283 cascade_ops=7277 prepared=334 selected=760 winners=1242 scopes=663 reads=2014
    local media_cases=508 variable_cases=2003 operations=13212 versions=2141
    local html_cases=2522 selector_cases=7047 queries=2248 declaration_cases=3942
    if [[ $name == ampliada ]]; then
        rows=(0 8390 89795 21415 34351 13674 42468 264430 30068 265742 750853 138943 188414)
        html_cases=5532
        selector_cases=10253
        queries=5448
        declaration_cases=8972
        cascade_cases=4284
        cascade_ops=109038
        prepared=8334
        selected=13260
        winners=24215
        scopes=12663
        reads=14014
        media_cases=1869
        variable_cases=6019
        operations=65585
        versions=14264
    fi
    for mode in run build; do
        for stage in {1..11}; do
            grep -Eq "^etapa $stage, $mode, ([0-9]+ (casos|consultas), )?${rows[stage]} filas idénticas$" "$dir/comparison"
        done
        grep -Fqx "etapa 6, $mode, $html_cases casos, ${rows[6]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 7, $mode, $selector_cases casos, ${rows[7]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 8, $mode, $queries consultas, ${rows[8]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 9, $mode, $declaration_cases casos, ${rows[9]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 9, $mode, 11 cuerpos de RegistrationView, 45 declaraciones" "$dir/comparison"
        grep -Fqx "etapa 10, $mode, $variable_cases casos, ${rows[10]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 10, $mode, 6724 consultas de matriz, 21 pares explícitos, 25 particiones" "$dir/comparison"
        grep -Fqx "etapa 10, $mode, $operations operaciones, $versions versiones, 76 barridos, 42533 intentos adicionales" "$dir/comparison"
        grep -Fqx "etapa 11, $mode, $media_cases casos, ${rows[11]} filas idénticas" "$dir/comparison"
        grep -Fqx "etapa 12, $mode, $cascade_cases escenarios, $cascade_ops operaciones, $prepared preparaciones, $selected selecciones, $winners ganadores, $scopes ámbitos, $reads consultas dobles, ${rows[12]} filas idénticas" "$dir/comparison"
        if [[ $name == ampliada ]]; then
            grep -Fq "etapa 12, $mode, Cobertura ampliada " "$dir/comparison"
            grep -Fq "etapa 11, $mode, 6000 mezclas, 4000 secuencias, 1024 umbrales," "$dir/comparison"
            grep -Fq "etapa 10, $mode, 4000 escenarios aleatorios, 28000 consultas," "$dir/comparison"
            grep -Fq "etapa 9, $mode, 5000 fuentes aleatorias," "$dir/comparison"
            grep -Fq "etapa 8, $mode, 3200 consultas aleatorias," "$dir/comparison"
        fi
    done
    if [[ $name == ampliada ]]; then
        python3 scripts/variable_measure.py "$dir" "$build/compiled" "$build/measure"
    fi
    # Distinguir las dos bases publicadas, el tramo nuevo y el flujo combinado.
    python3 -B scripts/media_hashes.py "$dir"
}

case ${1:-} in
    --both) run_series habitual; run_series ampliada --stress ;;
    --stress) run_series ampliada --stress ;;
    *) run_series habitual ;;
esac
python3 -B "$scripts/ui_paths.py" verify "$ref" >/dev/null
