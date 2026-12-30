# Primer candidato de Nexo.Data con el compilador fijo

**El equipo C descarta integrar este primer candidato.** El 30 de diciembre de 2026 las ocho sustituciones juntas preservaron la API, las respuestas, los diagnósticos previstos y los límites de recursos. Con 6,4 millones de filas, [el resumen de las diez columnas de C1 tardó más en los seis pares](../migration/evidence/implementation/matrix/6400000-C1-1-data.1.json). La mediana del aumento fue del 36,1 % y la CPU creció en la misma proporción. Según el [criterio acordado](propuesta-migracion.md#recursos-incertidumbre-y-decisión), esta regresión sin resolver impide aceptar el conjunto.

Las dos versiones alcanzaron en total 15 de las 16 metas de ingeniería. En [M con un trabajador](../migration/evidence/implementation/matrix/6400000-tty-1-integrated.1.json), las consultas del candidato alcanzaron 1,112 veces la mediana del programa original, por encima de 1,1. La atribución es incierta. El análisis de [los tres programas](#aplicación-mixta-y-metas-respecto-del-original) separa ese incumplimiento del efecto del cambio A → B. La revisión independiente de D sigue pendiente.

## Fuentes y criterios

El lado A es [Data 0.1.0 original](../migration/evidence/implementation/A.json), `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. B es el [candidato](../migration/evidence/implementation/B.json), `703e05f07d6b962d577e8cf5cb0ac57ea0eab628`, árbol de Data `789113235a347bba306fda57dcec1c1433ca0509`. Ambas compilaciones usan [Nexo 07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0), con SHA-256 `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d`, `--no-hot` y las órdenes del [banco](banco-migracion.md) de `09a22523db82abf765a0b4d1850b8b477519039c`. Esta es la comprobación de C. Las condiciones son las de la [propuesta](propuesta-migracion.md) y la [validación](validacion-propuesta-migracion.md).

Primero se compararon [las mismas fuentes con dos compiladores](comparacion-compiladores.md). Después se [ensayó un cambio cada vez](alternativas-migracion.md) y se publicó la [selección de ocho sustituciones](decisiones-migracion.md) antes de aplicarlas. En la implementación cambiaron exactamente tres módulos privados del motor, el programa del ejemplo y el del banco con sus dos bloqueos. El adaptador generado para M difiere solo en `adapter/nexo.lock`. O designa el programa de transacciones sin la integración de Data. Las dos copias de este control de M tienen las mismas fuentes y 346.616 bytes. Sus huellas difieren. En esta construcción, `cmp -l` mostró los 20 bytes del identificador de compilación de ELF y un byte de la ruta interna A o B de `control/otra.n`. En las 36 ejecuciones de O, incluidos pilotos y calentamientos, el banco utilizó exclusivamente el ejecutable de A con SHA-256 `6b1288c5b2977d28d13b8136b6c11590c7444ada6604a927f65f54bc0ea34564`.

Los dos programas integrados miden 418.000 y 439.312 bytes respectivamente. El ejecutable de C pasó de 379.000 a 380.728 y el del ejemplo de 276.696 a 298.024 bytes. El tamaño en disco y el pico de memoria residente se miden por separado.

## API, confianza y costes

El informe de documentación de la biblioteca coincide en sus 23.007 bytes, SHA-256 `f6f051aafcc0d85db6ed5fa23b63f35763b476bdd6ad959e2dc5cc556e19ad25`. Se comparó también la estructura de la API, incluidos campos privados, contratos y préstamos. En ambos lados pasaron las 21 pruebas originales por nombre y el ejemplo de documentación, los controles de formato y bloqueo, el consumidor interpretado y compilado y `TestDataOffsets` del adaptador. Se comprobaron rechazos de acceso privado, uso tras mover, escape de un préstamo y resolución de una versión incompatible. El bloqueo con estructura TOML alterada produjo NX-E0002. Se rechazó el cambio de suma de comprobación. Los [controles de renovación](../migration/evidence/compatibility.json) reproducen exactamente los dos bloqueos publicados. El ejemplo y el banco requieren actualizar el compilador, como explica la [guía de migración](migracion.md).

| Proyecto | Módulos de confianza A → B | Símbolos A → B | Funciones en el informe de costes A → B |
|---|---:|---:|---:|
| Biblioteca | 1 → 1 | 17 → 17 | 124 → 128 |
| Ejemplo | 5 → 5 | 33 → 34 | 7 → 7 |
| Banco | 5 → 5 | 51 → 52 | 20 → 20 |
| Adaptador | 6 → 6 | 57 → 57 | 75 → 75 |

Se cotejaron nombres e información de cada símbolo. No cambió ningún símbolo conservado. El ejemplo incorpora `std.console.RawWriteBytes` y `std.console.RawFlush` y deja de usar `std.console.RawWrite`. El banco añade `std.prelude.ListTry` para `TryReserve`. La biblioteca y el adaptador conservan todos sus símbolos. El inventario de módulos se mantiene en `std`. Donde se usa `std.task` permanece el símbolo implícito `task_stopping`. Ninguno de los cambios introduce módulos inseguros, enlaces nativos ni dependencias de producción fuera de la biblioteca estándar.

La inferencia de asignación y E/S cambió en las siguientes rutas.

- En `engine.table.Column.Matches` la asignación inferida pasa de posible a ausente. `engine.plan.CompareText` y `Accept` se verifican con `no_alloc`. En `Distinct` pasa de ausente a posible por el mapa de esquemas anchos. Sigue sin E/S, bloqueo ni suspensión.
- En la escritura, `Format` da paso a `Value`. `Check` valida las cuotas sin asignar y `Validated` puede ampliar la salida. Las cuatro funciones netas añadidas corresponden a `CompareText`, `Accept`, `Check` y `Validated`.
- En el banco, `Checked` e `Io` pueden asignar al formar el diagnóstico de `cli.Exit`. Al trasladar la traducción a cada error, el informe deja de inferir `no_io` en esas dos funciones y en `NewWorker`, `Integer`, `Reduce`, `Worker.Add`, `Worker.Totals` y `Combine`. Desaparece `Report` y se incorpora `Finish`, que puede bloquear al cerrar. Estos cambios afectan funciones privadas de un consumidor. Los contratos de Data se conservan.

## Lectura y precisión

El [oráculo adicional de vistas](../migration/evidence/views.json) se ejecutó con cada extracción desde un cliente externo. Se compararon una a una, con su longitud y todos sus bytes, 140 entregas por modalidad. Se contrastaron 41.470 bytes en intérprete y 2.392.368 en binario incluyendo el encuadre. La [prueba](../migration/check_views.py) verifica cuatro separadores y tres tokens, ocho predicados por 16 literales y 64 combinaciones de límites sobre una cadena que duplica sus cuatro comillas. Se repitieron los controles de planes estrechos y anchos, incluidos los errores de cuota, nombre desconocido y duplicado en su orden original.

Los dos programas pasaron también el [oráculo histórico](../tests/differential.py), con 2.073 entradas compiladas y 2.069 interpretadas. Las pruebas adicionales en [A](../migration/evidence/implementation/functional-A.json) y [B](../migration/evidence/implementation/functional-B.json) comparan las huellas de entradas y respuestas con los generadores del protocolo. Los errores son rechazos esperados del lector. Se comprobó la precedencia, incluyendo las coordenadas del campo original en valores omitidos o de filas descartadas.

| Familia | Entradas, binario | Errores previstos | Entradas, intérprete | Errores previstos |
|---|---:|---:|---:|---:|
| Alfabeto de seis bytes | 55.987 | 54.788 | 578 | 566 |
| Cortes y reglas léxicas | 29.952 | 28.856 | 309 | 303 |
| Conversión numérica | 36.350 | 6.710 | 375 | 69 |
| Vía rápida I64 y fronteras | 5.100 | 1.759 | 53 | 18 |

Se cotejaron los bits de 1.034 valores F64 finitos antes y después de codificar y releer. Se conservaron los dos ceros con su signo. El cliente externo verificó en ambos modos 298 entregas sobre 257 filas en 50 bloques tras sobrescribir las entradas. El binario añadió 308 resultados de ordenación entera y 132 combinaciones de errores de cuota. Se probaron ambas posiciones iniciales de la clave nula frente al primer entero, y las vías de texto, nulo y texto vacío. No se cambió la suma comprobada paso a paso ni el rechazo de desbordamientos intermedios de grupos.

## Archivos y errores

Se mantuvieron las pruebas de lectura desde memoria, archivo y entrada estándar, las 256 ejecuciones históricas y las 522 comprobaciones adicionales de prioridad por ordinal de archivo. Cada programa produjo los diagnósticos previstos cuando coincidían varios fallos, incluida la entrega previa de un bloque válido y las rutas con espacios y tilde. Las pruebas inyectaron fallos de lectura, escritura y cierre y comprobaron `/dev/full`. Una entrada inválida conservó la salida previa. Los éxitos sin filas truncaron la salida. El fallo de la segunda escritura dejó el primer fragmento y el primer error, sin línea de éxito.

Las trazas se recogieron fuera de la campaña temporal. El volumen y los tamaños de cada escritura se mantuvieron **idénticos** entre A y B. La diferencia en C3 fue el número de veces que se abrió y cerró el archivo.

| Control | A | B |
|---|---:|---:|
| C3, aperturas y cierres | 782 y 782 | 1 y 1 |
| C3, escrituras de 65.536 más una de 16.384 bytes | 781 + 1 | 781 + 1 |
| C3, bytes de salida contrastados | 51.200.000 | 51.200.000 |
| C2 de archivo único, bytes leídos | 439.016.030 | 439.016.030 |
| M, archivos CSV abiertos y cerrados una vez | 64 | 64 |
| M, bytes de respuesta contrastados | 850.282 | 850.282 |

Con la consola dirigida a una tubería sin lector, el ejemplo original terminó por SIGPIPE y el candidato devolvió estado 1 y diagnóstico −9002. En cada lado se repitieron los 96 casos del [control de consola](banco-migracion.md#salida-por-una-tubería-cerrada). Se propagó el error de `console.WriteBytes` y, en caso de escritura aceptada, el de `console.Flush` en el candidato. Los lectores de archivo y consola de la prueba de capacidad conservaron al menos los 131.072 bytes reservados, incluidas las lecturas cortas y EOF.

## Método de comparación

En los [datos de las series](../migration/evidence/implementation/matrix/) cada archivo identifica caso, escala, trabajador, modo y número de intento. Las entradas se comprobaron antes y después de la matriz. Se reutilizaron los [cinco corpus](../migration/evidence/corpus/) y la [auditoría de los resultados originales](../migration/evidence/history.json). Las mediciones cubren datos sintéticos. El ZIP privado sigue ausente.

- C1 lee las diez columnas, convierte y resume. C2 filtra y agrupa por producto. C3 ordena por importe e identificador y escribe todos los identificadores. C4 conserva los cien primeros. Se repite C2 con cuatro trabajadores y en la escala grande también con un trabajador y un único CSV. Cada proceso vuelve a abrir sus archivos. En total son 11 condiciones de C con 640.000 y 6.400.000 filas. El tiempo de operación abarca la creación del plan, el cálculo y el cierre. Se contrasta la respuesta íntegra una vez detenido ese reloj.
- M procesa CSV y JSONL, construye los índices y responde 1.200 consultas. Se alternan uno y cuatro trabajadores en dos modalidades. La tubería usa el medidor original para el total, CPU y memoria. El pseudoterminal crudo separa la carga hasta el primer LF de las consultas hasta el último LF. Emitir `ready` incluye también almacenamiento, construcción de índices y entrega de la línea inicial. Se verifican las 1.201 líneas, los 850.282 bytes de cada respuesta completa de control y los siete casos de dominio. La FIFO comprueba el primer LF antes de enviar la consulta. En estas cuatro condiciones, O designa el programa original recompilado sin la integración con Data.
- Los diez pilotos pequeños cubren 6.400 registros. En C verifican asimismo los motores externos y, en M, los tres programas. Se conservan sus registros fuera de las estimaciones de velocidad. Los [controles adicionales](../migration/evidence/implementation/matrix/extras.json) incluyen planes de Polars, C2 con bloques de 2.048 filas y el recorte a 30 grupos.
- Cada condición formal lleva un calentamiento y seis mediciones por programa. El orden relativo de A y B se alterna. En M se rota el original por las posiciones `OAB, BOA, ABO, OBA, AOB, BAO`. En C2 y C3 grandes a un trabajador se intercalan también Polars, DuckDB y Arrow. Las metas se calculan mediante cocientes de medianas de la misma serie. No se incorporan a las estimaciones los tiempos de las [referencias históricas](rendimiento.md).

En las tablas siguientes las parejas de valores son A → B. Los tiempos se dan en segundos. ± indica la desviación absoluta mediana respecto de la mediana. B/A es la mediana de los seis cocientes pareados. Cuando se da una diferencia, se toma la mediana de las seis diferencias B−A. Ambos cálculos son distintos de dividir o restar las dos medianas de las columnas. El [resumen](../migration/evidence/implementation/summary.json) conserva los valores sin redondear, sus distribuciones y los pares en los dos órdenes.

Los extremos son el mínimo y el máximo de los cocientes. Los pares independientes de una distribución común continua y sin deriva darían una cobertura del 96,875 % para la mediana poblacional con esos extremos. La potencia es limitada y no hay corrección por comparaciones múltiples. Se marca un efecto incierto cuando el intervalo incluye la unidad, los órdenes AB y BA discrepan o la dispersión alcanza la distancia entre la mediana de cocientes y la unidad. Un efecto incierto puede incluir tanto ganancias como pérdidas.

La [matriz](../migration/evidence/implementation/matrix/) se ejecutó de 09:25:20 a 09:58:23 UTC y los controles de recursos terminaron a las 10:02:20. Las 25 series fueron válidas al primer intento. Se conservan las 84 observaciones de los pilotos y las 280 de las 15 condiciones formales. Estas últimas incluyen 40 calentamientos. Se excluyen del cálculo de tiempos pero cuentan para los máximos. La carga media del último minuto estuvo entre 1,04 y 2,69. El grupo de control de la máquina acumuló 4,256 s de limitación de CPU en 698 de 19.825 periodos. Son cifras del entorno compartido, sin atribución a un par concreto.

## Efectos sobre los tiempos de C

| Caso · hilos · filas | Operación A → B en s | B/A | Extremos | AB / BA | Tiempo de B |
|---|---:|---:|---:|---:|---:|
| C1 · 1 · 640.000 | 0,282 ± 0,028 → 0,369 ± 0,031 | 1,210 | 0,765–2,477 | 1,317 / 0,818 | incierto |
| C2 · 1 · 640.000 | 0,258 ± 0,049 → 0,236 ± 0,033 | 0,906 | 0,702–1,134 | 0,877 / 0,935 | incierto |
| C3 · 1 · 640.000 | 0,456 ± 0,086 → 0,441 ± 0,058 | 0,999 | 0,743–1,130 | 0,956 / 1,043 | incierto |
| C4 · 1 · 640.000 | 0,190 ± 0,026 → 0,203 ± 0,031 | 1,083 | 0,553–2,471 | 0,879 / 1,233 | incierto |
| C2 · 4 · 640.000 | 0,200 ± 0,026 → 0,210 ± 0,032 | 1,141 | 0,555–1,313 | 1,231 / 1,064 | incierto |
| C1 · 1 · 6,4 M | 2,698 ± 0,121 → 3,556 ± 0,191 | 1,361 | 1,200–1,524 | 1,340 / 1,382 | mayor |
| C2 · 1 · 6,4 M | 2,458 ± 0,058 → 2,494 ± 0,168 | 1,011 | 0,936–1,946 | 0,989 / 1,015 | incierto |
| C3 · 1 · 6,4 M | 6,628 ± 0,541 → 6,760 ± 0,963 | 0,942 | 0,789–1,455 | 0,895 / 1,428 | incierto |
| C4 · 1 · 6,4 M | 2,147 ± 0,253 → 2,157 ± 0,220 | 0,952 | 0,882–1,422 | 0,982 / 0,926 | incierto |
| C2 · 4 · 6,4 M | 0,813 ± 0,035 → 0,873 ± 0,142 | 1,145 | 0,828–1,233 | 0,856 / 1,171 | incierto |
| C2 único · 1 · 6,4 M | 1,877 ± 0,093 → 1,769 ± 0,105 | 0,978 | 0,789–1,162 | 1,009 / 0,921 | incierto |

## Efectos sobre los tiempos de M

| Consumidor · hilos | Intervalo | A → B en s | B/A | Extremos | AB / BA | Tiempo de B |
|---|---:|---:|---:|---:|---:|---:|
| M Data · 1 | Total por tubería | 21,441 ± 1,531 → 23,156 ± 0,367 | 1,078 | 0,937–1,133 | 1,089 / 0,980 | incierto |
| M Data · 4 | Total por tubería | 8,982 ± 0,298 → 11,434 ± 1,818 | 1,236 | 0,763–1,559 | 0,770 / 1,316 | incierto |
| M Data · 1 | Carga | 21,886 ± 1,321 → 21,294 ± 0,509 | 0,988 | 0,849–1,066 | 0,997 / 0,980 | incierto |
| M Data · 4 | Carga | 9,679 ± 1,714 → 10,008 ± 0,582 | 1,019 | 0,788–1,386 | 1,102 / 0,929 | incierto |
| M Data · 1 | Consultas | 0,491 ± 0,030 → 0,617 ± 0,094 | 0,952 | 0,816–1,425 | 0,925 / 1,402 | incierto |
| M Data · 4 | Consultas | 0,248 ± 0,064 → 0,233 ± 0,033 | 1,039 | 0,826–1,434 | 0,953 / 1,126 | incierto |

**C1 grande es la única comparación temporal con resultado concluyente según el protocolo.** Sus seis cocientes fueron 1,219, 1,382, 1,415, 1,524, 1,340 y 1,200. La diferencia mediana fue de +0,932 s. La escala de 640.000 también dio una mediana desfavorable pero los órdenes discreparon. La [comparación entre compiladores](comparacion-compiladores.md) con las mismas fuentes había dado 1,053 con extremos 0,901–1,122 para C1 grande. Es un contraste distinto, con otro control y en otro momento.

Con cuatro trabajadores se vieron aumentos en la mediana del tiempo de C2 en ambas escalas y en el total de M por tubería. En [C2 grande](../migration/evidence/implementation/matrix/6400000-C2-4-data.1.json) y [M](../migration/evidence/implementation/matrix/6400000-pipe-4-integrated.1.json) la dirección cambia al separar AB de BA. En C2 grande con un trabajador, un par alcanzó 1,946. El margen frente a Polars merece atención. En C3 la razón mediana de 0,942 tampoco justifica afirmar una ganancia por la reducción de aperturas. Hay tres pares por orden y sus medianas difieren de signo respecto de la unidad.

## Duración, CPU y caudal

En C el reloj interno `time.Ticks()` incluye el trabajo desde la preparación hasta el cierre. El [lanzador](../bench/launch.py) mide con reloj monotónico desde antes de iniciar el proceso hasta recogerlo. En M por tubería el medidor original usa `perf_counter()`. Las duraciones incluyen las esperas. La CPU de `wait4` suma los tiempos de usuario y sistema del hijo, incluidos sus trabajadores. Con varios hilos puede superar la duración. En la tubería de M se redondean el tiempo a 0,001 s y la CPU a 0,01 s. Los datos siguientes cubren 6,4 millones de registros. Δ CPU es la mediana de las diferencias pareadas.

| Caso · hilos · salida | Duración del proceso A → B (s) | B/A | CPU A → B (s) | B/A | Δ CPU (s) |
|---|---:|---:|---:|---:|---:|
| C1 · 1 | 2,702 → 3,559 | 1,360 | 2,686 → 3,553 | 1,361 | 0,929 |
| C2 · 1 | 2,466 → 2,503 | 1,012 | 2,439 → 2,464 | 1,010 | 0,023 |
| C3 · 1 | 6,640 → 6,769 | 0,942 | 6,586 → 6,721 | 0,950 | -0,353 |
| C4 · 1 | 2,157 → 2,170 | 0,953 | 2,126 → 2,118 | 0,958 | -0,096 |
| C2 · 4 | 0,816 → 0,875 | 1,146 | 2,563 → 2,665 | 1,092 | 0,235 |
| C2 único · 1 | 1,880 → 1,773 | 0,978 | 1,875 → 1,767 | 0,978 | -0,037 |
| Data · 1 · tubería | 21,441 → 23,156 | 1,078 | 21,275 → 22,970 | 1,077 | 1,595 |
| Data · 1 · terminal | 22,594 → 22,140 | 0,995 | 22,324 → 21,873 | 0,991 | -0,195 |
| Data · 4 · tubería | 8,982 → 11,434 | 1,236 | 23,525 → 30,840 | 1,239 | 5,700 |
| Data · 4 · terminal | 10,002 → 10,402 | 1,026 | 27,661 → 27,184 | 1,021 | 0,524 |

En C1 el tiempo de proceso aumentó 0,931 s y el de CPU 0,929 s por par en la mediana. Las razones de CPU estuvieron entre 1,200 y 1,522. La coincidencia con el reloj interno descarta explicar el resultado solo por la espera del lanzador. Con cuatro trabajadores, la CPU de M por tubería aumentó 5,700 s por par en la mediana. La del terminal aumentó 0,524 s. En ambos modos hay pares de signo opuesto.

La siguiente tabla muestra las medianas de las tasas calculadas en cada ejecución. Se dividen las filas y los bytes de entrada por el tiempo de operación en C o el de carga hasta `ready` en M. Las consultas por segundo usan las 1.200 consultas del terminal. C2 único lee un CSV de 439.016.030 bytes frente a los 439.020.125 de los 64 archivos juntos.

| Caso · hilos | Millones de filas/s A → B | MiB/s A → B | Consultas/s A → B |
|---|---:|---:|---:|
| C1 · 1 | 2,373 → 1,800 | 155,2 → 117,8 | — |
| C2 · 1 | 2,604 → 2,567 | 170,4 → 167,9 | — |
| C3 · 1 | 0,966 → 0,948 | 63,2 → 62,0 | — |
| C4 · 1 | 3,004 → 2,973 | 196,5 → 194,5 | — |
| C2 · 4 | 7,876 → 7,338 | 515,3 → 480,0 | — |
| C2 único · 1 | 3,413 → 3,619 | 223,3 → 236,8 | — |
| Data · 1 · terminal | 0,292 → 0,301 | 90,1 → 92,6 | 2.442 → 1.946 |
| Data · 4 · terminal | 0,662 → 0,640 | 204,0 → 197,1 | 4.845 → 5.169 |

## Referencias contemporáneas de C2 y C3

Las [series de C2](../migration/evidence/implementation/matrix/6400000-C2-1-data.1.json) y [C3](../migration/evidence/implementation/matrix/6400000-C3-1-data.1.json) incluyen seis observaciones por motor a un trabajador, además de un calentamiento. Las metas usan el motor externo más rápido por mediana del tiempo de operación. El tiempo del proceso incluye también el arranque, importante al importar las bibliotecas de Python. El RSS de C2 con Data está próximo al del control de arranque.

| Caso | Programa | Operación (s) | Proceso (s) | CPU (s) | RSS mediana (MiB) | Máximo (MiB) | M filas/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| C2 | A | 2,458 ± 0,058 | 2,466 ± 0,055 | 2,439 ± 0,062 | 8,88 | 8,88 | 2,604 |
| C2 | B | 2,494 ± 0,168 | 2,503 ± 0,170 | 2,464 ± 0,165 | 8,88 | 8,88 | 2,567 |
| C2 | polars | 1,248 ± 0,202 | 1,937 ± 0,225 | 1,923 ± 0,217 | 107,47 | 115,38 | 5,130 |
| C2 | duckdb | 2,900 ± 0,488 | 3,291 ± 0,352 | 3,267 ± 0,354 | 92,32 | 92,39 | 2,208 |
| C2 | arrow | 3,490 ± 0,367 | 4,071 ± 0,340 | 4,042 ± 0,345 | 192,98 | 198,80 | 1,834 |
| C3 | A | 6,628 ± 0,541 | 6,640 ± 0,540 | 6,586 ± 0,489 | 344,71 | 344,71 | 0,966 |
| C3 | B | 6,760 ± 0,963 | 6,769 ± 0,965 | 6,721 ± 0,929 | 344,71 | 344,75 | 0,948 |
| C3 | polars | 7,291 ± 0,280 | 7,925 ± 0,312 | 7,887 ± 0,310 | 583,48 | 631,55 | 0,878 |
| C3 | duckdb | 4,381 ± 0,206 | 4,818 ± 0,255 | 4,761 ± 0,250 | 334,31 | 334,94 | 1,462 |
| C3 | arrow | 5,622 ± 0,507 | 6,158 ± 0,376 | 6,069 ± 0,354 | 419,79 | 422,43 | 1,139 |

| Programa | Caso | Referencia más rápida | Razón | Meta | Se alcanza |
|---|---:|---:|---:|---:|---:|
| Data original | C2 | polars | 1,970 | 2,0 | Sí |
| Data original | C3 | duckdb | 1,513 | 3,0 | Sí |
| Candidato | C2 | polars | 1,998 | 2,0 | Sí |
| Candidato | C3 | duckdb | 1,543 | 3,0 | Sí |

B cumple la meta de C2 por poco margen, con un cociente de 1,998127 respecto a Polars. En C3 queda en 1,543134 respecto a DuckDB. Estas razones describen la muestra. Los planes de Polars proyectan solo tres columnas en C2 y dos en C3. Data debe convertir y validar también los valores que no entrega. En DuckDB el máximo de búfer fue de 11.276.288 y 161.652.736 bytes respectivamente, sin bytes temporales ni volcados. Se contrastó la totalidad de las salidas en todos los motores. Las series históricas y los pilotos externos se mantienen aparte.

## Aplicación mixta y metas respecto del original

O carga el CSV con el programa original de transacciones. A lo hace con Data 0.1.0 anterior y B con el candidato. Comparten compilador, entradas y consultas. Entre A y B se conservan también las fuentes del adaptador. La duración total por tubería, la CPU del proceso por tubería y la memoria se obtienen del mismo medidor. Carga y consultas se miden en una serie distinta por terminal. Sumar esas fases no reconstruye el total por tubería.

| Hilos | Programa | Tubería, total (s) | CPU del proceso (s) | Carga (s) | Consultas (s) | Consultas/s | RSS mediana (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | O | 18,812 ± 0,306 | 18,665 ± 0,310 | 17,533 ± 0,655 | 0,554 ± 0,059 | 2.167,7 | 3.002,37 |
| 1 | A | 21,441 ± 1,531 | 21,275 ± 1,515 | 21,886 ± 1,321 | 0,491 ± 0,030 | 2.441,7 | 2.949,12 |
| 1 | B | 23,156 ± 0,367 | 22,970 ± 0,350 | 21,294 ± 0,509 | 0,617 ± 0,094 | 1.946,5 | 2.949,12 |
| 4 | O | 7,217 ± 0,842 | 17,690 ± 2,175 | 8,172 ± 0,408 | 0,238 ± 0,023 | 5.038,6 | 3.261,95 |
| 4 | A | 8,982 ± 0,298 | 23,525 ± 0,840 | 9,679 ± 1,714 | 0,248 ± 0,064 | 4.844,9 | 3.061,25 |
| 4 | B | 11,434 ± 1,818 | 30,840 ± 3,985 | 10,008 ± 0,582 | 0,233 ± 0,033 | 5.168,8 | 3.054,08 |

Las metas se aplican al cociente de medianas de cada integración respecto de O con el mismo número de trabajadores y el mismo modo de salida.

| Trabajadores | Data | Carga ≤ 1,5 | Consultas ≤ 1,1 | RSS ≤ 1,1 |
|---:|---|---:|---:|---:|
| 1 | A | 1,248 | 0,886 | 0,982 |
| 1 | B | 1,215 | **1,112** | 0,982 |
| 4 | A | 1,185 | 1,040 | 0,938 |
| 4 | B | 1,225 | 0,980 | 0,936 |

**Consultas con un trabajador.** El cálculo prescrito sobre los datos sin redondear da `mediana(B) / mediana(O) = 1,112108`. Las dos medianas son 0,617 s y 0,554 s. A dio 0,491 s y alcanzó la meta. En esta misma serie los seis cocientes B/O fueron 1,297, 1,507, 0,833, 0,846, 0,893 y 1,063. Su mediana de 0,978 es descriptiva. Sustituir el cálculo anterior por ese valor cambiaría la decisión sobre la meta.

Para estimar el efecto de la implementación se usan los seis pares de B frente a A. En orden temporal dieron 0,925, 1,402, 0,978, 0,915, 0,816 y 1,425. La razón mediana fue 0,952 y la diferencia mediana −0,026 s. El orden AB dio 0,925 y BA dio 1,402. Estos seis pares tienen una dispersión grande y ambos signos. En C1 el signo fue uniforme. La carga de Data finaliza antes de las consultas y el banco C que cambió su tratamiento de errores es otro ejecutable. El resultado justifica conservar la alerta de M, sin atribuir el exceso a `cli.Exit` ni deducir una mejora de las consultas.

## Máximos de memoria, incluidos los calentamientos

| Caso · hilos · filas | RSS máximo A → B en MiB | B/A | Extremos | AB / BA | RSS de B |
|---|---:|---:|---:|---:|---:|
| C1 · 1 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C2 · 1 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C3 · 1 · 640.000 | 35,77 → 35,77 | 1,0000 | 0,9999–1,0000 | 1,0000 / 0,9999 | incierto |
| C4 · 1 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C2 · 4 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C1 · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| C2 · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| C3 · 1 · 6,4 M | 344,71 → 344,75 | 1,0000 | 1,0000–1,0002 | 1,0000 / 1,0000 | incierto |
| C4 · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| C2 · 4 · 6,4 M | 11,05† → 10,86† | — | — | — | — |
| C2 único · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| M Data · 1 | 2.949,12 → 2.949,12 | 1,0000 | 1,0000–1,0000 | 1,0000 / 1,0000 | incierto |
| M Data · 4 | 3.104,77 → 3.076,10 | 0,9955 | 0,9907–1,0047 | 0,9908 / 1,0000 | incierto |

† Al menos una muestra quedó a 2 MiB o menos del mayor control de arranque de su serie. Se muestra el pico bruto y se omiten los cocientes afectados. Los 50 controles dieron de 9.088 a 12.583 KiB, con una diferencia de 0 KiB entre el inicio y el final de cada serie. Cumplen los topes de 24 y 4 MiB, respectivamente. El medidor de M por tubería redondea el RSS a 0,001 GiB.

Los máximos de C1, C2 y C4 cumplieron el límite de 256 MiB. A un trabajador el crecimiento observado entre escalas fue de 0 KiB en los tres casos, bajo el límite de 64 MiB, con la limitación del arranque anterior. El máximo de C3 quedó por debajo de 1,5 GiB. El mayor uso de archivos anotado durante la matriz, incluidas las entradas, fue de 3.237.106.591 bytes frente a los 8 GiB permitidos.

### Cuotas de capacidad y materializaciones

En los registros de [A](../migration/evidence/implementation/resources-A.json) y [B](../migration/evidence/implementation/resources-B.json) los máximos de RSS de las sondas coinciden con los 9.088 KiB del control. Los contadores permiten distinguir diferencias inferiores a este umbral.

- Para 4.096 pares las cuatro formas de entrega, incluidas las entradas por unidades y con exceso de reserva, alcanzaron 66.560 bytes al añadir y 99.328 tras sellar. El tope era de 545.280 bytes.
- Al retener cuatro filas el texto pasó de 1.048.576 bytes de pico a 4 al terminar las ocho filas. En orden inverso el pico fue de 4 bytes. La cuota final era de 264.
- Al recibir campos de N bytes en fragmentos de un byte, desde 64 hasta 512 KiB, se examinaron N+1, se acumularon y validaron N y se retuvieron N. La nota descartada de 1 MiB requirió N+3, N+2, N+2 y 1, respectivamente. Hubo una materialización a texto y ocho listas incluidas las copias por caso, bajo el máximo de 64. Las ampliaciones del primer búfer fueron 17, 18, 19, 20 y 22, dentro de la cota verificada.

### Reserva de enteros en la agrupación

La prueba histórica produjo diez tiempos por variante y cardinalidad. En B con 256 enteros la mediana fue de 89,52 µs con reserva y 93,49 µs sin ella. Los [lotes adicionales](../migration/evidence/implementation/aggregates.json) cubren nueve distribuciones con 8.192 filas por operación. Se registraron 252 observaciones, incluidos 36 calentamientos. La más corta duró 121,697 ms, superior al mínimo de 100 ms. Se calibró el número de operaciones por separado para cada programa y distribución. Cada par usa el mismo número de operaciones en ambas modalidades. Un cociente por encima de uno favorece reservar.

| Claves | Grupos | Iteraciones por lote A / B | A sin / con, extremos | B sin / con, extremos |
|---|---:|---:|---:|---:|
| Un entero | 1 | 2.696 / 3.045 | 1,240 (0,752–1,278) | 1,085 (0,851–1,433) |
| 256 enteros | 256 | 1.778 / 1.683 | 1,041 (0,838–1,355) | 1,044 (0,836–1,854) |
| 8.192 enteros | 8.192 | 321 / 177 | 0,903 (0,656–1,769) | 1,158 (0,960–1,721) |
| Nulo al principio | 258 | 2.400 / 1.350 | 0,944 (0,772–1,075) | 0,927 (0,718–1,273) |
| Nulo a continuación | 258 | 1.949 / 2.268 | 1,003 (0,813–1,331) | 0,868 (0,778–1,394) |
| Distribución sesgada | 82 | 2.552 / 2.799 | 1,017 (0,829–1,344) | 0,960 (0,724–1,505) |
| Entero y texto | 112 | 245 / 306 | 0,854 (0,685–1,584) | 0,802 (0,682–1,499) |
| Texto repetido | 31 | 108 / 74 | 0,975 (0,868–1,257) | 1,004 (0,683–2,050) |
| Texto único | 8.192 | 56 / 63 | 0,902 (0,609–1,627) | 0,893 (0,700–1,059) |

Los extremos incluyen uno en las nueve distribuciones de ambos programas. En B con texto único, por ejemplo, retirar la reserva dio 0,893 de mediana con extremos de 0,700 a 1,059. El control con nulo al principio ejercita la ruta que omite la reserva inicial de enteros. Se mantiene la política de agrupación. El ensayo es interno a cada versión y no mide el cambio de `TryReserve` en la escritura de identificadores. En la revisión de Nexo fijada sigue faltando `Map.TryReserve`, aunque [#84](https://github.com/Hackerprod/Nexo/issues/84) se cerró en una revisión posterior. Las observaciones sobre [Table](https://github.com/Hackerprod/Nexo/issues/91) y [SortBy](https://github.com/Hackerprod/Nexo/issues/92) corresponden a [alternativas que ya se descartaron](decisiones-migracion.md).

## Investigación de C1

### Perfiles y rutas de ejecución

Tras cerrar las series se tomó un perfil con `gprofng` por caso y programa a un trabajador. Se cotejaron las huellas de los ejecutables medidos, las entradas y la respuesta completa. Las columnas representan fracciones de las muestras de CPU de cada perfil. Los porcentajes inclusivos incluyen funciones llamadas y se pueden solapar. Los denominadores varían y los perfiles quedan fuera de las estimaciones anteriores.

| Caso y perfiles | Función | Fracción | A → B |
|---|---|---|---:|
| C1 [A](../migration/evidence/profiles/implementation-A-C1-1.json) y [B](../migration/evidence/profiles/implementation-B-C1-1.json) | `Cursor.Scan` | Exclusiva | 29,61 → 29,39 % |
| C1 | `Decode` | Inclusiva | 34,79 → 31,84 % |
| C1 | `Integer` | Exclusiva | 5,37 → 8,20 % |
| C2 [A](../migration/evidence/profiles/implementation-A-C2-1.json) y [B](../migration/evidence/profiles/implementation-B-C2-1.json) | `Cursor.Scan` | Exclusiva | 32,18 → 37,06 % |
| C2 | `Map_I64_I64_Find` | Exclusiva | 4,58 → 7,82 % |
| C2 | `Worker.Add` | Inclusiva | 10,95 → 14,68 % |
| M [A](../migration/evidence/profiles/implementation-A-M-1.json) y [B](../migration/evidence/profiles/implementation-B-M-1.json) | `JsonPart` | Inclusiva | 43,26 → 39,14 % |
| M | `KeepBlock` | Inclusiva | 15,87 → 18,11 % |
| M | `Query` | Inclusiva | 2,37 → 2,17 % |

En C1 la muestra inclusiva de `Reduce` en A fue del 11,72 %. En B el trabajo está integrado en `Worker.Add`, con una fracción inclusiva del 24,51 % para el conjunto. Las funciones cubren regiones distintas. Con los datos válidos del banco C1 recorre siete columnas de enteros y tres de texto. Esto supone 44,8 millones de accesos mediante `Integer` y 19,2 millones mediante `TextBytes` en la fuente. No hay agrupación ni ordenación en esta ruta. El lector CSV conserva la implementación y los recuentos de validación de las sondas. La escritura de C1 solo entrega 126 bytes.

Los perfiles de C2 incluyen agrupación y búsqueda en mapas. Los de M cubren también la carga JSONL y la creación de índices. Ninguno de los perfiles de M mide por separado la duración de las consultas. Las fracciones de `Query` no permiten explicar por sí solas el 1,112 de la meta.

### Código del consumidor y decisiones de GCC

La [inspección de los ejecutables](../migration/evidence/reduction.json) utiliza `nm -S` y `objdump`. Se registran bytes por símbolo y sitios de llamada estáticos a `Column_View` dentro de cada función. El guion indica ausencia del símbolo independiente en esa construcción. En las cuatro últimas combinaciones se cotejó en copias la salida completa de C1, C2 y C3 a un trabajador y 6.400 filas, sin cronometrarlas.

| Combinación | `Reduce`, bytes | `Integer`, bytes | Sitios en `Reduce` | Sitios en `Worker_Add` |
|---|---:|---:|---:|---:|
| A | 2.560 | 1.401 | 0 | 1 |
| B | — | 1.978 | — | 2 |
| A con `cli` | — | 1.978 | — | 2 |
| A con `writer` | 2.361 | 1.401 | 1 | 1 |
| `bench-only`, banco B sobre motor A | — | 1.978 | — | 2 |
| `engine-only`, banco A sobre motor B | 2.560 | 1.401 | 0 | 0 |
| `without-cli`, B con los errores de A | 2.560 | 1.401 | 0 | 0 |
| `without-cli-writer`, B con errores y escritura de A | 2.560 | 1.401 | 0 | 0 |

El [cambio de diagnósticos](../migration/studies/cli.diff) sustituye `Failure` por `I64` en el resultado de `Integer`, `Reduce` y sus llamantes. `cli.Exit` construye el mensaje en los caminos de error. No se ejecuta en el recorrido de los campos válidos de C1. Cambian el tipo devuelto, la propagación de errores y el código que GCC recibe para todo el programa. En el [ensayo aislado de cli](../migration/evidence/studies/series/cli-C2-4.1.json) se comprobó C2 con cuatro trabajadores. Ese resultado incierto no cubría la reducción de C1.

Para distinguir la integración de funciones de la ejecución de la biblioteca se emitió C de ambas extracciones. GCC 14.2.0 informó que integró `Batch_TextBytes` en `Reduce` en ambos lados. En A también integró `Column_View` en `Batch_TextBytes`. En B informó `--param inline-unit-growth limit reached` al considerar esa misma llamada. El [script del diagnóstico](../migration/inspect_reduction.py) conserva las opciones exactas. Estas órdenes ilustran A desde su extracción privada con salida en una carpeta nueva.

```sh
AUX=$(mktemp -d) || exit 1
nexo build --no-hot --emit-c bench -o "$AUX/A.c"
(
    cd "$AUX" || exit 1
    gcc -std=gnu11 -w -fno-strict-aliasing -ffp-contract=off -O3 -DNDEBUG -pthread -S \
        -fopt-info-inline-all=A.txt A.c -o A.s
)
```

Se identifica así una decisión de GCC sensible al programa completo. El cambio de escritura aislado también altera la integración sin introducir `cli.Exit`. Un ejemplo reducido que solo llame a `cli.Exit` o a `Column.View` modifica el presupuesto de crecimiento de la unidad de compilación y pierde la combinación medida. Quedan sin aislar la contribución de cada llamada, la representación del resultado y la disposición del código al 36,1 %. Con esta evidencia no se puede atribuir una regresión propia a la biblioteca estándar ni al generador de Nexo.

## Dictamen y contraste pendiente

Se conserva `703e05f` con sus ocho sustituciones y todos sus resultados como **primer candidato rechazado**. El [protocolo previo](propuesta-migracion.md#recursos-incertidumbre-y-decisión) separa las cuotas obligatorias de los objetivos de tiempo. Cumplir los límites de memoria y reducir las reaperturas de C3 no resuelve la pérdida de C1.

La hipótesis para una revisión de la propuesta es evaluar primero `without-cli`. Restituye `Failure` y `Report` solo en el banco, conserva las otras siete sustituciones y recupera el tamaño de los símbolos `Reduce` e `Integer` de A. Falta medir si recupera el rendimiento. Conviene contrastar en copias la modificación aislada y su combinación sobre C1 en ambas escalas, mantener los controles de archivos y diagnósticos paralelos y fijar por adelantado la comprobación completa de la versión que se pretenda aceptar, incluida la meta de M y sus tres programas. Los resultados iniciales quedan separados de toda serie nueva. La propuesta complementaria y su validación son previas a cualquier cambio del producto.

## Verificar o reproducir

El banco rechazó las [64 alteraciones de control](../migration/evidence/implementation/rejections.json). El [verificador específico](../migration/check_candidate.py) cotejó los dos árboles, las variaciones de confianza, la referencia de O, las pruebas literales de 0.1.0 para CSV y las versiones del agregado compiladas con y sin reserva. Rechazó nueve alteraciones más.

Desde `Nexo.Data/` se verifican los registros de la campaña de C en el entorno del [banco](banco-migracion.md#entorno-y-datos). Los siguientes comandos leen los resultados publicados y recalculan sus resúmenes.

```sh
CANDIDATE=703e05f07d6b962d577e8cf5cb0ac57ea0eab628
python3 -B migration/verify.py implementation --product "$CANDIDATE" --folder migration/evidence
python3 -B migration/verify_probes.py implementation --folder migration/evidence
python3 -B migration/check_compatibility.py --product "$CANDIDATE" --check migration/evidence
python3 -B migration/check_views.py --product "$CANDIDATE" --check migration/evidence
python3 -B migration/check_candidate.py
python3 -B migration/inspect_reduction.py --check migration/evidence
for v in implementation-A implementation-B; do
    for caso in C1 C2 M; do
        python3 -B migration/profile_migration.py --case "$caso" --variant "$v" --check migration/evidence
    done
done
```

Para repetir el experimento con extracciones privadas, establecer `BANK=09a22523db82abf765a0b4d1850b8b477519039c` antes de preparar el entorno. Usar el SHA de candidato anterior. Seguir las instrucciones del banco para los datos sintéticos y las verificaciones comunes de `history.py` y `corpus.py`. En un espacio de resultados nuevo ejecutar las órdenes de construcción y las pruebas funcionales.

```sh
python3 -B migration/build.py implementation --product "$CANDIDATE"
python3 -B migration/probes.py implementation functional
```

La matriz y las dos series de recursos requieren la ventana exclusiva. El verificador con `--work` vuelve a cotejar las huellas de los binarios de la carpeta privada.

```sh
python3 -B migration/matrix.py implementation
python3 -B migration/probes.py implementation resources
python3 -B migration/verify.py implementation --write --product "$CANDIDATE" --work "$NEXO_DATA_WORK/implementation"
python3 -B migration/verify_probes.py implementation --write
python3 -B migration/rejections.py implementation --product "$CANDIDATE"
```

Para cotejar además las copias privadas y reproducir el diagnóstico tras la medición, se necesitan GCC, GNU binutils, `gprofng` y las herramientas del [estudio individual](alternativas-migracion.md#reproducción). Las dos variantes `cli` y `writer` se construyen solo si se parte de un espacio nuevo.

```sh
python3 -B migration/check_candidate.py --folder "$NEXO_DATA_RESULTS" --work "$NEXO_DATA_WORK/implementation"
export NEXO_DATA_STUDIES=5db41de3013241e0160267a37a871b22f686ca50
python3 -B migration/study_build.py cli writer
python3 -B migration/inspect_reduction.py
for v in implementation-A implementation-B; do
    for caso in C1 C2 M; do
        python3 -B migration/profile_migration.py --case "$caso" --variant "$v"
    done
done
```

En la campaña de C, `inspect_reduction.py --prepared` reutilizó construcciones y listados del diagnóstico ya realizados en una carpeta privada, cotejando las fuentes regeneradas de las cuatro combinaciones con las utilizadas en esas copias. La orden sin esa opción los genera de nuevo. La verificación del registro publicado comprueba referencias e invariantes, mientras que observar directamente los sitios de llamada y las decisiones de GCC requiere las construcciones.

Esta comparación corresponde a C. La [guía](migracion.md) identifica además los dos controles suplementarios del primer candidato. La réplica independiente de D exige extracciones y mediciones propias e invierte el orden relativo de los pares con `--reverse` al ejecutar la matriz.
