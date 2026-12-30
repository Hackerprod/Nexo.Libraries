# Migración de Nexo.Compression 0.2.0 a Nexo 07ac8865

**Propuesta A · 30 de diciembre de 2026.** Mantener el códec y su API en 0.2.0. Medir primero qué cambia al recompilar exactamente las mismas fuentes. Hay una intervención concreta que merece un segundo ensayo. El ejemplo de archivos reabre la salida por cada entrega y copia los prefijos parciales. Con el compilador nuevo puede quedar el temporal si falla el cierre al crearlo. Propongo probar un único escritor con cierre comprobado. El resultado de esa prueba decidirá qué adoptar.

## 1. Puntos de comparación

Partir de `21d076782fa7366942353c1609618c8b67202fbd`, árbol de `Nexo.Compression` `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`. Incluye el [PASS de D](validacion-implementacion-02.md) sobre `669502c5b74348bd3a6842eabe272697e986f168`. Los archivos fuente del códec coinciden con los de `1147d95239b5227ffa0959d5795058f60c9c80f6`. Rigen la [propuesta inicial](propuesta.md), la [ampliación de constructores](propuesta-02.md) y sus verificaciones [de flujos](validacion-implementacion.md) y [de reservas](validacion-implementacion-02.md).

| Nexo 0.9.0 | Revisión de la guía y del compilador | SHA-256 del ejecutable usado en las sondas |
|---|---|---|
| Anterior | [bc58b9b20bae1bdea09893579591d61b54f5f867](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/GUIA.md) | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| Objetivo | [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md) | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

1. **Comparación del compilador.** Tras el PASS de B, C extraerá dos veces el mismo SHA de partida. Conservará idénticos los archivos de producto, consumidores, bloqueos, adaptadores, opciones, entradas y particiones. Un mismo programa de medida por ruta, compilado con cada revisión. Antes de tocar el producto, los ejemplos o sus guías, publicará fuentes de prueba, manifiestos, muestras, diagnósticos e informe de esta comparación en un corte verificable. Una incompatibilidad se registra en su estado original. Cualquier adaptación mínima se mide en otro par identificado. Una compilación fallida queda como tal.
2. **Comparación de la implementación.** Solo tras confirmar ese corte, ensayar en 07ac8865 cada alternativa del §7 frente a la fuente original en 07ac8865. Fijar un SHA por candidato y mostrar el cambio exacto. Medir los pares de nuevo dentro de una nueva ventana común. Conservar por separado los tres extremos, incluidos resultados desfavorables. Si se combinan cambios, validar y medir también el conjunto final.
3. **Validación.** D repetirá ambas comparaciones en copias limpias, con sus propios controles, oráculos y muestras. Emitirá PASS o FAIL sobre los SHA exactos del primer corte y de la entrega final. Una corrección exige nueva comprobación. Ningún cambio de versión, firma, límite, dependencia o comportamiento del códec se aprueba implícitamente.

Usar directorios de salida, cachés y procesos separados. Resolver `command -v nexo`, cotejar `sha256sum`, `nexo version --json` (revisión exacta, `dirty=false`) y `git rev-parse HEAD` del compilador antes de cada fase, también en los subprocesos que invocan `nexo` por nombre. En otro equipo identificar la reconstrucción y su huella. Publicar rutas relativas, versiones, comandos y variables que afectan al resultado. Registrar el sistema, CPU efectiva, afinidad, cuota, páginas, glibc, compilador de C, opciones, reloj y límites. Las dos revisiones dicen 0.9.0.

### Lo comprobado durante A

En copias del SHA inicial, ambos compiladores pasaron `check`, las 20 pruebas, los 7 ejemplos, `fmt . --check` (19 archivos), `check` y `lock --check` en los tres clientes. Desde un consumidor, importar `compression.engine.Min` dio NX-E1308 en ambos. Coincidieron byte por byte las tres salidas siguientes, incluidos los saltos de línea.

| Orden desde el paquete | SHA-256 de la salida en las dos revisiones |
|---|---|
| `nexo doc --json` | `84b449e1f3ea4319e90d8511400a06a2a9f7ae0a74e9aaa2b6249dbef7ca493e` |
| `nexo check --costs --json` | `722002ddc6ff868442bf959e45c83c7402f32348dfe706118a1b9f0ddeda10b6` |
| `nexo check --trust --json` | `752d2505c9236f52edf2533d7b68dd038b11dc4a0d302dabab7e23e4405eb85c` |

Estas sondas y las del §7 acotan los riesgos. Quedan para C y D las campañas nuevas, el contraste completo por llamada y la decisión sobre la escritura.

## 2. Referencias y cambios que sí afectan al paquete

Consulté en línea estas fuentes primarias el 30 de diciembre de 2026. Las bibliotecas externas solo intervienen al probar.

