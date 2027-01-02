# Resultados complementarios de C para 66b077bf

Este corte agrega evidencia autónoma al primer corte `99deb4e0c90c1d4e1cad698d151d7902cbec33a7`. No contiene medidas formales ni cambia producto, pruebas históricas o ejemplo. Las pruebas usaron la extracción fuente intacta del commit `21d076782fa7366942353c1609618c8b67202fbd` (`Nexo.Compression` tree `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`) frente a las revisiones `bc58b9b20bae1bdea09893579591d61b54f5f867` y `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`. El árbol del worktree añade solo documentación A/B y tiene tree distinto `f4fa417ef3e863aabef2fdc69600f6123f7086aa`.

## Resultado de presión y asignador

`pressure-v4` guarda la tabla y trazas `strace` del control original. Los 44 procesos del auditor `pressure.n` (11 rutas por dos compiladores, cliente presente/ausente y las posiciones de D/S/F) terminaron con rc 0: cada uno comprobó `TryReserve` denegado y reconstrucción posterior. En separado, los casos del constructor clásico que prueban rechazo de reserva terminan con rc 101 esperado; cada intento corre en hijo nuevo. No se cuenta el código 0 del proceso padre como el resultado de esos hijos. El control conserva también las negativas previas a reservar.

`allocator/denials-fixed` conserva otras 44 corridas de `pressure.n` con un interposer glibc que registra cada malloc/calloc/realloc/free y sus fallos, sin filtro. El `LD_PRELOAD` se aplicó solo al proceso Nexo dentro de `env` bajo `prlimit` y `strace`, no a las herramientas del orquestador. Cada hijo terminó rc 0. En cada una de las 44 trazas aparecen ocho fallos malloc del tamaño pedido en la posición, además de las asignaciones de prefijo, sus liberaciones y las asignaciones de reconstrucción. La calibración del piso se repitió bajo el mismo interposer y límite AS; no se trasladó directamente el piso sin instrumentar. Los logs incluyen el límite exacto de cada hijo y hashes. El intento inicial con preload heredado a `strace` se excluyó de la cápsula como inválido. La captura repetida por `denials.py` está bajo `allocator/denials-script-validated`; son 44 celdas exactas, todas rc 0. `allocator/denials-negative` conserva los preflight esperados que rechazan tabla duplicada, celda ausente y directorio existente sin lanzar hijos. `pressure66.py` rechazó `python -O` y `-OO` antes de abrir salidas; esos mensajes también están en ese índice. El primer fixture usado para probar fila ausente quitó una fila base y no una checked; su ejecución completa se conserva solo en el temporal y no se usa como control negativo.

El límite AS de 65,536 KiB fuerza el rechazo de `mmap(68,719,542,272)` (tramo de 64 GiB) con `ENOMEM`; la ruta baja entonces a `nx_spot_heap_big`, que llama a `malloc(n)`. Bajo esta ruta el tamaño pedido por malloc es distinto de la clase de mapa: en D se observan 32,768, 8,672, 1,024, 1,328 y **318 bytes**; no se redondeó 318 a 320. Cada dirección queda correlacionada con su mapa de página y se libera una vez. La identidad de punteros se registró por separado de los hashes de datos. Corridas sin RLIMIT, donde la reserva de 64 GiB puede tener éxito, están en registros separados y no se mezclan con presión.

El orden estricto histórico de `munmap` queda en `pressure-v4/drop-order.json`. La revisión 66 mostró FIFO en listas independientes en algunos modos, mientras la base y el control `--cc gcc` mostraron LIFO. No se interpreta como incumplimiento de T08: `Resource.Close` sigue el orden inverso en dos variables, en un agregado con dos campos `Resource` y en dos archivos reales observados con `strace`, tanto en 66 propio como en C. El orden interno de mapas no constituye por sí mismo defecto de lenguaje ni se abre issue.

## Semilla y límites API

La semilla diferencial `0xd1950202` terminó rc 0 en base y objetivo, con stdout idéntico (518 bytes, SHA-256 `bf16b57f2e81db47b89c9937abbbf192039aa8ad6492ca7927945280afd462d6`). Cubre 1,024 entradas en cuatro familias y ambos sentidos, tipos 0/1/2, y 10,000 mutaciones. Las divergencias observadas se clasifican en el índice y coinciden con familias conocidas; no se añadió discrepancia nueva.

