# Captura de memoria Compression C para pin 66

## Alcance y ejecutables

Esta captura funcional contiene 24 contextos nativos: pin A/B × constructor classic/checked × ilimitado/RLIMIT de 64 MiB × D/S/F. Para cada combinación pin × constructor × límite corren tres hijos separados y cubren en conjunto los 11 sitios: D=5, S=2, F=4. El manifiesto expande esos sitios en 88 filas únicas: 44 filas de A/C-GCC y 44 de B/own. Los 24 hijos terminaron con código 0. Cada sitio conserva una dirección de asignación observada y una liberación emparejada. Len, Capacity y anchura se leyeron una vez después de construir el estado; la línea SNAP repite esos escalares guardados tras una barrera, no vuelve a leerlos. No hubo avance real del estado entre observaciones. El observador externo tomó una sola instantánea viva de direcciones; no demuestra identidad de almacenamiento entre dos instantáneas vivas durante avance.

Los 24 contextos publicables usan dos ejecutables, A y B, compilados desde el mismo cliente de sonda con `--no-hot --stack 8` y `NEXO_CACHE=no`. A (compiler 0.9.0) genera C y, sin `--cc` ni `NEXO_CC`, este host seleccionó `/usr/bin/gcc` 14.2.0-19; el ELF tiene 14 program headers, 32 sections y `.comment` GCC. B (0.10.0) seleccionó el generador propio de Nexo; su ELF tiene 9 program headers y 0 sections. No confundas backend de generación con el asignador de runtime, que se observó aparte. Los SHA y registros están en `memory66.json` y `backend/selection.json`. Cada mismo ELF corre `CHECKED=0` classic y `CHECKED=1` checked; no se compilaron cuatro variantes.

En la preparación hubo otra pareja: A SHA `9d73f245…` (C/GCC por defecto) y B SHA `60af50ed…` (generador propio), compilada sin flags. Solo se usó en pilotos tempranos y no aparece en las filas publicables. Un intento de 64 MiB con esos workers falló al crear la pila, así que se descartó. Los 24 contextos publicables usan A SHA `6203c22a…` y B SHA `65a3d50b…`, ambos con `--no-hot --stack 8`. Ningún ELF, `.so`, objeto ni worker compilado se incluye en Git.

Sin límite, ambos pines muestran la reserva del span de 64 GiB. Con RLIMIT 64 MiB, el span no aparece y los sitios toman malloc/calloc, incluidos D3=1,024 B y D5=318 B. El límite deja espacio suficiente para las solicitudes nominales; no induce un fallo del constructor. Esta observación de ruta es distinta de la batería histórica de 44 celdas que elige pisos para forzar fallos en allocations concretas y probar rechazo/recovery.

Además hay seis corroboraciones independientes de `strace` + preload para A/B checked × D/S/F bajo el mismo límite de 64 MiB. Cada una registra la llamada exacta de 68,719,542,272 bytes con `ENOMEM`. Las 22 filas de sitio checked bajo presión apuntan a la traza que corresponde a su hijo D/S/F. Los otros contextos registran el resultado de mapa observado en el PID; no se presentan como trazas individuales de syscall.

El corte incluye código de sonda y herramientas, lockfiles, fuentes del runtime con atribución Git, SHA y licencia, extractos de selección de backend (con path/revisión/SHA del source completo), `readelf` y `version --verbose` crudos, stdout/stderr, eventos allocator, trazas syscall y SHA256SUMS. La fuente A es `compilador/rt/nx_core.h` del repo `Nexo-bc58b9b`; B tiene `compilador/rt/heap.n` y `compilador/rt/nx_pages.h` de `Nexo-66b077bf`. Ambos archivos `source/{A,B}/LICENSE` son Apache-2.0, SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`. El manifiesto de origen da commit, ruta original y hash de cada fuente y licencia.

## Reconstruir los dos workers

Use una carpeta temporal nueva. Extraiga dos veces `Nexo.Compression` del producto exacto `21d076782fa7366942353c1609618c8b67202fbd`, árbol `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`. Las copias A y B deben comparar igual antes de instrumentarlas. Desde la raíz de esta carpeta publicada:

```sh
set -eu
WORK=/ruta/a/temporal-memory-c66
REPO=/ruta/al/repo/nexo-libs-agent
mkdir -p "$WORK/original/A" "$WORK/original/B" "$WORK/instrumented" "$WORK/A-client" "$WORK/B-client"
git -C "$REPO" archive 21d076782fa7366942353c1609618c8b67202fbd Nexo.Compression | tar -x -C "$WORK/original/A"
git -C "$REPO" archive 21d076782fa7366942353c1609618c8b67202fbd Nexo.Compression | tar -x -C "$WORK/original/B"
diff -qr "$WORK/original/A/Nexo.Compression" "$WORK/original/B/Nexo.Compression"
cp -a "$WORK/original/A/Nexo.Compression" "$WORK/instrumented/A"
cp -a "$WORK/original/B/Nexo.Compression" "$WORK/instrumented/B"
python3 -B tools/instrument_memory_copies.py --a-copy "$WORK/instrumented/A" --b-copy "$WORK/instrumented/B"
cp build/A/nexo.toml build/A/nexo.lock "$WORK/A-client/"
cp build/B/nexo.toml build/B/nexo.lock "$WORK/B-client/"
cp tools/memory-state-probe-captured.n "$WORK/A-client/main.n"
cp tools/memory-state-probe-captured.n "$WORK/B-client/main.n"
```

Construya A con el compilador `bc58b9b20bae1bdea09893579591d61b54f5f867` y B con `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`. Asigne estas rutas al comienzo de la sesión, según su checkout:

```sh
BASE_CC=/ruta/target-compiler-bc58b9b/release/nexo
BASE_REF=/ruta/Nexo-bc58b9b
PIN_CC=/ruta/Nexo-66b077bf/compilador/hecho/nexo
PIN_REF=/ruta/Nexo-66b077bf
```

La orden para A es:

```sh
(cd "$WORK/A-client" && env -u NEXO_CC NEXO_CACHE=no NEXO_REF="$BASE_REF" "$BASE_CC" \
  build --no-hot --stack 8 main.n -o "$WORK/A-pressure.worker")
