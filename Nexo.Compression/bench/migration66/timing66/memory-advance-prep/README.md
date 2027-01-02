# Sonda funcional de avance de memoria

Este trabajo es independiente de `memory-c66`. No reescribe sus 88 resultados. La captura preliminar completa `raw-v4` está guardada en el temporal privado y corresponde a una revisión anterior de la sonda; no se debe usar para aprobar el código actual. La fuente actual añade puntos de sincronización para separar construcción, llamada de avance y salida de diagnóstico.

## Qué observa la sonda

`memory-state-advance-probe.n` mide los once sitios acordados en copias desechables e idénticas del paquete 21d. Obtiene `Len`, `Capacity` y `mem.SizeOf` después de construir el Reader o Writer; tras un avance real vuelve a consultar los tres. D consume un zlib stored válido de tres bytes y exige 14 bytes consumidos, 3 escritos y `ABC`. S/F escriben un byte, serializan el bloque y llaman a `Block.Next`; Fast obtiene el ancho de `index` mediante `mem.SizeOf<I64>()`.

Las barreras usan una ficha de un byte por stdin, en una lista preparada antes de empezar. La primera llamada calienta la lectura antes de tomar la línea base. No se crean procesos `sleep` dentro del hijo. El observador toma snapshots del mismo PID antes de construir, con el estado vivo, tras el avance y tras `Drop`. Las llamadas al asignador y las cabeceras del taco se conservan completas en los registros crudos. Para cada sitio exige la misma dirección no nula y viva antes/después del avance y comprueba su liberación. El churn no relacionado se conserva por fase; jamás se descarta por igualdad de tamaño.

En D, los marcadores `READ-PREPARED` y `READ-DONE` aíslan la llamada de `Reader.Read` de las impresiones y los getters posteriores. En S/F se usan `WORK-PREPARED` y `WORK-DONE` alrededor de la serialización y `Block.Next`. `reader-inspection-noop-probe.n` es el control sin `Read`: construye el mismo Reader, emite las mismas dimensiones con los getters instrumentados, conserva src/dst de igual tamaño y repite el protocolo de impresión. Su ejecutor impone RLIMIT_AS de 64 MiB al hijo y guarda evidencia de que no existe la reserva de 64 GiB. Sin ese límite y ese mapa, el control no sirve para explicar eventos bajo presión.

## Instrumentación y build

Use un temporal nuevo y dos extracciones byte a byte iguales del producto original:

```sh
set -eu
WORK=/ruta/temporal/memory-advance
REPO=/ruta/al/worktree/fijo66/compression-c
mkdir -p "$WORK/original/A" "$WORK/original/B" "$WORK/instrumented/A" "$WORK/instrumented/B"
git -C "$REPO" archive 21d076782fa7366942353c1609618c8b67202fbd Nexo.Compression | tar -x -C "$WORK/original/A"
git -C "$REPO" archive 21d076782fa7366942353c1609618c8b67202fbd Nexo.Compression | tar -x -C "$WORK/original/B"
diff -qr "$WORK/original/A/Nexo.Compression" "$WORK/original/B/Nexo.Compression"
cp -a "$WORK/original/A/Nexo.Compression/." "$WORK/instrumented/A/"
cp -a "$WORK/original/B/Nexo.Compression/." "$WORK/instrumented/B/"
python3 -B timing66/memory-c66/tools/instrument_memory_copies.py \
  --a-copy "$WORK/instrumented/A" --b-copy "$WORK/instrumented/B"
```

Copie `timing66/memory-c66/build/{A,B}/nexo.toml` y `nexo.lock` a clientes A/B separados, apunte cada dependencia a su copia `instrumented/{A,B}` y copie `memory-state-advance-probe.n` como `main.n`. A usa `bc58b9b20bae1bdea09893579591d61b54f5f867`, generador C predeterminado compilado por GCC del host; B usa `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, generador propio por defecto. Defina `NEXO_CACHE=no` y use `--no-hot --stack 8`; deje sin definir `NEXO_CC`, `NEXO_PROPIO` y `NEXO_UNIT`. Pase `--cc` solo en la comparación diagnóstica documentada. Antes de agregar los resultados, guarde SHA exacto de cada worker y SHA de su captura `readelf` en `backend-evidence.json`.

Compile el logger del asignador fuera del producto:

```sh
gcc -shared -fPIC -O2 -o "$WORK/malloc-observer.so" \
  supplement66/probes/malloc_observer_all.c
