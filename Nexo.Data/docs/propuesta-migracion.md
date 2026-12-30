# Nexo.Data 0.1.0 · propuesta de migración a 07ac8865

**Decisión propuesta.** Mantener `data` 0.1.0, su [manifiesto](../nexo.toml), la [API](../data.n) y el contrato del [diseño aprobado](propuesta.md). Medir primero el efecto de cambiar de compilador sobre las fuentes intactas. Después evaluar por separado la validación sin copia de UTF-8, la escritura por fragmentos con un descriptor y la entrega de errores entre tareas. Las dos últimas afectan a consumidores. La biblioteca seguirá siendo Nexo puro, con entrada y salida en memoria, sin FFI ni nuevas dependencias.

La referencia del paquete es `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. El árbol Git de `Nexo.Data`, `cb92ce787561a6ccf45d95bda7c4d96c670fcbd1`, coincide con el del [dictamen de 0.1.0](validacion-implementacion.md) en `167beb8cd01726566340a6b202b130eadd5a0d49`. Siguen vigentes sus [pruebas](pruebas.md), [datos de rendimiento](rendimiento.md) y [muestras](../bench/results/). Todos los ensayos grandes de esta propuesta son **sintéticos**. Sigue faltando el ZIP de la aplicación privada. El lote mixto reproduce el trabajo de ingesta y consulta de una aplicación concreta. No permite extrapolar latencia de un servidor HTTP.

## 1. Cómo separar los efectos

| Comparación | Variante inicial | Variante de contraste | Pregunta que contesta |
|---|---|---|---|
| Compilador | Fuentes originales con [4badaa41](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador) | Las mismas fuentes con [07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador) | ¿Qué cambia al recompilar, incluida la biblioteca estándar enlazada? |
| Implementación | Fuentes originales de nuevo con 07ac8865 | Candidato con 07ac8865 | ¿Qué aportan los cambios de Data, de su ejemplo y del banco? |
| Atribución | Misma revisión de Data y mismo compilador | Una sola sustitución cada vez sobre copias temporales | ¿Se evitó una copia o una apertura? ¿Se conservó el diagnóstico? |

1. B revisará esta propuesta en su SHA exacto. C preparará el banco de comparación fuera de las fuentes medidas. Publicará **antes de adaptar** la primera comparación con las huellas, órdenes, salidas, incidencias y muestras brutas, y esperará confirmación del corte. Si alguna fuente no compila, conservará el diagnóstico original. Una adaptación mínima se medirá aparte, nunca como par de fuentes idénticas.
2. Con el corte confirmado, C probará las sustituciones en copias. Sobre el mismo compilador repetirá los controles con la versión elegida y una base contemporánea. Conservará también los intentos desfavorables. Si coinciden dos variantes byte por byte, identificar la misma evidencia y explicar por qué no hay efecto de código que medir.
3. D usará extracciones, compilaciones, mediciones y oráculos propios para las dos comparaciones de Nexo y comprobará los resultados externos por huella. Exigirá una réplica de los controles pertinentes cuando cambien el aparato de medida, sus dependencias, el entorno o la comparabilidad. Separar los resultados de C y D. Cada dictamen y nueva verificación identificará el SHA examinado. La migración queda pendiente hasta el PASS de D.

**Identidad del compilador.** Ambos binarios dicen 0.9.0. En esta máquina los SHA-256 fueron `42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0` y `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d`, respectivamente. Identificar cada reconstrucción con su propio SHA-256 y el del árbol de origen. Usar procesos separados, activar primero el entorno Python y después seleccionar explícitamente el compilador. Un segundo entorno virtual puede restaurar el `PATH` anterior. La variable que señala las fuentes de Nexo por sí sola no acredita el binario activo. Verificar también qué ejecuta Python cuando invoca `nexo`.

```sh
command -v nexo
python3 -B -c 'import shutil,sys; print(sys.executable, shutil.which("nexo"))'
sha256sum "$(command -v nexo)"
git -C "$FUENTES_COMPILADOR" rev-parse HEAD
git -C "$FUENTES_COMPILADOR" status --porcelain
nexo --version
# En 07ac8865 exigir la revisión completa y dirty=false.
nexo version --json
```

Mantener el mismo compilador de C, opciones, CPU, bibliotecas, árbol de trabajo relativo y política de caché. Usar `nexo build --no-hot` sin optimizaciones exclusivas de una variante. Preferir las mismas rutas relativas en ambas. El nuevo [`--map-path`](https://github.com/Hackerprod/Nexo/commit/f23ac17) permite auditar aparte la reproducibilidad desde rutas distintas. Evitar comparar el SHA de ejecutables construidos con rutas absolutas distintas como si identificara cambios de fuente.

## 2. Qué aportan los referentes

Consulté las fuentes primarias el 30 de diciembre de 2026. Las versiones que se ejecutarán como comparadores son las de [requirements.txt](../bench/requirements.txt).

| Documentación | Decisión y límite que se comprobará |
|---|---|
| Polars, [optimizaciones del plan](https://github.com/pola-rs/polars/blob/main/docs/source/user-guide/lazy/optimizations.md) y [`scan_csv`](https://github.com/pola-rs/polars/blob/main/py-polars/src/polars/io/csv/functions.py#L559) | Resolver filtros y columnas antes de leer. Medir la reducción de materialización y contrastar `Select` con la selección temprana. Conservar los planes físicos del comparador, que puede leer menos columnas. |
| DuckDB 2.0, [errores de CSV](https://github.com/duckdb/duckdb-web/blob/97f371fe6835efdd22d58b182de65fc694fd53ce/docs/2.0/data/csv/reading_faulty_csv_files.md) y [preservación de orden](https://github.com/duckdb/duckdb-web/blob/97f371fe6835efdd22d58b182de65fc694fd53ce/docs/2.0/sql/dialect/order_preservation.md) | Una proyección puede evitar el error de conversión de una edad omitida. Data debe detectarlo aun en una fila filtrada. `GROUP BY` no garantiza orden y `ORDER BY` puede ser inestable. Hacer explícito el ordinal en el oráculo de empates y ordenar los grupos por todos los criterios. |
| Apache Arrow, [representación columnar](https://arrow.apache.org/docs/format/Columnar.html) y [CSV incremental](https://arrow.apache.org/docs/python/csv.html) | Separar validez, desplazamientos y carga útil. Probar las filas 7, 8 y 9 con nulo y texto vacío. El lector incremental de Arrow usa un hilo y fija la inferencia tras el primer bloque. Configurar tipos explícitos y comprobar un valor incorrecto en el último. Data no ofrece intercambio binario Arrow. |
| Rust csv, [`read_byte_record`](https://docs.rs/csv/latest/csv/struct.Reader.html#method.read_byte_record) y [`flush`](https://docs.rs/csv/latest/csv/struct.Writer.html#method.flush) | Reutilizar los bytes de entrada y comprobar explícitamente la terminación de la salida. La vista de entrada expira al volver a leer. El bloque entregado por Data sigue siendo propio. Comprobarlo sobrescribiendo la entrada. La salida de Nexo exige distinguir `Writer.Finish` de `console.Flush`. |

## 3. Cambios de Nexo y decisiones por ruta

La [comparación de revisiones](https://github.com/Hackerprod/Nexo/compare/4badaa41d921902731fe644de9a8f8d27aefe680...07ac8865adada732f82f264d90a5fce9d33709a0) y la [guía de destino](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md) permiten separar las API nuevas de las facilidades que ya existían. El cambio abarca [primitivas de texto, listas, E/S y reloj](https://github.com/Hackerprod/Nexo/commit/91680c2), [errores, costes y locks](https://github.com/Hackerprod/Nexo/commit/d8a06ce), [visibilidad](https://github.com/Hackerprod/Nexo/commit/94756ab) y [cierres, consola y reservas de lectura](https://github.com/Hackerprod/Nexo/commit/6460d5a). No cambiaron `std.map`, `std.table`, `std.task`, `std.parse` ni las fuentes de transacciones. La generación de código para [bucles](https://github.com/Hackerprod/Nexo/commit/a030a04), [valores grandes](https://github.com/Hackerprod/Nexo/commit/792ee47), [constantes](https://github.com/Hackerprod/Nexo/commit/445a0c2) y [lecturas de texto](https://github.com/Hackerprod/Nexo/commit/614a186) sí puede afectar a fuentes idénticas. Inspeccionar el C generado fuera de la medición si hay diferencias repetibles.

### Lectura, conversión y texto

- [`Machine.Feed`, `Cursor.Scan` y `Decode`](../engine/csv.n) conservan el residuo entre fragmentos y hoy crean un `String` por registro y otros al localizar un error. Probar [`text.CheckUtf8`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/text.n#L4-L46) ([#59](https://github.com/Hackerprod/Nexo/issues/59)) sobre la vista de **un registro cerrado**. En la ruta común sin escapes, con enteros ya reconocidos y texto, usar rangos y `Bytes.Append` para las columnas conservadas. El filtro textual puede comparar con `String.ByteAt`. Para las rutas que necesiten el registro entero como texto, conservar la conversión única si cuesta menos. Evitar dos validaciones siempre y evitar convertir por separado cada celda descartada.
- Si falla UTF-8, `NotUtf8.At` localiza el inicio del escalar respecto de la vista. Buscar el rango afectado y usar `CellError` con el inicio original del campo, incluida la comilla de apertura y su línea inicial. Un carácter incompleto en un fragmento aún abierto puede completarse. En el registro cerrado, también `Unfinished=true` implica `InvalidUtf8`. Mantener la precedencia de cuota, estructura, UTF-8, cabecera o ancho y luego valores de izquierda a derecha. Ejemplo con dos textos sin cabecera y bytes `61 2c 22 78 c3 22 0a`. El escalar empieza en 4 y el error de Data marca byte **2**, línea 1, registro 1 y columna 2, con cualquier partición. Confirmé ese resultado con los ocho cortes en dos al proyectar solo la primera columna, en ambos compiladores y modos de ejecución.
- Mantener el autómata, `PartialBom`, el CR pendiente, las comillas dobles y la acumulación provisional de hasta 18 cifras. `WrappingMul` y `WrappingAdd` solo valen con la cota demostrada de 10¹⁸−1. Confirmar signo, fin, nulidad y ancho antes del valor. Para dudas y campos partidos o citados conservar [`text.NumberAt`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/text.n) con `End` exacto y [`parse.I64` y `parse.F64`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/parse.n). La sintaxis de exponentes que ahora admite el compilador para literales no modifica el dialecto del lector.
- En [el plan](../engine/plan.n), conservar `Compact()` para nombres, literales y token guardados. Un corte de más de 23 bytes puede retener el texto entero en binario ([#44](https://github.com/Hackerprod/Nexo/issues/44)). Probar cortes de 23 y 24 bytes de un texto grande. Resolver índices una vez. El recorrido de duplicados es cuadrático en las columnas, acotadas a 1.024. Solo cambiarlo por un mapa si mejora el caso ancho sin alterar la primera causa de error ni los costes del caso habitual.
- [`TextBytes`](../data.n) conserva `from(self)` y `Text` entrega texto propio. En [`Column.Matches`](../engine/table.n), [`ReadKey`](../engine/groups.n) y el [codificador](../engine/writer.n), revisar las conversiones `ToText().Or("")` de vistas validadas. Comparar o emitir directamente por bytes donde aporte una copia menos. Los textos de clave retenidos necesitan dueño. Nunca usar el valor vacío para ocultar bytes externos inválidos. Mantener `text.General(x, 17)`, la decisión de citar tras formatear y el cálculo de límites antes del anexo.

### Tablas, mapas y orden

| Ruta | Qué se conserva y qué se probará |
|---|---|
| [`Block` y `Column`](../engine/table.n) | El esquema se decide al ejecutar. Validez por bits desde el menos significativo, texto contiguo y desplazamientos U32 comprobados con centinela final. [`Table<T, layout: Soa>`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/table.n) exige filas `Copy` de tipo fijo. Solo tiene sentido un control sobre una proyección de dos I64 o `Stats`, comparando `Aos`, `Soa` y la lista actual. Nunca materializar una fila dinámica por registro por adoptar `Table`. |
| [`Reducer`](../engine/groups.n) | Conservar índice en `Map<I64,I64>`, nulo aparte, `Map<List<Key>,I64>` para claves mixtas y lista de estados en orden de aparición. `Get` copia un índice. Crear un estado tras comprobar ambas cuotas. `Map.EditOr` inserta antes de ejecutar la acción, por lo que no sustituye directamente esta secuencia. Comparar claves repetidas largas y claves únicas, incluida la primera clave nula. Revalidar la reserva limitada a `min(256,MaxGroups,MaxGroupBytes/105)` si la primera inserción entera tiene índice cero. |
| [`Combine` en C2 paralelo](../bench/main.n) | Aquí se copian seis I64 al hacer `Get` y después se vuelve a buscar con `Set`. Probar [`Edit` o `EditOr`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L1088-L1115) sin duplicar el primer subtotal ni inicializar mal mínimos y máximos. Mantener `Visit` y el orden final explícito. La combinación es segura para estas entradas por la cota 6.400.000 × 100.000.000. El contrato general de `Groups.Add` exige sumar en orden y detectar cada desbordamiento intermedio. |
| [`Ranker`](../engine/sort.n) | Conservar copia de enteros por bloques solo con validez alineada y ambas cuotas suficientes. Mantener el camino por fila ante la primera duda. Contrastar `IntegerPass` y sus pares de 16 bytes con [`SortBy` estable](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L883-L923) sobre índices con clave capturada por vista. Contar también claves temporales, permutaciones y copias. La mezcla de índices admite claves mixtas sin construir texto por comparación. `Some(k)` conserva un montículo con ordinal global y bytes propios. No hay sustituto en `std` que asegure sus cotas ordenando todos los datos. |
| Reservas de capacidad | [`List.TryReserve`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L717-L727) pide elementos **adicionales**. Probarlo para reservas auxiliares conocidas, por ejemplo en `Ids`, propagando el error de recurso en el consumidor si procede. En el paquete, no convertir `-9901` en un falso exceso de cuota o en `Overflow`. Una reserva local exitosa tampoco protege los `Push`, copias y ordenaciones posteriores. [Nexo#84](https://github.com/Hackerprod/Nexo/issues/84) documenta la ausencia de `Map.TryReserve`. Mantener la política de límites lógicos de 0.1.0 y no prometer recuperación general ante agotamiento físico. |

El módulo [`engine`](../engine.n) ya está oculto por `mod engine`. [`pub(package)`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L577-L590) permite expresar el alcance de los auxiliares compartidos. Probarlo si hace falta precisar la frontera. Mantenerla privada y comprobar los consumidores externos antes de cambiar declaraciones. Evitar ampliar `with` o alterar nombres, parámetros, variantes, visibilidad y modos de préstamo. El compilador infiere costes más precisos en ciertas instancias genéricas. [#83](https://github.com/Hackerprod/Nexo/issues/83) aún desaconseja sustituir un `match` por `OrErr` a ciegas.

### E/S, concurrencia y medición

- [Ejemplo de ventas](../examples/consumer/main.n). Conservar `fs.OpenRead` y `console.ReadBytes` con un búfer reutilizado de 65.536 bytes ([#58](https://github.com/Hackerprod/Nexo/issues/58)). Agotar los sufijos tras cada `Feed`, también en lecturas cortas. Verificar `Capacity()` antes y después de las lecturas, incluida la reserva previa en el intérprete ([#82](https://github.com/Hackerprod/Nexo/issues/82)). Sustituir en prueba `console.Print(result.ToText()?)` por [`console.WriteBytes` y `Flush`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/console.n) sobre los mismos bytes. Conservar la publicación del informe solo al concluir con éxito. Documentar la retención de la salida completa del ejemplo y la cuota por llamada de `EncodeCsv`.
- [`Write`, `Ids` y `Products`](../bench/main.n). Probar [`fs.OpenWrite`, `edit writer.Write` y `move writer.Finish`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L223-L244) en lugar de reaperturas ([#60](https://github.com/Hackerprod/Nexo/issues/60)). Abrir cuando se vaya a emitir el primer fragmento, o al confirmar una salida vacía que deba truncarse. Una apertura, 781 bloques de 65.536 bytes y 16.384 bytes finales en C3 grande. Incluir toda apertura, escritura y cierre en el reloj. Confirmar con trazas fuera de él. Si solo hay una escritura como en C1, `fs.WriteBytes` ya comprueba el cierre en destino. Mantener el primer error de operación, comprobar `Finish` en éxito y dejar liberar el descriptor en salidas tempranas. Un error tardío puede dejar un prefijo en disco. `Finish` no ofrece atomicidad ni persistencia física.
- [`Parallel`, `One`, `Failure` y `Report`](../bench/main.n). Conservar la ventana de cuatro tareas [migrables](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/task.n), consumo por ordinal y archivo propio por lector. `RemoveAt(0)` mueve a lo sumo tres posiciones. Esperar a todos los archivos con `task.All` cambiaría la retención y el momento de parar. [`cli.Exit`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/cli.n#L59-L80) ya distingue errores ([#63](https://github.com/Hackerprod/Nexo/issues/63)), aunque conserva los últimos 256 mensajes. Probar conversión a `cli.Exit` al fallar cada tarea, formando el mensaje con ruta, `data.Error` o código de E/S propio. Nunca depender del último detalle global del sistema. Si la simplificación pierde contexto, altera el código o no mejora el resultado, conservar `Failure` por valor y actualizar el comentario histórico.
- [Aplicación mixta](../bench/adapter.n.in). Preservar `Keep`, `Layout`, el recuento de hechos, la correspondencia de errores, los índices, JSONL y las consultas. No retirar las conversiones de texto exigidas por el almacén del consumidor sin una prueba de propiedad y coste. El [medidor original](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/medir.py) y el pseudoterminal se conservan. Para investigar el retardo de `ready` ([#61](https://github.com/Hackerprod/Nexo/issues/61)), probar `console.Flush` en una sonda separada por tubería y FIFO. No insertar un vaciado en un solo competidor ni atribuir al lector el tiempo del terminal, del JSON o de atender consultas.
- [Relojes](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/time.n). `time.Ticks` mide duración, `CpuTicks` suma CPU del proceso y de todos sus hilos. Contrastar la segunda en una sonda nueva con CPU de `wait4`. Separar ambos intervalos, incluyendo el arranque en el segundo. Mantener la interfaz y los campos existentes del banco y los medidores comunes de la primera comparación.

## 4. Sondas de diseño ya realizadas

Sobre copias temporales de la referencia, sin modificar el producto ni ejecutar las campañas históricas, observé lo siguiente. Son comprobaciones preliminares que B, C y D pueden reproducir. No sustituyen la comparación formal.

| Sonda | Observación |
|---|---|
| `check`, `fmt . --check`, `doc --json`, `check --costs --json` y `check --trust --json` de raíz, ejemplo y banco, más ambos `lock --check` | Pasan con ambos compiladores. En la raíz el SHA-256 de `doc --json` fue `f6f051aafcc0d85db6ed5fa23b63f35763b476bdd6ad959e2dc5cc556e19ad25` y el de costes `4c4226229561a4b33797238c1f49acf368b4e5635d3f2d563020ea38dfcb53c3`, idénticos entre versiones. 11 estructuras, 4 enumeraciones, 34 campos públicos, 49 variantes, 6 funciones libres y 17 métodos. Costes de 124, 7 y 20 funciones de raíz, ejemplo y banco. En confianza, 17 primitivas de raíz. En ejemplo y banco se añade `std.fs.RawFinish` y se pasa de 32 a 33 y de 50 a 51. |
| Pruebas y controles históricos | En destino pasaron 21 pruebas y una de documentación, la verificación de los pilotos y de los perfiles grandes, las dos verificaciones de perfiles con `--check` y 48 alteraciones rechazadas. Para `profile_csv.py` hubo que hacer accesible el historial Git desde la extracción. |
| Consumidor externo de destino | `data.engine.Closed()` y `b.block.Rows` fallaron con NX-E1308. Usar `b` tras `Drop(move b)` dio NX-E0202. Devolver `b.TextBytes(0,0)` desde un parámetro `b: move data.Batch` dio NX-E1318. Pedir `data` 0.1.1 dio NX-E1311. En copias, alterar la suma de comprobación hizo fallar `lock --check` y usar `[package]` en lugar de `[[package]]` dio NX-E0002. |
| `run --no-hot` y `build --no-hot` | En ambos compiladores, `parse.F64` seguido de `text.General(x,17)` y nueva lectura conservó `math.Bits` para `-0.0`, `5e-324`, `2.2250738585072014e-308`, `0.1`, `1.0000000000000002` y `1.7976931348623157e308`. Funcionaron `Table<Row,layout: Soa>` de dos I64 y la actualización de una clave existente. `EditOr` con suma y `SortBy` en descenso por vista pasaron `check --costs` y ejecución interpretada en ambos, y binario en destino. Los índices 0,1,2,3 con claves 3,1,3,2 dieron 0,2,3,1. |
| Dos `cli.Exit` de códigos 3 y 5, consultados con `cli.Status` tras crear ambos | Antes se obtuvo 5 y 5, ahora 3 y 5 en ambos modos. En una sonda de cuatro tareas, al devolver el resultado de la primera se vio salir el binario antiguo con el mensaje de la segunda. La nueva ejecución dio el de la primera. Repetir carreras deterministas en la prueba completa. |

**Texto y E/S reproducibles en 07ac8865.** Guardar esta sonda independiente como `bytes.n` en un temporal. El archivo y stdout deben contener los ocho primeros bytes, incluido NUL. La comprobación de costes de `Validate` certificó `no_alloc`. En la base antigua falta `text.NotUtf8` (NX-E0101). En destino prometer `no_block` en una función que llama a `console.WriteBytes` produjo NX-E0413.

```text
use std.fs;
use std.console;
use std.text;
use std.cli;

