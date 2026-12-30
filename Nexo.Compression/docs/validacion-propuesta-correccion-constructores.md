# Nexo.Compression 0.2.0 · validación de la corrección propuesta para los constructores

**B · PASS del [apéndice de A](propuesta-correccion-constructores.md) en `0d5efc0034025d23d14ce4f82e49f3f11b055629` · 30 de diciembre de 2026.** Es viable probar la construcción en una sola fase de inicialización, manteniendo el rechazo en cada adquisición. El diseño permite distinguir sus efectos de los del compilador, del clásico y de la escritura de archivos. La autorización se limita al ensayo de C una vez confirmado el corte. Sigue vigente el **FAIL** de [la comparación original](comparacion-migracion.md) en `eac86ce638547c506bbd1c55633185b41cb501ab`. La eficacia del cambio, la adopción de las APIs de archivo y el dictamen independiente de D están pendientes.

## El fallo que hay que resolver

Entre los dos cortes solo cambia el apéndice. Conserva la [propuesta inicial corregida](propuesta-migracion.md) y las [condiciones del PASS de B](validacion-propuesta-migracion.md) sobre `e64a60c4122a3640b173bf0079e40cb50f123572`. El producto O sigue siendo `21d076782fa7366942353c1609618c8b67202fbd`. En una extracción de `eac86ce` con acceso al historial, Python 3.12.14 sin optimización y sin lanzar otra campaña, hice estas comprobaciones.