```

Construya B con la misma configuración, en una subshell para conservar el directorio actual y sin definir sus variables de selección:

```sh
(cd "$WORK/B-client" && env -u NEXO_CC -u NEXO_PROPIO -u NEXO_UNIT \
  NEXO_CACHE=no NEXO_REF="$PIN_REF" "$PIN_CC" \
  build --no-hot --stack 8 main.n -o "$WORK/B-pressure.worker")
```

No pase `--cc` a ninguno: en A la resolución automática de C cae en GCC porque clang no está disponible; B cumple las condiciones para el generador propio. Compare cada salida con su worker SHA en `memory66.json` y consulte `backend/selection.json` junto con los dos `readelf` crudos. `tools/verify_backend66.py` valida la atribución y rechaza el control negativo que intercambia los labels A/B.

Compile el interposer solo en temporal, desde la fuente ya publicada en la cápsula anterior:

```sh
gcc -shared -fPIC -O2 -o "$WORK/malloc-observer.so" \
  ../../supplement66/probes/malloc_observer_all.c
```

## Reproducir los 24 contextos

Para cada worker A/B, ruta D/S/F, constructor checked/classic y condición ilimitada/RLIMIT ejecute `tools/heap_observer66.py`; los hijos funcionales se fijaron con `taskset -c 3,4`. `--route D` observa las cinco filas Decoder, S observa dos filas Store y F observa cuatro Fast. `CHECKED=1` se selecciona con `--checked`; classic omite la opción.

Ejemplo checked Reader bajo 64 MiB:

```sh
taskset -c 3,4 python3 -B tools/heap_observer66.py "$WORK/A-pressure.worker" \
  --route D --checked --preload "$WORK/malloc-observer.so" \
  --limit-as-bytes 67108864 --output "$WORK/A-checked-rlimit-D.json" \
  --stdout-output "$WORK/A-checked-rlimit-D.stdout" \
  --stderr-output "$WORK/A-checked-rlimit-D.stderr"
```

Para el caso ilimitado se omite `--limit-as-bytes`; para classic se omite `--checked`. El observador inicia y sigue el mismo PID, registra allocator events, el mapa de 64 GiB cuando existe, una instantánea viva de direcciones y la posterior liberación explícita. Para las listas pequeñas del taco, la dirección se resuelve comparando cabeceras antes y después de construcción; para malloc/calloc se emparejan eventos del preload.

Las seis corroboraciones de syscall usan este patrón con A/B × D/S/F, bajo 64 MiB; no heredan preload a `strace`:

```sh
env -u LD_PRELOAD -u ALLOC_TRACE strace -qq -f \
  -e trace=mmap,mremap,munmap,brk -o "$WORK/A-D.syscalls" \
  prlimit --as=67108864 --core=0 -- env \
  LD_PRELOAD="$WORK/malloc-observer.so" ALLOC_TRACE="$WORK/A-D.alloc" \
  ROUTE=D1 CHECKED=1 "$WORK/A-pressure.worker"
```

## Verificar

```sh
python3 -B tools/memory66.py memory66.json
python3 -B tools/test_heap_observer66.py
python3 -B tools/test_memory66.py
python3 -B tools/verify_backend66.py
sha256sum -c SHA256SUMS
```

El verificador exige las 88 filas exactas, runtime y compiladores identificados, worker hashes y selección de backend, fuente y lockfile, artefactos íntegros, rutas de allocator/clases, adquisición/liberación y las 22 filas checked bajo RLIMIT con traza de syscall. Rechaza matrices truncadas o duplicadas, cambio de Capacidad y rutas incorrectas. Esta captura tiene alcance limitado: no valida relectura de dimensiones tras un avance, identidad de dirección en dos instantes vivos, ni el ancho de `fast.index` mediante `SizeOf`. Esas afirmaciones quedan pendientes de una sonda separada. Estas son observaciones funcionales de memoria; no son tiempos ni atribución del ELF de producción.