fn Validate(b: view Slice<U8>) -> Result<(), text.NotUtf8> with no_alloc, no_block, no_io, no_suspend {
    return text.CheckUtf8(b);
}

fn Main() -> Result<(), I64> {
    let b: Bytes = [97,195,169,0,240,144,128,128,255];
    AssertEq(Validate(b[0..<8]).IsOk(), true);
    AssertEq(Validate(b[0..<7]), Err(text.NotUtf8(4,true)));
    AssertEq(Validate(b), Err(text.NotUtf8(8,false)));
    AssertEq(Validate(b[2..<3]), Err(text.NotUtf8(0,false)));
    var f = fs.OpenWrite(cli.Require(0)?)?;
    edit f.Write(b[0..<1])?;
    edit f.Write(b[1..<8])?;
    move f.Finish()?;
    console.WriteBytes(b[0..<8])?;
    console.Flush()?;
    return Ok(());
}
```

```sh
nexo check --costs bytes.n
nexo build --no-hot bytes.n -o bytes
nexo run --no-hot bytes.n "$PWD/out" > console.bin
cmp out console.bin
./bytes "$PWD/out" > console.bin
cmp out console.bin
# Cada inyección debe fallar con estado 1 y stdout vacío.
strace -f -qq -yy -e trace=write,close,openat -e inject=write:error=EIO:when=2 \
  -P "$PWD/out" -o write.log ./bytes "$PWD/out" > console.bin
