# Resultados complementarios de C para 66b077bf

Este corte agrega evidencia autónoma al primer corte `99deb4e0c90c1d4e1cad698d151d7902cbec33a7`. No contiene medidas formales ni cambia producto, pruebas históricas o ejemplo. Las pruebas usaron la extracción fuente intacta del commit `21d076782fa7366942353c1609618c8b67202fbd` (`Nexo.Compression` tree `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`) frente a las revisiones `bc58b9b20bae1bdea09893579591d61b54f5f867` y `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`. El árbol del worktree añade solo documentación A/B y tiene tree distinto `f4fa417ef3e863aabef2fdc69600f6123f7086aa`.

## Resultado de presión y asignador

`pressure-v4` guarda la tabla y trazas `strace` del control original. Los 44 procesos del auditor `pressure.n` (11 rutas por dos compiladores, cliente presente/ausente y las posiciones de D/S/F) terminaron con rc 0: cada uno comprobó `TryReserve` denegado y reconstrucción posterior. En separado, los casos del constructor clásico que prueban rechazo de reserva terminan con rc 101 esperado; cada intento corre en hijo nuevo. No se cuenta el código 0 del proceso padre como el resultado de esos hijos. El control conserva también las negativas previas a reservar.

`allocator/denials-fixed` conserva otras 44 corridas de `pressure.n` con un interposer glibc que registra cada malloc/calloc/realloc/free y sus fallos, sin filtro. El `LD_PRELOAD` se aplicó solo al proceso Nexo dentro de `env` bajo `prlimit` y `strace`, no a las herramientas del orquestador. Cada hijo terminó rc 0. En cada una de las 44 trazas aparecen ocho fallos malloc del tamaño pedido en la posición, además de las asignaciones de prefijo, sus liberaciones y las asignaciones de reconstrucción. La calibración del piso se repitió bajo el mismo interposer y límite AS; no se trasladó directamente el piso sin instrumentar. Los logs incluyen el límite exacto de cada hijo y hashes. El intento inicial con preload heredado a `strace` se excluyó de la cápsula como inválido. La captura repetida por `denials.py` está bajo `allocator/denials-script-validated`; son 44 celdas exactas, todas rc 0. `allocator/denials-negative` conserva los preflight esperados que rechazan tabla duplicada, celda ausente y directorio existente sin lanzar hijos. `pressure66.py` rechazó `python -O` y `-OO` antes de abrir salidas; esos mensajes también están en ese índice. El primer fixture usado para probar fila ausente quitó una fila base y no una checked; su ejecución completa se conserva solo en el temporal y no se usa como control negativo.

El límite AS de 65,536 KiB fuerza el rechazo de `mmap(68,719,542,272)` (tramo de 64 GiB) con `ENOMEM`; la ruta baja entonces a `nx_spot_heap_big`, que llama a `malloc(n)`. Bajo esta ruta el tamaño pedido por malloc es distinto de la clase de mapa: en D se observan 32,768, 8,672, 1,024, 1,328 y **318 bytes**; no se redondeó 318 a 320. Cada dirección queda correlacionada con su mapa de página y se libera una vez. La identidad de punteros se registró por separado de los hashes de datos. Corridas sin RLIMIT, donde la reserva de 64 GiB puede tener éxito, están en registros separados y no se mezclan con presión.

El orden estricto histórico de `munmap` queda en `pressure-v4/drop-order.json`. La revisión 66 mostró FIFO en listas independientes en algunos modos, mientras la base y el control `--cc gcc` mostraron LIFO. No se interpreta como incumplimiento de T08: `Resource.Close` sigue el orden inverso en dos variables, en un agregado con dos campos `Resource` y en dos archivos reales observados con `strace`, tanto en 66 propio como en C. El orden interno de mapas no constituye por sí mismo defecto de lenguaje ni se abre issue.

## Semilla y límites API

La semilla diferencial `0xd1950202` terminó rc 0 en base y objetivo, con stdout idéntico (518 bytes, SHA-256 `bf16b57f2e81db47b89c9937abbbf192039aa8ad6492ca7927945280afd462d6`). Cubre 1,024 entradas en cuatro familias y ambos sentidos, tipos 0/1/2, y 10,000 mutaciones. Las divergencias observadas se clasifican en el índice y coinciden con familias conocidas; no se añadió discrepancia nueva.

El probe base aceptó el flujo raw válido de 67,108,864 bytes. Ambos compiladores devolvieron `INPUT_LIMIT 67108864` para el fixture raw válido actual, de 67,108,870 bytes (+6 sobre el límite). La base ya aceptó la frontera inclusive de 67,108,864 bytes. Queda ejecutar esa frontera en 66 y crear un flujo válido de longitud exacta 67,108,865 bytes para ambos compiladores; no se infieren del resultado actual. Un fixture previo que anexaba un byte final a un flujo válido produjo `TrailingData`; ese ensayo queda explícitamente como control del fixture y no se interpreta como violación del límite. Los casos del límite de output de 256 MiB siguen pendientes. No se han abierto relojes formales.

## Reproducción y estado

La cápsula `evidence.tar.gz` contiene salidas crudas de presión, malloc, semilla, sondas Resource, pruebas de contratos y EIO; los manifiestos conservan SHA/tamaño antes y después de normalizar prefijos de workspace. Verificar con:

```sh
python3 verify_capsule.py evidence.tar.gz
sha256sum -c SHA256SUMS
```

`limits-progress.json` registra el límite de entrada comprobado y deja pendiente el límite de salida. El interposer sin filtro está en `probes/malloc_observer_all.c`. Ejemplo de captura de una ejecución D sin denegación, manteniendo las herramientas fuera de `LD_PRELOAD`:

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