La frontera de input de 67,108,864 bytes y su flujo raw válido exacto +1 de 67,108,865 bytes se probaron en ambos compiladores: ambos aceptan el inclusive y devuelven `INPUT_LIMIT 67108864` en +1. El oráculo zlib consume ambos flujos hasta EOF. El fixture antiguo de 67,108,870 bytes queda separado como +6; el flujo que solo añade un byte después de EOF dio `TrailingData` y no cuenta como +1 válido. Para Output, los dos compiladores aceptan la salida zlib exacta de 268,435,456 bytes y devuelven `OUTPUT_LIMIT 260918` al flujo válido de +1. El oráculo zlib confirma el cursor comprimido; `Error.Byte` es un cursor de entrada, no el contador de salida. `limits/initial-byte-expectation-mismatch.json` conserva por separado la primera expectativa errónea del harness. Un fixture previo que anexaba un byte final a un flujo válido produjo `TrailingData`; ese ensayo queda explícitamente como control del fixture y no se interpreta como violación del límite. Estos resultados son del API de archivo completo (`fs.ReadBytes` seguido de `compression.Decode`). El control separado del API incremental (`NewDecoder`/`Feed`/`Finish`) ahora cubre límites exactos y +1 en ambos modos, con progreso, `NeedInput`, `NeedOutput` y fidelidad de bytes. Esa sonda usa `fs.ReadBytes` para cargar el archivo antes de dividir las llamadas `Feed`; acredita incrementalidad del decodificador, no lectura incremental del archivo ni su perfil de memoria. No se han abierto relojes formales.

### Control incremental de decoder

`limits/incremental-limits.n` entrega los datos en llamadas `Feed` con fragmentos de 65,536 bytes, drena `NeedOutput` y finaliza con `Finish`; `dst` es de 1,048,576 bytes. Son tamaños de llamada de esta prueba adicional de fronteras/drenado, no una sustitución de las particiones de `matrix.py`/`readers.py`, ni del destino histórico 257. B define 64 KiB y 1 MiB como límites de carga útil lógica de los estados lector/escritor; atribuir capacidad real y máximos lógicos de estado queda separado. El fixture se carga inicialmente con `fs.ReadBytes`, así que el control valida el protocolo de decoder por tramos pero no la memoria de lectura desde archivo. Las dos revisiones compilaron el cliente con `nexo lock` y `build --no-hot`, sin `--cc`; las compilaciones y los ocho resultados están en `limits/incremental-builds.json` y `limits/stream-boundaries.json`.

La reproducción usa las fuentes ya archivadas. Para cada fuente y compilador, el cliente temporal tiene manifiesto propio, dependencia local a la extracción de producto y lock generado por esa versión del compilador; no escribe sobre la extracción. La forma de build probada fue `nexo lock` seguida de `nexo build --no-hot -o <worker>` con `NEXO_CACHE=no` y `NEXO_REF` apuntando al árbol limpio del compilador. Los nombres de paquete válidos usan `_` (por ejemplo `limitstream_bc58b9b`); el compilador rechazó guiones en el nombre.

Comandos para generar y compilar los dos clientes incrementales, también usados para estos resultados:

```sh
for spec in "bc58b9b:$BASE_CC:$BASE_PKG:$BASE_REF" "66b077bf:$PIN_CC:$PIN_PKG:$PIN_REF"; do
  IFS=: read -r label compiler package compiler_ref <<EOF
$spec
EOF
  for probe in incremental-limits incremental-digest; do
    if [ "$probe" = incremental-limits ]; then name="limitstream_$label"; else name="limitdigest_$label"; fi
    client="$WORK/$probe-$label"; mkdir -p "$client"
    tar -xOf evidence.tar.gz "limits/$probe.n" > "$client/main.n"
    dep_path=$(realpath --relative-to="$client" "$package")
    cat > "$client/nexo.toml" <<MANIFEST
[package]
name = "$name"
version = "0.1.0"
root = "main.n"

[dependencies]
compression = { path = "$dep_path" }
MANIFEST
    (cd "$client" && NEXO_CACHE=no NEXO_REF="$compiler_ref" "$compiler" lock && NEXO_CACHE=no NEXO_REF="$compiler_ref" "$compiler" build --no-hot -o "$WORK/$probe-$label.worker")
  done
done
```

