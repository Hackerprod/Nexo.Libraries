# Nexo.Compression 0.2.0 · validación independiente de la propuesta

**B · PASS**, 29 de diciembre de 2026. El diseño de la [propuesta 02](propuesta-02.md) permite preparar un flujo zlib y recuperar el control si se rechaza una reserva, sin entregar un estado parcial. Comprobé los once puntos de fallo con el motor real en una copia experimental. Los constructores recuperables devolvieron el error esperado, liberaron los recursos y permitieron procesar otro flujo. Procede pasar a implementación.

El dictamen cubre el diseño y la viabilidad del protocolo. La aceptación de la versión requiere repetirlo sobre el producto, con los oráculos y las mediciones de C y D. Este informe no adelanta la validación de Nexo.Image.

| Referencia | Identificación |
|---|---|
| Rama y revisión examinadas | `compression/b-02` en `1404560ce1cf5723c246786278ad4e06085764e0` |
| SHA-256 de la propuesta | `7db763e00b6170eed499b1c0a7808402f9bc5f079e46cc8cef1635e56836e507` |
| Base de 0.1.0 | `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` |
| Nexo 0.9.0 según `nexo version --verbose` | `bc58b9b20bae1bdea09893579591d61b54f5f867` sin cambios locales |
| SHA-256 del compilador | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| Entorno | Linux x86-64 6.18.64, CPU lógica 4, páginas de 4 KiB, glibc 2.41, GCC 14.2.0, strace 6.13, Python 3.12.14 con zlib 1.3.2 y Go 1.27.5 |

## Contrato y referentes

Entre la base y la revisión examinada solo se añadió la propuesta en este paquete. Partí de una extracción con `git archive`. En una segunda copia, añadí las firmas propuestas y rutas de construcción experimentales en Nexo. Dejé los algoritmos y las rutas clásicas intactos. Los resultados de esas sondas son independientes de cualquier implementación posterior.

Contrasté las fuentes siguientes en línea el día de la revisión.

