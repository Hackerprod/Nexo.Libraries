# Plan del control de capacidad, identidad y mapping de C

Este control es aparte del benchmark. A y B fijan once rutas nominales y cada una debe ejecutarse con el pin y la base, además de conservar el contraste de presión ya corrido. Los datos de presión no sustituyen los casos sin RLIMIT, y ninguna cifra C se atribuye al ELF de producción.

## Rutas nominales

| Estado | Cantidad | Solicitudes lógicas nominales |
| --- | ---: | --- |
| Decoder | 5 | 32,768; 8,672; 1,024; 1,328; 318 bytes |
| Store | 2 | 32,768; 32,774 bytes |
| Fast | 4 | 65,536; 131,072; 524,288; 32,774 bytes |

Las cinco solicitudes Decoder no son las cinco posiciones de presión en KiB del control histórico. Conservar ambas tablas y no convertir una en la otra. Ejecutar las once rutas en classic y checked; en checked, confirmar la devolución de error y reconstrucción en el mismo hijo. Classic debe conservar su fallo esperado y el caso sano de recuperación se prueba en un hijo nuevo.

## Observaciones que tienen que quedar en cada registro

Por hijo: identidad de producto/fuente/compiler, SHA del worker y config, modo/estrategia/ruta, solicitud nominal, estado de la reserva previa de 64 GiB y su errno, lista antes/después de cada avance, dirección de backing storage, `Len`, `Capacity`, anchura/element size, adquisición, crecimiento, liberación/reutilización, llamada de asignador externa, código/stdout/stderr, RSS máximo de `wait4` y capturas separadas de proceso (`/proc`, `smaps`). Distinguir capacidad solicitada de la capacidad efectiva y del bloque/taco de 64 KiB. La solicitud 318 B queda registrada como 318, no se redondea a 320.

Para decidir qué ruta se está observando:

1. Comprobar por ejecución si `nx_reserve` del tramo de 64 GiB tiene éxito. Guardar cada syscall de ese tramo y el resultado. Si tiene éxito, describir la ruta normal sin inferir que todas las reservas pequeñas vienen del sistema.
2. Bajo RLIMIT, comprobar denegación `ENOMEM` y desvío a `nx_spot_heap_big`/`malloc(n)` por los fuentes de esa revisión. Guardar el request literal y el resultado de libc. Esto no revela las subasignaciones internas dentro del taco.
3. Para el propio, instrumentar el hijo con una sonda externa validada que observa los headers documentados por `rt/heap.n` en cada barrera. Asociar sitio, taco, lista y dirección antes/después del call, reserva y free; demostrar identidad a partir de la dirección, no de un identificador de lista ni de bytes iguales.
4. En copias instrumentadas idénticas y desechables del mismo source, cotejar `Len`, `Capacity` y element width de campos privados con esas capturas. El diff cerrado solo agrega getters de inspección en seis módulos; nunca altera el producto o sus pruebas. La dirección sigue viniendo del observador externo, no de la sonda Nexo.
5. Correr positivo y negativo del observador antes de interpretar filas: el positivo debe detectar la reserva, crecimiento y liberación elegidos; el negativo no debe atribuir una lista ajena, un taco de otro hijo ni una llamada de arranque como sitio bajo prueba. Mantener los auxiliares y sus binarios fuera del producto y del reloj.

`malloc/realloc/free` no capturan toda la actividad del heap propio y pueden perder `calloc`; `strace`/`smaps` no separan listas dentro de un mismo mapa. El mapping observado debe ser reproducible desde los headers del runtime y barreras del hijo, y conservar la huella del runtime consultado. Los perfiles o interposiciones del generador C son diagnósticos de ese binario específico, no una atribución al ELF nativo.

## Evidencia actual del piloto funcional (no cronometraje)

