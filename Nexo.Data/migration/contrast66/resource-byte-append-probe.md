# Mínimo candidato sin Nexo.Data

`resource-byte-append-probe.n` compara dos caminos que usan la misma entrada de `n` bytes y comprueban el mismo texto resultante. `append` anexa cada rebanada de un byte a una lista `Bytes` y la convierte de nuevo a texto. `control` materializa los mismos bytes iniciales y los convierte a texto sin acumular rebanadas. No importa ni llama a Nexo.Data. Se probaron 65.536 y 131.072 bytes; las líneas de salida fueron deterministas e idénticas entre compiladores.

Este candidato se inspira en el bucle de `tests/internal.n.in::Long`, que llama a `reader.Feed` con `input[i..<i+1]`. La sonda no replica el parser ni atribuye el resultado del perfil grande a `Bytes.Append`; compara contadores de instrucciones del mínimo.

## Identidades y resultados

Los builds se hicieron en la misma carpeta y cwd del fuente, con caché desactivada: `nexo build --no-hot resource-byte-append-probe.n -o …` para el generador propio de 66 y el mismo comando más `--cc gcc` para el control C. Los SHA-256 de binarios son `d0bfb9755f8510ced33ce20d4dc6dbf6077abdee8037e188b640227f04b9f249` (propio, 53.928 bytes) y `79189331843f77151568b0afa55b0e34bef07dc0cc8f7eedb7d92fb1ea8af7e6` (GCC, 61.872 bytes). La fuente tiene SHA-256 `a0288a94f8d6758b7a43fcd450efbc6f93a1de45fcbacf156cd610440823ca75`; el compilador pin 66 usado para ambos builds tiene SHA-256 `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`. GCC fue 14.2.0 `x86_64-linux-gnu`, ejecutable SHA-256 `a23ecab8ff08f09ad8c80602c2c5df7f49e09c25905cb8975902e101bf72635f`.

Las cuatro ejecuciones nativas por binario (dos modos, dos tamaños) terminaron con estado 0 y stderr vacío; stdout coincidió byte a byte entre lados. Los ocho perfiles Callgrind usaron el evento Ir y terminaron con estado 0. Los conteos `summary=totals` fueron:

| compilador | modo | n | 2n |
|---|---|---:|---:|
| propio | append | 4.146.857 | 8.125.024 |
| propio | control | 404.924 | 582.415 |
| GCC | append | 1.079.234 | 2.044.213 |
| GCC | control | 351.497 | 530.450 |

No se recogió ni se interpreta tiempo. Las capturas completas y manifiestos originales permanecen en el temporal C04; se incorporarán al índice portable del corte.

## Repetición

Define `SOURCE`, `PIN_NEXO`, `OWN_BINARY`, `GCC_BINARY`, `DEBUG_PATH` y un directorio de salida nuevo. Los runners exigen afinidad CPU2, SHA del compilador pin, archivos regulares, binarios distintos y destino inexistente.

    taskset -c 2 python3 -B run_byte_append_native.py \
      --own-binary "$OWN_BINARY" --gcc-binary "$GCC_BINARY" \
      --output "$AGENT_TMP/native-new"
    taskset -c 2 python3 -B run_byte_append_profiles.py \
      --source "$SOURCE" --pin-nexo "$PIN_NEXO" \
      --own-binary "$OWN_BINARY" --gcc-binary "$GCC_BINARY" \
      --debug-path "$DEBUG_PATH" --output "$AGENT_TMP/profiles-new"

El control evita atribuir al append el coste de crear la entrada y validar el resultado. Se mantienen fuera todos los datos de Nexo.Data y de las series C/D.