strace -f -qq -yy -e trace=write,close,openat -e inject=close:error=EIO:when=1 \
  -P "$PWD/out" -o close.log ./bytes "$PWD/out" > console.bin
```

Tanto en el intérprete como en el binario, al inyectar EIO en la segunda escritura quedó un byte y al inyectarlo en el cierre quedaron ocho. Se comunicó `-9299` en ambos casos. `/dev/full` devolvió `-9207`. Redirigir stdout a una tubería cuyo extremo de lectura se cerró antes de lanzar el programa devolvió `-9002` y estado 1. Verificar el fallo en `WriteBytes` **o** `Flush` según el búfer. [#79](https://github.com/Hackerprod/Nexo/issues/79), [#80](https://github.com/Hackerprod/Nexo/issues/80) y [#81](https://github.com/Hackerprod/Nexo/issues/81) dan el contexto.

**Reserva fallida.** En Linux x86-64, con `nexo build --no-hot --stack 2` y `ulimit -v 65536` solo en el proceso ejecutado, `Map<I64,I64>` con 7 → 42 conservó valor y longitud tras `Reserve(1)`. `Reserve(16777216)` terminó con 101 y «fallo: no queda memoria». `TryReserve` sobre ese mapa dio NX-E1402 en compilación. Con la misma configuración, `List<I64>` inicializada con 42 devolvió `Ok(())` y `Err(-9901)` respectivamente sin cambiar el dato ni abortar. La [reproducción completa](https://github.com/Hackerprod/Nexo/issues/84) incluye el control positivo. Sin reducir la pila, la creación del proceso de trabajo fallaba antes de llegar a la reserva. Esta sonda de rechazo queda fuera de las cuotas de RSS del banco.

## 5. Pruebas exigidas y conservación del histórico

Seguir [la guía de pruebas](pruebas.md) en copias limpias con `NEXO_DATA_WORK`, `NEXO_DATA_RESULTS`, temporales y salidas privados y distintos de los originales. Ejecutar Python sin `-O`. Guardar revisión de producto y scripts, hashes de cada fichero, comandos efectivos, códigos, salida y errores. El siguiente conjunto mínimo de órdenes se aplica al original con cada compilador y al candidato con el de destino. Se ejecuta desde el paquete después de preparar los directorios.

```sh
set -eu
mkdir -p "$NEXO_DATA_WORK" "$NEXO_DATA_RESULTS"
for p in . examples/consumer bench
do
  (cd "$p" && nexo check && nexo check --trust --json && nexo check --costs --json && nexo doc --json)