- La [especificación PNG, §10](https://www.w3.org/TR/png-3/#10Compression) define un flujo zlib para los datos concatenados de los IDAT. Los límites entre fragmentos son arbitrarios. Conviene adquirir un solo lector, conservarlo entre cortes y comprobar `Consumed` en `First`. El control de CRC y la política sobre bytes sobrantes corresponden al lector PNG.
- [zlib 1.4](https://zlib.net/manual.html#Basic) distingue `Z_MEM_ERROR` durante la inicialización y puede aplazar la ventana hasta `inflate`. Aquí interesa adquirirla antes de devolver el estado para preservar `no_alloc`. [liblzma 5.8.5](https://tukaani.org/xz/liblzma-api/base_8h.html) diferencia `LZMA_MEM_ERROR` de `LZMA_MEMLIMIT_ERROR`. Separar el rechazo del asignador de los límites de flujo evita inventar un cursor de error o ampliar `Kind`.
- [Rust](https://doc.rust-lang.org/std/vec/struct.Vec.html#method.try_reserve) reserva capacidad adicional en elementos y preserva el contenido en caso de error. [Zig 0.15.2](https://ziglang.org/documentation/0.15.2/#errdefer) muestra la limpieza tras fallos parciales y [aconseja provocar rechazos](https://ziglang.org/documentation/0.15.2/#Choosing-an-Allocator). En Nexo la prueba decisiva es observar la liberación de los dueños locales en cada retorno.
- Revisé [Nexo#70](https://github.com/Hackerprod/Nexo/issues/70), [Nexo#73](https://github.com/Hackerprod/Nexo/issues/73), la [guía fijada](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/GUIA.md#L196-L236) y el [contrato de las listas](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/std/prelude.n#L717-L729). El método garantiza sitio suficiente y admite sobrecapacidad. La recuperación solo alcanza los rechazos síncronos. Siguen fuera el arranque, la pila, las reservas del cliente, las copias posteriores y la memoria concedida que el sistema no pueda respaldar físicamente.

## Sonda de construcción y efectos

Hice que cada constructor nuevo comprobase [`engine.Validate`](../engine.n) antes de llamar a los módulos internos. Para cada lista vacía de elementos escalares usé el patrón siguiente. Los niveles superiores tomaron cada resultado con `?` y transfirieron cada dueño con `move`, también al construir `Ok`. Conservé las fases iniciales, los contadores, el cursor, la ventana de 32.768, las semillas de suma y los campos de bloque de la base.

```text
var xs: List<T> = [];
if (edit xs.TryReserve(n)).IsErr() {
    return Err(InitError.ReserveFailed);
}
for _ in 0..<n {
    edit xs.Push(value);
}
return Ok(move xs);
```

La tabla recoge las capacidades observadas en elementos. En el [lector](../engine/reader.n) cada [árbol](../engine/huffman.n) requiere `2^width + 2*symbols` entradas. En el [escritor](../engine/writer.n) Fast usa una sola lista para las cabezas y los enlaces. Todas las posiciones se inicializaron a cero salvo ese índice, a −1. Store conservó tokens e índice vacíos y `Start = 0`. Fast comenzó en 32.768.

| Estado | Listas adquiridas en orden | Bytes útiles | Bytes del estado en línea | Mapas en KiB con el proceso acotado |
|---|---|---:|---:|---|
| Lector | U8 × 32.768, I64 × 1.084, 128 y 166, U8 × 318 | 44.110 | 504 | 36 + 12 + 4 + 4 + 4 |
| Store | U8 × 32.768 y 32.774 | 65.542 | 248 | 36 + 36 |
| Fast | U8 × 65.536, U32 × 32.768, I64 × 65.536, U8 × 32.774 | 753.670 | 248 | 68 + 132 + 516 + 36 |

En una sonda de las once listas, `run --no-hot` y el ejecutable dieron la capacidad solicitada y la misma al terminar las inserciones. `mem.SizeOf` confirmó 1, 4 y 8 bytes para U8, U32 e I64. Los descriptores ya cuentan en el estado en línea. La capacidad útil no mide la cantidad de memoria residente.

En ambas copias pasaron `nexo check`, `check --costs --json`, `check --trust`, 17 pruebas, seis ejemplos de documentación y `fmt . --check` en 17 archivos. Los cuatro métodos `Feed` y `Finish` conservaron `never`, `verified`, máximo 0 y las promesas `no_alloc, no_io, no_block, no_suspend`. Los cuatro constructores de la sonda conservan las tres últimas y dieron `maybe` con estimación sin máximo. El auxiliar genérico dio certeza `unknown` por la posible copia de T y `maybe` en las tres especializaciones. El informe reconoce el posible crecimiento en `TryReserve` y `Push`. Ese análisis no cuenta las asignaciones reales. El ejemplo de #73 ya informa de la reserva transitiva tanto en el método genérico como en U8 y al añadir `no_alloc` produce NX-E0412. No detecté una carencia nueva del compilador.

## Rechazo y recuperación en procesos nativos

Reproduje el control con `nexo build --no-hot --stack 8`, `MODE` leído antes de reservar capacidad para 39.313.408 elementos en una lista vacía de bytes, `MALLOC_ARENA_MAX=1`, `MALLOC_MMAP_THRESHOLD_=1`, plazo de cinco segundos, volcado de núcleo desactivado y [RLIMIT_AS](https://man7.org/linux/man-pages/man2/getrlimit.2.html) aplicado al proceso de prueba. Con 49.152 KiB la base admitió la reserva retenida, otra de 44.110 U8 devolvió `Err(-9901)` en el control de fallo y los tres constructores clásicos terminaron con 101. Con la pila predeterminada el control terminó con 2 antes de llegar a la prueba.

Calibré por búsqueda binaria en páginas de 4 KiB. Localicé el mínimo que permitía conservar `held` y comprobé el fallo una página antes. Le sumé el tamaño de los mapas de las listas precedentes, tomado de un éxito a 65.536 KiB. Estos son los topes de espacio virtual que provocaron el fallo de cada lista en su orden de adquisición.

| Estado | Base, KiB | Sonda con ambas API, KiB |
|---|---|---|
| Lector | 49.128, 49.164, 49.176, 49.180, 49.184 | 49.208, 49.244, 49.256, 49.260, 49.264 |
| Store | 49.128, 49.164 | 49.208, 49.244 |
| Fast | 49.128, 49.196, 49.328, 49.844 | 49.208, 49.276, 49.408, 49.924 |

Con `strace -f -e trace=mmap,mremap,munmap,brk` separé el arranque por la concesión de 39.317.504 bytes para `held`. El [asignador de Nexo](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/rt/nx_core.h#L426-L442) intenta reservar antes un espacio virtual de 64 GiB más 64 KiB para objetos pequeños. Aquí ese intento falla y se usa el asignador de C. Sin tope observé solo tres mapas del lector, pues dos listas cabían en el asignador pequeño. La [configuración de glibc](https://man7.org/linux/man-pages/man3/mallopt.3.html) por sí sola no garantiza un mapa por lista.

- La ruta clásica terminó con 101 en las once posiciones, tanto en la base como en la sonda. En la recuperable, cuatro intentos seguidos en cada posición dieron **44 errores `ReserveFailed`**. Identifiqué cada prefijo de éxito, el tamaño rechazado y sus reintentos. El [runtime](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/rt/nx_core.h#L813-L830) reintenta y glibc puede recurrir a `brk` y a otro `mmap`. Agrupé los reintentos de una petición. No hubo solicitudes de listas posteriores ni crecimiento del segmento de datos.
- Cotejé por dirección y longitud los 68 mapas concedidos antes de los fallos y sus 68 liberaciones antes del siguiente intento. No imprimí durante la presión. Tras comprobar la capacidad de `held` y soltarla se completó un flujo zlib en cada uno de los once procesos, todos con salida 0.
- Con los cinco límites negativos por separado en cada estado hubo 15 errores `InvalidArgument` sin adquisiciones. Con todos a cero y con todos en el máximo I64, la construcción tuvo las mismas reservas que con los predeterminados.
- Repetí la matriz desde un cliente que adquiría primero dos listas propias de 65.536 y 1.025 bytes. Con su mínimo de 49.212 KiB más 72 KiB de mapas del cliente y cada prefijo del códec, observé los 44 rechazos y la devolución de los 88 mapas adicionales del cliente al propagar el error. La posterior reconstrucción funcionó en los once procesos. Es una simulación del patrón de propiedad necesario en PNG.
- En un control puntual con el [lanzador](../bench/launch.c), tope de 65.536 KiB y la base, el máximo residente fue de 768 KiB para control, lector y Store, y 1.280 KiB para Fast. Difiere de la muestra de A. Las extensiones de los mapas sí coincidieron. Los máximos residentes dependen del proceso y del asignador y exigen su propio control.

## Equivalencia de los flujos y memoria

Adapté una copia del [consumidor de lotes](../tests/stream/main.n) para alternar dos estados paso a paso, uno de cada familia, sobre las mismas vistas y cortes. En cada llamada comparé el `Result<Step, Error>` y todos los bytes del destino, incluso tras un error. Conservé las comprobaciones de centinelas, entrada consumida sobrescrita, sufijo, reintentos, fin y estado inválido. Las funciones de archivo completo siguieron por su ruta habitual.

- Pasaron las 36.532 ejecuciones de [lectura y límites](../tests/matrix.py) y las 4.026 de [escritura y cruces](../tests/writer.py). Se cubrieron Raw, Zlib y Gzip, ambos modos y ambas estrategias. Las comparaciones por paso se aplicaron a las operaciones incrementales. Los tamaños raw de Z, R, L y P y las decisiones de almacenamiento coincidieron con el modelo histórico.
- El cruce de lectura dio 250 coincidencias con Go y Python/zlib y los cuatro rechazos conocidos de nombres gzip largos en Go. `image/png` confirmó 15 cortes y dos fallos de integridad. Repetí [TestIdat](../tests/idat.n) con la construcción recuperable. También contrasté los 15 cortes, destinos de 1, 2 y 7 bytes y ambos modos en 90 casos. En `First` añadí dos bytes ajenos y se consumieron exactamente los 14 de zlib.
- En un arnés externo incluí intacto el C emitido por `nexo build --no-hot --stack 8 --emit-c`. Con `NX_AUDIT` y GCC `-O2` inspeccioné longitudes, capacidades, relleno inicial y el contador `nx_allocs`. Repetí con `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all` sin diagnósticos. Cada familia adquirió 5, 2 y 4 listas al crear y soltar, procesar vacío, procesar P en tramos de 4.096 y repetir P en tramos de 7. Fueron 88 reservas en 24 construcciones. En **1.206.162 llamadas de avance** por ejecución se conservaron longitudes y capacidades sin aumentar el contador. El arnés es un control separado del cliente en Nexo y del banco.

## Viabilidad de la medida

El perfil de creación aísla la variación de coste de las reservas. El flujo vacío añade la envoltura y el cierre para un mensaje mínimo. [P](propuesta.md#7-banco-de-rendimiento-reproducible) representa filas filtradas de PNG, con 33 bloques de escritura y tramos que obligan a reanudar. Estos perfiles bastan para estudiar el cambio de constructor. Las demás entradas y formatos siguen cubiertos por las pruebas funcionales.

Regeneré P por fórmula, con SHA-256 `efd6be7107d622bbdb37fd3daf10a7fc3a34ff2831aed8c3aecdb96083e9e73a`. Envié a las tres rutas los mismos bytes de Python/zlib 1.3.2 a nivel 6 para leer en `First` y las mismas fuentes para escribir. Contrasté el consumo y las salidas completas y descomprimí ambas escrituras con zlib. Los tamaños siguientes están en bytes.

| Fuente | Original | zlib externo para lectura | Salida Store | Salida Fast |
|---|---:|---:|---:|---:|
| Vacía | 0 | 8 | 11 | 8 |
| P | 1.049.600 | 7.039 | 1.049.771 | 11.903 |

Las escrituras de P coinciden por SHA-256 con [los registros de 0.1.0](../bench/results/cases.json). El zlib externo de P de mi sonda tiene SHA-256 `65e7a6eea3e2ecbbbb07e8c5f047356b5a175e367992239e4c949c41a43662ba`. El dinámico histórico de zlib 1.4 tiene la misma longitud y otra huella. Conviene fijar generador, versión, opciones y huella por entrada antes de alternar las rutas.

**Comprobación del método sin cronometrajes.** Las 27 configuraciones producen 243 lotes con los dos calentamientos y siete rondas. Quedan 189 lotes medidos y 18 comparaciones por pares. Los 243 lotes de al menos 100 ms suman un mínimo de 24,3 segundos antes de controles, réplicas y arranques. Ensayé con datos sintéticos una planificación por ternas contiguas, barajando los nueve casos con `0x1951c3 + ronda` y rotando las seis permutaciones de rutas. El control rechazó una fila ausente, un intercambio de orden, un lote de 99.999.999 ns y un recuento nulo.

Para cada ronda medida dividí los nanosegundos entre el número de operaciones de cada ruta. La mediana de los siete cocientes de estos tiempos normalizados se calcula por separado para clásica/base y recuperable/clásica. En la prueba sintética, una mediana de 1,10 exacto no activó la repetición y una de 1,11 señaló las nueve ternas afectadas. En los [datos antiguos de creación](../bench/results/profile/components.tsv) la MAD relativa fue 5,26 % para el lector, 13,45 % para Store y 4,68 % para Fast. En [flujo de 4 KiB sobre P](../bench/results/medidas.tsv) fue 14,07 % y 13,96 % en escritura. Esa variabilidad justifica exigir que el exceso reaparezca en el mismo par y caso en una serie nueva. Deben conservarse ambas series.

Para C y D procede seguir el [protocolo](../bench/README.md) con el mismo compilador en las tres rutas, afinidad fija y ejecución exclusiva. Hay que retirar los límites artificiales y ajustes de glibc de la prueba de fallo, las trazas y la instrumentación. Verificar aparte que la creación y liberación sobreviven a la optimización, consumir el resultado de cada operación y comprobar bytes, sumas y final fuera del intervalo. El máximo residente y su control requieren procesos nuevos con los mismos datos residentes. Para creación y entrada vacía basta la latencia por operación, sin atribuirles una tasa de bytes. Una regresión reproducible superior al 10 % o un aumento de memoria sin explicar bloquean el cierre. No ejecuté la campaña formal.

## Versiones, auditoría y cierre

- La misma llamada a `TryReserve(1024)` produjo NX-E1402 en Nexo 0.9.0 `4badaa41` y `Ok(())` en `bc58b9b`. Es adecuado publicar 0.2.0 e identificar la revisión exacta del compilador. La compatibilidad de código fuente no elimina el cambio de requisito ni la necesidad de actualizar los bloqueos.
- En `nexo doc --json` los 26 elementos originales de ambos módulos públicos coincidieron íntegramente. La sonda añadió solo `InitError`, `TryNewDecoder` y `TryNewEncoder`. Compilé el mismo consumidor con un `match` exhaustivo de las 24 variantes de `Kind` contra ambas versiones y otro con las dos variantes de `InitError`.
- Los tres bloqueos de `examples/consumer`, `tests/stream` y `bench/nexo` pasaron en la base. Frente a 0.2.0 los tres `lock --check` antiguos fallaron y `check` dio NX-E1311 en cada caso. Tras `nexo lock` pasaron `nexo lock --check` y `nexo build --no-hot`. La dependencia de Image y sus bloqueos corresponden al equipo de PNG 0.3.1.
- Ejecuté la extracción por SHA y la auditoría indicadas en la [propuesta](propuesta-02.md#criterios-de-aceptación). Pasaron 2.180 casos, 19.620 muestras, 2.664 controles de sumidero, 341 flujos, piloto, capacidades, perfil, nueve tablas e informes y las 28 entradas de `SHA256SUMS`. El verificador histórico rechazó correctamente la copia experimental por diferencia en las fuentes. La guía nueva debe indicar la extracción por SHA para auditar 0.1.0 y conservar el historial del piloto y su compilador para repetir sus medidas.

No encuentro bloqueos para que C implemente la propuesta. Quedan para C y D la verificación completa del producto definitivo, los lotes diferenciales de todos los motores, la campaña con datos crudos y verificador independiente y la revisión de los bloqueos reales. La integración conjunta en `main` queda condicionada a los dos dictámenes D favorables.