La revisión de fuentes de runtime confirma que A conserva el asignador en el monolito `rt/nx_core.h`, mientras que B lo separa en `rt/heap.n` y `rt/nx_pages.h`. Ambos fijan `NX_SMALL_MOST=1024`, span 2^36 y clases redondeadas en pasos de 16 bytes; A pide span+64 KiB y B pide `68,719,542,272` bytes (span 68,719,476,736 + taco de 65,536). En ambas revisiones el umbral separa las rutas: D3=1,024 y D5=318 son pequeños; D1/D2/D4, S1/S2 y F1..F4 son mayores de 1,024 y van por malloc/calloc directo. D5 conserva 318 como solicitud; su clase de taco cuando hay span es 320.

Se ejecutaron 24 contextos funcionales (A/B × classic/checked × unlimited/64 MiB RLIMIT × D/S/F), que observan los 11 sitios por combinación de compiler/family/limit. Sin RLIMIT la reserva de 64 GiB está presente. Con 64 MiB el intento literal de reserva está ausente en los mapas y todas las solicitudes por sitio toman malloc/calloc; en D esto incluye el fallback de 1,024 y 318 B. Los estados classic y checked completaron rc 0 en ese límite, porque 64 MiB basta para los pedidos nominales; los intentos históricos que fallan bajo los pisos del banco de presión son una prueba distinta. El guard externo comprobó cada sitio vivo/liberado y positivo/negativo. Además, seis ejecuciones checked A/B×D/S/F combinaron `strace`, el mismo límite 64 MiB y preload: cada una registró la llamada exacta `mmap(NULL, 68719542272, ..., MAP_NORESERVE) = -1 ENOMEM`; el alloc log de ambas ejecuciones D incluye requests 1,024 y 318. La ubicación de logs y códigos se registra en el inventario privado hasta congelar un corte publicable.

En todos esos contextos A/B la sonda leyó `Len`, `Capacity` y anchura una vez después de construir el estado. La segunda línea `SNAP`, emitida tras una barrera, repite esos escalares guardados: el contraste acredita que la salida repetida coincide, no una segunda lectura ni ausencia de cambios durante un avance. Para `fast.index`, el 8 se imprimió como literal y no con `mem.SizeOf`. Los valores registrados fueron Reader ring 32,768×1, literal 1,084×8, distance 128×8, aux 166×8, lengths 318×1; Store data 32,768×1 y cola 32,774×1; Fast data 65,536×1, tokens 32,768×4, índice 65,536×8 y cola 32,774×1. Los payloads lógicos suman 44,110 B para D, 65,542 B para S y 753,670 B para F, por debajo de sus topes de 64 KiB/1 MiB. No se avanzó el Reader/Writer entre observaciones. Cada sitio tuvo una dirección de asignación observada en una instantánea viva y una liberación emparejada; ese par no prueba identidad de dirección entre dos instantes vivos durante avance. El control sintético de solicitud ajena 3,000 B no produjo atribución.

La atribución del generador está separada de la del asignador: A (0.9.0) no tiene generador propio y produjo C compilado por el GCC predeterminado disponible; B (0.10.0) eligió su generador propio, sin `--cc`. El mismo par de ELF corre `CHECKED=0` y `CHECKED=1`; los 88 renglones se etiquetan 44 `c-gcc` y 44 `own`. `backend/selection.json`, los `readelf` crudos y los sources/SHAs de toolchain de la cápsula respaldan la diferencia; los workers preliminares se identifican aparte y no participan en la matriz publicable.

Los contextos sin límite descartan allí la rama denegada/fallback; los de 64 MiB descartan allí el tramo de reserva exitoso y muestran el camino malloc para las pequeñas. Los positivos/negativos sintéticos refuerzan rechazo de ruta equivocada, release ausente, dirección duplicada viva y cambio de Capacity. No sustituyen las 44 celdas históricas de presión que fuerzan fallos nominales, ni demuestran cada errno/orden de llamada por sitio bajo esa presión más baja, ni crecimiento/reutilización real; esos puntos siguen separados.