| Fuente | Decisión y límite de la comparación |
|---|---|
| zlib 1.4, [fin del escritor](https://github.com/madler/zlib/blob/v1.4/zlib.h#L330-L363) e [inicialización y fin del lector](https://github.com/madler/zlib/blob/v1.4/zlib.h#L382-L519) | Repetir el drenaje hasta el fin, admitir que falte espacio y confirmar la suma. `Z_BUF_ERROR` puede ser recuperable. No convertirlo mecánicamente en un `Kind`. zlib puede diferir la reserva de ventana. Nexo tiene que adquirirla antes de entregar el estado para cumplir `no_alloc` en el avance. |
| libdeflate 1.27, [compresión y cota](https://github.com/ebiggers/libdeflate/blob/v1.27/libdeflate.h#L68-L115) y [consumo exacto](https://github.com/ebiggers/libdeflate/blob/v1.27/libdeflate.h#L257-L325) | Verificar el consumo con `*_decompress_ex` y recorrer explícitamente los miembros gzip. Su cota puede saturar en `SIZE_MAX`. Nexo devuelve `SizeOverflow`. Distintas versiones pueden comprimir de forma diferente. Exigir bytes comprimidos idénticos entre las variantes del mismo escritor Nexo y contra su modelo, y contenido recuperado idéntico entre motores. |
| Rust 1.99.1, [Vec::try_reserve](https://github.com/rust-lang/rust/blob/1.99.1/library/alloc/src/vec/mod.rs#L1494-L1541) | Separar longitud de capacidad adicional y observar el estado al fallar. Incluso una petición ajustada puede obtener más memoria. En Nexo medir capacidad real y comprobar liberación de las adquisiciones anteriores en cada retorno. |
| Go 1.27.5, [Reader y Multistream](https://github.com/golang/go/blob/go1.27.5/src/compress/gzip/gunzip.go#L64-L145) y [validación del tráiler](https://github.com/golang/go/blob/go1.27.5/src/compress/gzip/gunzip.go#L257-L290) | Considerar la salida provisional hasta EOF. `Close` por sí solo no valida el tráiler. Para comprobar el sufijo de un miembro usar `Multistream(false)` con `io.ByteReader`. El búfer de 512 bytes de Go no fija el máximo de Nexo. |

El [cambio entre revisiones](https://github.com/Hackerprod/Nexo/compare/bc58b9b20bae1bdea09893579591d61b54f5f867...07ac8865adada732f82f264d90a5fce9d33709a0) afecta a `std/fs.n`, los simuladores de `std/prelude.n` y `std/raw.n` de uso interno del compilador. El códec seguirá en Nexo puro, sin acceso a `std.raw`, FFI, memoria manual ni dependencias de producción. No se incorporan otros paquetes. La actualización de Image y sus bloqueos corresponde a su propia migración, tras validar esta versión.

| Sitio e incidencia | Qué probar o conservar |
|---|---|
| [List.TryReserve, #70](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L717-L729), [core.FillList](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/core.n#L32-L40) | Ambas existían en bc58b9b. [TryFill](../engine.n) ya usa la primera con retorno recuperable. La segunda sigue en la ruta clásica. No hay un relleno recuperable equivalente que justifique sustituir el bucle por `FillList`. |
| [Visibilidad de paquete, #57](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L577-L590) | La sonda `pub(package) mod helper` con función del paquete dio NX-E0002 en bc58b9b y pasó en 07ac8865. El actual `mod engine` ya oculta el árbol. Mantenerlo privado, con `pub mod binary` como única rama pública. No extender el alcance de los auxiliares ni quitar sus promesas. Exigir NX-E1310 al [exponer un tipo interno en una firma pública](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/contrato/invalido/d13_nombrar_algo_del_paquete.n) en un control aislado de 07ac8865. |
| [Índice editable, #68](https://github.com/Hackerprod/Nexo/issues/68) y [escrituras contiguas, #69](https://github.com/Hackerprod/Nexo/commit/a030a048bae8c10dd9ccc32f88d1c02980da72e5) | En el C de [numero_prestado.n](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas/numero_prestado.n), `build --no-hot --emit-c` trasladó en la vía rápida de `Copia` las comprobaciones de suma y rango del destino desde el cuerpo a los extremos del bucle. Conservar [CopyBytes](../engine.n) entre vistas distintas y validadas. El solapamiento LZ77 en [Raw.Copy](../engine/inflate.n) exige reutilizar bytes recién escritos. El cambio de código generado no prueba una ganancia ni habilita copiar un tramo solapado como si fuera independiente. |
| [Tablas constantes, #77](https://github.com/Hackerprod/Nexo/commit/6460d5a1a3d3f57445ec672c8c552b45592f1b8e) y [valores grandes, #49](https://github.com/Hackerprod/Nexo/issues/49) | Inspeccionar C emitido y contadores de [CRC](../engine.n), [emisión](../engine/emit.n), [Huffman](../engine/huffman.n) y construcción. Conservar tablas `comptime`, movimiento de dueños y arreglos locales. Buscar reconstrucciones dentro del bucle y copias intermedias. El [control oficial](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas/tabla_junto_a_otra.n) pasó en 07ac8865 pero en bc58b9b dio NX-E1318 en la vista anidada de la línea 43. Esa sonda aislada no permite comparar tiempos. |
| [Archivos](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L196-L242), [#60](https://github.com/Hackerprod/Nexo/issues/60), [#65](https://github.com/Hackerprod/Nexo/issues/65), [#81](https://github.com/Hackerprod/Nexo/issues/81) | Ya en bc58b9b se podía pasar una vista y mantener abierto un escritor. Cambió la propagación del fallo del cierre real en `Finish`, `WriteBytes` y `AppendBytes`. Evaluar por separado la copia, la reapertura y el tratamiento de errores del §7. |
| [Entrada por tramos, #82](https://github.com/Hackerprod/Nexo/issues/82) | Con [leer_en_lo_reservado.n](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas/leer_en_lo_reservado.n) y su `.in`, `run --no-hot` mantuvo capacidad ≥ 4096 en las seis lecturas de un byte por archivo y consola, incluido EOF, en 07ac8865. En bc58b9b las doce comprobaciones eran falsas. Repetir en nativo, con lectura corta seguida de más datos y con crecimiento real. |
| [Consola, #66](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/console.n#L28-L36), [#79](https://github.com/Hackerprod/Nexo/issues/79) y [#80](https://github.com/Hackerprod/Nexo/issues/80) | `WriteBytes` y `Flush` ya existen en ambas revisiones. El [protocolo de lotes](../tests/stream/README.md) reserva stdout a registros y conserva `cases.bin` y `actual.bin` para reproducir bytes. Mezclar ambos canales cambiaría el protocolo. Ensayar aparte 0–255, vaciado y tubería cerrada. En 07ac8865 esperar `Err(-9002)` en escritura o vaciado, con limpieza posible. `Print` puede terminar el programa. Un cierre de stdout tras publicar el archivo no invalida ese archivo. |

## 3. Compatibilidad y análisis estático

Desde la raíz de cada copia de `Nexo.Compression`, con `out` absoluto, vacío y externo al árbol, y el compilador ya verificado, conservar salidas, errores y códigos de terminación.

```sh
set -eu
nexo version --json
nexo check
nexo doc --json > "$out/api.json"
nexo doc --all --json > "$out/interno.json"
nexo check --costs --json > "$out/costes.json"
nexo check --trust --json > "$out/confianza.json"
nexo test
nexo test --doc
nexo fmt . --check
for client in tests/stream examples/consumer bench/nexo; do
    (
        cd "$client"
        name=${client##*/}
        nexo lock --check
        nexo check
        nexo check --costs --json > "$out/$name-costes.json"
        nexo check --trust --json > "$out/$name-confianza.json"
        nexo test
        nexo test --doc
        nexo fmt . --check
        nexo build --no-hot -o "$out/$name"
    )
done
```

Guardar los registros por revisión y por cliente. En el árbol de partida, cada uno ejecuta una prueba y un ejemplo desde su directorio. Las cifras de funciones y símbolos de confianza que siguen corresponden solo a la biblioteca. Comparar aparte los informes de cada consumidor con los de ese mismo consumidor, incluida su E/S.

- Comparar `compression` y `compression.binary` por ruta, sin omitir miembros, orden, campos privados, valores predeterminados, tipos, modos `view/edit/move`, derivados, documentación ni promesas. Hay 29 elementos, las 24 variantes de `Kind`, los dos casos de `InitError` y ocho operaciones binarias. Si cambian líneas, conservar el original y normalizar solo posiciones para el cotejo semántico. Compilar el [cliente clásico](../tests/init/classic.n), uno que distinga exhaustivamente ambos `InitError` y un consumidor con la dependencia exacta `compression = { path = "../..", version = "0.2.0" }` en una copia del ejemplo. Probar acceso prohibido a `engine` y a los campos internos. Confirmar también que un cliente que exige 0.1.0 rechaza 0.2.0.
- [Los tres bloqueos](../tests/init/compat.py) fijan `compression` 0.2.0, ruta `../..`, formato 1 y `sha256:0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7`. Guardar primero los originales y exigir `lock --check` sin regenerar. En copias, poner los de 0.1.0, exigir fallo de `lock --check` y NX-E1311 en `check`, ejecutar `nexo lock` y comparar byte a byte con los vigentes. Alterar además una fuente alcanzable sin cambiar versión y exigir rechazo de `lock --check`. Restaurar y comprobar los tres. Documentación, pruebas externas y cambios solo del cliente deben dejar intacta la huella de la dependencia. No aceptar una recalculada para encubrir diferencias de código.
- Comparar por nombre las 119 funciones del [informe de costes](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L1111-L1179), incluidas promesas, efectos deducidos, certeza, máximos, lugares y cadenas de reserva. En las sondas hubo 90 `never/verified`, 25 `maybe/estimated`, tres `always/verified` y una `maybe/unknown`. Los cuatro avances y siete inicializadores dan `never/verified`, máximo cero y `no_alloc, no_io, no_block, no_suspend`. Exigir también las cuatro promesas en enteros, sumas, límites por defecto y cota. Los cuatro constructores dan `maybe/estimated`, sin máximo, y las últimas tres promesas. `Encode` y `Decode` pueden reservar.
- [TryFill](../engine.n) contempla una copia genérica, `TryReserve` y el posible crecimiento de `Push`. Exigir las tres instancias U8, U32 e I64 con `maybe`. Contrastar con el recuento dinámico. Prometer `no_alloc` artificialmente en clientes de ambos constructores recuperables y en un genérico que llama a `TryReserve` debe producir NX-E0412 con la cadena de llamadas ([#73](https://github.com/Hackerprod/Nexo/issues/73)).
- Para [#83](https://github.com/Hackerprod/Nexo/issues/83) distinguir el tipo de éxito del de reemplazo. [B comprobó](validacion-propuesta-migracion.md#identidad-api-y-compilador) que, con las cuatro promesas y `r: move Result<T, I64>` para `T: Copy and SuspendSafe` instanciado con I64, tanto `move r.OrErr(42)` como `move r.OrErr(compression.InitError.InvalidArgument)` dan NX-E0412, NX-E0415 y NX-E0413 en ambas revisiones. Exigir controles positivos con éxito concreto I64 y con `MapErr`, tanto en `Ok` como en `Err`. En `TryFill<T>` el resultado de `TryReserve` es `Result<(), I64>`. Su éxito ya es concreto aunque la lista sea genérica. Mantener esa traducción a `InitError.ReserveFailed` y todas las promesas.
- Confianza limitada a `std.prelude`, sin enlaces, solo `list_room`, `mem_capacity`, `list_append` y `mem_try_room` del runtime. Auditar por separado la E/S de clientes. Probé los controles [de consola](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/contrato/invalido/p05_print_puede_esperar.n) y [de cierre implícito](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/contrato/invalido/p05_cerrar_un_archivo_puede_esperar.n). Bajo `no_block` pasan en bc58b9b y dan NX-E0413 en 07ac8865. El control positivo `p05_escribir_no_reserva.n` pasa en ambos. Asignar efectos de espera a la capa que opera con archivos.

## 4. Exactitud binaria, flujos y cruces

Usar los programas y plazos de [pruebas](../tests/README.md) y [constructores](../tests/init/README.md). Mantener Python con aserciones, zlib de Python 1.3.2, zlib C 1.4 y libdeflate 1.27 con [huellas comprobadas](../tests/native.py), Go 1.27.5, GNU gzip 1.13 y Rust 1.99.1 con [flate2 1.2.0 y miniz_oxide 0.9.1](../tests/rust/Cargo.lock), `--release --locked --offline`. Registrar también GCC, ar, el bloqueo de [Rust del banco](../bench/rust/Cargo.lock) y las huellas de los oráculos. Preparar una vez por revisor los mismos archivos para cada par y cotejar sus hashes antes de probar. Usar `archives` como ruta absoluta de las dos distribuciones.

```sh
python3 -B tests/matrix.py
python3 -B tests/writer.py
python3 -B tests/readers.py
python3 -B tests/init/paired.py "$archives"
for seed in 0x19501952 0xd1950202; do
    python3 -B tests/differential.py "$archives" --seed "$seed"
done
```

La ejecución directa comprueba el cliente publicado. [paired.py](../tests/init/paired.py) genera en una copia el cliente de ambas familias y repite matrices, oráculos y las dos semillas. Conservar por ejecución la identidad de cada lote, decisiones, bytes, errores, consumos y trazas de paso en casos dirigidos. Un resumen de aceptaciones idénticas puede ocultar permutas entre casos.

1. **Enteros y sumas.** Al menos 10.000 controles con modelo independiente, incluidas las ocho operaciones de [binary](../binary.n), ambos órdenes de bytes, desplazamientos desalineados, extremos I64, máximos de U16/U32, destino un byte corto y centinelas. `OutOfRange` conserva el desplazamiento y todos los bytes. Probar CRC-32 y Adler-32 por cortes, vacío, semillas, colas de 1–3 y 4095/4096/4097 bytes. `123456789` da `cbf43926` y `091e01de`. Probar ISIZE módulo 2³² y calcular en enteros anchos `n + 6 × max(1, ceil(n / 32768)) + envoltura` con 0/6/18. Buscar el mayor `n` representable por formato y su sucesor. Un negativo da `InvalidArgument`, desbordar da `SizeOverflow`. No reservar tamaños extremos para decidir la cota.
2. **Estado y límites.** Conservar las 36.532 operaciones de lectura y límites y las 4.026 de escritura. Contrastar corte a corte `Step(Consumed, Written, Status)`, todos los bytes del destino y `Error(Kind, Byte, Bit, Member, DictionaryId)`. El [cliente de lotes](../tests/stream/main.n) imprime `DictionaryId.Or(0)`. Comprobar además en Nexo que `78 20 00 00 00 00` da `DictionaryRequired` con `Some(0)` y que los demás tipos de error llevan `None`. Cubrir ambos modos de lectura, ambas estrategias de escritura y las dos familias de constructores en los tres formatos, además de `Encode` y `Decode`.
3. **Particiones.** Para vectores de hasta 160 bytes probar prefijos y biparticiones con salidas de 1, 2, 7, 257 y 258 bytes, entradas vacías, reutilización inmediata, sufijos y centinelas. Para los mayores usar semilla y límites de bloque y ventana. `NeedInput` agota la vista, `NeedOutput` llena el destino y exige reenviar el sufijo aunque sea vacío. `Finish` no consume ni solicita entrada. Durante su drenaje rechazar `Feed`. Tras `End` o error de flujo exigir `InvalidState`, incluso antes de validar un destino vacío. En estado activo este último da `InvalidArgument` sin avance y permite reintentar. Comparar cada ejecución con la misma partición en su par. Entre particiones exigir idéntico resultado global, cursores y bytes.
4. **Presupuestos.** Conservar máximos inclusivos de 64 MiB de entrada, 256 MiB de salida, 65.536 bloques, 1024 miembros y 128 KiB por cabecera. Probar justo debajo, en el límite y uno más, vacíos, límites simultáneos y cambios del cliente tras construir. En First no cargar al presupuesto el sufijo. Verificar en lectura el límite de una pareja antes de copiar y en escritura el coste real de cabecera, bloque y tráiler. Mantener precedencia de truncamiento físico y controles de entrada, miembro y cabecera ante un byte adicional. Repetir las pruebas de salida por tramos hasta el máximo sin materializarla toda. Contrastar éxitos y errores dirigidos en `nexo run --no-hot` y en el ejecutable nativo, con los mismos registros de cada paso.
5. **Estructura.** Mantener los [vectores de la propuesta](propuesta.md), con mezcla de bloques no alineados, LEN/NLEN, códigos de 15 bits, repeticiones 16–18, árboles degenerados, ausencia de fin, declaraciones de 31/32 distancias, reservados y distancias de 1, 2, 3, 256, 257, 32.767 y 32.768. Comprobar ventana zlib declarada, FCHECK, FDICT y su identificador, FHCRC, CRC, Adler e ISIZE. Gzip Whole reinicia historial por miembro, valida todos y rechaza incluso cero sobrante. Verificar `1f`, `1f 00` y `1f 8b 09` tras miembro válido. En escritura usar el [modelo de colas](../tests/writer.py) y [analizador de bits](../tests/blockscan.py). Comprobar cabeceras deterministas, estrategia, relleno, corte cada 32.768 bytes, historial, máximo de 16 candidatos, longitud 258 con 285 y empate a favor de almacenado. Conservar el alias de lectura 284 con extras 31.
6. **Interoperabilidad.** Cada semilla cubre 1024 entradas cruzadas en ambos sentidos y 10.000 mutaciones únicas. Mantener 1821 y 1715 aceptaciones respectivamente en el entorno fijado. D añadirá una semilla independiente, así como casos propios de límites, cortes y errores. Requerir fin y consumo exactos, integridad y contenido completo. Conservar los topes de 4 MiB de entrada y salida descomprimida de los oráculos, y en las mutaciones de Nexo 64 KiB de entrada y salida, 4096 bloques, 32 miembros y 16 KiB por cabecera. Python/zlib y zlib C cuentan como una familia. Conservar las 250 coincidencias con lectores y los cuatro rechazos de Go por nombres largos, los casos de banderas reservadas y relleno, FHCRC, distancias sin historial y símbolos 286/287 o ramas unitarias aceptadas por otro motor. Verificar cada discrepancia con el cursor y los bits decisivos según los [casos mínimos](../tests/README.md). No eximir en bloque una categoría de error. Una nueva divergencia sin explicar, un plazo agotado, una señal o un exceso de recursos bloquean el cierre.
7. **IDAT sin acoplar paquetes.** En [el vector de dos filas](../tests/idat.n) pasar a un solo lector zlib los 15 cortes entre dos IDAT, ambas modalidades y tres anchos (90 casos). Repetir los 120 pares de cortes en tres tramos, incluso vacíos, con original, Adler alterado, sufijo `de ad` y tope de 13. Exigir los [2880 resultados de referencia](validacion-implementacion-02.md), incluidos 1080 éxitos. Comprobar CRC de fragmento, Adler y longitud de filas por separado y confirmar los 15 PNG y dos daños con Go `image/png`. Ningún cambio en Image.

## 5. Reservas, presión y memoria

[compat.py](../tests/init/compat.py) y [pressure.py](../tests/init/pressure.py) exigen deliberadamente bc58b9b. Ejecutar ambos intactos con esa revisión desde una copia con historial. Para comparar las dos revisiones, publicar un adaptador de pruebas común que reciba el SHA esperado y lo valide estrictamente contra el binario activo. Reutilizar los cuerpos de contratos, bloqueos, extracción, calibración y trazas. Si hace falta generar copias, verificar el hash de partida y mostrar el cambio limitado a la selección del compilador y el acceso al historial. Conservar las aserciones, las rutas de prueba de ambas versiones de Compression y los scripts originales. Una extracción sin historial necesita apuntar las consultas de Git al repositorio de origen. Un compilador distinto del declarado debe fallar antes de compilar.

```sh
python3 -B tests/init/compat.py
pressure=$(mktemp -d)
python3 -B tests/init/pressure.py "$pressure"
cat "$pressure/pressure.tsv"
```

El constructor clásico usa `FillList`, también al pasar por `Encode` o `Decode`. Conservar su política. `TryNewDecoder` y `TryNewEncoder` validan antes de adquirir memoria, piden una vez los **elementos** de cada lista vacía, rellenan sin crecer y transfieren los dueños con `move`. Traducir el rechazo síncrono a `InitError.ReserveFailed` y liberar el prefijo, sin nuevos intentos del códec ni cambio de estrategia. La garantía excluye arranque, pila, memoria del cliente, copia posterior de un estado y respaldo físico posterior a la concesión.

| Estado | Elementos por orden de adquisición | Bytes útiles | En línea en la base |
|---|---|---:|---:|
| Decoder | U8 × 32.768, I64 × 1084, 128 y 166, U8 × 318 | 44.110 | 504 |
| Encoder Store | U8 × 32.768 y 32.774 | 65.542 | 248 |
| Encoder Fast | U8 × 65.536, U32 × 32.768, I64 × 65.536, U8 × 32.774 | 753.670 | 248 |

- Aplicar el [protocolo bajo presión](../tests/init/README.md) en Linux x86-64, páginas de 4 KiB, glibc 2.41, `--no-hot --stack 8`, `MALLOC_ARENA_MAX=1`, `MALLOC_MMAP_THRESHOLD_=1`, cinco segundos por hijo y sin volcado. Calibrar por binario el mínimo de `RLIMIT_AS` para 39.313.408 U8 retenidos. Cotejar éxito, fallo una página antes y la denegación de control de 44.110 U8. Obtener el orden de mapas en éxito. No copiar los mínimos históricos. Controlar aparte [#67](https://github.com/Hackerprod/Nexo/issues/67). En ambas revisiones funcionaron `nexo --version` y una sonda de E/S con `run --no-hot` bajo `ulimit -v 1048576`. Ese tope de la CLI no mide el RSS del códec.
- Denegar por turno las 5 + 2 + 4 posiciones y registrar `strace -f -e trace=mmap,mremap,munmap,brk`. Verificar direcciones y tamaños, reintentos internos del asignador, liberación inversa y ausencia de solicitudes posteriores, fugas, `mremap` o crecimiento de `brk`. Rechazar patrones desconocidos hasta explicarlos. Exigir las 44 filas con 22 controles clásicos (0.1.0 y 0.2.0, salida 101), 22 procesos recuperables con y sin listas del cliente, cuatro rechazos por proceso, 136 liberaciones del códec y 88 del cliente, 22 reconstrucciones zlib en el mismo proceso y salida 0. Los 15 límites negativos individuales dan `InvalidArgument` sin adquisiciones.
- Repetir la extensión de D con una lista viva de 65.537 U8 y contenido `i % 251`. Verificar sus bytes, las 48 combinaciones de formato, ruta y posición, 144 rechazos con límites cero, máximos y predeterminados, 243 liberaciones y 48 reconstrucciones. En las 12 rutas probar 32 combinaciones de cero y máximo I64 y 31 combinaciones negativas. Exigir 372 rechazos por familia antes de reservar, `InitError.InvalidArgument` o `Error(Kind.InvalidArgument, 0, 0, 0, None)` según corresponda.
- **Auditor histórico de capacidad.** Conservar [audit.c](../bench/init/audit.c) intacto. Sobre el C emitido sin editar, ejecutar este control y la sonda siguiente con `-DNX_AUDIT` tanto en `-O2` como en `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`. En 0.2.0, dos familias por tres estados por cuatro tareas (crear, vacío, P a 4096 y 7 bytes) suponen 24 inspecciones, 88 reservas y 1.206.162 avances por serie y compilador. Conservar la comprobación de campos iniciales, semillas, ceros salvo el índice Fast a −1, listas vacías de Store, tamaños 1/4/8, longitudes, capacidades y contador de reservas. [`inspect`](../bench/init/audit.c#L12-L21) compara la nulidad del puntero con la longitud cero. [El bucle](../bench/init/audit.c#L89-L97) exige éxito antes de inspeccionar.
- **Sonda adicional de direcciones y errores.** C y D verificarán por separado la [estabilidad de las listas](validacion-propuesta-migracion.md#reserva-y-liberación) con un arnés externo sobre el mismo C emitido. Guardar por lista la dirección, la longitud, la capacidad y el ancho del elemento tras construir. Dentro de la vida de ese estado exigir la misma tupla y el mismo contador `nx_allocs` tras **cada** `Feed` y `Finish`, tanto en éxito como en error y antes de destruir el estado. Aplicar el control a los recorridos largos y a ambas familias con centinelas, destino inicial vacío, reintento con un byte, flujo correcto o `MaxOutput=0` y cierre repetido con destino vacío. Publicar los recuentos y errores de esta sonda separados de los del auditor histórico. Exigir ausencia de crecimiento, copias de estado o reservas en avance y cierre. Mantener los topes lógicos de 64 KiB para lector y 1 MiB para escritor y las capacidades útiles de la tabla. Justificar cualquier diferencia física o de tamaño en línea.
- D añadirá el [control de 900 flujos](validacion-implementacion-02.md) con estados terminales y errores, cortes propios y destinos de 0 a 4096, y verificará límites reales de 64/256 MiB, las [132 operaciones de 4 MiB + 101 bytes](validacion-implementacion.md), llamadas largas y solapamientos con sanitizadores. Separar constantes, pila, memoria del llamante, los 8192 bytes de destino y capacidad del resultado de la API completa. Nunca comparar tiempos instrumentados con los ordinarios.

## 6. Medida pareada y condiciones para decidir

El objeto de la medida es el cambio de compilador sobre 0.2.0 y, después, el de los clientes que se adapten. Usar las [fuentes de corpus](../bench/corpus.py), [plan](../bench/plan.py), [casos y huellas](../bench/results/cases.json), [trabajador del paquete](../bench/nexo/main.n) y [plantilla de constructores](../bench/init/worker.n.in) de la revisión inicial. Preparar una sola entrada por clave, validar cantidad y tipo de bloques y distribuirla sin recomprimir entre lectores. En R forzar literales fijos o dinámicos según el [generador](../bench/run.py) si la referencia eligió almacenamiento.

Antes de medir, comprobar **fuera de los intervalos cronometrados** las 425 claves Nexo del plan con el producto 0.2.0 en cada compilador. Hay 88 por cada uno de memoria, conocido, flujo4 y flujo64, 33 mensajes, 28 archivos y 12 de RAM. Cotejar consumo, bytes, SHA-256, final, límites, sumas, cuentas de apertura y materialización, y bloques con las expectativas verificadas. En la captura de flujo con objetivo cero se escribe un archivo de control. El flujo cronometrado usa solo el sumidero. Cotejar las cuentas de cada modo por separado. Para Fast raw conservar Z y P por debajo del 5 % y L del 60 %, referencias LZ77 reales y bloques almacenados en R. Store solo emite almacenados. Esta comprobación utiliza las entradas y el modelo histórico. No se cronometran de nuevo las 2180 configuraciones multilenguaje.

### Límites efectivos del trabajador original

Conservar intactas las fuentes del primer par y registrar estos límites por modo en los manifiestos. El verificador de la migración debe contrastarlos con el trabajador seleccionado. Los §§4 y 5 comprueban por separado los máximos predeterminados de la API pública, 64 MiB de entrada y 256 MiB de salida.

- [`Own`](../bench/nexo/main.n#L161-L167) usa `DefaultLimits()` en memoria completa y mensajes. También usan esos valores el [cliente de constructores](../bench/init/worker.n.in) y el [ejemplo](../examples/consumer/main.n).
- [`Work`](../bench/nexo/main.n#L139-L159) termina antes de crear el códec en el sumidero. En destino preasignado, flujo de 4096, flujo de 65.536, archivos y RAM usa `Limits(536870912, 536870912, 65536, 1024, 131072)`, es decir, 512 MiB de entrada y 512 MiB de salida con los otros tres máximos predeterminados. Solo algunos casos de RAM necesitan superar el máximo predeterminado de entrada.

### Casos fijados antes de medir

| Grupo | Claves por compilador, además de controles |
|---|---|
| Constructores, 18 | Clásica y recuperable de 0.2.0 × lector First, Store, Fast × crear y soltar, flujo vacío y P zlib a 4096. Solo difieren los nombres de constructor entre clientes. Usar [empty.zlib](../bench/init/samples/empty.zlib) y [P.zlib](../bench/init/samples/P.zlib). |
| Memoria completa, 12 | Raw de Z, R, L y P, en cada entrada escritura Fast y Store y lectura dinámica. |
| Destino preasignado, 2 | Raw de R, escritura Store y lectura del almacenado externo con un byte de margen. |
| Flujo de 4096 y 65.536, 16 | En cada ancho, P zlib con Fast, Store y lectura dinámica, L gzip con Fast y lectura de dos miembros, R raw con Store y lectura almacenada y Z raw con lectura fija. Añadir el sumidero sin códec para cada huella y ancho. |
| Mensajes, 8 | Raw de 1, 32.767, 32.768 y 32.769 bytes con Fast y lectura z6. |
| Archivos, 28 | Todas las claves Nexo de archivos. En Z, R, L y P, Fast y lectura dinámica de los tres formatos, más lectura gzip de dos miembros. |
| RAM, 12 | Gzip Z y R con fuente residente de 1 MiB repetida 8 y 128 veces, Fast, Store y lectura de miembros. Destino de 65.536 bytes y los límites comunes de `Work`. Medir crecimiento de memoria sin clasificar velocidad. |
| Ejemplo de archivos, 3 | Descompresión del gzip de dos miembros de L y los zlib dinámicos de R y P con el programa original, un directorio propio y destino nuevo por operación. Medir por separado el tiempo de proceso completo con arranque, apertura, cierre y publicación. |

En el banco de constructores la fuente [P](../bench/init/results/cases.json) ocupa 1.049.600 bytes, el zlib de lectura 7039 y las salidas Store y Fast 1.049.771 y 11.903. El zlib histórico de igual longitud tiene otra huella. Comprobar los 258, 514 y 258 pasos respectivos de lector, Store y Fast para P. Validar fuera del intervalo salida, huella, acumulador de pasos y sumas de **cada** configuración. Con trazas aparte, confirmar tres ciclos consecutivos de adquisición y liberación en los mismos ejecutables antes de medir cada una de las 18 configuraciones.

### Procedimiento para C y para D

- Reservar ventana exclusiva, misma CPU lógica y afinidad en cada par, sin instrumentos, límites de presión, compilaciones simultáneas ni cambios del asignador. Usar procesos nuevos, compilación optimizada `--no-hot`, mismo GCC, entorno y sistema de archivos. Mantener los datos residentes en los casos de memoria. Para archivos declarar caché del sistema y ausencia de sincronización explícita con el disco. Validar los binarios y datos antes de cada serie y después de cualquier interrupción.
- Medir operaciones completas con `time.Ticks`, los mismos límites del intervalo del [banco](../bench/README.md) y de [constructores](../bench/init/README.md), y reloj monotónico externo para el ejemplo. Sumar intervalos de operaciones completas hasta **250 ms como mínimo por lote**, incluso en los calentamientos. Para el ejemplo acumular tiempos de hijos individuales sin incluir la verificación ni el borrado. Conservar entradas, salidas, bytes, llamadas y nanosegundos. Comprobar FNV-1a, `probe`, recuentos y final según cada modo. Verificar archivos íntegros fuera de reloj. En flujo incluir la huella en la medida y publicar el control del sumidero por separado.
- Barajar claves ordenadas por ronda con `random.Random(semilla + ronda)`, semilla `0x1951c307` en C y `0x1951d307` en D. Mantener las variantes del par contiguas y alternar AB/BA por paridad del índice **estable** de la clave más la ronda. Dos rondas de calentamiento y 16 medidas, ocho de cada orden. Para constructores agrupar las dos familias por tarea, alternar cuál empieza y compensar el orden de compiladores dentro de cada una. Registrar el orden real y rechazar pares ausentes, desordenados, duplicados o de duración insuficiente. Conservar interrupciones y fallos, sin descartar atípicos.
- Para cada clave informar `ns/operación`, MiB/s sin comprimir, tamaño y cociente comprimido/original si procede, mediana, MAD, extremos y cocientes pareados de tiempos `(ns/calls) nuevo / (ns/calls) referencia`. Separar compilador, implementación y recuperable/clásica. Para vacío y creación usar latencia. No presentar una media de operaciones heterogéneas como mejora global.
- Publicar el intervalo entre el cuarto y el decimotercer cociente ordenado. Bajo pares independientes y continuos su cobertura para la mediana es 97,87 % por clave. Para superar un umbral con ese límite inferior hacen falta al menos 13 de 16 pares por encima. Si la probabilidad por par es 0,8, la potencia binomial de ese contraste es aproximadamente 60 %, y si es 0,9, 93 %. Publicar también los dos órdenes, la deriva temporal y la dispersión entre C y D. Correlación, empates y comparaciones múltiples limitan la interpretación. Si el intervalo incluye 1, no afirmar ventaja. Si alcanza 1,10, consignar que no se descarta una pérdida del 10 %.
- Ante **mediana superior a 1,10** repetir la clave completa con ambas variantes, familias si procede, semilla desplazada en 1000, orden inicial invertido y perfil separado. Revisar también discordancias por orden, alertas comunes a C y D e intervalos que crucen el umbral. Registrar ambas series. Si el mismo exceso se reproduce en la réplica del mismo par y caso, bloquea el PASS aunque exista ruido o mejoren otras claves. No escoger la mejor repetición. Investigar el C emitido, costes, trazas de E/S, perfiles y reproducciones mínimas antes de atribuir la causa.
- Con el [lanzador](../bench/launch.c) medir máximo residente por hijo en KiB mediante `wait4`. Verificar control vacío y un control sin códec con los mismos datos y destinos residentes y tocados por lote del banco. Publicar máximos y controles por separado, sin restar como si fueran mediciones del mismo proceso. Para el ejemplo añadir control de proceso y E/S equivalente. Comparar parejas entre versiones y 8 frente a 128 MiB. Repetir cualquier aumento de mediana y explicar con capacidad, mapas, páginas, pila, código y controles. Memoria adicional sin explicar, crecimiento interno o regresión reproducible impiden cerrar.

## 7. Segundo ensayo en 07ac8865 · salida de archivos

En el [ejemplo](../examples/consumer/main.n), `Extract` crea el temporal con `fs.WriteBytes` antes de entrar en la rama que limpia los fallos de `Stream`. Después `Save` abre por entrega y materializa una lista cuando solo se escribe un prefijo. [El trabajador](../bench/nexo/main.n) reproduce ese patrón en archivos y en la captura de comprobación del flujo. La [guía nueva](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L1523-L1586) y las firmas de [bc58b9b](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/std/fs.n#L190-L231) permiten escribir vistas. Comprobé con ambos motores y ambas revisiones que dos `Write` sobre `[1..<3]` y `[3..<4]` de `[99, 0, 255, 128, 88]`, seguidos de `Finish` y `AppendBytes` de `[0..<1]`, dejan exactamente `00 ff 80 63`.

### El fallo que hay que reproducir

Desde una copia de `examples/consumer`, en Linux, con strace 6.13. Se simula EIO **solo** al cerrar el temporal indicado. La inyección omite la llamada del sistema. Sirve para verificar propagación y limpieza, sin demostrar pérdida física ni equivalencia con todos los sistemas de archivos.

```sh
set -eu
work=$(mktemp -d)
nexo build --no-hot -o "$work/consume"
cd "$work"
printf '\170\001\163\004\000\000\102\000\102' > test.zlib
./consume zlib test.zlib control
for k in 1 2; do
    dest="$PWD/out-$k"
    rc=0
    strace -f -qq -y -P "$dest.part" -o "close-$k.log" \
        -e trace=openat,write,close,dup,rename,unlink,unlinkat \
        -e inject=close:error=EIO:when="$k" \
        ./consume zlib test.zlib "$dest" || rc=$?
    printf '%s %s\n' "$k" "$rc"
    ls -A
done
```

Observé `bytes=1 crc32=3554254475` en ambos controles, con salida `41` hexadecimal. En el programa intacto, el primer cierre corresponde a la creación vacía y el segundo a la entrega de la A.

| Cierre simulado | bc58b9b con fuentes iniciales | 07ac8865 con las mismas fuentes |
|---|---|---|
| Primero | Salida 0, publica | Salida 1, error −9299, no publica, deja `.part` |
| Segundo | Salida 0, publica | Salida 1, error −9299, no publica, borra `.part` |

Con un solo escritor habrá un cierre de salida. Verificar que la traza identifica el descriptor original y confirma la inyección. En esa variante el segundo ordinal debe servir de control sin fallo inducido. Añadir el [ensayo oficial de cierre real seguido de EIO simulado](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/salida.rs) adaptado solo al nombre temporal y limitado al hijo de prueba. Verificar el resultado en `run --no-hot` y nativo. Mantener este instrumental fuera del producto y del reloj.

### Alternativas y decisión

1. **Solo vistas.** Eliminar la lista del prefijo y pasar `dst[0..<count]` a `fs.AppendBytes` cuando hay datos. Mantener la política de aperturas para aislar la copia. Medir contra la referencia intacta. Es un control intermedio, pues por sí solo deja sin resolver el primer fallo de limpieza.
2. **Escritor único.** Abrir una vez el temporal con `fs.OpenWrite`, usar `edit writer.Write(dst[0..<step.Written])?` para las entregas positivas, incluida la del último paso, y exigir `move writer.Finish()?` tras `Status.End` y antes de `Rename`. Diferenciar el fin del códec del cierre del archivo. Garantizar que el escritor se suelte antes de intentar borrar un temporal propio. Si hay dos fallos, conservar el primario. No borrar un archivo preexistente. Mantener el directorio sin escritores concurrentes y documentar que comprobar existencia y crear son pasos distintos. El cierre no asegura persistencia física. Comparar con el original y con la alternativa de vistas.
3. **Condición de adopción.** En el ejemplo exigir una única apertura del temporal, cero listas parciales y cero bytes copiados para adaptar prefijos, sin publicación prematura ni residuos propios si el borrado funciona. Mantener CLI, recuento, CRC, diagnósticos y sobrescritura prohibida. En el trabajador activo adaptar la ruta de archivo y la captura de validación solo si se preservan los modos, el formato de resultados y los controles. Por operación de archivo exigir dos aperturas de datos en total (entrada y salida), cero copias y cierre comprobado. Confirmar contadores con trazas y costes reales, sin confiar solo en campos declarados por el trabajador. Por ejemplo, la lectura dinámica zlib de P en el [registro original](../bench/results/cases.json) cuenta 19 aperturas y una copia de 1024 bytes. Con vistas se esperan 19 y cero. Con escritor, dos y cero. Eliminar trabajo de adaptación verificable y corregir la limpieza justifican el cambio incluso si el tiempo queda indeterminado, siempre sujeto al §6.
4. **Alcance de la nueva medida.** Repetir las 28 claves de archivos y los tres casos del ejemplo para cada variante pertinente. Revalidar las 425 salidas al cambiar el trabajador, incluidas las capturas de comprobación. Medir además los otros modos del §6 si cambia el código compartido de medida. Si el núcleo y los binarios de constructor son idénticos por SHA, vincular su evidencia del primer corte. Si cambia cualquier fuente alcanzable del códec, exigir justificación ante B, renovar la matriz completa y medir el producto final en el mismo compilador. No alterar los programas ni tablas históricos para hacerlos coincidir.
5. **Contingencia.** Si el escritor introduce una regresión o cambia el protocolo, conservar la ruta compatible y probar en un par independiente la corrección mínima de limpieza del temporal y las vistas. Si tampoco pasa, registrar FAIL y resolver el problema antes de migrar. Comunicar al proyecto Nexo cualquier carencia reproducida con versión, mínimo, esperado y observado, distinguiendo el fallo del cliente del de la biblioteca estándar.

Distinguir un flujo válido que produce cero bytes de una entrada física vacía y truncada. Probar 1, 65.535, 65.536 y 65.537 bytes de salida, varias entregas, lecturas cortas, destinos y temporales existentes con centinelas, ausencia de entrada, segundo miembro dañado y sobrante. En copias privadas provocar además fallos de apertura, lectura, escritura parcial, cierre, renombrado y borrado. Verificar entrega completa antes de publicar, estado del directorio, intento de limpieza y diagnóstico. Los éxitos deben conservar todos los bytes y el CRC. Los fallos previos a la publicación no deben dejar un destino nuevo.

## 8. Auditoría histórica y entrega

Preservar los datos, scripts, perfiles, pruebas, informes y dictámenes originales en sus revisiones. Desde la raíz del repositorio con historial completo y Python sin `-O`, se pueden auditar las cifras sin compilar ni relanzar campañas. La segunda extracción permite que el verificador consulte los SHA con `git show` aun cuando cambie el árbol de trabajo.

```sh
set -eu
old=$(mktemp -d)
init=$(mktemp -d)
history=$(git rev-parse --absolute-git-dir)
git archive 142e0be56c4ead06e9ec0c28fc455f3c37dfa58b -- Nexo.Compression | tar -xf - -C "$old"
git archive 21d076782fa7366942353c1609618c8b67202fbd -- Nexo.Compression | tar -xf - -C "$init"
(cd "$old/Nexo.Compression" && python3 -B bench/verify.py &&
    cd bench/results && sha256sum --check SHA256SUMS)
(
    cd "$init/Nexo.Compression"
    export GIT_DIR="$history"
    python3 -B bench/init/test_verify.py
    for series in results replica; do
        python3 -B bench/init/verify.py "bench/init/$series" --git
        (cd "bench/init/$series" && sha256sum --check SHA256SUMS)
    done
)
```

Cotejar también las [huellas externas de los tres manifiestos](validacion-implementacion-02.md). Para 0.1.0 conservar 2180 configuraciones, 19.620 muestras, 2664 controles de sumidero y 341 flujos, con piloto, réplica y perfiles. Para 0.2.0 conservar en C 243 + 135 lotes y en D 243 + 162, incluidos los casos que superaron el 10 %. [prepare.py](../bench/init/prepare.py) extrae por SHA el producto anterior y [verify.py](../bench/init/verify.py) fija su procedencia. Ninguno demuestra por sí solo que se haya medido el candidato actual.

Publicar los ensayos nuevos en directorios separados de C y D, con comandos completos, scripts, SHA de las fuentes seleccionadas y de las plantillas ya expandidas, manifiestos de entradas y salidas, registros de comprobación, datos por lote, controles y tablas derivadas. Conservar los valores crudos y distinguir lo observado de lo deducido. Un verificador independiente del planificador debe reconstruir casos, orden, tiempos, cocientes, umbrales, memoria y decisiones. En copias exigir rechazo al cambiar revisión, fuente, entrada, salida, paso, huella, orden, ronda, mínimo temporal, número de operaciones, RSS, control, cuenta de aperturas, réplica o resumen. Recalcular también el manifiesto alterado para probar que se comprueba el contenido.

Actualizar tras el primer corte la [guía del paquete](../README.md), el [ejemplo](../examples/consumer/README.md) y las instrucciones de prueba vigentes, enlazando la comparación, el candidato adoptado y el dictamen. Identificar qué comandos reproducen la historia y cuáles validan 07ac8865. Mantener los códecs opcionales para sus consumidores. Entregar a D la relación exacta de cambios, límites pendientes y evidencias. Solo procede integrar con PASS independiente y los bloqueos de los consumidores compatibles en la revisión que se vaya a publicar.