Para el control de progreso, extraer `limits/incremental-limits.n` a `main.n` en el cliente y compilar ambos lados de la misma forma que el bloque de archivo completo. Para la integridad, crear clientes separados desde `limits/incremental-digest.n` y compilarlos con nombres `limitdigest_<label>`. En cada caso copiar el mismo fixture a la ruta `input`, ejecutar con `KIND=input` para los dos raw o `KIND=output` para los dos zlib. `incremental-builds.json` registra locks, workers y argv; `stream-boundaries.json` y `stream-integrity.json` registran todos los resultados.

Repetición exacta de las 8 salidas de frontera, 8 salidas con FNV y 8 salidas de progreso (dos compiladores × cuatro fixtures):

```sh
mkdir -p "$WORK/replay"
for label in bc58b9b 66b077bf; do
  for probe in limits digest; do
    worker="$WORK/incremental-$probe-$label.worker"
    for fixture in raw-exact.bin raw-exact-plus1.bin zlib-exact.bin zlib-plus1.bin; do
      case "$fixture" in raw-*) kind=input ;; zlib-*) kind=output ;; esac
      run="$WORK/replay/$probe/$label"
      mkdir -p "$run"
      cp "$WORK/fixtures/$fixture" "$run/input"
      (cd "$run"; KIND="$kind" "$worker" > "$fixture.stdout" 2> "$fixture.stderr"; rc=$?; printf '%s\n' "$rc" > "$fixture.rc")
    done
  done
done
python3 verify_incremental_runs.py "$WORK/replay" --fixtures "$WORK/fixtures"
```

El verificador comprueba los 16 códigos de salida y stdout exactos, stderr vacío, las ocho celdas de progreso y longitud/SHA-256 de cada fixture contra los registros publicados. También confirma que las filas FNV son exactamente las del índice independiente. Para regenerar ese oráculo C desde cero:

```sh
gcc -O2 probes/fnv-a-oracle.c -o "$WORK/fnv-a-oracle"
"$WORK/fnv-a-oracle" 67103744
"$WORK/fnv-a-oracle" 268435456
"$WORK/fnv-a-oracle" 268336160
```

Las salidas esperadas son `67103744 3605608901`, `268435456 3508313541` y `268336160 2831074917`. Esto comprueba el hash de todos los A para las dos salidas válidas y del prefijo antes del error de límite. El caso raw +1 acaba con NUL, por lo que no se incluye como un cuarto contador de A.

Los dos compiladores producen estos acumulados: input raw inclusivo `OK consumed=67108864 written=67103744 need_input=1024 need_output=0 end=true`; raw +1 `InputLimit` en Byte 67108864 tras consumir 67108864 y escribir 67103744. Zlib de output inclusivo `OK consumed=260923 written=268435456 need_input=4 need_output=255 end=true`; output +1 `OutputLimit` en Byte 260918 Bit 5, con 260822 bytes consumidos por Steps exitosos antes del error, 268336160 escritos y `need_output=255`. `Step.Consumed` acumulado antes del error no es `Error.Byte`; el oráculo independiente de output confirma el cursor comprimido byte 260918 (su prefijo produce 268435328; el byte comprimido siguiente lleva la salida a 268435457).

`limits/incremental-digest.n` repite las ocho celdas por separado y calcula FNV-1a sobre cada `dst[0..<step.Written]`, incluidos los prefijos previos al error. `probes/fnv-a-oracle.c` calcula el mismo FNV con aritmética C `uint32_t` independiente. Los valores cotejados son 3605608901 para 67,103,744 A, 3,508,313,541 para 268,435,456 A y 2,831,074,917 para 268,336,160 A. Un oráculo Python `zlib.decompressobj` verificó EOF y contenido: raw exacto es todo A, raw +1 es 67,103,744 A seguidas por NUL, y ambas salidas zlib son todo A (268,435,456 / 268,435,457 bytes). Las huellas del oráculo y los resultados de los ocho lados están en `limits/stream-integrity.json`.

## Reproducción y estado

La cápsula `evidence.tar.gz` contiene salidas crudas de presión, malloc, semilla, sondas Resource, pruebas de contratos y EIO; los manifiestos conservan SHA/tamaño antes y después de normalizar prefijos de workspace. Verificar con:

```sh
python3 verify_capsule.py evidence.tar.gz
sha256sum -c SHA256SUMS
```