- Verifiqué las entradas de ambos manifiestos y sus SHA-256 externos, `6f3e678270fe6860e8dd876ffb66276d010e9a13d4080e79be966db820f3ae5c` para [la comparación](../bench/migration/results-c/SHA256SUMS) y `c16153cafe5dcb7ad70a9990c8d3461904ad6251e52b3168f733c7bdee3a20b1` para [el diagnóstico](../bench/diagnostico/results-c/SHA256SUMS).
- Seguí la [comprobación del corte](comparacion-migracion.md#comprobación-del-corte). Con `bench/migration/results-c --owner C`, `bench/test_verify_migration.py` rechazó las 27 alteraciones y aceptó la restauración. `bench/verify_migration.py` confirmó el banco `a82de5757f9f34ff0c2bda4d2373d3a22c5645d4`, sus 23 instrumentos de `7c71b8e28c911671fb9f053af4d4670085027334`, 4140 lotes iniciales, siete alertas de tiempo, 18 de RSS y 936 lotes de réplica en 21 claves. Devolvió 1 por `FAIL por exceso de tiempo repetido`, con los cuatro casos de la tabla.
- Por separado leí [la serie inicial](../bench/migration/results-c/main.jsonl) y [la réplica](../bench/migration/results-c/repeat.jsonl). Para cada tarea de construcción y cada ronda de la 2 a la 17 emparejé `checked` y `classic` del mismo compilador. Calculé `(ns_R × llamadas_L) / (llamadas_R × ns_L)` como fracción y la media de los dos cocientes centrales ordenados. Redondeé después de comparar con 11/10. A y B en los archivos indican los compiladores anterior y nuevo.

| Tarea | Compilador | Inicial | Réplica |
|---|---|---:|---:|
| Crear Decoder | bc58b9b | 1,11667295 | 1,17276583 |
| Decoder con zlib vacío | 07ac8865 | 1,19672662 | 1,16080632 |
| Crear Store | bc58b9b | 1,10562112 | 1,15809485 |
| Crear Store | 07ac8865 | 1,16385216 | 1,14968880 |

Crear Decoder en 07ac8865 dio 1,09446042 y 1,12900012. Para el vacío en bc58b9b obtuve 1,09007978 y 1,12664766. En ambos casos solo la réplica excede 1,10. Es importante conservar las dos series completas de las nueve tareas. Las cifras no permiten atribuir los cuatro excesos al cambio de compilador.

## Viabilidad del mecanismo y recuperación

Recalculé [los diagnósticos guardados](../bench/diagnostico/README.md#recalcular-los-recuentos) con `counts.py`, `pages.py` sobre `pages` y `flow` y `layout.py`. Pasaron 24 controles de trabajadores, cuatro del mínimo, 66 capturas con Fast vivo, diez avances completos y la comparación de doce cuerpos y sus llamadas. En [#87](https://github.com/Hackerprod/Nexo/issues/87) y [su control anterior](https://github.com/Hackerprod/Nexo/issues/87#issuecomment-8212863348), la entrega directa de un resultado del mismo tipo ahorra tres transferencias de 408 bytes. Aquí los tipos interiores y exteriores son distintos. En los [recuentos de `Work`](../bench/diagnostico/results-c/counts/counts.tsv) el exceso por creación de Decoder y por flujo vacío es de 1576 bytes de `rep movs`. Al crear Store hay cero por ese mecanismo en ambos casos, pero 71 escrituras directas de pila adicionales por operación. Fast también tiene esas 71. Los recuentos justifican investigar la composición de los estados, sin demostrar la causa de la latencia.

K debe suprimir entregas intermedias y reducir transferencias efectivas en Decoder y Store. Hay que sumar los eventos propios de las funciones invocadas una sola vez, incluidos accesos indirectos y vectoriales, y separar la inicialización de listas y el asignador. Encargar esas copias a otra función o cambiar los cuerpos clásicos invalidaría la justificación.

### Prueba independiente de visibilidad

Usé dos Nexo 0.9.0 limpios, `bc58b9b20bae1bdea09893579591d61b54f5f867` y `07ac8865adada732f82f264d90a5fce9d33709a0`, comprobando ruta, revisión y SHA-256 del ejecutable contra las identidades de [A](../bench/migration/results-c/A/compiler.json) y [B](../bench/migration/results-c/B/compiler.json). Creé un paquete mínimo `holder` 0.2.0 independiente con estos tres archivos.

```nexo
// holder.n
mod engine;
pub fn Make() -> Result<I64, I64> with no_io, no_block, no_suspend {
    var data: Bytes = [];
    edit data.TryReserve(3)?;
    edit data.Push(8);
    let state = engine.item.Init(move data);
    return Ok(I64(state.Data[0]));
}

// engine.n
pub mod item;

// engine/item.n
pub struct State {
    pub Data: Bytes;
}
pub fn Init(data: move Bytes) -> State with no_alloc, no_io, no_block, no_suspend {
    return State(move data);
}
```

En el paquete vecino con dependencia local, `nexo lock` y `nexo check` pasaron. `Print(holder.Make()?);` desde `Main` con resultado `Result<(), I64>` produjo 8 tanto en `run --no-hot` como en el ejecutable de `build --no-hot`. Al sustituir el cliente por `use holder.engine.item.Init;` y una llamada a `Init(move a)`, ambos compiladores dieron NX-E1308 en `engine`. Esto comprueba que la raíz puede entregar una lista a un inicializador que el cliente no puede importar. C y D deben repetir los negativos sobre el paquete real, incluidos `engine.Min` e `Init*`.

### Comprobaciones que siguen siendo obligatorias

- [La validación de límites](../compression.n#L140-L144) precede a toda adquisición. En [`TryFill`](../engine.n#L19-L27), `OrErr` opera sobre éxito unitario. Mantener [`TryReserve`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L712-L729) sobre listas vacías, la traducción específica a `ReserveFailed` y todos los elementos inicializados antes del primer uso. Como en [`Vec::try_reserve`](https://github.com/rust-lang/rust/blob/1.99.1/library/alloc/src/vec/mod.rs#L1494-L1529), la capacidad adicional no implica longitud inicializada. Los tres árboles de [Huffman](../engine/huffman.n#L18-L31) requieren 1084, 128 y 166 elementos I64. Con el anillo y las longitudes resultan 44.110 bytes útiles. Para [Store y Fast](../engine/search.n#L23-L44), incluida la cola, resultan 65.542 y 753.670. Mantener los tamaños en línea de 504 y 248 bytes, las listas de Store sin reserva y el índice de Fast a −1.
- [zlib](https://github.com/madler/zlib/blob/v1.4/deflate.c#L1312-L1326) ilustra la devolución inversa y [libdeflate](https://github.com/ebiggers/libdeflate/blob/v1.27/lib/deflate_compress.c#L4189-L4228) el dimensionamiento por estrategia. Un bloque único perdería posiciones de rechazo. Reutilizar un estado como en [Go](https://github.com/golang/go/blob/go1.27.5/src/compress/flate/inflate.go#L786-L806) cambiaría el trabajo medido.
- Recalibrar la [presión por ejecutable](../tests/init/pressure.py). Las 5, 2 y 4 posiciones generan prefijos de suma 10 + 1 + 6. Cuatro rechazos con y sin listas del cliente exigen 136 liberaciones del códec. Conservar 44 filas, 22 salidas clásicas 101 y 22 procesos recuperables con 88 rechazos, 88 liberaciones del cliente y 22 reconstrucciones. Exigir además 15 límites negativos sin reservas. En la [extensión](../bench/migration/extra.py) las seis rutas de lectura y tres por estrategia dan 48 posiciones y `3 × (6 × 10 + 3 × 1 + 3 × 6) = 243` liberaciones ante 144 rechazos. Por familia, comprobar también las 384 combinaciones válidas y las 372 negativas. Verificar las 48 reconstrucciones, el orden inverso exacto, la lista viva de 65.537 bytes y que la primera denegación detiene las adquisiciones del códec. Los mínimos históricos de espacio de direcciones son observaciones, no cuotas transferibles.
- Se mantienen las dos comprobaciones de [capacidad](../bench/init/audit.c) y [direcciones](../bench/migration/addresses.c), en optimizado y con sanitizadores. El avance largo suma 24 estados, 88 reservas y 1.206.162 pasos. Los 12 estados, 44 reservas, 76 pasos y 30 errores dirigidos se verifican aparte. Conservar la tupla de cada lista y `nx_allocs` hasta el último cierre, incluso en error, y los topes lógicos de 64 KiB y 1 MiB.

## Creación, cierre y publicación

### Sondas de B en ambas revisiones y ambos motores

En Linux 6.18.64 x86-64 y con `strace` 6.13 usé un directorio privado distinto y centinelas nuevos por ejecución. Probé las dos formas de abrir en [`std.fs`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L223-L241) y [`Path`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L309-L334). Contrasté `nexo doc std.fs --json` con el [nativo](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/rt/nx_std.h#L609-L615) y [el intérprete](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/src/rt.rs#L291-L298). El [mínimo de #90](https://github.com/Hackerprod/Nexo/issues/90) y [el ejemplo real](https://github.com/Hackerprod/Nexo/issues/90#issuecomment-8213514935) documentan la reproducción.

Cada combinación de versión y motor tuvo 50 ejecuciones. Ocho contrastaron `Exists` y `Size`, 32 abrieron y terminaron un escritor, cuatro ejecutaron el ejemplo original, tres probaron `Rename` directamente y tres comprobaron directorio, enlace colgante y diagnóstico. Añadí cuatro controles de error al abrir por combinación. En total fueron 216 ejecuciones sobre archivos desechables. Para dirigir el error a una sola ruta absoluta usé `strace -f -qq -y -P "$ruta"` y `-e inject=newfstatat:error=EIO:when=1` en nativo, `statx` en intérprete y `openat` para el error al abrir. Verifiqué el marcador de inyección, la salida del proceso, los bytes y el estado de los nombres.

| Operación | Nombre libre | Archivo con `PRI` |
|---|---|---|
| `Exists`, `Size` sin inyección | `false`, −9201 | `true`, 3 |
| EIO en la consulta correspondiente | `false`, −9299 | `false`, −9299 |
| Abrir desde cero y terminar, sin escribir o escribiendo `NEW` | Vacío o `NEW` | Vacío o `NEW` |
| Abrir para añadir y terminar, sin escribir o escribiendo `NEW` | Vacío o `NEW` | `PRI` o `PRINEW` |
| EIO al ejecutar `openat` para escribir desde cero | −9299, sigue ausente | −9299, conserva `PRI` |

Las dos modalidades de escritura devolvieron éxito también con EIO en la consulta previa dentro de la apertura. Las trazas muestran `O_CREAT` y `O_TRUNC` u `O_APPEND`, sin `O_EXCL`. Ninguna modalidad garantiza que el nombre estuviera libre. Es una carencia de API, compatible con las firmas actuales. La referencia de [`OpenOptions::create_new`](https://github.com/rust-lang/rust/blob/1.99.1/library/std/src/fs.rs#L1896-L1931) describe la garantía buscada, incluido el rechazo de un enlace colgante. `Size` devolvió −9204 para un directorio y −9201 para un enlace colgante.

En [`Extract` intacto](../examples/consumer/main.n#L61-L85) usé zlib `78 01 73 04 00 00 42 00 42` en hexadecimal. Con ambos nombres libres se publicó `A`. Con destino libre y `PRI` en `.part`, el control y el ordinal 99 rechazaron la extracción con salida 1 sin modificar `PRI`. Un único EIO en la primera consulta del temporal dio salida 0 y `bytes=1 crc32=3554254475`. La consulta siguiente encontró los tres bytes, se abrió con truncado, se añadió `A` y el renombrado ordinario publicó ese byte sin dejar `.part`. El fallo precede a la publicación.

En cambio, para [#88](https://github.com/Hackerprod/Nexo/issues/88) llamé directamente a `fs.Rename` con origen `SRC` y destino `PRI`. Sin inyección y con ordinal 99 obtuve −9203 y ambos archivos intactos. EIO al consultar el destino dentro de [`Move`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L162-L165) produjo éxito, destino `SRC` y desaparición del origen. La incidencia documenta también el caso del origen. C y D deben cubrir ambos puntos.

### Criterios para admitir el cambio

- G debe rechazar un archivo ordinario, incluso vacío, o un directorio en cualquiera de los dos nombres y propagar cualquier EIO en las consultas explícitas. Sin apertura satisfactoria no hay autorización para borrar. Tras adquirir el escritor, comprobar cada `Write`, incluido el último prefijo, el `End` del códec, `Finish` del archivo, tamaño escrito y nueva consulta de destino. Ante error soltar el dueño antes de intentar borrar solo el temporal propio. Conservar el [control de escritura parcial y del cierre real](validacion-propuesta-migracion.md#es-real-cierres-simulados-y-decisión-sobre-el-escritor), además de la inyección que omite la llamada. Probar también un flujo válido sin salida.
- Guardar el primer entero y [`app.Report`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/app.n#L10-L16) antes de otro fallo. En mi sonda `fs.Size(out)` falló con −9201 y conservé `app.Report(e)` antes de llamar a `fs.Delete(other)` sobre otra ruta ausente. El texto guardado identifica `out`. Una nueva llamada a `app.Report(e)` identifica `other` con el mismo entero, como explica [`ReportOf`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L1247-L1255). Comprobar el código de extracción por separado del texto y del estado del proceso. `app.Fail` produce −1 y solo cabe para presentar el texto ya capturado en `Main`.
- Las consultas explícitas abordan el error observado con nombres ordinarios en [directorio propio sin otros escritores](../examples/consumer/README.md). Sigue abierta la limitación de las consultas internas de `Move`. Ni la comprobación de tamaño ni la existencia del escritor prueban exclusión atómica. Documentar las condiciones del directorio y probar por separado el enlace colgante en destino y temporal, conservando la identidad de las entradas. Si se daña una entrada ajena en el ámbito admitido, bloquear la adopción según el §4. No atribuir al cierre persistencia física ni a esta guarda protección en directorios no controlados.
- Los 33 controles de archivos originales y las inyecciones nuevas se exigen al producto que se adopte, con ordinales efectivos y controles inalcanzables diferenciados. Mantener 425 resultados del trabajador y, en la lectura dinámica zlib de P, verificar las 19 aperturas y una copia de 1024 bytes en O y K, 19 y cero en V, dos y cero en W. En W y G exigir una apertura del temporal del ejemplo. Si falla W, la contingencia con vistas requiere sus propios pares y comprobación de propiedad, incluso al fallar el primer cierre.

## Comparación y condiciones para C y D

1. **Preservar el clásico.** Por cada una de las nueve tareas intercalar las ocho combinaciones de O o K, clásico L o recuperable R y ambos compiladores. Comprobé la fórmula del §5 del apéndice para las nueve tareas. En las 16 rondas útiles de cada serie cada valor de `h` aparece dos veces por sentido. Cada pareja de rondas invierte la lista completa. También al rotar cuatro o cinco variantes del producto hay ocho órdenes en cada sentido por contraste, aunque las cinco posiciones del ejemplo no tienen igual frecuencia. Publicar las posiciones y las dos mitades. [El intercalado de repeticiones](https://github.com/google/benchmark/blob/v1.9.4/docs/random_interleaving.md) ayuda a controlar la deriva, sin garantizar independencia.
2. **Decidir sin elegir denominador.** Exigir en ambos compiladores K.R/K.L, K.R/O.L, K.L/O.L y K.R/O.R, además de nuevo/anterior de K en cada familia. Conservar aparte los controles contemporáneos de O. Una pérdida demostrada del clásico impide cerrar incluso por debajo del 10 %. En cada revisor, **mediana superior a 11/10 para el mismo par y tarea en las dos series implica FAIL**. No compensar un exceso con otra tarea o con E/S. Repetir siempre las nueve tareas y perfilar como mínimo las tres de los cuatro bloqueos. Detener la adopción si fracasan. El intervalo del 4.º al 13.º cociente informa sobre incertidumbre. Si incluye 1 no acredita ganancia y si alcanza 1,10 deja abierta esa pérdida.
3. **Separar cambios.** En 07ac8865 evaluar O, K, V y W en las 78 claves generales y 16 sumideros y añadir G en los tres ejemplos. Comparar cada variante posterior con cada anterior. Las 12 claves de RAM se evalúan por memoria. No omitir las escalas 8 y 128 MiB ni las diez subidas históricas de 2 a 6 KiB en Fast. Conservar `wait4` y controles por hijo, mapas, pila y capacidades. Repetir cada clave pertinente ante alerta de tiempo o cualquier aumento de mediana de RSS. Una pérdida reproducible, crecimiento interno o aumento inexplicado bloquean el cierre.
4. **Mantener los contratos.** Conservar la matriz completa del [§3 del apéndice](propuesta-correccion-constructores.md#3-validación-del-núcleo-y-de-los-consumidores) en ambos compiladores. Comparar por nombre las 119 funciones anteriores, las siete posibles bajas y cualquier alta. Mantener los 29 elementos públicos, cuatro avances y siete inicializadores sin reserva, los contratos de los constructores y las rutas hasta `TryReserve`. Verificar que los tres bloqueos antiguos quedan obsoletos y regenerarlos con `nexo lock`. No rebajar las 36.532 operaciones de lectura, 4.026 de escritura, cruces, límites, errores, semillas, 145 discrepancias explicadas, casos IDAT ni controles independientes de D. Distinguir los límites públicos de 64 y 256 MiB de los 512 MiB por sentido del trabajador.
5. **Auditoría independiente.** Conservar los datos y decisiones históricos por SHA y los instrumentos intactos. Congelar por separado cada candidato, plantilla, selección, binario, cliente y mecanismo de verificación antes de medir. Los nuevos verificadores deben rechazar cambios reencadenados de identidad, orden, referencia, recuperación, E/S y diagnóstico, además de las alteraciones históricas. Mantener separados los datos de C y D. Si D carece de comparación sobre las fuentes iniciales, debe obtenerla antes de validar los cambios. Para una campaña cerrada basta la auditoría del corte.

### Ventana de medida

La [serie original](../bench/migration/results-c/events.jsonl) duró 1341,029 s y su réplica 271,768 s. La cuota local coincide con la original en cuatro CPU y 16 GiB. Usar una sola CPU lógica por ventana exclusiva. Con los 250 ms mínimos por lote, dos calentamientos y 16 rondas, las dos series de constructores requieren `9 × 8 × 18 × 2 = 2592` lotes y el resto `(94 × 4 + 3 × 5) × 18 = 7038` antes de repetir alertas. El mínimo conjunto es 40 min 7,5 s.

Para estimar la ventana sumé los `ns` de la serie inicial con factor dos en construcción por cada una de las dos series previstas, factor 2,5 en los tres ejemplos y dos en el resto. Si se mantuviera esa distribución, resultarían unos 652 s y 2209 s de intervalos acumulados. Solo las doce claves RAM ya consumieron 318,89 s en la serie inicial de C. La previsión de 34–38 min para el producto queda justa al incluir lanzamiento y controles. Con la sobrecarga media observada conviene reservar unos **39–40 min para producto y 13–14 min para construcción**, más las réplicas. La hora ampliable por revisor del apéndice es razonable. Cada alerta general añade 72 lotes y cada ejemplo 90, con posible coste mayor en RAM. Reservar aparte unos 27 min para la comparación propia de D si sigue pendiente y ventanas separadas para preparación, presión, perfiles y auditoría. Estas proyecciones reutilizan las muestras publicadas. No se han tomado tiempos nuevos.

Solo un PASS de D sobre el producto final exacto y sus consumidores permite integrar.
