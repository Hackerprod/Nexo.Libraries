# Nexo.Data · validación independiente de la implementación

## Dictamen final de los pasos 1 a 4

**PASS en `302f8f0bb8cb272dc9fbc3e8fd34c082334cec05` · 29 de diciembre de 2026.** Se cumplen las condiciones de corrección y memoria y las metas de rendimiento de la [propuesta aprobada](propuesta.md#7-pruebas-y-condiciones-de-aceptación). No encontré bloqueantes para entregar Nexo.Data 0.1.0. La evaluación cubre las cargas sintéticas C y M definidas en la [propuesta](propuesta.md#6-banco-reproducible). El archivo histórico `Nexo-Real-App-Benchmark.zip` nunca estuvo disponible. No se pueden extrapolar estas cifras al conjunto histórico.

Revisé los cambios de `1dab808` tras la aprobación funcional de `8def01c`. Repetí la entrega desde una extracción de `git archive` con trabajo y resultados separados. Los perfiles que consultan el historial se ejecutaron en el árbol Git de la misma revisión. Conservé las [mediciones publicadas](rendimiento.md) y comparé con ellas mis resultados. Los dos dictámenes anteriores quedan como historial al final.

### Comprobación funcional y de recursos

| Paso | Estado | Resultado en la revisión final |
|---|---|---|
| 1 · Paquete, API y construcción | PASS | Nexo 0.9.0 en `4badaa41`. Pasaron `check`, costes, confianza, formato de 13 archivos, 21 pruebas, ejemplo documentado y las comprobaciones de ambos archivos de dependencias. El consumidor externo funcionó en intérprete y compilado. El paquete mantiene la API. Las dependencias de comparación son exclusivas del banco. Los oráculos iniciales de `7ad0619` permanecen intactos. |
| 2 · CSV, tipos y errores | PASS | Se reprodujeron los 2.073 casos compilados y 2.069 interpretados, las pruebas de propiedad, filtros y cuotas, y las fuentes de memoria, archivo y tubería. Coincidieron otra vez 85.939 casos léxicos y 36.350 conversiones adicionales. |
| 3 · Grupos, orden y límites | PASS | Se repitieron los grupos vacíos, nulos y de alta cardinalidad, los desbordamientos intermedios y los estados de error. Coincidieron las 298 salidas de 50 bloques y los prefijos respecto del orden total. |
| 3 · Atribución de errores de C2 | PASS | Pasaron de nuevo 256 comprobaciones del proyecto, las 240 ejecuciones del fallo original y las 282 adicionales con errores de lectura, contenido o escritura. Con uno y cuatro trabajadores el consumidor identificó el primer archivo erróneo en orden lógico. |
| 3 · Pilotos y evidencias | PASS | En 48 ejecuciones de C y 16 de M, con calentamientos, coincidieron las respuestas. Mi generador independiente reprodujo los 192 archivos de entrada de los pilotos, el archivo único, las consultas y los bytes de salida. Se rechazaron las 48 alteraciones del banco y otras 13 propias. |
| 4 · Mediciones, perfiles y documentación | PASS | Los cinco motores en C y los dos ejecutables en M coincidieron con los oráculos. Se cumplieron las cuotas y los objetivos en las series publicadas y en la repetición independiente. Se verificaron tablas, instrucciones y enlaces internos. |

**Ruta optimizada del lector.** En [`Cursor.Plain`](../engine/csv.n) el entero provisional queda limitado a 18 cifras, incluida cualquier cifra inicial cero. El signo se aplica después. El recorrido vuelve al autómata general al encontrar un corte, CR, comilla, posible exceso o cifra adicional. Se comprueban estructura, UTF-8 y ancho antes de publicar el valor, y los tokens nulos numéricos se resuelven contra la grafía original.

Con semilla 1568808 generé 5.100 entradas de una a tres filas y de una a ocho columnas I64, con y sin cabecera o BOM, los cuatro separadores, LF y CRLF, tokens como `00123`, `-0` y el máximo I64, comillas, ceros iniciales, límites de 18 y 19 cifras y ambos extremos. En uno de cada tres casos alteré la última fila con valor inválido, UTF-8 incorrecto o un vecino exterior de I64. Los 5.096 casos de hasta 512 bytes pasaron por todos los cortes en dos y la alimentación unitaria. Todos tuvieron además particiones pseudoaleatorias. Python, el binario de `8def01c` y el actual coincidieron en escritura o primer diagnóstico con coordenadas.

**Ruta optimizada del orden.** [`CopyIntegers`](../engine/sort.n) anexa valores y bits solo si el destino empieza en un byte de validez nuevo, todas las columnas son I64 y el bloque cabe en las dos cuotas. En otro caso se comprueba fila por fila. Las pasadas estables de enteros guardan valor y posición, con el comparador elegido por pasada.

Probé 257 filas de seis I64, las tres últimas anulables, con extremos, nulos y empates. Usé bloques de 1, 7, 8, 9, 15, 16, 17, 63, 64, 253 y 257 filas. Para cuatro órdenes de dos y tres claves contrasté el orden completo y `take` de 0, 1, 7, 30, 100 y 257 contra pasadas estables de Python. Las 308 salidas sumaron 1.367.080 bytes idénticos. Con un objetivo de 149 bytes lógicos y un máximo de 13 filas, cada bloque de salida contuvo de una a tres filas. Otras 132 combinaciones probaron `SortLimit`, `SortBytesLimit`, su prioridad al coincidir y el rechazo posterior de `Seal`.

**Memoria retenida.** El nuevo listado de costes coincide con [la medición instrumentada](../bench/results/resources.json). `PlainEnd` no reserva y `Cursor.Plain` puede ampliar la lista de intervalos. Con vistas de un byte no se entra en esa vía rápida. Para campos de 64, 128, 256 y 512 KiB hubo 23, 24, 25 y 26 ampliaciones, ocho listas incluidas las copias y una conversión a texto por ejecución. Cada contador de bytes creció a lo sumo 2× por duplicación. Al descartar la nota de 1 MiB solo se retuvo un byte útil. En los cuatro ensayos de 4.096 pares se retuvieron 66.560 bytes antes de sellar y 99.328 después, bajo el límite de 545.280. El montículo pasó de 1.048.576 a cuatro bytes de texto y en orden inverso mantuvo cuatro de pico. Con 256 claves la mediana de la sonda de reserva fue de 95.148,5 ns con reserva y 111.202,5 ns sin ella. La dirección cambió entre repeticiones y no permite afirmar una ventaja temporal.

### Paso 4 · Integridad de las mediciones

Contrasté los 23 archivos que identifica cada informe, la versión y huella del compilador, la máquina, las afinidades, las diez huellas grandes de [la revisión de la propuesta](validacion-propuesta.md#resultados-de-las-comprobaciones) y la rotación real de los motores. En las 15 series grandes hubo 211 muestras válidas y 55 calentamientos. Recalculé por separado medianas, desviaciones absolutas medianas (MAD), máximos, tasas y cocientes de las muestras sin calentamiento. Revisé las 248 cifras o marcas de las tablas cuantitativas de [rendimiento](rendimiento.md) y sus redondeos. Al regenerar en una copia el [resumen publicado](../bench/results/summary.json) coincidió byte por byte.

**Interrupción de C3.** Comparé la copia previa a la [reanudación](../bench/results/reanudacion-csv.txt) con la [evidencia final](../bench/results/csv-6400000.json). Entorno, manifiesto, oráculo, comprobaciones y las 60 ejecuciones de C1 y C2 permanecen intactos. Las 14 líneas de progreso de C3 coinciden con el registro previo y el orden rotatorio esperado. Faltaban el control final y las muestras persistidas de esa tanda. Se excluyó completa y se repitió desde el calentamiento, con los dos controles y 30 ejecuciones. Las huellas del script y del binario de reanudación coinciden. Mi compilación de Data produjo también ese ejecutable de 378.728 bytes.

**Integración M.** Comprobé las huellas de `otra.n` y `medir.py`, la copia de control, la licencia y la diferencia generada por [`adapt.py`](../bench/adapt.py). La única bifurcación nueva en `ReadPart` devuelve el resultado de Data para CSV antes de la lectura completa. Se mantiene `Keep`, se comprueban sumas y anchos U32 y U16, y se contrasta por archivo el contador de filas procesadas con los hechos conservados. La suma de los recuentos CSV llega a `ready`. El lector JSONL, los índices, las consultas y su salida son los originales.

Los binarios originales de M conservados para el perfil concuerdan con las huellas publicadas. En una carpeta distinta, [la compilación](../bench/adapt.py) pasa rutas absolutas que quedan grabadas en los ejecutables. Por eso pueden cambiar las huellas de binario entre carpetas. En una prueba independiente, el mismo programa compilado en dos carpetas conservó esas rutas en la tabla de diagnósticos `nx_files` del C generado. Con rutas de entrada relativas las dos compilaciones resultaron idénticas. Véase [Nexo #64](https://github.com/Hackerprod/Nexo/issues/64). El control, el adaptador y el parche generado coinciden byte por byte. Las dos verificaciones de perfiles con `--check` pasaron para la publicación y para la repetición en rutas externas.

### Repetición independiente de C

Ejecuté cada motor por separado, con procesos nuevos y la afinidad de la propuesta. Los tiempos son medianas ± MAD en segundos. El RSS indica máximos absolutos de Data en MiB fuera del calentamiento. Los cocientes dividen la mediana de Data por la menor de Polars, DuckDB y Arrow entre los que se midieron a igual número de hilos. También comprobé las cuotas en cada calentamiento.

| Caso | Hilos | Data a 640.000 | Data a 6.400.000 | RSS a 640.000 y 6.400.000 | Referencia más rápida a 6.400.000 | Cociente |
|---|---:|---:|---:|---:|---|---:|
| C1 | 1 | 0,370 ± 0,078 | 2,700 ± 0,050 | 8,88† / 8,88† | Polars 1,644 | 1,64× |
| C2 | 1 | 0,180 ± 0,010 | 1,736 ± 0,050 | 8,88† / 8,88† | Polars 0,964 | 1,80× |
| C3 | 1 | 0,320 ± 0,011 | 4,093 ± 0,267 | 35,76 / 344,70 | DuckDB 3,172 | 1,29× |
| C4 | 1 | 0,158 ± 0,003 | 1,465 ± 0,121 | 8,88† / 8,88† | Polars 0,631 | 2,32× |
| C2 | 4 | 0,079 ± 0,009 | 0,591 ± 0,052 | 8,88† / 10,82† | Polars 0,322 | 1,84× |
| C2 único | 1 | — | 1,763 ± 0,088 | — / 8,88† | — | — |

† El mayor control fue de 9.088 KiB. Al menos una muestra quedó a 2 MiB o menos por encima de él. Esos máximos pueden reflejar el lanzamiento y se omiten sus cocientes de memoria. En C1, C2 y C4 con un trabajador no observé incremento entre escalas por encima del nivel del lanzador. Cada ejecución quedó bajo 256 MiB, incluido el archivo único de 439.016.030 bytes. C3 quedó por debajo de 1,5 GiB. La capacidad máxima observada de lectura fue de 65.536 bytes.

Coincidieron todos los bytes de Data, Polars, DuckDB, Arrow y pandas en los cuatro casos. También pasaron C2 con cuatro trabajadores de Data, Polars y DuckDB, las variantes con bloques de 2.048 filas, los 30 primeros grupos y el archivo único. En C2 se seleccionaron 781.511 filas en 20.000 grupos. En C3 se comprobó la permutación completa de 6.400.000 identificadores y en C4 su prefijo de 100. En otra ejecución de C3 fuera del cronometraje, `strace` limitado a la salida contó 782 llamadas de cada clase a `newfstatat`, `openat`, `write` y `close`. Hubo 781 escrituras de 65.536 bytes y una de 16.384. Los 51.200.000 bytes coincidieron con el oráculo.

Con un trabajador y 6.400.000 filas se cumplieron los objetivos de C2 y C3 respecto del motor más rápido entre Polars, DuckDB y Arrow. La publicación arroja 1,92× y 1,68× con metas de 2× y 3×. Mi repetición dio 1,80× y 1,29×. C4 también recorre toda la entrada y tardó 2,32 veces lo que tardó Polars. El contrato de Data obliga a validar incluso las columnas descartadas.

**Interrupción de mi repetición.** Tras C1, C2 y C3 un reinicio interrumpió el calentamiento de C4. Conservé una copia y comprobé la identidad del entorno salvo la fecha, los 64 archivos, el archivo único, oráculos, código y binario. Las tres series completas tenían controles válidos y 30 ejecuciones cada una. Descarté las cuatro líneas parciales de progreso de C4 y reinicié la serie desde su calentamiento con la misma función `series` de [`bench/run.py`](../bench/run.py). Después ejecuté C2 con cuatro trabajadores y C2 de un archivo. Verifiqué que las 90 ejecuciones previas permanecieran intactas.

### Repetición independiente de M

Para carga y consultas usé las fases por pseudoterminal crudo. El tiempo total y el RSS proceden del medidor original por tubería. En cada celda figuran la mediana del control, la mediana de la integración y su cociente. Los tiempos se expresan en segundos.

| Hilos | Carga | Consultas | Total | RSS en GiB |
|---:|---:|---:|---:|---:|
| 1 | 9,836 → 13,769 (1,40×) | 0,401 → 0,432 (1,08×) | 9,484 → 12,249 (1,29×) | 2,932 → 2,880 (0,98×) |
| 4 | 4,291 → 4,508 (1,05×) | 0,162 → 0,132 (0,82×) | 3,895 → 4,420 (1,13×) | 3,185 → 2,994 (0,94×) |

La publicación y la repetición cumplieron las metas a igual número de hilos. Los objetivos eran 1,5× en carga, 1,1× en consultas y 1,1× en memoria. Respectivamente, los cocientes publicados fueron 1,30×, 0,89× y 0,98× a un hilo, y 1,14×, 0,94× y 0,97× a cuatro. La carga incluye indexación. La diferencia en consultas a un hilo cambió de signo entre las dos mediciones. Con tres muestras por combinación y la misma lógica de consultas, no la atribuyo al lector.

Repetí los controles de FIFO en las cuatro combinaciones. En cada prueba llegó `ready` antes de abrir el escritor de consultas y se recibieron los 76 bytes del caso mínimo. En la carga grande, ambos programas a uno y cuatro hilos produjeron 62 bytes de disponibilidad y 850.220 de respuestas, con 3.200.000 registros de cada formato, 1.200 respuestas ordenadas, 40 ausencias y 203 consultas de cuenta vacías. Lo verifiqué en la comprobación completa por tubería y en cada pasada por terminal. En las mediciones con `medir.py` se comprobaron estado, número de respuestas y prefijo de huella.

Las parejas de controles de lanzamiento dieron 9.088 KiB en CSV y terminal y 0,012 GiB por tubería. Cumplieron los máximos de 24 MiB y variación de 4 MiB. El máximo de archivos de trabajo al cerrar una serie principal fue de 3.108.145.566 bytes frente a los 8 GiB disponibles para el banco. DuckDB declaró cero bytes de volcado y de espacio temporal en ambas escalas.

### Diagnóstico de memoria y CPU

Repetí el [contraste pareado](../tests/profile_csv.py) de `8def01c` y `1dab808` con un trabajador, seis vueltas alternadas por caso y los mismos datos. Las huellas de los dos ejecutables coincidieron con [las publicadas](../bench/results/profile-csv.json). Las primeras vueltas se excluyen de las medianas. Los perfiles de CPU se ejecutaron aparte.

| Caso | Antes en s | Después en s | Reducción |
|---|---:|---:|---:|
| C1 | 5,480 ± 0,185 | 2,260 ± 0,138 | 58,8 % |
| C2 | 3,096 ± 0,089 | 1,558 ± 0,081 | 49,7 % |
| C3 | 6,033 ± 0,029 | 4,115 ± 0,126 | 31,8 % |
| C4 | 2,911 ± 0,098 | 1,466 ± 0,074 | 49,6 % |

En C3 la repetición dio 442,34 MiB de pico antes y 344,71 después. Con `nexo build --no-hot --emit-c bench` identifiqué los tipos que usa `IntegerPass` y comprobé su tamaño mediante `_Static_assert` y GCC 14.2. El elemento de la lista pasó de 24 a 16 bytes, también en la pasada descendente. [`List.Sort` de Nexo](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/prelude.n#L811-L848) usa otra lista para mezclar pasadas. Reducir ocho bytes por elemento en dos vectores de 6.400.000 pares equivale a 97,66 MiB, muy cerca de los 97,63 MiB observados. Esta comprobación explica el orden de magnitud del cambio. El RSS incluye todo el proceso. La sonda de C4 comprobó cada inserción y cada fila. El pico fue de 100 candidatos y la salida coincidió con los primeros 800 bytes de C3.

En los perfiles de gprofng, `Integer` y `Reduce` de C1 pasaron en conjunto del 31,97 % al 7,32 % de muestras exclusivas. En C2, `DecimalAt` bajó del 14,24 % a no aparecer en la lista y `Cursor.Scan` conservó el mayor peso con un 41,01 %. En C3 los símbolos principales fueron `Ranker.Seal` y `Ranker.Next`, con el 28,95 % y el 24,35 %. En C4 el recorrido de CSV reunió el 56,25 %. Son muestras de código compilado, sensibles a la integración de funciones por GCC.

En los [perfiles del lote mixto](../bench/results/profile-mixed.json) la atribución solo es válida para el proceso completo. En mi repetición con uno y cuatro hilos, `JsonPart` reunió el 23,21 % y el 29,58 %, `Cursor.Scan` el 8,65 % y el 13,47 %, y `KeepBlock` el 7,25 % y el 7,07 %. La integración paga la lectura incremental, la validación y la transferencia de columnas a la aplicación. El RSS de M incluye el texto, los hechos y los índices retenidos por la aplicación.

### Cómo repetir el dictamen

Usar [la guía de reproducción](pruebas.md) en la revisión indicada, con el historial local de `8def01c` y `1dab808`, Nexo en `4badaa41`, CPython 3.12.14, las versiones de [`requirements.txt`](../bench/requirements.txt), `strace` y gprofng 2.44. Para verificar la publicación sin generar datos, ejecutar desde `Nexo.Data/` con las rutas de salida predeterminadas.

```sh
python3 bench/verify_results.py --pilot
python3 bench/verify_results.py
python3 tests/profile_csv.py --check
python3 tests/profile_mixed.py --check
```

Para repetir las mediciones, fijar primero `NEXO_DATA_WORK` y `NEXO_DATA_RESULTS` en carpetas privadas distintas y `NEXO_REF` en el árbol de Nexo. Ejecutar los contratos y pilotos de la guía, copiar los cuatro resúmenes de pruebas como en la [revisión funcional](#verificación-de-evidencias-y-pilotos) y continuar en serie.

```sh
python3 bench/run.py --profile csv --rows 640000
python3 bench/run.py --profile csv --rows 6400000
python3 bench/run.py --profile mixed --rows 6400000 --nexo-ref "$NEXO_REF"
python3 bench/verify_results.py --folder "$NEXO_DATA_RESULTS" --write
python3 tests/profile_csv.py
python3 tests/profile_csv.py --check
python3 tests/profile_mixed.py
python3 tests/profile_mixed.py --check
```

Las sondas adicionales de esta revisión se hicieron en carpetas temporales. Para un segundo oráculo, independiente de `bench/oracle.py`, regeneré las seis palabras por fila de la semilla 6400000 en CPython. Comprobé la secuencia en orden de bytes de menor a mayor peso y usé NumPy para acumular por producto, ordenar de forma estable los importes negados y comprobar una aparición de cada identificador. En M agrupé los índices por región y estado y resolví las cuentas por máscaras e intervalos semiabiertos. Recalculé todas las consultas y respuestas y comparé la serialización compacta completa. Los 480 archivos de datos, controles y oráculos de las cinco combinaciones de perfil y escala coincidieron byte por byte con los originales conservados para la revisión.

---

## Revalidación de los pasos 1 a 3

**PASS en `8def01c754405102f02c3ac6359217620d585de6` · 29 de diciembre de 2026.** Se cierra el fallo de atribución de errores y se puede iniciar el paso 4. Las mediciones de 640.000 y 6.400.000 filas y sus criterios de memoria y velocidad quedan pendientes.

La implementación del paquete y el adaptador M permanecen intactos. Cambiaron el consumidor del banco, las pruebas de errores paralelos, el inventario de fuentes y el verificador. Repetí los controles en una nueva extracción de `git archive`, con directorios de trabajo y resultados externos y Nexo 0.9.0 en `4badaa41`. El dictamen inicial se conserva más abajo.

| Requisito | Estado | Evidencia de esta revisión |
|---|---|---|
| 1 · Paquete, API, dependencias y oráculos | PASS | Las 18 pruebas, el ejemplo documentado, el formato y la comprobación de los dos archivos de dependencias pasaron. `--trust` no informó módulos de confianza ni bibliotecas C del paquete o de los consumidores. Coinciden el listado de costes, los controles iniciales y las salidas del ejemplo interpretado y compilado. |
| 2 · Lectura, escritura, tipos, fragmentación, propiedad y cuotas | PASS | Volvieron a coincidir los 2.073 casos compilados y los 2.069 cortos interpretados, así como los 85.939 casos léxicos y los 36.350 de conversión adicionales. Pasaron archivo, tubería, memoria y cierre anticipado. |
| 3 · Grupos, orden, montículo y capacidad | PASS | Se reprodujeron las pruebas de fronteras y las 298 salidas de 50 bloques en intérprete y binario. Se mantuvieron los 99.328 bytes después de sellar, los cuatro bytes finales de texto del montículo y todos los contadores de las cinco pruebas de campos. |
| 3 · Entrega de errores entre archivos | PASS | En 240 ejecuciones de la reproducción original hubo cero diagnósticos desplazados y cero pérdidas de ruta. Pasaron las 256 comprobaciones de regresión nuevas y otras 282 ejecuciones independientes. |
| 3 · Consumidores, adaptador M y pilotos | PASS | En 48 ejecuciones de C y 16 de M, incluidos los calentamientos, se cumplieron los controles con los cinco motores en C y con ambos ejecutables a uno y cuatro hilos en M. Se verificaron los 414.815 bytes de M con sus 1.200 respuestas y la señal de disponibilidad antes de abrir la FIFO. |
| 4 · Mediciones largas | Pendiente | Los pilotos se limitan a 6.400 filas por perfil. |

### Cierre del fallo de C2

Cada tarea de [`bench/main.n`](../bench/main.n) devuelve `Failure.Data` o `Failure.Io` con la ruta y la causa por valor. `Parallel` espera y combina según el orden de archivo. Solo `Main` forma el diagnóstico mediante `Report` al volver de `task.Run`. Esta solución evita depender del último detalle global cuando llegan varias tareas. La [incidencia de Nexo #63](https://github.com/Hackerprod/Nexo/issues/63) se conserva como antecedente del lenguaje.

La reproducción del dictamen inicial devolvió `shard001.csv`, `InvalidValue` y byte 65 en las 100 ejecuciones de cada configuración. Las 20 ejecuciones de archivo ausente por configuración conservaron la ruta y `-9201`. [La nueva prueba](../tests/parallel_errors.py) añade errores tardíos después de 8.192 filas, dos archivos ausentes y una segunda lectura fallida mediante `strace`. Observé el primer `read` de 65.536 bytes, `EIO` inyectado en el segundo y cierre del descriptor, con `-9299` y la ruta esperada. Si el primer fragmento ya era inválido se cerró sin una segunda lectura.

En un ejercicio aparte usé rutas con espacio y Unicode y situé el primer error en 14 posiciones entre 0 y 63. Tras 10 u 8.201 filas con nota multilínea provoqué conversión inválida, comilla abierta al final, CR libre o UTF-8 inválido. Probé también archivo ausente y hasta tres errores posteriores. En cada caso ejecuté una vez con un trabajador y tres con cuatro. Comprobé estado, stderr completo, distinción entre línea física y registro lógico, stdout vacío y ausencia de archivo de salida. Las 280 ejecuciones y dos errores de escritura en una ruta inexistente pasaron.

### Verificación de evidencias y pilotos

Los 48 controles negativos de [`tests/verification.py`](../tests/verification.py) rechazaron la alteración prevista. En otras 13 ejecuciones a través de la interfaz de línea de órdenes, cada una sobre una copia distinta, el verificador rechazó las cinco anomalías del dictamen inicial y ocho casos de control. Estos cubrieron salida incorrecta, RSS de control alto, dependencia omitida, clave JSON repetida, pérdida de una ejecución paralela, ausencia de la evidencia de errores, serie de reserva vacía y mediana alterada.

En la copia limpia repetí ambas cargas de 6.400 filas. La interrupción de la sesión durante la preparación de M obligó a reiniciar ese piloto completo. Solo se consideró la ejecución final. Los manifiestos, oráculos, comprobaciones y huellas de las 23 fuentes y el compilador coincidieron con los publicados. Regeneré aparte los archivos y respuestas sin usar módulos del banco. Las huellas de las salidas coinciden con la tabla del dictamen inicial. Los tiempos de piloto sirven para verificar el procedimiento.

Para reproducir con una carpeta de resultados externa, seguir la [guía actual](pruebas.md) y ejecutar también `python3 tests/parallel_errors.py`. Hay cuatro resúmenes de pruebas. Después de las pruebas y los pilotos usé las órdenes siguientes.

```sh
mkdir -p "$NEXO_DATA_RESULTS"
for name in dialect resources reserve
do
    cp "$NEXO_DATA_WORK/$name/summary.json" "$NEXO_DATA_RESULTS/$name.json"
done
cp "$NEXO_DATA_WORK/errors/summary.json" "$NEXO_DATA_RESULTS/parallel-errors.json"
python3 bench/verify_results.py --pilot
python3 bench/verify_results.py --pilot --folder "$NEXO_DATA_RESULTS"
python3 tests/verification.py
```

## Dictamen inicial e historial en `3565797`

**FAIL en `3565797dd18b9e2c599082f16f61a3f53cf77bd3` · 29 de diciembre de 2026.** Los pasos 1 y 2 de la [propuesta, §7](propuesta.md#7-pruebas-y-condiciones-de-aceptación) pasan. En el paso 3 los resultados de agrupación, orden, selección parcial y del adaptador mixto coinciden con los oráculos. **C2 con cuatro tareas puede comunicar el error del archivo equivocado**. Corregir y repetir la prueba de errores antes de iniciar las mediciones largas. Las escalas de 640.000 y 6.400.000 filas, los objetivos de velocidad y los máximos de RSS a esas escalas corresponden al paso 4 y quedan pendientes.

### Bloqueante · El primer archivo con error en C2

El [contrato de errores](propuesta.md#5-ejecución-errores-y-límites) exige el primer archivo en orden de entrada. En [`bench/main.n`](../bench/main.n), `Parallel` espera las tareas en ese orden, pero `Checked` ya ha llamado a `cli.Exit` desde cada trabajador. La identidad de cada error se pierde. En 100 ejecuciones con una tarea, las 100 señalaron `shard001.csv`, `InvalidValue`, byte 65, línea 2, registro 2 y columna 1. Con cuatro, solo 48 devolvieron ese diagnóstico. Las otras 52 señalaron `shard002.csv`, `HeaderMismatch`, byte 0. En ambos casos el estado fue 2 y stdout quedó vacío. La proporción depende de la planificación.

Desde una copia limpia del paquete, con `NEXO_DATA_WORK` en un directorio temporal privado, se reproduce así.

```sh
mkdir -p "$NEXO_DATA_WORK"
nexo build --no-hot bench -o "$NEXO_DATA_WORK/c2"
python3 - <<'PY'
from collections import Counter
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

work = Path(os.environ["NEXO_DATA_WORK"]).resolve()
header = b"id,account,ts,region,product,amount,status,channel,merchant,note\n"
with TemporaryDirectory(dir=work) as scenario:
    root = Path(scenario)
    for i in range(64):
        (root / f"shard{i:03d}.csv").write_bytes(header)
    first = root / "shard001.csv"
    first.write_bytes(header + b"x1,1,0,0,1,1,1,pos,x,y\n")
    (root / "shard002.csv").write_bytes(b"bad\n")
    for missing in (False, True):
        if missing:
            first.unlink()
        for threads in (1, 4):
            seen = Counter()
            for _ in range(20 if missing else 100):
                cmd = [work / "c2", "C2", root, root / "out", str(threads)]
                p = subprocess.run(cmd, capture_output=True, timeout=10)
                assert not p.stdout and not (root / "out").exists()
                seen[p.returncode, p.stderr.decode().strip()] += 1
            print(missing, threads, seen)
PY
```

En la segunda variante, con `shard001.csv` ausente, las 20 ejecuciones de un hilo conservaron la ruta. Con cuatro hilos 10 de 20 perdieron la ruta, aunque se conservó `-9201`. Para cerrar el fallo, hacer que cada tarea devuelva el archivo y el error de Data o de E/S como datos propios. Elegir el primero en orden de archivo y formar el diagnóstico de proceso una sola vez, al volver de la región. Comprobar las dos variantes en serie y en paralelo, sin salida parcial. Repetir el piloto de C y actualizar las huellas de los consumidores que hayan cambiado.

#### Reproducción mínima en Nexo

Registrada como [Hackerprod/Nexo#63](https://github.com/Hackerprod/Nexo/issues/63). El siguiente programa `exit.n` reproduce el problema sin Data y sin concurrencia.

```text
use std.cli;
fn Main() -> Result<(), I64> {
    let first = cli.Exit(3, "first");
    let second = cli.Exit(4, "second");
    Print(cli.Status(first));
    Print(cli.Status(second));
    return Err(first);
}
```

Con `nexo run --no-hot exit.n` y `nexo build --no-hot exit.n -o x1 && ./x1` obtuve dos líneas con 4, `error: second` y estado 4. Según [`std.cli`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/cli.n#L59-L75) se esperarían 3 y 4, `error: first` y estado 3. [`nx_app_exit`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L174-L180) usa el mismo código para ambos. Al recibir los resultados de tareas [se sustituye el último diagnóstico](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_task.h#L241-L245). El consumidor puede cumplir el contrato con la revisión fijada.

### Evidencia por requisito

Revisión estática de la API, los seis módulos privados, los consumidores, el generador, los contrastes y el lanzador. Ejecuté las pruebas en una extracción de `git archive` sin binarios ni cachés del paquete. Usé Linux, AMD EPYC 9V74, cuota de cuatro CPU y 16 GiB, CPython 3.12.14 y Nexo 0.9.0 en `4badaa41d921902731fe644de9a8f8d27aefe680`. Los temporales y las muestras propias estaban fuera de la extracción. Los pilotos son sintéticos.

| Paso y requisito | Estado | Comprobación |
|---|---|---|
| 1 · Paquete, dependencias y API | PASS | `data` 0.1.0, raíz `data.n`, motor privado. Los dos `nexo lock --check` pasaron. Se verificaron los contratos públicos, `TextBytes from(self)`, los tipos opcionales y la transferencia al clasificador. `--trust` declara 17 primitivas de la biblioteca estándar, ningún módulo de confianza ni librería C del paquete. |
| 1 · Controles anteriores a la implementación | PASS | `7ad0619` fijó `fixtures.py`, `oracle.py` y `baseline.json` antes del lector de `2d6203a`. Los tres siguen idénticos. `bench/baseline.py` y los oráculos propios coinciden. |
| 1 · Construcción y ejemplo | PASS | `nexo check`, `--costs`, `--trust`, formato de los 13 archivos, 18 pruebas y un ejemplo de documentación. El consumidor interpretado y el compilado produjeron los mismos bytes. Compilé también el banco con `--no-hot`. |
| 2 · Fuentes, progreso y propiedad | PASS | Misma salida desde memoria, tubería y archivo, incluida lectura corta positiva, nota multilínea y EOF sin LF. Archivo ausente, fallo inyectado y error de sintaxis sin informe parcial. Con `strace -f -yy -e openat,read,close` sobre 131.072 bytes y comilla libre en el byte 39 observé una lectura de 65.536 bytes y cierre inmediato. Se verificó el bloque después de destruir el lector y sobrescribir la entrada. |
| 2 · Sintaxis, valores y coordenadas | PASS | 73 dirigidos, 1.000 generados, 500 mutaciones válidas y 500 inválidas con semilla 6400000. Coincidieron los 2.073 casos compilados y los 2.069 cortos interpretados con sus referencias. Se probaron BOM, CRLF, UTF-8, comillas, campos vacíos, token citado, cabeceras, NUL, líneas físicas y errores en filas o columnas descartadas. |
| 2 · Escritura, filtros y proyección | PASS | Coinciden escritura y relectura, colisiones del token tras normalizar, expansión por comillas, F64 extremos y cero con signo. Se comprobaron las ocho operaciones sobre los cuatro tipos y equivalencia de lectura con filtro y `Select`. |
| 2 · Cuotas y estado | PASS | Configuración en 0, 1, máximo menos uno, máximo y exceso para los once límites. Se ejercitaron cuotas simultáneas, contadores de bloque aun con filas descartadas, metadatos UTF-8 y estados terminales. La prueba independiente alcanzó 1.024 columnas, el separador de la 1.025 y 64 y 65 condiciones. |
| 3 · Grupos y desbordamiento | PASS | Grupo global vacío, claves nulas, medidas ausentes, orden de aparición, ocho claves, 8.192 claves en 8.192 filas, colisiones de nombres y ancho mínimo de cinco agregados. Se rechazaron suma máxima más uno y mínima menos uno antes de compensación, también entre bloques. |
| 3 · Orden total y primeros k | PASS | Posiciones estables en la ruta entera y en la mezcla general, texto UTF-8 sin normalizar, ambos ceros, nulos en ambos sentidos y empates entre bloques. Prefijos de 0, 1, 7, 30, 100 y más que la longitud. Esquema incompatible incluso con k cero, `Next` prematuro, segundo `Seal`, error persistente y agotamiento repetido. |
| 3 · Memoria y costes | PASS | Se reprodujeron las capacidades y los contadores detallados abajo. Las cotas de las pruebas de fragmentación se cumplen por separado del RSS. |
| 3 · Consumidor y adaptador M | PASS | Se conservan `Keep`, carga JSONL, índices y consultas. El desvío CSV precede a `fs.ReadBytes`, verifica filas procesadas frente a hechos y vuelve antes de llegar al lector antiguo. `TestDataOffsets` cubre U16, U32 y sumas I64 sin archivos gigantes. Pasaron los extremos, ausencias, duplicados, dominio, nota excesiva y las cuatro comprobaciones de la FIFO. |
| 3 · Atribución de errores entre archivos de C2 | **FAIL** | Reproducción anterior. Afecta al consumidor paralelo del banco. En los archivos válidos coincidieron todas las respuestas de C2. |
| 4 · Escala larga | Pendiente | Medir después de resolver el bloqueante. Los pilotos solo permiten comprobar procedimiento y corrección a pequeña escala. |

#### Pruebas propias adicionales

- Con un analizador independiente en Python y el protocolo hexadecimal de [`tests/dialect.n`](../tests/dialect.n) enumeré las 55.987 cadenas de cero a seis bytes del alfabeto `61 2c 22 0a 0d 80`, una columna de texto sin cabecera. Añadí 29.952 entradas con una a tres columnas, límites pequeños, encabezados, marcas parciales, tokens, NUL y UTF-8. Comparé bytes de salida o primer código, desplazamiento, línea, registro, columna, nombre y cuota. El binario con `all` verificó además cada corte, fragmentos unitarios, vacíos y cortes pseudoaleatorios. Las 85.939 respuestas coincidieron.
- Probé otras 36.350 entradas de enteros, reales y booleanos. La referencia usó gramática ASCII completa, rango I64, F64 finito y escritura de 17 cifras. Incluí valores alrededor de ±2⁵³ y ±2⁶³, secuencias incompletas, ceros iniciales, NUL, Unicode y muestras de patrones binarios F64. No hubo discrepancias.
- Un consumidor externo procesó 257 filas de once columnas en 50 bloques, con `BatchRows=7` y `BatchBytes=259`. Sobrescribió cada prefijo consumido con `ff` antes de acceder a los resultados. Comparé 298 salidas de lectura, grupos, órdenes y filtros con listas tipadas y orden estable de Python. Coincidieron los 1.429.811 bytes en intérprete y binario. SHA-256 `8a29ec84d035a7aabe7bb0194692819563ef7cc228ed11873c7bd07245eab916`.
- Para `Text?` e `Int?` con token `NA` y filas `é,NA`, `NA,3`, `é,-8`, `NA,NA`, comprobé cuotas justo por debajo, en el límite y por encima. Los dos grupos por texto cuestan 212 bytes y las cuatro filas ordenadas 268, tanto con orden completo como con `take=4`. A igualdad de posición se devolvió la cuota de cantidad antes de la de bytes. Verifiqué los bits de validez para 7, 8 y 9 filas y el rechazo de infinito y NaN en los predicados.

#### Capacidad retenida y costes

La suma de capacidades del orden completo fue **66.560 bytes antes de sellar y 99.328 después** en los cuatro modos de 4.096 pares. Coincidieron el bloque denso, los unitarios con reserva para 8.192 enteros por vector, los de lector y la selección dispersa. Se respetaron las cotas tras cada `Add`, al sellar y en la comparación denso frente a unitarios. El límite final era 545.280 bytes. El montículo de cuatro candidatos pasó de un pico de 1.048.576 bytes de texto a cuatro desde el octavo elemento. En orden inverso el pico fue cuatro. Ambas salidas dieron 4.096, 4.095, 4.094 y 4.093 con el texto previsto. Los picos de RSS coincidieron con los controles de 9.088 KiB. El lanzamiento puede dominar esas cifras.

| Campo en KiB | Examinados | Residuo | Validación | Retenidos | Ampliaciones |
|---:|---:|---:|---:|---:|---:|
| 64 | 65.537 | 65.536 | 65.536 | 65.536 | 23 |
| 128 | 131.073 | 131.072 | 131.072 | 131.072 | 24 |
| 256 | 262.145 | 262.144 | 262.144 | 262.144 | 25 |
| 512 | 524.289 | 524.288 | 524.288 | 524.288 | 26 |
| 1.024 descartados tras `x,` | 1.048.579 | 1.048.578 | 1.048.578 | 1 | 28 |

Cada contador creció menos de 2,1 veces por duplicación. El listado de `nexo check --costs` dio SHA-256 `0408d045768ef5c703ffd5441de9ac751855972a54be027dffdfbc81362a1a61`. Revisé los cinco sitios de `Machine.Feed`. En la ruta ASCII de un byte sin BOM se anexa el residuo, al LF se agrega el rango y se valida el texto una vez. Se omiten la copia del prefijo BOM y la decodificación directa. El bloque nuevo supone ocho listas o copias según el recuento de la [sonda](../tests/resources.py), incluida la copia del esquema. Son nueve temporales con la conversión a texto, por debajo de 64. El recuento de listas procede de la estructura de `table.Empty` y de sus llamadas observadas. No mide las reservas internas del asignador. Las dos versiones contrastan los valores y el diagnóstico de comilla libre.

En la prueba de `Map.Reserve` para 256 claves, las medianas propias fueron 102.610 ns con reserva y 91.067,5 ns sin ella, en sentido opuesto a las del [ensayo publicado](../bench/results/reserve.json). Los valores y recuentos coincidieron. La dispersión impide concluir una mejora estable de tiempo en este ensayo corto.

### Pilotos y reproducibilidad

Ejecuté los comandos de la [guía](pruebas.md) con `NEXO_DATA_WORK` y `NEXO_DATA_RESULTS` en directorios separados. `bench/verify_results.py --pilot` validó las muestras publicadas. Para verificar una repetición propia, los tres scripts de pruebas escriben su resumen en el directorio de trabajo. Después de ejecutarlos, copié sus resúmenes y repetí los pilotos.

```sh
mkdir -p "$NEXO_DATA_RESULTS"
for name in dialect resources reserve
do
    cp "$NEXO_DATA_WORK/$name/summary.json" "$NEXO_DATA_RESULTS/$name.json"
done
python3 bench/run.py --profile csv --rows 6400
python3 bench/run.py --profile mixed --rows 6400 --nexo-ref "$NEXO_REF"
python3 bench/verify_results.py --pilot --folder "$NEXO_DATA_RESULTS"
```

Coincidieron con los publicados los manifiestos, oráculos, comprobaciones y huellas del código medido. En otra comprobación regeneré los 192 archivos de ambos perfiles y las consultas usando las fórmulas del §6, sin importar módulos del banco. Para C calculé los agregados con acumuladores y ordené los identificadores con orden estable. Para M recorrí las 6.400 filas por consulta, incluidos los intervalos semiabiertos y los desempates. Coincidieron las entradas y todos los bytes de salida.

| Piloto | Bytes | SHA-256 |
|---|---:|---|
| C1 | 90 | `fbdea51096a1b8967dfb8474c574aaeb33ac294c15da754651100263159eda96` |
| C2 | 28.093 | `00fb02150361b5bed5db56fa5f18bfebc924f9eaf7b8d7fcdaaac1a67b20f8a5` |
| C2 primeros 30 | 1.104 | `47821812ba269931b85ef69ac86975411f76c8bd44412b3ffa62b3ddc62d68a0` |
| C3 | 51.200 | `8dc8951fbf005d9072f82ce329f3f9f3eacb594b707d01fddefc155bcae58a7f` |
| C4 | 800 | `8d298b37f5ed2ddadfc29dee593efde5b91d3c9e6c11a0652c5730216aeb6ae1` |
| M con disponibilidad | 414.815 | `5722895c0ae16cef7d6d29323bddc1ae5657e85ef90b4381c4ff98db5de67e07` |

**C.** Data, Polars 2.2.0, DuckDB 2.0.1, Arrow 27.0.0 y pandas 2.2.3 coincidieron en C1–C4. Hubo 48 ejecuciones con calentamientos, incluidas C2 con cuatro trabajadores en los tres motores previstos y C2 de un solo archivo. Se seleccionaron 793 filas, con 777 grupos. C3 empezó por 3725, 3500, 4638 y 1374. También se comprobaron C2 con bloques de 2.048 filas y sus primeros 30 productos.

**M.** El SHA-256 de `otra.n` intacto fue `29a14acbb0d636b0318acf90d5220fc3160227ccc6f915c21857676f11f45040`. El parche generado cambia solo la lectura CSV. Se verificaron 3.200 filas por formato, 1.200 respuestas y 40 ausencias a uno y cuatro hilos, tanto con el control como con la integración. Las dos series sumaron 16 ejecuciones con calentamientos. La FIFO recibió los 76 bytes previstos en las cuatro combinaciones. Los controles del lanzador fueron 9.088 KiB y los de `medir.py` 0,012 GiB sin variación dentro de cada serie. Las incidencias [#59](https://github.com/Hackerprod/Nexo/issues/59), [#60](https://github.com/Hackerprod/Nexo/issues/60) y [#61](https://github.com/Hackerprod/Nexo/issues/61) siguen contempladas en las sondas de conversión, las aperturas por bloque de salida y el uso del pseudoterminal.

#### Alcance del verificador

En copias de prueba, [`verify_results.py`](../bench/verify_results.py) rechazó una longitud de salida alterada y un control de C de 25.000 KiB. Aceptó, cambiando un único dato en cada ocasión, `resources.fields=[]`, `resources.control_kib=[200000,200000]`, `resources.unit.rss_kib=0`, `dialect.compiled.count=0` o `environment.code={}` de C. Recomiendo exigir presencia, cardinalidad y rangos de estas evidencias al validar una entrega. En esta revisión se cotejaron las muestras reales con las ejecuciones independientes, que sí contienen los datos completos.