El corte actual conserva los 705 miembros de la cápsula anterior byte por byte y añade seis miembros: la receta de build incremental, las dos sondas Nexo y los tres índices de progreso, fronteras e integridad. Los dos índices de ejecución guardan argv; se sustituye solo el prefijo privado de los workers por `<TMP_C>/limits66/incremental-build-v1/`. `capsule-index.json` registra SHA y longitud de origen y de los bytes almacenados. El empaquetador portable es `pack_incremental_capsule.py`; se invoca sobre una copia nueva del tar y escribe un tar e índice nuevos. Al ejecutarlo sobre este checkout publicado comprueba los seis miembros contra sus copias sueltas normalizadas y reconstruye exactamente el mismo tar e índice. El verificador exige 711 filas únicas; se probó que rechaza tanto un índice duplicado como otro con una fila ausente:

El miembro histórico `limits/limits-progress.json` de los 705 originales conserva el estado anterior, cuando faltaba el control incremental. El archivo suelto `limits-progress.json` de este corte es el índice actual y registra ambas fronteras de archivo completo y el control incremental verificado; no sustituye ni reescribe el miembro histórico.

```sh
python3 pack_incremental_capsule.py --package "$SUPPLEMENT" \
  --output "$WORK/evidence.tar.gz" --index-output "$WORK/capsule-index.json"
python3 verify_capsule.py "$WORK/evidence.tar.gz" --index "$WORK/capsule-index.json"
```

Al publicar, el tar y el índice producidos se colocan como `evidence.tar.gz` y `capsule-index.json`; después se regenera `SHA256SUMS` para todos los archivos sueltos y el tar. Los JSON sueltos de fronteras se copian desde los miembros normalizados del tar para que coincidan exactamente. Los JSON crudos con rutas completas se conservan solo en el temporal.

`limits-progress.json`, `limits/input-boundaries.json`, `limits/output-boundaries.json` y `limits/raw-exact-plus1.json` contienen índices y evidencia de ambas fronteras de archivo completo. `probes/make-limit-fixtures.py` contiene la receta desde cero: crea 1,024 bloques raw almacenados (1,023 con LEN=65,535; el último con LEN=61,439 o 61,440) y dos flujos zlib de bytes `A` con 268,435,456 y 268,435,457 bytes descomprimidos. El script se niega a sobrescribir. La orden de generación es `python3 probes/make-limit-fixtures.py "$WORK/fixtures"`; después se debe cotejar `fixtures.json` contra las longitudes y SHA-256 de `limits/input-boundaries.json` y `limits/output-boundaries.json`. `probes/make-raw-input-plus1.py` es el constructor independiente que extiende en un byte el raw inclusivo y comprueba LEN/NLEN y EOF con zlib. El interposer sin filtro está en `probes/malloc_observer_all.c`. Ejemplo de captura de una ejecución D sin denegación, manteniendo las herramientas fuera de `LD_PRELOAD`:

```sh
gcc -shared -fPIC -O2 probes/malloc_observer_all.c -o "$WORK/malloc-observer.so"
MODE=Do MALLOC_ARENA_MAX=1 MALLOC_MMAP_THRESHOLD_=1 \
strace -f -e trace=mmap,mremap,munmap,brk -o "$WORK/maps.trace" \
  prlimit --as=67108864 --core=0 -- env \
  LD_PRELOAD="$WORK/malloc-observer.so" ALLOC_TRACE="$WORK/malloc.alloc" \
  "$WORK/checked.worker"
```

Para reproducir las 44 denegaciones use ambas tablas y workers, con los pisos observados y sin interposer del índice: `python3 denials.py --pressure-tsv "$PRESS/bc58b9b/pressure.tsv" --pressure-tsv "$PRESS/66b077bf/pressure.tsv" --worker "bc58b9b=$WORK/bc58b9b/checked.worker" --worker "66b077bf=$WORK/66b077bf/checked.worker" --floor bc58b9b=49416,49204 --floor 66b077bf=50436,50228 --observer "$WORK/malloc-observer.so" --output "$WORK/denials" --cpu 4`. El ejecutor deriva cada límite de la fila elegida más el piso calibrado bajo el mismo interposer; véanse `allocator/denials-fixed/index.json` y los archivos `.alloc`/`.syscalls` bajo `allocator/denials-fixed` en la cápsula. `pressure66.py` debe ejecutarse con Python normal: rechaza explícitamente `-O` y `-OO` porque importa el auditor histórico que usa `assert`. Una reproducción de presión requiere los dos compiladores, la extracción exacta del producto, `strace`, `prlimit` y Linux x86-64 de páginas de 4096 bytes; fijar los hijos con `taskset -c 4` (las capturas originales fueron algunas con CPU 3 y otras con CPU 3,4, según los índices). `--cc gcc` es un control diagnóstico, no el ELF nativo de producción.

