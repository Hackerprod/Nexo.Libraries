# Propuesta de migración de Nexo.Data a Nexo 66b077bf

**Corte A · propuesta prospectiva.** Fuente objetivo de Nexo fijada en [`66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`](https://github.com/Hackerprod/Nexo/tree/66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024), Linux x86-64. El producto que se migrará es Nexo.Data 0.1.0 con sus fuentes publicadas sin modificaciones. La base del compilador es [`4badaa41d921902731fe644de9a8f8d27aefe680`](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680). La primera comparación construye esas mismas fuentes y entradas con ambos compiladores en la misma máquina, bajo opciones y afinidades equivalentes. No atribuye al pin nuevo los resultados de las comparaciones históricas con 07ac8865.

## Estado certificado y alcance

La última validación independiente del producto registró **PASS en `302f8f0bb8cb272dc9fbc3e8fd34c082334cec05`**, con compilador 4badaa41. Verificó API, formatos, precisión, errores, límites, ejecución con uno y cuatro trabajadores, C1–C4 y M sintéticos. No certifica un binario del pin 66. El ZIP privado de la aplicación real no está disponible. Por ello el ensayo mixto se llamará **M sintético**; no se presentarán sus resultados como datos reales ni se sustituirá por el ZIP ausente.

La evidencia independiente ya conservada incluye pruebas de corte y fragmentación CSV, comparación de valores y primeros errores con coordenadas, consumidor externo, fallos de lectura y escritura, precisión binaria F64, agrupación, orden completo y prefijos, propiedad de bloques, cuotas y mediciones de memoria. Se comprobarán sus manifiestos y huellas antes de reusarlos. No se repetirán campañas de 4badaa41 frente a 07ac8865, pruebas de alternativas ya concluidas ni la comprobación central p05. La referencia inmutable del PASS del compilador de destino es el [expediente congelado](https://github.com/Hackerprod/Nexo.Libraries/blob/d63459e2bfce07ba56805c4d38772a7a5183b06c/Nexo.Compression/docs/compilador-66b077bf/informe.md). Sus pruebas no sustituyen la comparación de Data.

El contraste parcial anterior mantuvo las fuentes de Data y comparó 4badaa41 con 07ac8865. Halló una diferencia de semántica al informar un error de cierre de salida y una reserva de búfer distinta entre intérprete y binario. El cambio de carga mixta tuvo una señal favorable, mientras los totales de tubería y varias series C no dieron dirección concluyente. Después se evaluaron hipótesis como acceso directo a texto, un escritor persistente, `SortBy`, subtotales paralelos, propagación de `cli.Exit`, reserva, disposición de datos y menos conversiones. Hubo cambios con regresión o metas incumplidas y se exigió una corrección concreta antes de continuar. Ningún resultado, hipótesis, candidato, semilla o umbral de aquella campaña es una aprobación para 66b077bf. Aquí se recuperan sus controles útiles solo por referencia y se valida primero el binario 66 con la fuente original.

## Lecciones de fuentes primarias

Consulté las páginas oficiales y el código/documentación publicados por los autores. Estas bibliotecas respaldan decisiones del diseño, pero ninguna ofrece un oráculo intercambiable con el contrato de Data.

| Fuente primaria | Lección aplicada | Límite y contraste requerido |
|---|---|---|
| [Rust `csv-core`](https://docs.rs/csv-core/latest/csv_core/struct.Reader.html) | La lectura por partes debe mantener estado entre llamadas y comunicar consumo y salida; conservar esa propiedad hace posible probar cada corte de entrada. | Su contrato de dialecto y recuperación de errores no coincide con el de Data. Se contrastan bytes y primer error del contrato Data, no solo registros decodificados. |
| [Go `encoding/csv`](https://pkg.go.dev/encoding/csv) | Registrar posición de lectura y distinguir registro lógico de líneas físicas. | Go normaliza CRLF en campos citados. Data conserva sus bytes. Prueba dedicada de CRLF interior, líneas y offset. |
| [Apache Arrow CSV](https://arrow.apache.org/docs/python/csv.html) y [formato columnar](https://arrow.apache.org/docs/format/Columnar.html) | El esquema explícito, offsets de texto y mapa de validez evitan inferencias tardías y permiten columnas propias. | Arrow tiene su propia política de inferencia, conversión y nulidad. El oráculo fija el esquema desde el comienzo y contrasta los bloques de Data aparte. |
| [Polars, optimizaciones lazy](https://docs.pola.rs/user-guide/lazy/optimizations/) y [`scan_csv`](https://docs.pola.rs/api/python/stable/reference/api/polars.scan_csv.html) | La proyección y el filtro temprano pueden evitar materialización, y el plan físico permite auditar qué columnas se leen. | Data valida estructura, UTF-8, ancho y tipos incluso en campos descartados. Comparar resultados y planes con esa diferencia declarada; no llamar equivalente a una omisión de validación. |
| [DuckDB, agregación externa](https://duckdb.org/2024/03/29/external-aggregation) y [ordenación externa](https://duckdb.org/2021/08/27/external-sorting) | Cardinalidad, volumen escaneado y estado retenido son dimensiones distintas. Medir agrupaciones de cardinalidad baja y alta y separar top-k de orden total. | Data no promete spill a disco. Aplicar sus cuotas y observar RSS/capacidad real; no atribuir una ventaja a un algoritmo externo que Data no usa. |
| [Python `csv`](https://docs.python.org/3/library/csv.html) | Sirve como oráculo secundario en el subconjunto común, con archivos abiertos en `newline=""` y modo estricto. | Descarta información léxica de comillas, trata algunas filas vacías de forma distinta y usa otro límite de campo. La referencia tipada original decide nulidad/citas y sus discrepancias se prueban explícitamente. |

## Nexo 0.10 fijado y diferencias que deben comprobarse

La fuente oficial [`NOVEDADES.md`](https://github.com/Hackerprod/Nexo/blob/66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024/compilador/NOVEDADES.md), la [guía](https://github.com/Hackerprod/Nexo/blob/66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024/compilador/GUIA.md) y el [contrato](https://github.com/Hackerprod/Nexo/blob/66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024/compilador/CONTRATO.md) son la autoridad para firmas, efectos, CLI y semántica del pin. El skill local es histórico de 0.9 y no se usa para inferir compatibilidad.

En Linux x86-64, `nexo build` usa por defecto el generador propio de producción. `--cc gcc` solicita el generador C para diagnóstico. Las novedades oficiales también documentan `fs.OpenRead`/`Read` con búfer reutilizable, `fs.OpenWrite`/`Write`/`Finish`, `text.CheckUtf8`, `List.TryReserve`, `Map.Reserve`/`Visit`, `String.Compact`, `text.NumberAt`, `SortBy` y `--costs`/`--trust`. Son capacidades disponibles para investigar, no cambios de producto autorizados por esta propuesta.

La primera fase conservará los nombres, firmas, cuerpos y bloqueos existentes. Se compararán `check`, `test`, el consumidor y los proyectos del banco, la API pública, diagnósticos y códigos de salida, formato, contratos de préstamo y confianza. Poner `with` obligatorio en funciones públicas, cambios en contratos de métodos de trait, mejor propagación de errores de cierre (`Finish`, `WriteBytes`, `AppendBytes`), y nuevas formas de salida en buffer/terminal merecen controles explícitos. La semántica de E/S al cerrar y el estado del proceso pueden distinguirse aunque la salida de datos sea idéntica. Se conservará el error original y el de cierre en pruebas separadas y combinadas.

Las mejoras anunciadas no son garantía del resultado de Data: el `SortBy` optimizado no demuestra que sustituya el clasificador estable con claves compuestas, nulos y ordinales; `OpenRead` no demuestra igualdad de lecturas cortas o errores; y `TryReserve` no prueba recuperación general de memoria. `--costs` localiza posibilidades de reserva, pero no cuenta todas las temporales ni la frecuencia ejecutada. `--trust` revisa confianza, no equivalencia funcional. Cada afirmación pasa por un oráculo y evidencia de ejecución propios.

## Protocolo A → B → C → D

### A · fijar esta propuesta

A fija el producto, entradas, instrumentos, medidas y decisiones que siguen. No ejecuta compilaciones, ensayos ni cargas. Los datos y herramientas conservados se tratan como lectura. A entrega a B esta propuesta completa, con el archivo y commit exactos del corte.

### B · validar independientemente el plan

B revisa contratos 0.10 en las tres fuentes oficiales, audita las identidades de la base y del destino, huellas y pasos de los oráculos, condiciones de comparación, umbrales y reglas de repetición. B emite PASS o FAIL explícito sobre el commit de A, sin editar la propuesta ni el producto. Las objeciones se corrigen en otro corte de A y vuelven a B. No empieza C antes de PASS.

### C · implementación y evidencia, tras aprobación

Solo con propuesta aprobada y ventana de CPU autorizada por coordinación, C congela antes de medir el SHA exacto del producto, los instrumentos nuevos y los programas generados. Primero hace la fase de fuente idéntica descrita abajo. Conserva cada intento y captura cruda. No optimiza antes de cerrar el contraste de migración. Si se autoriza luego un cambio opcional, C lo realiza en un cambio separado, mantiene una variante de referencia y vuelve a medir ese candidato con 66b077bf.

### D · comprobación independiente

D recibe el SHA de producto, el pin, opciones, huellas de ejecutables y el protocolo cerrado por C. En un directorio de trabajo y una ejecución propios, vuelve a verificar las fuentes y corpus originales, prepara sus clientes/oráculos independientemente cuando sea posible, reconstruye los dos programas y repite corrección, errores, memoria y series pareadas. D emite PASS o FAIL para esa combinación exacta de código, compilador, generador y configuración. No reutiliza aprobaciones de otro SHA o pin. Si D encuentra discrepancia, la preserva, repite exactamente el mismo caso en 66b077bf con `--cc gcc` y separa los dos resultados. No corrige el producto.

## Primera fase: fuente idéntica y comparación pareada

La prueba inicial compila los bytes publicados de Data 0.1.0, su consumidor y los programas de la matriz de banco, sin adaptar fuentes. Variante A usa `4badaa41d921902731fe644de9a8f8d27aefe680`; B usa exclusivamente `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`. Ambas usan el generador predeterminado propio de Linux x86-64. Mismo hardware, datos, orden, modo de entrada, afinidad, límites, dependencias y opciones equivalentes; NEXO_CACHE desactivada. Se resuelven rutas y versiones en shell nueva, se comprueban los dos ejecutables efectivos y sus SHA-256 contra manifiestos antes y después. Registrar revisión del compilador, huella de fuentes/dependencias, corpus y cada salida, opciones, generador efectivo, `--no-hot`, GCC, CPU, kernel, RAM, disco y afinidad. No se reemplaza el binario del pin.

| Condición | Entradas sin adaptar | Oráculo y resultado esperado | Controles y decisión |
|---|---|---|---|
| API, contratos y cliente | Biblioteca, ejemplo y consumidor externo actuales | Compilación y acceso público; mismas firmas y observables, códigos, diagnósticos normalizados y bytes de ejemplo | `check`, pruebas, costes, confianza, formato, bloqueos y dependencias. Un diagnóstico diferente se registra y explica, no se silencia. |
| CSV corto y dirigido | Corpus diferencial conservado, cortes de bytes, fragmentos vacíos, BOM, CRLF, comillas, UTF-8, tipos, nulos y límites | Referencia tipada/oráculo Python para subconjunto compartido; iguales valores y primer error con fila/campo/byte/registro | Ejecutable y modo interpretado solo en la cobertura corta histórica. Sin ejecutar de nuevo campañas concluidas que no cambian con el pin. |
| Precisión y propiedad | Extremos I64, vecindad fuera de rango, ceros, subdesbordamiento, extremos F64, F64 con bits, texto retenido y entrada sobrescrita | Valores exactos o bits y propiedad idéntica, errores del contrato y cuotas | Contraste de ambos compiladores con la misma petición y corpus. No permitir tolerancias para resultados deterministas. |
| E/S y fallos | Memoria, archivo, pipe y fragmentos; ausencia, lectura corta, EIO, escritura parcial, cierre fallido y salida cerrada | Bytes, estado, causa y primer error contrastados por caso | Mantener probes positivas y negativas, comprobar truncado y prefijo. No clasificar una salida parcial como éxito. |
| C1–C4 CSV | 6.400, 640.000 y 6.400.000 filas conservadas; 64 archivos CSV y archivo único con cabecera según el caso | Fixtures/oráculo de banco independiente; C1 reducción, C2 grupos completos y primeros 30, C3 permutación de 6,4 M, C4 primeros 100 idénticos al prefijo C3 | Mismos calentamientos y alternancia para ambos compiladores. Series grandes requieren ventana exclusiva. Reutilizar corpus validado, verificar huellas, no regenerar datos dentro del tiempo. |
| M sintético | 64 CSV y 64 JSONL con 3,2 M de filas por formato, consultas conservadas; una y cuatro tareas | Bytes completos y 1.200 respuestas contrastadas con oráculo; readiness separada de consulta mediante PTY crudo y prueba FIFO | No se abre el ZIP no disponible. Conservar control original y adaptador generado de la misma fuente; la integración es ejercicio del lector, no un benchmark de consultas propias de Data. |
| Lógica/concurrencia | Errores en varios archivos, orden de consumo, concurrencia 1 y 4 | Primer error según ordinal lógico, mismos recuentos, sumas, índices y salidas | Separar controles de uno y cuatro trabajadores, incluir cierre y estado del proceso. |

Para cada muestra temporal se cronometran separadamente operación, proceso y CPU. En C1 y C2 se guarda la salida agregada; C3 incluye construcción de la permutación, todos los bloques de salida y cierre; C4 incluye escaneo total y retención del heap acotado. En M se conservan las medidas intactas de total/CPU/RSS por tubería y las fases de carga/respuestas con PTY crudo. No se mezclan relojes de las dos vías. Registrar RSS absoluto del proceso por ejecución, máximos, capacidad del búfer, límites lógicos, capacidades vivas del sorter y número de candidatos; nunca restar RSS del lanzador. Control vacío del lanzador al inicio y final.

Para C2 y M se comparan 1 y 4 trabajadores, con máximo 4 tareas activas y el mismo orden de archivos. El resto de C se compara a un trabajador. Se intercalan motores/variantes y se rota quién empieza; una vuelta de calentamiento seguida de cinco muestras por condición en la comparación principal, conservando la matriz anterior si su serie ya está aprobada para la misma fuente y corpus. La comparación 4badaa41/66 es nueva y no puede heredar sus tiempos. D genera su propia réplica. Se publican las seis razones o pares por condición, mediana, MAD, extremos, tiempos absolutos y los dos órdenes, también resultados desfavorables. Si la variación cruza la unidad, se etiqueta como incierto, no como equivalencia.

### Umbrales y decisión de la primera fase

| Área | Aceptación para seguir |
|---|---|
| Correctitud | Cero diferencias inexplicadas en API observable, bytes, precisión, nulidad, orden, códigos, primer error, propiedad o bloqueos. Toda diferencia intencional documentada por 0.10 exige identificar el cambio y oráculo válido y elevar alcance a coordinación. |
| Recursos | C1/C2/C4 a un hilo bajo 256 MiB RSS y aumento menor de 64 MiB entre 640.000 y 6.400.000 filas; C3 bajo 1,5 GiB; C2 de archivo único bajo 256 MiB; montículo nunca sobre k; límites de capacidad y metadatos de la propuesta original se mantienen. Informar máximos absolutos, incluso muestras calientes. |
| Coste | Revisar `--costs` del pin nuevo y código instrumentado separado para contar ampliaciones, copias y conversiones en los sitios pertinentes. El listado estático no equivale a frecuencia ni a RSS. Medir rendimiento con binarios normales no instrumentados. |
| Rendimiento | Reportar todos los cocientes pareados, sin convertir un objetivo de optimización en requisito de corrección. Mantener como objetivos informativos de Data los cocientes previos de C2 ≤2×, C3 ≤3×, M carga ≤1,5×, respuestas ≤1,1× y memoria ≤1,1× frente a los mismos comparadores contemporáneos y control original. Una brecha se perfila, no se oculta. |
| Fallo inesperado | Preservar stdout, stderr, estado, traza, entradas y manifiesto. Repetir el mismo vector, límites y opciones con el pin fijo y `--cc gcc`; conservar resultados del generador propio y de C en secciones distintas. Si el fallo se reproduce en Nexo, enviar al coordinador la reproducción mínima comprobada, dos salidas y códigos en inglés para abrir/actualizar incidencia; continuar superficies independientes. |

Si cambia la máquina, datos, fuente, compilador, parámetros o entorno entre una pareja, invalidar esa pareja y documentar el motivo. Solo interrupción externa o control inválido permite repetir una condición completa, preservando intentos y máximo de tres intentos por condición. No se repite por signo desfavorable, fallo del producto, cuota rebasada o resultado lento.

## Cambios opcionales después de equivalencia confirmada

No forman parte de la primera fase. Cada candidato requiere propuesta/aprobación concreta, cambio separado y evidencia de que mantiene los contratos y mejora una métrica relevante. Las capacidades de 66b077bf pueden habilitar estudios acotados, sin presumir beneficio:

| Candidato posible | Equivalencia obligatoria | Evidencia de beneficio antes de integrar |
|---|---|---|
| `fs.OpenRead` / `Read` en consumidor o harness | Misma lectura corta, fragmentación, EOF, ruta Unicode, error tardío y cierre | Comparación pareada de tiempo, CPU, RSS y bytes leídos en archivo único y fragmentado |
| `fs.OpenWrite` / `Write` / `Finish` para C3 | Igual truncado, prefijos, error de escritura/cierre y bytes completos | Trazas de apertura/escritura/cierre más tiempo pareado y RSS; el `Finish` debe conservar error real |
| `text.CheckUtf8`, `NumberAt`, `AppendText` y `Compact` en lector | Mismo byte de error, UTF-8, comillas/escapes, offsets, nulos, préstamo y vida del bloque | Contadores de materializaciones/copias/capacidad con control positivo y perfil; probar entradas inválidas y descartadas |
| `SortBy` o reservas de lista/mapa | Mismos empates, ordinal, nulos, sentido descendente, overflow, límites y prefijos top-k | C3/C4 pareados con RSS y capacidad; no aceptar solo microbenchmark ni benchmark de una clave |
| `Map.Visit` o subtotal paralelo | Mismo orden de primer error y sumas intermedias I64; mismas cuotas por cardinalidad | C2 con uno/cuatro y claves frecuentes/únicas, perfiles y límites por paso |

Una intervención sin equivalencia confirmada, ventaja estable y evidencia bajo el mismo pin se descarta o queda pendiente. No se agrupan varios candidatos para atribuir el efecto a uno. Toda modificación aprobada reinicia B y D sobre su SHA exacto y no reemplaza el resultado de fuente idéntica.

## Registros y artefactos

C y D conservarán manifiesto de cada compilación, datos y salidas con SHA-256, comandos literales, revisiones, entorno, logs completos stdout/stderr/status, trazas de E/S, CSV crudo de muestras, calentamientos, controles de lanzador, cálculo de métricas y verificador independiente. Los registros binarios se comprimen solo con índice/huella y procedimiento de inspección reproducible; no se archivan caches ni ejecutables en Git. El resumen no sustituye datos crudos. Para publicación, C y D indicarán al coordinador el corte exacto y su SHA antes de pasar de fase. Este documento no contiene rutas privadas ni resultados nuevos de ejecución.
