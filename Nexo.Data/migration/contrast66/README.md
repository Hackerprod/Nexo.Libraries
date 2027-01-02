# Evidencia funcional C01

Este corte conserva la comparación funcional inicial de Nexo.Data 0.1.0 en la revisión 302f8f0bb8cb272dc9fbc3e8fd34c082334cec05, árbol ae5171ba652fef00430cc573dc1e80b67b2384a1. Compara la base 4badaa41d921902731fe644de9a8f8d27aefe680 con el pin 66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024. No contiene mediciones formales de tiempo ni memoria.

## Identidad y corpus

evidence-inputs-c01 incluye capturas completas antes y después de las pruebas funcionales. El comparador encontró iguales el inventario de 59 blobs del producto y los 480 archivos de corpus. Los datos CSV/M compartidos se leyeron directamente y no se copiaron.

evidence-binaries-c01.json registra tamaño y SHA-256 de ambos compiladores, ambos programas bench, ambos consumidores y los cuatro programas M ejecutados. La base de Data 0.9 genera C; su traza muestra /usr/bin/gcc. El pin 0.10 usa su generador propio por defecto; sus trazas de bench y consumidor muestran solo el proceso Nexo y las órdenes no incluyen --cc. evidence-pin-original-c01 documenta también el programa M original con generador propio y con `--cc gcc`.

## Controles incluidos

evidence-csv-c01/manifest.json lista 42 casos CSV. Para cada uno conserva comando parametrizado, estado, hashes de stdout/stderr, tamaño y SHA-256 de la salida y del oráculo, resultado individual y huellas del binario antes/después. Las salidas completas se guardan como gzip determinista. Los C3 de 640.000 y 6.400.000 filas están en el temporal asignado; sus hashes y receta de verificación aparecen en corte-funcional-01.md.

evidence-m-c01/manifest.json lista 16 casos M sintéticos de tubería: original e integración, 6.400 y 6.400.000 filas, uno y cuatro trabajadores, en ambos compiladores. Incluye las salidas completas, estados, hashes de ejecutables y comparación con el oráculo M.

evidence-pin-original-c01 conserva ocho comprobaciones adicionales del programa original M bajo Nexo 0.10. Cuatro usan el generador propio y cuatro el generador C mediante `--cc gcc`. Ambas variantes reciben la misma fuente absoluta, cwd, datos y trabajadores; todas coinciden con el oráculo.

evidence-build-c01 guarda salidas, estados y trazas de builds y comandos de contrato. Sus prefijos de ruta se normalizaron a variables. Los originales sin normalizar se conservan en el temporal asignado.

## Reproducción

El coordinador proporciona LIBS_REPO, BUILD_ROOT, DATA_WORKTREE, DATA_INPUTS, AGENT_TMP y EVIDENCE. El repositorio contiene los objetos de Git fijados y los datos compartidos se usan en lectura.

    mkdir -p "$BUILD_ROOT/base" "$BUILD_ROOT/pin"
    git -C "$LIBS_REPO" archive 302f8f0bb8cb272dc9fbc3e8fd34c082334cec05 Nexo.Data | tar -x -C "$BUILD_ROOT/base"
    git -C "$LIBS_REPO" archive 302f8f0bb8cb272dc9fbc3e8fd34c082334cec05 Nexo.Data | tar -x -C "$BUILD_ROOT/pin"

Para reconstruir los binarios, cargar en shells nuevas los entornos BASE_ENV y PIN_ENV, verificar sus revisiones/SHA aprobados, fijar `NEXO_CACHE=no` y compilar la misma extracción:

    source "$BASE_ENV"
    export NEXO_CACHE=no
    cd "$BUILD_ROOT/base/Nexo.Data"
    nexo build --no-hot bench -o "$BASE_DATA_BENCH"
    nexo build --no-hot examples/consumer -o "$BASE_CONSUMER"

    source "$PIN_ENV"
    export NEXO_CACHE=no
    cd "$BUILD_ROOT/pin/Nexo.Data"
    nexo build --no-hot bench -o "$PIN_DATA_BENCH"
    nexo build --no-hot examples/consumer -o "$PIN_CONSUMER"

No se usa --cc en la comparación principal. Los corpus se toman de DATA_INPUTS y se cotejan con evidence-inputs-c01. Si falta un corpus, se debe regenerar con la receta original de bench/fixtures.py y bench/oracle.py y comprobar el manifiesto antes de usarlo; no sustituir M sintético por datos privados. Por ejemplo:

    taskset -c 0,1 python3 -B "$DATA_WORKTREE/Nexo.Data/migration/contrast66/audit_inputs.py" capture \
      --repo "$DATA_WORKTREE" --inputs "$DATA_INPUTS" --output "$AGENT_TMP/inputs.json"

    taskset -c 0,1 python3 -B "$DATA_WORKTREE/Nexo.Data/migration/contrast66/run_csv_functional.py" \
      --inputs "$DATA_INPUTS" --evidence "$EVIDENCE/csv" \
      --large-output-dir "$AGENT_TMP/csv-large" \
      --base "$BASE_DATA_BENCH" --pin "$PIN_DATA_BENCH"

    taskset -c 0,1 python3 -B "$DATA_WORKTREE/Nexo.Data/migration/contrast66/run_m_functional.py" \
      --inputs "$DATA_INPUTS" --output "$EVIDENCE/m" \
      --base-original "$BASE_M_ORIGINAL" --base-integrated "$BASE_M_INTEGRATED" \
      --pin-original "$PIN_M_ORIGINAL" --pin-integrated "$PIN_M_INTEGRATED"

Para verificar el C3 de 6.400.000 filas guardado como gzip, el oráculo es el archivo conservado C3 y se compara por bloques:

    taskset -c 0,1 python3 -B "$DATA_WORKTREE/Nexo.Data/migration/contrast66/verify_gzip_oracle.py" \
      --gzip "$AGENT_TMP/csv-large/base-6400000-C3-1.output.gz" \
      --oracle "$DATA_INPUTS/csv-6400000/C3" --output-bytes 51200000 \
      --output-sha256 0e14b442e88c937bdce46dc068f316d481505958c68bdfedec89f146ebb59422 \
      --gzip-sha256 a4b939ec3aadddcdcc386de91c0c36199dc756aa7c0255a833ffddf04317e930

El runner guarda los C3 grandes bajo el directorio dado a `--large-output-dir`; por eso el gzip real de este ejemplo está en `$AGENT_TMP/csv-large/base-6400000-C3-1.output.gz`. El manifiesto usa `$AGENT_TMP/<nombre>` como etiqueta simbólica para esa ubicación. Los valores `--gzip-sha256` deben copiarse del índice C01 para cada archivo concreto. Para recuperar fuentes del M original, se fija 4badaa41 y se validan los SHA de otra.n y medir.py registrados en corte-funcional-01.md antes de adaptar. La validación independiente D sigue pendiente.

## Cortes funcionales posteriores

El corte [C02](corte-funcional-02.md) conserva el transporte M corregido, con PTY crudo para consultas FIFO y canales separados de tubería y archivo. [C03](evidence-functional-c03/README.md) conserva precisión, contratos y E/S, incluidos los corpus completos y sus negativos. [C04](corte-recursos-procesos-c04.md) añade recursos, errores concurrentes, perfiles de instrucciones y preflights del medidor/instrumento; enlaza el diagnóstico mínimo separado en [issue #102](https://github.com/Hackerprod/Nexo/issues/102). C04 no contiene una serie formal de tiempos. La guía del mínimo documenta resultados nativos y Callgrind; C/D sigue pendiente de autorización formal.