```

## Control no-Read y captura

Prepare dos clientes desde los mismos paquetes instrumentados. Copie `timing66/memory-c66/build/B/nexo.toml` y `nexo.lock` a `$WORK/B-own-noop/` y `$WORK/B-cc-noop/`, dejando la dependencia con ruta relativa `../instrumented/B`; copie `reader-inspection-noop-probe.n` como `main.n` en ambos. Defina `PIN_CC` y `PIN_REF` a las rutas del compilador objetivo fijado por `encargo.md`, y ejecute:

```sh
mkdir -p "$WORK/B-own-noop" "$WORK/B-cc-noop"
cp timing66/memory-c66/build/B/nexo.toml timing66/memory-c66/build/B/nexo.lock "$WORK/B-own-noop/"
cp timing66/memory-c66/build/B/nexo.toml timing66/memory-c66/build/B/nexo.lock "$WORK/B-cc-noop/"
cp timing66/memory-advance-prep/tools/reader-inspection-noop-probe.n "$WORK/B-own-noop/main.n"
cp timing66/memory-advance-prep/tools/reader-inspection-noop-probe.n "$WORK/B-cc-noop/main.n"
(cd "$WORK/B-own-noop" && env -u NEXO_CC -u NEXO_PROPIO -u NEXO_UNIT \
  NEXO_CACHE=no NEXO_REF="$PIN_REF" "$PIN_CC" build --no-hot --stack 8 main.n \
  -o "$WORK/B-own-noop.worker")
(cd "$WORK/B-cc-noop" && env -u NEXO_CC NEXO_CACHE=no NEXO_REF="$PIN_REF" \
  "$PIN_CC" build --no-hot --stack 8 --cc gcc main.n -o "$WORK/B-cc-noop.worker")
readelf -h -l -S "$WORK/B-own-noop.worker" > "$WORK/B-own-noop.readelf.txt"
readelf -h -l -S "$WORK/B-cc-noop.worker" > "$WORK/B-cc-noop.readelf.txt"
NOOP_PROBE_SHA256=$(sha256sum tools/reader-inspection-noop-probe.n | cut -d' ' -f1)
OWN_READELF_SHA256=$(sha256sum "$WORK/B-own-noop.readelf.txt" | cut -d' ' -f1)
CC_READELF_SHA256=$(sha256sum "$WORK/B-cc-noop.readelf.txt" | cut -d' ' -f1)
```

The executor requires the worker hash, backend label and `readelf` output hash for that exact worker. Example of the own-default checked cell:

```sh
taskset -c 3,4 python3 -B tools/observe_barrier_noop66.py "$WORK/B-own-noop.worker" \
  --preload "$WORK/malloc-observer.so" --family checked \
  --limit-as-bytes 67108864 --read-marker READ-NOT-CALLED \
  --compiler 66b077bf-own --backend own-default \
  --probe-sha256 "$NOOP_PROBE_SHA256" --readelf-sha256 "$OWN_READELF_SHA256" \
  --output "$RAW/noop/66b077bf-own/checked.json"
```

Capture classic/checked for own-default and `--cc gcc`, all at the same RLIMIT, and conservar JSON, stdout, stderr y `.alloc` crudos. Sella con `tools/seal_noop66.py --raw-root "$RAW/noop" --own-worker "$WORK/B-own-noop.worker" --cc-worker "$WORK/B-cc-noop.worker" --probe tools/reader-inspection-noop-probe.n --output noop-evidence.json`. El sealer exige cuatro contextos únicos, código de salida, etiqueta de backend, hashes, ficha `READ-NOT-CALLED`, 64 MiB y mapas sin reserva de 64 GiB.

## Capturar y sellar

Ejecute todos los contextos D/S/F × classic/checked × sin límite/RLIMIT 64 MiB × A/B con `heap_observer66-advance.py`. Guarde un JSON, stdout, stderr y traza `.alloc` por celda. Use `taskset -c 3,4` para los hijos funcionales; para RLIMIT pase `--limit-as-bytes 67108864`. Conserve las capturas en el temporal hasta verificarlas. Este procedimiento no incluye relojes formales ni pilotos.

```sh
for side in A B; do
  for family in classic checked; do
    for limit in unlimited rlimit; do
      for route in D S F; do
        worker="$WORK/$side-advance.worker"
        output="$RAW/advance/$side/$family/$limit/$route.json"
        mkdir -p "$(dirname "$output")"
        args=("$worker" --route "$route" --preload "$WORK/malloc-observer.so" --output "$output"
              --stdout-output "${output%.json}.stdout" --stderr-output "${output%.json}.stderr")
        if [ "$family" = checked ]; then args+=(--checked); fi
        if [ "$limit" = rlimit ]; then args+=(--limit-as-bytes 67108864); fi
        taskset -c 3,4 python3 -B tools/heap_observer66-advance.py "${args[@]}"
      done
    done
  done