No se ejecutó el reloj formal. El control de 64 GiB y malloc está condicionado por RLIMIT, glibc y el interposer; no debe extrapolarse a ejecuciones sin límite. La atribución de perfiles C y el binario de producción siguen separadas; la petición de mapas de funciones opcionales para el ELF `--no-hot` está registrada en Nexo #96.


### Repetir el control de archivo completo

Desde una extracción intacta del paquete exacto y compiladores en `$BASE_CC` y `$PIN_CC`, extraer del tar la sonda independiente `limits/limits.n`. Crear un proyecto cliente temporal por compilador; la extracción del paquete queda solo como dependencia de lectura. El cliente usa manifiesto propio y `nexo lock` genera su `nexo.lock` reproducible antes del build. La primera forma probada con guiones en el nombre fue rechazada (`NX-E0002`); la receta válida usa `limitcheck_bc58b9b` y `limitcheck_66b077bf`. Nexo aceptó la dependencia local por ruta sin una versión adicional. La sonda abre el archivo relativo `input` y elige límite por `KIND`:

```sh
python3 probes/make-limit-fixtures.py "$WORK/fixtures"
for spec in "bc58b9b:$BASE_CC:$BASE_PKG:$BASE_REF" "66b077bf:$PIN_CC:$PIN_PKG:$PIN_REF"; do
  IFS=: read -r label compiler package compiler_ref <<EOF
$spec
EOF
  client="$WORK/client-$label"
  mkdir -p "$client"
  tar -xOf evidence.tar.gz limits/limits.n > "$client/main.n"
  dep_path=$(realpath --relative-to="$client" "$package")
  cat > "$client/nexo.toml" <<MANIFEST
[package]
name = "limitcheck_$label"
version = "0.1.0"
root = "main.n"

[dependencies]
compression = { path = "$dep_path" }
MANIFEST
  (cd "$client" && NEXO_CACHE=no NEXO_REF="$compiler_ref" "$compiler" lock && NEXO_CACHE=no NEXO_REF="$compiler_ref" "$compiler" build --no-hot -o "$WORK/$label.worker")
done
for label in bc58b9b 66b077bf; do
  for name in raw-exact.bin raw-exact-plus1.bin zlib-exact.bin zlib-plus1.bin; do
    case "$name" in raw-*) kind=input ;; zlib-*) kind=output ;; esac
    mkdir -p "$WORK/run-$label-$name"
    cp "$WORK/fixtures/$name" "$WORK/run-$label-$name/input"
    (cd "$WORK/run-$label-$name" && KIND="$kind" "$WORK/$label.worker")
  done
done
```

La receta de manifiesto, lock y build se ejecutó con ambos compiladores y ambos builds terminaron rc 0; los workers ejecutaron las cuatro celdas de cada lado con rc 0 y las salidas esperadas de `limits/`. `limits/client-builds.json` y `limits/client-run-results.json` registran los comandos, revisiones y huellas.

Cada fixture se valida como flujo completo con `zlib.decompressobj`: para los raw usar `wbits=-15`, para los zlib `wbits=15`, y exigir `eof`, `unused_data == b""` y `unconsumed_tail == b""`. Exigir longitudes de salida 67,103,744 / 67,103,745 para raw y 268,435,456 / 268,435,457 para zlib. El resultado esperado por cada compilador es el registrado en los JSON de `limits/`: `OK 67103744`, `INPUT_LIMIT 67108864`, `OK 268435456` y `OUTPUT_LIMIT 260918`, respectivamente.

Oráculo reproducible de streams, longitudes y huellas:

```sh
python3 - "$WORK/fixtures" <<'PY'
import hashlib, pathlib, sys, zlib
root = pathlib.Path(sys.argv[1])
for name, wbits, wanted in (("raw-exact.bin", -15, 67103744), ("raw-exact-plus1.bin", -15, 67103745), ("zlib-exact.bin", 15, 268435456), ("zlib-plus1.bin", 15, 268435457)):
    data = (root / name).read_bytes()
    dec = zlib.decompressobj(wbits)
    output = dec.decompress(data) + dec.flush()
    if len(output) != wanted:
        raise SystemExit(f"{name}: decoded {len(output)} bytes, expected {wanted}")
    if not dec.eof or dec.unused_data or dec.unconsumed_tail:
        raise SystemExit(f"{name}: stream did not reach exact EOF")
    print(name, len(data), hashlib.sha256(data).hexdigest(), len(output), "EOF")
PY
```