done
nexo fmt . --check
nexo test --json
nexo test --doc --json
(cd examples/consumer && nexo lock --check)
(cd bench && nexo lock --check)
nexo run --no-hot examples/consumer
nexo build --no-hot examples/consumer -o "$NEXO_DATA_WORK/consumer"
"$NEXO_DATA_WORK/consumer"
nexo build --no-hot bench -o "$NEXO_DATA_WORK/data-bench"
python3 -B bench/baseline.py
python3 -B tests/sources.py
python3 -B tests/parallel_errors.py --binary "$NEXO_DATA_WORK/data-bench"
python3 -B tests/differential.py --seed 6400000
python3 -B tests/resources.py
python3 -B tests/reserve.py
```

Reservar la ventana de medición para los scripts que toman tiempos o RSS. `baseline.py` regenera solo los pilotos en el espacio privado. En los consumidores locales, si cambia la huella de la dependencia, demostrar el rechazo del lock antiguo antes de regenerar ambos en el candidato con `nexo lock`. Conservar versión, ruta relativa y dependencia exacta. Verificar también el adaptador generado y su `TestDataOffsets`. Comparar los documentos públicos de forma estructural, ignorando únicamente ubicaciones y redacción, incluidos modos, `from`, variantes, campos privados, atributos, contratos y valores predeterminados. La política de confianza exige auditar el inventario de módulos y símbolos por proyecto y justificar cada diferencia de `std`. Cero `unsafe mod`, enlaces externos o dependencias de producción añadidos por el paquete. Repetir los negativos del §4.

**Archivo histórico.** No reescribir los JSON ni adaptar su verificador a las nuevas fuentes. [`verify_results.py`](../bench/verify_results.py) contrasta el inventario con archivos locales y la revisión antigua. [`profile_csv.py`](../tests/profile_csv.py) consulta los commits `8def01c` y `1dab808`. Publicar una orden compatible para exportar y verificar la instantánea original, y un verificador adicional para la migración. Esta secuencia se probó en un repositorio con ese historial y un directorio temporal nuevo, `$HIST`, creado antes de ejecutar las órdenes.

```sh
base=142e0be56c4ead06e9ec0c28fc455f3c37dfa58b
gitdir=$(git rev-parse --absolute-git-dir)
git archive "$base" -- Nexo.Data | tar -x -C "$HIST"
(
  cd "$HIST/Nexo.Data"
  export GIT_DIR="$gitdir" GIT_WORK_TREE="$HIST"
  unset NEXO_DATA_RESULTS
  python3 -B bench/verify_results.py --pilot
  python3 -B bench/verify_results.py
  python3 -B tests/verification.py
  python3 -B tests/profile_csv.py --check
  python3 -B tests/profile_mixed.py --check
)
```

Ejecutar la extracción desde la raíz del repositorio. Mantener [los 48 controles negativos](../tests/verification.py) y las [13 alteraciones independientes](validacion-implementacion.md#verificación-de-evidencias-y-pilotos). Verificar que el resumen histórico recalculado en una copia concuerda byte a byte con [el publicado](../bench/results/summary.json). En el verificador nuevo exigir el conjunto exacto de fuentes, insumos, motores y combinaciones, fechas, comandos y binarios de cada variante. Recalcular huellas, rendimientos, resúmenes y límites a partir de datos brutos. Rechazar claves duplicadas, no finitos, booleanos donde se esperan enteros, rutas o manifiestos intercambiados, omisiones, pares desordenados, repeticiones, resúmenes manipulados, salidas truncadas, controles de RSS inválidos y atribuciones a otro compilador. Probar cada rechazo sobre copias y registrar el control positivo.

### Contratos que ninguna variante puede perder

- **Interpretación y binario.** Conservar todas las pruebas actuales por nombre y resultado y el ejemplo ejecutable. El [oráculo tipado](../tests/differential.py) cubre al menos 2.073 casos compilados y 2.069 cortos interpretados, con todos los cortes, bytes unitarios, vacíos y particiones aleatorias. Conservar los casos y hashes de la base y añadir nuevos vectores separados. D contrastará también las familias de su [validación independiente](validacion-implementacion.md#pruebas-propias-adicionales), incluidas las 55.987 cadenas exhaustivas del alfabeto de seis bytes, otras 29.952 entradas léxicas, 36.350 conversiones y el consumidor externo de 257 filas y 50 bloques. En el consumidor contrastar las 298 salidas en los dos modos. Repetir además las [pruebas del lector optimizado y el orden entero](validacion-implementacion.md#comprobación-funcional-y-de-recursos), con 5.100 entradas I64 de semilla 1568808, 308 salidas para once tamaños de bloque y 132 combinaciones de cuotas. Usar generadores propios reproducibles en las series adicionales.
- **CSV y precisión.** Verificar BOM, CRLF, NUL, comillas, separadores, nulos citados, campos no proyectados y UTF-8 partido, inválido o truncado. Comparar cada `Error` completo con prioridad y coordenadas, incluyendo nombre y límite. Fronteras de 18, 19 y 20 cifras, ±2⁵³, extremos de I64 y vecinos, 4.301 ceros, signo, exponente, subnormales y patrones F64 finitos con referencia independiente y comparación bit a bit tras escribir y releer. Cero con signo se conserva y ambos ceros empatan al ordenar. Rechazar no finitos. Exigir `InvalidValue` para `-9101` y `OutOfRange` para `-9102`.
- **Propiedad y límites.** Verificar todos los máximos de [§5 del contrato](propuesta.md#5-ejecución-errores-y-límites) debajo, en el borde, por encima y en empate, incluida expansión al escribir. Sobrescribir entrada, destruir lector, comprobar bloques entregados, `Consumed`, agotamiento reiterado y `InvalidState` tras fallo mutante. Validar esquema incluso con `Some(0)`. Con grupos vacíos, nulos, claves compuestas o casi únicas, contrastar orden y valores. `[9223372036854775807,1,-1]` falla al segundo sumando. Comparar orden completo con prefijos para 0, 1, 30, 100 y más que la entrada, con nulos, empates entre bloques, datos crecientes, decrecientes e iguales.
- **E/S real.** Conservar [memoria, disco y stdin](../tests/sources.py), entradas mayores que 65.536, lectura corta y EOF sin LF. Repetir las [128 comprobaciones por configuración](../tests/parallel_errors.py) con uno y cuatro trabajadores. Mantener 100 carreras de datos, 20 de ausencias, errores tardíos de valor y EOF, dos archivos ausentes, parada tras la primera lectura y EIO en la segunda. Verificar estado, stderr literal con la ruta correcta, stdout vacío y ausencia de salida si falló la entrada. D repetirá las 240 ejecuciones del fallo original y las 282 independientes de errores enfrentados, incluidas rutas Unicode y con espacios. Añadir salida vacía, truncado previo, fallo de apertura, EIO de escritura y cierre, disco lleno y tubería cerrada. Comprobar prefijo, cierre único, diagnóstico de la primera causa y ausencia de mensaje de éxito. Separar las trazas de las medidas.

### Memoria y coste de las copias

Mantener las [pruebas de capacidad](../tests/resources.py) y sus [cuotas originales](propuesta.md#memoria-retenida-bajo-fragmentación). Si se sustituye `ToText`, la instrumentación textual actual deja de encontrar sus puntos de inserción. Adaptar la sonda en el candidato, comprobar el número exacto de inserciones, contar rutas directas y alternativas y conservar el verificador anterior para la instantánea original. Un sitio eliminado exige demostrar cero ejecuciones o conversiones. No rellenar el contador con una constante. Contrastar valores y errores del binario normal y el instrumentado. Medir velocidad solo en el normal.

| Prueba | Puerta de aceptación |
|---|---|
| Campo ASCII de 64, 128, 256 y 512 KiB de uno en uno y nota de 1 MiB descartada | Para N bytes, examinados, residuo, validación y retenidos serán `N+1,N,N,N` y en el descarte `N+3,N+2,N+2,1`. Contar aparte las segundas pasadas efectivas y todas las materializaciones. Crecimiento máximo 2,1× por duplicación, a lo sumo `4+4·ceil(log₂(N+1))` ampliaciones y 64 temporales. Incluir listas, copias y conversiones. Auditar cada sitio del bucle frente a `--costs`. |
| 4.096 pares densos, unitarios sobrerreservados, de lector y dispersos | Medir después de cada `Add` y de `Seal`. Si L es tamaño lógico y C columnas, capacidad de valores y permutación `P ≤ 2L+4096+256C`. Al final `L=270336`, `P≤545280`. En ambos puntos finales, unitarios ≤ dos veces densos más 4.608 bytes. RSS de cada sonda <256 MiB. |
| `take=4`, 4.096 filas con sustituciones o descartes, cuatro primeros textos de 256 KiB | Para m candidatos con T bytes de texto vivo exigir `Ptext ≤ 2T+64m`. Desde la octava fila quedan cuatro bytes útiles y ≤264 de capacidad. Comprobar el orden inverso y los cuatro identificadores. En C4 instrumentar cada inserción y cada fila, nunca más de 100 candidatos en 6.400.000 filas. |
| Agrupación | Repetir la [sonda con y sin reserva](../tests/reserve.py) de 8.192 filas y 1, 256 y 8.192 claves. Conservar dos pasadas en sentido opuesto con calentamiento y cinco muestras por variante y pasada, y verificación de cada grupo. Para comparar tiempos tan breves añadir lotes de duración suficiente. Incluir sesgo, claves compuestas y nulas y cardinalidad límite. |

## 6. Nueva comparación pareada

**Insumos de solo lectura.** Usar los conjuntos de 6.400, 640.000 y 6.400.000 filas asociados a [los pilotos y campañas originales](../bench/results/), con CPython 3.12.14 y semilla 6400000. Recalcular por archivo filas, bytes y SHA-256, verificar la concatenación lexicográfica por formato contra [las constantes independientes](../bench/fixtures.py), el generador, el manifiesto y los resultados contra [el oráculo](../bench/oracle.py). Comprobar otra vez las huellas al cerrar la campaña. El archivo único grande de C2 mide 439.016.030 bytes y tiene SHA-256 `b5f9e78fe640c0ba794a24bdce301d7432d49d5c5cdf4f0ff96863ef9bdfd875`. Separar explícitamente rutas de entradas y salidas. No lanzar `bench/run.py` ni `csv_setup` sobre el original compartido, pues generan archivos. Reutilizar las rutinas de medida y contraste sobre las entradas ya verificadas.

**Fuentes de M.** [`adapt.py`](../bench/adapt.py) fija la procedencia en 4badaa41. Pasarle esa referencia de solo lectura también con el compilador nuevo. Separar `FUENTES_COMPILADOR` de la procedencia de [`otra.n` y `medir.py`](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones), que siguen bajo Apache-2.0. Exigir los SHA-256 íntegros de `CONTROL` y `METER`. En la primera comparación también deben coincidir el código de integración generado (`24966aa2a07a6d80005a281262cfda452282123cf2046a05833ec50fe3ef90d6`), su diferencia (`7d8a745f98eec4e1ace8da999b46a5412732927bdda85c76a2864f9965a17887`), manifiestos y fuentes de Data. Generar una vez en una estructura relativa fija y compilar con ambos. Registrar aparte los locks y binarios. No versionar una copia de la aplicación.

### Matriz mínima por comparación de Nexo

Cada fila se ejecuta para los dos lados del par. Usar procesos nuevos y pasadas completas de calentamiento por variante y celda. Guardarlas, aplicarles los controles de corrección y recursos y excluirlas solo del resumen de tiempos. Por celda formal tomar **seis pares medidos**, tres en cada orden, alternando AB, BA. D comienza en sentido contrario. Conservar las repeticiones por encima del mínimo histórico incluso en el archivo único y en M.

| Perfil y tamaño | Trabajo por variante y condiciones de salida |
|---|---|
| Pilotos de 6.400 | Controles funcionales de C1–C4, C2 paralelo y único, M original e integrado en ambos modos y configuraciones. En C contrastar también una vez los cinco motores a un hilo y los tres admitidos a cuatro para C2, comprobando versiones, planes y salidas. Reusar la comprobación externa si conserva entradas, ejecutables, dependencias y entorno. |
| C de 640.000 y 6.400.000 | C1, C2, C3, C4 a un trabajador y C2 a cuatro, 64 CSV abiertos de nuevo por caso. C2 único adicional a un trabajador en grande. Mantener 8.192 filas por bloque y verificar aparte C2 con 2.048 y los 30 primeros grupos. No compartir el escaneo. |
| M de 6.400.000 | Un trabajador y cuatro, en tubería y pseudoterminal. Comparar por separado el original y la integración al cambiar de compilador. En la segunda fase intercalar el mismo control original recompilado con 07ac8865 junto a ambas integraciones. Rotar su posición manteniendo el orden alterno de cada par. |

Para C grande, 439.020.125 bytes de entrada. Verificar **todos los bytes** de cada salida, fuera del reloj y por fragmentos. C1 son 126 bytes con suma de identificadores 20.480.003.200.000. C2 elige 781.511 filas y 20.000 productos, con 781.934 bytes en orden de suma, recuento y producto. C3 produce una permutación completa de 51.200.000 bytes con importe descendente e identificador ascendente. C4 da sus primeros 800 bytes tras leerlo todo. Registrar máximos de capacidad de entrada y contrastar la petición de 65.536 bytes con cada lectura. Ningún máximo de capacidad se deducirá del tamaño solicitado.

En M, exigir 64 CSV y 64 JSONL, con 3.200.000 registros de cada formato, 885.892.301 y 1.181.518.362 bytes, y 95.588 bytes de consultas. Verificar `Keep` por archivo, recuento de CSV sin doble lectura, 40 ausencias y los [siete controles de dominio](../bench/run.py). Antes de medir, la FIFO debe confirmar `ready` antes de enviar la primera consulta, 76 bytes en el control mínimo y plazo de 10 s. Para cada variante y configuración verificar por tubería completa fuera del reloj los 850.282 bytes, incluidos los 62 de `ready` y 1.200 respuestas. En cada muestra de `medir.py` conservar la fila original, exigir estado cero, 1.200 respuestas y prefijo SHA-256 `8934e28967ef9a4f`. Usar de esa fila total, CPU y GiB. Para medir carga hasta el primer LF y consultas hasta el último LF usar el [pseudoterminal crudo](../bench/launch.py), comprobar los 1.201 LF y todos los bytes por muestra y separar EOF de fin de proceso. Mantener stderr aparte.

**Comparadores externos.** Conservar las [15 series de referencia](rendimiento.md) con sus verificaciones. Mantener la comparación de bytes con los cinco motores en todas las escalas contrastando las nuevas salidas con cada oráculo y con las huellas históricas de cada motor intacto. Si ha cambiado una referencia o falta cobertura, repetir el control afectado con los mismos archivos. Hacer una calibración nueva intercalada en C2 y C3 grandes a un hilo con el candidato, Polars 2.2.0, DuckDB 2.0.1 y Arrow 27.0.0, rotando el arranque y con un calentamiento y al menos cinco muestras por motor. Puede intercalarse en los seis pares finales siempre que se respete el orden relativo de las variantes y se identifique cada ejecución una sola vez. Verificar además los bytes de pandas 2.2.3 en el piloto, NumPy 2.3.5, planes Polars y memoria de búfer, temporales y volcado de DuckDB. Toda comparación usa las mismas entradas válidas y salidas completas. D puede auditar la calibración sin volver a ejecutar motores ajenos intactos si confirma su comparabilidad. No calcular razones nuevas mezclando tiempos de días distintos.

### Recursos, incertidumbre y decisión

1. Medir en ventanas exclusivas por perfil, caso, tamaño y número de trabajadores. Registrar plataforma, CPU, afinidad, cuotas, disco libre, versiones, caché caliente y carga durante cada ventana. Usar Linux con 16 GiB y cuota de cuatro CPU, fijar la primera CPU disponible o las cuatro primeras y las variables de hilos de [`configured`](../bench/run.py). Ejecutar un motor a la vez. Plazo máximo 300 s por proceso grande. Guardar cada par antes de avanzar, reciclar salidas contrastadas y mantener el espacio del banco ≤8 GiB incluyendo datos activos. Conservar y etiquetar cada interrupción. Nunca repetir una serie concluida para mejorar su resultado.
2. Usar `python3 -I -S`, `pidfd_open` y una sola recogida con `wait4` por hijo en el lanzador ligero. Control de `/bin/true` antes y después por idéntica vía, también con `medir.py`. Cada control ≤24 MiB y diferencia absoluta ≤4 MiB. Si falla, guardar el intento, aislar la causa y repetir la serie inválida completa. Marcar cada RSS a ≤2 MiB por encima del mayor control y omitir cocientes afectados. No restar picos. Incluir cada ejecución válida en las cuotas absolutas, aun los calentamientos. C1, C2 en todas sus modalidades y C4 exigen RSS <256 MiB. C3 exige <1,5 GiB. En C1, C2 y C4 a un trabajador exigir crecimiento de máximos <64 MiB entre 640.000 y 6.400.000.
3. Publicar tiempos de operación, proceso, CPU, fases, RSS, filas/s, MiB/s y consultas/s por muestra, mediana, MAD y máximo, incluyendo dispersión por orden de ejecución. Para los microensayos adicionales usar lotes idénticos de al menos 100 ms calibrados fuera de la serie, con comprobación de salida y el mismo número de operaciones. Comparar C desde la planificación hasta el cierre. Solo las importaciones, configuración del entorno y verificación final quedan fuera.
4. Calcular por par la razón contraste/inicial para tiempos y RSS interpretable, y su mediana. Informar también diferencias absolutas. Con seis pares independientes de una distribución común sin deriva, el intervalo entre mínimo y máximo cubre la mediana poblacional con probabilidad al menos 96,875 % bajo el modelo continuo. Es muy ancho y no corrige comparaciones múltiples. Publicar los seis datos, separar AB de BA y C de D. Si el intervalo contiene la unidad, los órdenes discrepan o la dispersión domina, declarar el efecto incierto. Un resultado inconcluso no demuestra equivalencia. Con seis pares y probabilidad 0,8 de mejora en un par independiente, la probabilidad de observar las seis mejoras es solo 0,8⁶, aproximadamente el 26 %. No proclamar un ganador global. Para atribuir un efecto pequeño hará falta un contraste específico preregistrado de mayor potencia.
5. Mantener las **metas de ingeniería** por cociente de medianas a igualdad de hilos. C2 ≤2× y C3 ≤3× respecto del más rápido de Polars, DuckDB y Arrow a un hilo. En M, carga ≤1,5×, consultas ≤1,1× y memoria mediana ≤1,1× del control, tanto a uno como a cuatro. Publicar toda brecha, perfilar fuera del reloj y mostrar intentos y coste dominante. Ante retroceso repetible investigar lectura, validación, mapas, orden, escritura y aplicación por separado. Si proviene del compilador, aislarlo en Nexo mínimo y remitir la reproducción en inglés.
6. **Aceptar una sustitución** si mantiene todos los contratos y aporta una ganancia demostrada de corrección, simplicidad verificable, copias, E/S, capacidad o tiempo sin una regresión reproducible sin resolver. Comprobar las copias con contadores y aperturas con trazas incluso si el tiempo es incierto. Si la evidencia es insuficiente, mantener el camino existente con su justificación. Se exigen cero discrepancias de resultados, errores sin explicar, abortos en el uso admitido y violaciones de memoria. Cualquier puerta obligatoria fallida o pendiente impide el PASS. Registrar los límites de las conclusiones en la guía y enlazar la comparación de compiladores, las decisiones de implementación y la réplica independiente desde la documentación de destino.