La captura detecta calle equivocada (malloc frente a taco/clase), liberación ausente y direcciones duplicadas entre sitios vivos. No detecta cambios reales de `Len`/`Capacity`/anchura entre barreras: la línea SNAP reimprime los valores iniciales ya guardados. El test sintético de Capacity comprueba que el guard rechaza un valor mutado, no que el avance del códec produzca ni que el observador externo vea un cambio real. `memory-c66/tools/test_heap_observer66.py` fuerza y rechaza cinco mutaciones: ruta D→S, allocator incorrecto para D3, `released=false`, dirección duplicada y cambio de Capacity. Bajo RLIMIT 64 MiB el observador del PID muestra ausencia de la reserva y todos los sitios por malloc/calloc; seis runs checked A/B×D/S/F tienen además strace+preload y `ENOMEM` literal. Las otras 18 filas no se presentan como trazas syscall. La batería histórica separada de 44 celdas retiene los fallos nominales. Un delta agregado o `strace` aislado no acredita identidad de lista. No se forzó ni se observó crecimiento real en el códec. Las dimensiones registradas son de después de construcción y no hubo avance; el test sintético solo comprueba que el guard rechaza una Capacity distinta.

## Puertas de aceptación

- No se relajan las once rutas ni se mezcla el estado de reserva sin RLIMIT con el régimen bajo presión.
- Cada uno de los 11 sitios observados por contexto conserva tamaño solicitado, capacidad efectiva, una dirección de asignación, adquisición y liberación emparejadas. No se afirma contabilidad de reservas transitorias durante avances; la sonda histórica no avanzó estado. Los estados lógicos distinguen el máximo payload de 64 KiB del Reader y 1 MiB del Writer de las anchuras de cualquier sonda.
- Hay evidencia positiva y negativa de cada observador y se mantiene la ruta real que alcanzó cada ejecución.
- La observación C de 64 MiB no simula fallos de constructor: classic y checked terminan rc 0 porque todas las solicitudes nominales caben. Los rechazos y recuperaciones `TryNew`/classic de la batería de 44 fallos se conservan en su índice histórico aparte.
- Si una subasignación o ruta no queda observada, la conclusión de esa ruta se marca pendiente. No se rellena con estimados del allocator C, ni se extrapola desde presión al caso sin límite.

Los controles de 64 KiB/1 MiB de `incremental-limits.n` son una prueba adicional de `Feed` y drenado. No sustituyen `tests/readers.py` (destino 257) ni las particiones/destinos de `tests/matrix.py`.

## Forma que acepta `memory66.py`

El manifiesto publicable está en `memory-c66/memory66.json` y se verifica con `memory-c66/tools/memory66.py`. Identifica producto original `21d0767:Nexo.Compression`, ambos compiladores, SHA de dos workers (también usados con CHECKED=0/1), la pareja de workers preliminares excluida y fuentes/licencias de runtime. `runs` tiene exactamente 88 filas: tres hijos por pin×constructor×límite y 5+2+4 sitios. Cada fila mantiene PID/argv/env, worker/config/sonda, request, límite lógico, map result y asignador. `syscall_trace` existe solo para las 22 filas checked/RLIMIT correspondientes a seis capturas A/B×D/S/F; otras filas solo reportan el resultado de mapa de su propio PID. Cada sitio mantiene dirección, bytes pedidos, Len/Capacity/anchura, allocator/clase cuando aplique, adquisición y liberación.

Cada sitio incluye nombre contractual, dirección hexadecimal de la asignación observada, bytes pedidos, longitud/capacidad leídas una vez tras construcción, anchura (salvo que fast.index se emitió como literal 8), ruta de asignador, clase de taco cuando aplica, adquisición/liberación emparejadas y si coexistió con otro sitio. Se rechazan links que escapen del raíz de evidencia, rutas inexistentes, SHA discordantes, duplicados, filas ausentes, asignador inesperado y direcciones nulas o no observadas. La sonda Nexo complementaria obtiene dimensiones de campos privados solo en copias instrumentadas idénticas; un valor inferido no se acepta como identidad del observador.

El manifiesto no puede certificar por sí mismo una afirmación no observada: el compilador, árbol de runtime, calibración, capturas y registros deben enlazar la ejecución real. Un control no lanzado, texto de ejemplo o registro simulado no satisface ninguna fila.