done
```

La traza del asignador de cada hijo se guarda junto al JSON con sufijo `.alloc`.

Selle la matriz de 24 celdas con `tools/seal_advance.py` cuando todas las capturas terminen con código 0, progreso y salida exactos, direcciones vivas estables antes/después, liberación observada, atribución del backend y cuatro controles no-op bajo el mismo límite. El sealer genera referencias portables `raw/advance/...` con SHA-256 y longitud para JSON/stdout/stderr/alloc. `observations66.py` exige esos archivos, 24 filas únicas y `noop-evidence.json`. No sintetice filas a partir de la captura antigua de 88, de una huella, una anotación de fuente ni un worker anterior.

## Resultados de avance y diferencia de asignador

La captura antigua `raw-v4` se conserva en el temporal y no es evidencia vigente. La matriz v2 de 24 celdas pasó para D/S/F × classic/checked × sin límite/64 MiB × ambos compiladores: cada hijo terminó con código 0, verificó su operación, mantuvo las mismas direcciones de respaldo vivas al avanzar y observó su liberación con `Drop`. Bajo RLIMIT estaban los 11 sitios y no estaba el mapa reservado de 64 GiB; sin RLIMIT el mapa sí estaba. El sealer registra hashes de worker/readelf, dimensiones, límites lógicos de payload, fases completas del asignador y longitudes/SHA-256 de JSON/stdout/stderr/alloc. `advance-evidence.json` es el índice portable y los brutos están bajo `raw/advance/`.

El control no-op conserva la construcción del mismo Reader, las lecturas de getters de estado, la barrera stdin y el protocolo de salida; omite la llamada `Reader.Read`. Sus cuatro hijos terminaron con código 0 y no tenían el mapa de 64 GiB. Con 66 own-default classic y checked, el id de asignador 9 registra un par allocate/free de 88 bytes en `baseline_events` (tras la primera barrera calentada); el id 23 registra otro par entre `after_read_events` y `after_noop_events`, después de la siguiente barrera `console.ReadBytes` y antes de `NOOP-ADVANCED`. En la captura D real no hay actividad entre `READ-PREPARED` y `READ-DONE`; el mismo segundo par aparece después de `READ-DONE`, en la fase posterior de barrera/salida. El control `--cc gcc` no registra eventos de 88 bytes en esos intervalos. Esto ubica el evento en la fase observada del protocolo Reader/getters/barrera/salida, pero no atribuye por sí solo la causa a una operación específica. El mínimo autónomo de `console.ReadBytes` se conserva aparte en el temporal y no reprodujo 88 bytes. No es evidencia de defecto de códec o lenguaje. El índice no-op es `noop-evidence.json`; los brutos están bajo `raw/noop/`. Las pruebas antiguas checkpoint y raw-v4 siguen identificadas como históricas.

## Atribución y recreación

La matriz A usa `bc58b9b20bae1bdea09893579591d61b54f5f867`, generador C por defecto (GCC del host). La matriz B usa `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, generador propio por defecto. El no-op usa el mismo pin 66: own-default y `--cc gcc` son diagnósticos separados. La carpeta `backend/` contiene salidas `readelf -h -l -S` de los dos workers de avance y los dos workers no-op, con worker SHA y readelf SHA en `backend/manifest.json`. No se publican ejecutables.

Las sondas se compilan para Nexo 0.10.0 del pin 66, con `NEXO_CACHE=no`, `--no-hot --stack 8`; los clientes apuntan a extracciones instrumentadas en temporales desechables y usan `nexo.toml`/`nexo.lock` copiados del cliente de medición publicado en `timing66/memory-c66/build/`. La fuente `memory-state-advance-probe.n` y `reader-inspection-noop-probe.n` está en `tools/`; la observación externa vive en `tools/heap_observer66-advance.py` y `tools/observe_barrier_noop66.py`; el logger de malloc se toma de `supplement66/probes/malloc_observer_all.c`. El informe y los brutos verifican los ejecutables exactos por SHA. Para reproducir desde `Nexo.Compression`, consulte `encargo.md`, use el pin `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024` en su ruta local, prepare las dos extracciones de `21d076782fa7366942353c1609618c8b67202fbd:Nexo.Compression`, aplique solo las sondas y pasos descritos arriba, y ejecute `observations66.py` tras copiar los registros conservados a sus rutas `raw/`.
