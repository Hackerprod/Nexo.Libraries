# Nexo.Compression 0.2.0 · construcción con reserva recuperable

Complemento de la [propuesta inicial](propuesta.md). Un consumidor de PNG necesita preparar un único estado zlib antes de procesar los IDAT y poder descartar sus propios búferes si el sistema rechaza una reserva. Propongo una versión menor por la API pública añadida y el nuevo requisito de compilador. Base de las pruebas, `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. Fijar [Nexo 0.9.0, bc58b9b20bae1bdea09893579591d61b54f5f867](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador) y comprobar `nexo version --verbose`. El número 0.9.0 también identifica revisiones sin `TryReserve`.

## Contrato

Añadir a `compression.n` únicamente estas declaraciones públicas.

```text
@derive(Format, PartialEq)
pub enum InitError { InvalidArgument, ReserveFailed }

pub fn TryNewDecoder(format: view Format, mode: view Mode, limits: view Limits)
    -> Result<Decoder, InitError> with no_io, no_block, no_suspend
pub fn TryNewEncoder(format: view Format, strategy: view Strategy, limits: view Limits)
    -> Result<Encoder, InitError> with no_io, no_block, no_suspend
```

1. Aplicar `engine.Validate` antes de reservar. Cualquier límite negativo devuelve `Err(InitError.InvalidArgument)`. Cero es válido. Los límites de flujo se copian y nunca dimensionan las listas.
2. Al primer rechazo devolver `Err(InitError.ReserveFailed)`, liberar todo lo ya adquirido y permitir una construcción nueva. Sin estado parcial, posiciones ficticias, mensajes que requieran memoria ni cambio automático de estrategia. El consumidor puede distinguirlo de datos dañados y de un límite excedido.
3. En éxito entregar por movimiento los mismos estados que hoy. Mantener íntegros `Feed`, `Finish`, sus cuatro promesas y sus diagnósticos `Error`. Preservar las 24 variantes de `Kind` para los `match` exhaustivos.
4. Conservar las firmas y rutas de `NewDecoder`, `NewEncoder`, `Decode` y `Encode`, incluida su política actual de reserva. La garantía nueva cubre solo el rechazo síncrono al preparar el estado. Quedan fuera la memoria del llamante, la pila, el arranque, las copias posteriores del estado y la falta de memoria física tras una concesión del sistema.

## Preparación y evidencia

Usar Nexo puro y su biblioteca estándar, sin FFI ni memoria manual. Seguir las ramas de creación de [Reader](../engine/reader.n) y [Writer](../engine/writer.n) hasta cada lista. Separar la adquisición de la inicialización común de campos. Mantener fases, contadores, ventana, semillas, `Start` y centinelas. No modificar búsqueda, árboles, sumas ni emisión.

Para cada lista vacía pedir una sola vez los **elementos** mediante [`edit xs.TryReserve(n)`](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/std/prelude.n#L717-L729). Traducir su `Err` (hoy −9901) y propagar con `?`. Tras `Ok`, ejecutar exactamente `n` inserciones escalares, a cero salvo el índice de Fast a −1. Transferir cada dueño con `move`. Evitar `Reserve`, `FillList`, copias y reservas de tanteo en todo el recorrido nuevo. Store deja tokens e índice vacíos.

| Estado | Listas por orden de reserva, en elementos | Capacidad útil en bytes | Estado en línea, bytes | Mapas observados, KiB |
|---|---|---:|---:|---|
| Decoder | anillo 32768 U8, tablas 1084, 128 y 166 I64, longitudes 318 U8 | 44110 | 504 | 36 + 12 + 4 + 4 + 4 = 60 |
| Encoder Store | bloque 32768 U8, cola 32774 U8 | 65542 | 248 | 36 + 36 = 72 |
| Encoder Fast | historial y bloque 65536 U8, tokens 32768 U32, índice 65536 I64, cola 32774 U8 | 753670 | 248 | 68 + 132 + 516 + 36 = 752 |

**Sonda sobre 0.1.0**, Linux x86-64, glibc 2.41, páginas de 4 KiB. `mem.SizeOf` incluye los descriptores. La última columna suma extensiones virtuales de `mmap` para las listas con el asignador configurado abajo. En una ejecución por proceso con el [lanzador](../bench/launch.c) y tope de 65536 KiB, el RSS máximo fue 512 KiB para control, lector y Store, y 1152 KiB para Fast. Son observaciones puntuales. La pila, el asignador y las constantes compartidas impiden deducir el RSS sumando capacidades. El contrato de Nexo permite sobrecapacidad. Medirla por tipo y por ejecutable.

**Reproducción del fallo.** Compilar un consumidor con `nexo build --no-hot --stack 8`. La pila predeterminada de 256 MiB impediría arrancar. En cada hijo leer primero `MODE` con `env.Get`, conservar un `Bytes` vacío tras `edit held.TryReserve(39313408)?` y comprobar su capacidad al final. Con `ulimit -c 0`, `ulimit -v 49152`, `MALLOC_ARENA_MAX=1` y `MALLOC_MMAP_THRESHOLD_=1`, el control terminó con 0. Otra lista vacía con `TryReserve(44110)` dio `Err(-9901)` y salida 0. Con `Format.Zlib` y límites predeterminados, `NewDecoder` en `First` y `NewEncoder` en ambas estrategias terminaron con 101.

En este binario, el mínimo que admitió la reserva retenida fue 49128 KiB. Al sumarle cada prefijo propio de la última columna, incluido el vacío, reproduje el fallo en las **5 + 2 + 4** posiciones. Recalibrar por binario. En una sonda independiente de tres listas, tras llenar 1084 I64 y 32768 U32, falló cuatro veces la petición de 64 MiB bajo el tope de 49152 KiB. Cada vez se liberaron los dos mapas previos y luego se completó la misma secuencia con 318 U8 finales. Falta verificarlo con los constructores propuestos.

### Fuentes primarias consultadas en línea el 29 de diciembre de 2026

- [zlib 1.4](https://zlib.net/manual.html#Basic) distingue `Z_MEM_ERROR` al iniciar y puede diferir la ventana hasta `inflate`. Prepararla aquí antes del éxito permite mantener `Feed` sin reservas. [liblzma 5.8.5](https://tukaani.org/xz/liblzma-api/base_8h.html) diferencia `LZMA_MEM_ERROR` de `LZMA_MEMLIMIT_ERROR`.
- [Rust, Vec::try_reserve](https://doc.rust-lang.org/std/vec/struct.Vec.html#method.try_reserve) preserva el contenido al fallar y garantiza espacio adicional al aceptar. [Zig 0.15.2](https://ziglang.org/documentation/0.15.2/#errdefer) ilustra la limpieza parcial y [recomienda inyectar fallos](https://ziglang.org/documentation/0.15.2/#Choosing-an-Allocator). En Nexo comprobar la liberación automática de los dueños locales en cada retorno.

## Criterios de aceptación

**Rechazos reales.** En procesos nativos acotados por tiempo y espacio, repetir cada posición con el producto intacto. Registrar `strace -f -e trace=mmap,mremap,munmap,brk`, distinguir los mapas de arranque y cotejar direcciones y tamaños con un control de éxito. El [runtime](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/rt/nx_core.h#L813-L830) puede reintentar dentro de una sola petición. Exigir el prefijo concedido exacto, rechazo de la siguiente lista, liberación completa de aquel prefijo, ninguna petición posterior del códec, `ReserveFailed` y salida 0. Repetir sin imprimir bajo presión, soltar `held` y completar un flujo en el mismo proceso. Probar cada límite negativo bajo presión sin una sola adquisición. Un aborto, una fuga, un rechazo previo al constructor o una posición sin identificar impiden el PASS.

**Compatibilidad.** Contrastar base y candidata con el mismo compilador. Ejecutar `nexo check`, `check --costs --json`, `test`, `test --doc`, `fmt . --check` y los [lotes funcionales y oráculos](../tests/README.md). Tras [#73](https://github.com/Hackerprod/Nexo/issues/73), revisar también instancias genéricas y promesas. En la base, los cuatro métodos de avance dan `never`, `verified` y máximo 0. Los constructores pueden reservar. El análisis de `Push` es conservador. Verificar además longitudes, capacidades y ausencia de crecimiento en cada paso. Compilar un consumidor antiguo con coincidencia exhaustiva de `Kind` y uno nuevo con ambas ramas de `InitError`. En los tres formatos, ambos modos y ambas estrategias, enfrentar las dos familias de constructores con idénticos cortes, límites, entradas válidas y corruptas. Exigir igualdad de bytes, `Step`, sufijos, centinelas, errores completos y estado terminal, incluidos los cortes IDAT.

**Coste incremental.** Acotar la comparación a 27 configuraciones zlib. Cruzar las tres rutas (base, clásica actual, recuperable), los tres estados y tres tareas (crear y soltar, flujo vacío completo, flujo completo de [P](propuesta.md#7-banco-de-rendimiento-reproducible) en tramos de 4096). Para leer usar `First` y un mismo zlib externo por entrada. Incluir construcción y liberación, comprobar que se ejecutan las reservas y consumir cada resultado. Validar bytes, sumas y final fuera del intervalo. Aplicar el [protocolo](../bench/README.md) con asignador normal, sin trazas, CPU fija y sin campañas simultáneas, orden alternado con semilla, dos calentamientos y siete rondas de al menos 100 ms por lote. Publicar tiempos crudos, mediana y MAD de ns/operación, MiB/s sin comprimir cuando proceda, tamaños, RSS máximo y control en procesos nuevos, versiones, opciones, huellas y verificador aparte. Comparar por pares clásica/base y recuperable/clásica. Si la mediana del cociente de tiempos supera 1,10, repetir la terna y perfilar. Una regresión reproducible superior al 10 % o memoria adicional sin explicar bloquean el cierre.

**Historial e integración.** Conservar intactos los datos, huellas, pruebas y verificador de 0.1.0. Este último contrasta las fuentes y los bloqueos. Para auditarlos desde la raíz, extraer por SHA en un directorio vacío y ejecutar allí el verificador original.

```sh
dest=$(mktemp -d)
git archive 142e0be56c4ead06e9ec0c28fc455f3c37dfa58b -- Nexo.Compression | tar -xf - -C "$dest"
(cd "$dest/Nexo.Compression" && python3 -B bench/verify.py && cd bench/results && sha256sum --check SHA256SUMS)
```

Verifiqué así 2180 casos, 19620 muestras y 341 flujos históricos. Para repetir mediciones antiguas conservar el historial del piloto y Nexo `4badaa41d921902731fe644de9a8f8d27aefe680`. En 0.2.0 actualizar la guía y regenerar con `nexo lock` los bloqueos de `examples/consumer`, `tests/stream` y `bench/nexo`. Exigir `nexo lock --check` y `nexo build --no-hot` en cada consumidor. El equipo de Image actualizará su dependencia y bloqueos para PNG 0.3.1. Validar la propuesta antes de implementar y repetir las pruebas de forma independiente antes del avance conjunto y único de `main`.
