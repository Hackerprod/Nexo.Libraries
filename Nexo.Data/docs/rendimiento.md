# Rendimiento de Nexo.Data 0.1.0

Los perfiles son **sintéticos**. La carga C compara cinco motores con los mismos archivos válidos. El ensayo M cambia el lector CSV de una aplicación de transacciones y conserva su carga JSONL, sus índices y sus consultas. El archivo histórico `Nexo-Real-App-Benchmark.zip` sigue ausente. Los tiempos históricos de la [propuesta](propuesta.md) corresponden a otro ensayo.

Con un trabajador, Data tardó 1,413 s de mediana en filtrar y agrupar los 6,4 millones de registros y 5,002 s en ordenar todos los pares y escribir su permutación. Ambos casos cumplieron sus objetivos de velocidad y memoria. En la aplicación mixta, cambiar el lector CSV aumentó el tiempo de carga un 30 % con un trabajador y un 14 % con cuatro. El RSS mediano por tubería disminuyó un 2 % y un 3 %, respectivamente.

## Entorno y lectura de las cifras

Linux x86-64 6.18.64, AMD EPYC 9V74, 16 GiB de memoria y cuota de cuatro CPU. Afinidad al procesador 0 para una tarea y a 0–3 para cuatro. Archivos locales en overlayfs, caché caliente, una operación por proceso. Se usó Nexo 0.9.0 en [4badaa41](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680), `build --no-hot` y GCC 14.2.0. Los comparadores fueron Polars 2.2.0, DuckDB 2.0.1, PyArrow 27.0.0 y pandas 2.2.3 sobre CPython 3.12.14 y NumPy 2.3.5.

Cada combinación empieza con una vuelta de calentamiento. Se toman cinco muestras para cada caso de 6.400.000 filas CSV y tres para 640.000 filas, C2 en archivo único y cada combinación de M. Los motores se intercalan y se rota el motor de arranque. Los tiempos se dan en segundos. El signo ± indica desviación absoluta mediana (MAD) respecto de la mediana. El [resumen de las series](../bench/results/summary.json) conserva mediana, MAD y máximo, cocientes de tiempo y memoria, CPU, duración de proceso y tasas de los motores de C. Las [instrucciones de reproducción](pruebas.md) explican el aislamiento del lanzador y las comprobaciones.

## C · CSV

Se vuelven a abrir los 64 archivos para cada operación. El cronómetro cubre la construcción del plan por operación, la apertura, el análisis, el cálculo y la escritura hasta cerrar la salida. La inicialización de los motores Python, sus importaciones y la comparación byte por byte quedan fuera de ese intervalo. El proceso completo incluye el arranque y las importaciones. El RSS es el máximo absoluto de cada proceso nuevo, sin sustracciones.

| Caso | Operación | Salida grande comprobada |
|---|---|---|
| C1 | Leer diez columnas y reducirlas | 126 bytes con el número de filas, siete sumas enteras y tres longitudes acumuladas de texto. La suma de identificadores es 20.480.003.200.000. |
| C2 | Filtrar por estado e importe, agrupar y ordenar | 781.511 filas elegidas, 20.000 grupos y 781.934 bytes. Se comprobaron también los primeros 30 grupos y el resultado completo con bloques de 2.048 filas. |
| C3 | Orden global por importe descendente e identificador ascendente | Permutación completa de 51.200.000 bytes. Data incluyó en su tiempo las 782 aperturas y cierres de salida por bloques. |
| C4 | Retener los 100 primeros del mismo orden | 800 bytes idénticos al prefijo de C3. Los primeros identificadores son 5.097.921, 636.487, 2.486.374 y 4.907.648. |

Los planes físicos de Polars se incluyen en `checks.plans`. El escaneo lee diez columnas en C1, tres en C2 con el filtro y dos en C3 y C4. En C4 aparecen además un predicado dinámico de importe y `top-k`. Data valida también las columnas omitidas y las filas que se descartan. El oráculo del dialecto comprueba los casos defectuosos por separado. Arrow usa el lector incremental de un hilo y combina subtotales. pandas usa el motor C en lotes de 50.000. En C4 ambos ordenan candidatos por lote antes del recorte global.

### Tiempos sobre 640.000 filas

[Muestras, entradas, salidas y planes](../bench/results/csv-640000.json). Se leyeron 43.265.482 bytes y C2 produjo 19.609 grupos a partir de 78.127 filas.

| Caso | Hilos | Data ± MAD | Polars | DuckDB | Arrow | pandas |
|---|---:|---:|---:|---:|---:|---:|
| C1 | 1 | 0,204 ± 0,012 | 0,138 | 0,268 | 0,192 | 1,816 |
| C2 | 1 | 0,169 ± 0,001 | 0,120 | 0,302 | 0,434 | 0,640 |
| C3 | 1 | 0,349 ± 0,024 | 0,251 | 0,285 | 0,484 | 0,879 |
| C4 | 1 | 0,185 ± 0,00023 | 0,095 | 0,244 | 0,443 | 0,696 |
| C2 | 4 | 0,095 ± 0,021 | 0,124 | 0,136 | — | — |

### Tiempos sobre 6.400.000 filas

[Muestras, entradas, salidas y planes](../bench/results/csv-6400000.json). Los 64 CSV suman 439.020.125 bytes. El control con cabecera única mide 439.016.030 bytes.

La sesión se interrumpió durante la primera serie de C3, sin control final de RSS. Del intento quedaron 14 líneas de progreso, registradas en `interruptions`, sin tiempos persistidos. Se descartó esa serie completa y se volvió a empezar C3 desde su calentamiento. El [registro de reanudación](../bench/results/reanudacion-csv.txt) muestra cómo se comprobaron el entorno, las fuentes, el archivo único, los 64 fragmentos, los resultados del oráculo y los controles antes de conservar C1 y C2. Las series pendientes se ejecutaron con la misma función `series` y el mismo binario. La reproducción ordinaria usa los comandos de la guía.

| Caso | Hilos | Data ± MAD | Polars | DuckDB | Arrow | pandas |
|---|---:|---:|---:|---:|---:|---:|
| C1 | 1 | 2,191 ± 0,106 | 1,214 | 2,446 | 2,018 | 13,353 |
| C2 | 1 | 1,413 ± 0,020 | 0,735 | 1,805 | 1,968 | 3,792 |
| C3 | 1 | 5,002 ± 0,671 | 5,368 | 2,986 | 4,121 | 11,853 |
| C4 | 1 | 1,942 ± 0,064 | 0,596 | 1,890 | 2,028 | 6,738 |
| C2 | 4 | 0,785 ± 0,151 | 0,536 | 0,905 | — | — |
| C2 único | 1 | 1,823 ± 0,022 | — | — | — | — |

Los dos objetivos de tiempo del perfil C se cumplieron en esta ejecución. En C2 la mediana de Data fue **1,92×** la de Polars, el más rápido de los tres comparadores de referencia. El objetivo era 2×. En C3 fue **1,68×** la de DuckDB, frente al objetivo de 3×. Las cinco muestras de Data en C3 variaron entre 4,18 y 6,34 segundos. Esta dispersión aconseja comparar series completas bajo las mismas condiciones.

### Proceso, capacidad y tasas de Data

Los tiempos de operación, proceso y CPU son medianas. Las tasas dividen las filas y los MiB leídos por la duración de la operación de cada muestra. El RSS se expresa en MiB y se muestra el máximo por serie, sin el calentamiento. Se comprobaron además las cuotas de cada ejecución de calentamiento.

| Caso | Hilos | Operación | Proceso | CPU | Filas/s | MiB/s | RSS máx. 640.000 | RSS máx. 6.400.000 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 | 1 | 2,191 | 2,200 | 2,175 | 2.920.913 | 191,1 | 8,88† | 8,88† |
| C2 | 1 | 1,413 | 1,415 | 1,414 | 4.529.428 | 296,3 | 8,88† | 8,88† |
| C3 | 1 | 5,002 | 5,005 | 4,958 | 1.279.452 | 83,7 | 35,76 | 344,71 |
| C4 | 1 | 1,942 | 1,947 | 1,919 | 3.294.856 | 215,5 | 8,88† | 8,88† |
| C2 | 4 | 0,785 | 0,788 | 2,591 | 8.147.751 | 533,0 | 8,88† | 11,03† |
| C2 único | 1 | 1,823 | 1,827 | 1,819 | 3.511.547 | 229,7 | — | 8,88† |

† Al menos una muestra de la serie tiene un RSS situado a 2 MiB o menos por encima del mayor control de arranque. En estos casos el lanzador puede determinar el pico observado y se omiten los cocientes de memoria. El límite se aplica al valor absoluto. En C1, C2 y C4 a un hilo se exige menos de 256 MiB por ejecución y menos de 64 MiB de crecimiento entre escalas. C3 exige menos de 1,5 GiB de RSS y C2 de archivo único exige menos de 256 MiB.

Los controles de los dos tamaños de C registraron 9.088 KiB. En C1, C2 y C4 a un hilo no se observó crecimiento al multiplicar las filas por diez. La capacidad máxima observada del búfer de entrada fue de 65.536 bytes en todas las muestras de Data. En C2 con cuatro tareas la mediana de operación fue menor y la CPU total fue mayor. El ensayo de archivo único comprueba la lectura acotada. Las diferencias de tiempo entre esas tres modalidades incluyen la variación de carga de la máquina antes y después de la interrupción.

### Cocientes de medianas sobre 6.400.000 filas

Cada cociente divide la mediana de Data por la mediana del motor de la columna. Los de tiempo comparan la operación y los de memoria el RSS máximo de los procesos. Se omiten los cocientes de RSS afectados por el arranque.

| Métrica | Caso | Hilos | Polars | DuckDB | Arrow | pandas |
|---|---|---:|---:|---:|---:|---:|
| Tiempo | C1 | 1 | 1,81× | 0,90× | 1,09× | 0,16× |
| Tiempo | C2 | 1 | 1,92× | 0,78× | 0,72× | 0,37× |
| Tiempo | C3 | 1 | 0,93× | 1,68× | 1,21× | 0,42× |
| Tiempo | C4 | 1 | 3,26× | 1,03× | 0,96× | 0,29× |
| Tiempo | C2 | 4 | 1,47× | 0,87× | — | — |
| RSS | C3 | 1 | 0,57× | 1,03× | 0,83× | 0,38× |

En Data, pasar del orden completo de C3 a los 100 primeros de C4 redujo la mediana de 5,002 a 1,942 s. Aun así, C4 mostró la mayor diferencia relativa con Polars. La selección acotada evita ordenar 6,4 millones de posiciones, pero Data tiene que recorrer la entrada completa y validar todas sus columnas. La alternativa más rápida en C4 leyó dos columnas y pudo aplicar un filtro dinámico en su plan. DuckDB informó de cero bytes temporales y cero bytes volcados en ambos tamaños. Su mayor pico de memoria de búfer fue de 161.652.736 bytes en C3.

## Antes y después de optimizar

El [ensayo pareado](../bench/results/profile-csv.json) alterna la revisión funcional `8def01c` y la optimizada `1dab808` sobre los mismos 6.400.000 registros, a un hilo. Ambas se compilaron con las mismas opciones. El [script](../tests/profile_csv.py) contrasta las fuentes de la segunda con los archivos actuales, comprueba las salidas y conserva una vuelta de calentamiento y cinco medidas por variante. Es una serie independiente de la comparación con los otros motores. La carga de la máquina varió entre series. Los porcentajes siguientes se calculan solo a partir de las medianas de esta tabla.

| Caso | Antes ± MAD | Después ± MAD | Reducción de tiempo |
|---|---:|---:|---:|
| C1 | 6,642 ± 0,128 | 2,695 ± 0,232 | 59,4 % |
| C2 | 3,400 ± 0,112 | 1,767 ± 0,155 | 48,0 % |
| C3 | 7,642 ± 0,282 | 5,156 ± 0,110 | 32,5 % |
| C4 | 3,333 ± 0,291 | 1,760 ± 0,227 | 47,2 % |

La huella del ejecutable optimizado coincide con la del binario de la serie principal. En C3 el pico de RSS del contraste pasó de 442,34 a 344,71 MiB, un 22,1 % menos. Para cada clave I64 obligatoria, la ordenación estable pasó de guardar el sentido de orden en cada par a elegir el comparador una vez por pasada. El par ocupa dos I64. El clasificador copia por tramos los vectores de enteros y bits alineados si cabe todo el bloque en sus cuotas.

La ejecución instrumentada de C4 comprobó el límite antes de cada inserción y después de cada fila. El montículo terminó con 100 candidatos tras recorrer 6.400.000 filas, sin rebasar los 100 en ningún momento. Su salida fue idéntica al prefijo del oráculo.

### Dónde se emplea la CPU

Los perfiles se tomaron en ejecuciones distintas con GNU gprofng 2.44. Los porcentajes corresponden a muestras exclusivas del contador de programa y pueden incluir funciones integradas por GCC. Cada porcentaje se refiere a su propia ejecución. Para medir el efecto de los cambios se usan los tiempos pareados.

- En C1, los símbolos `Integer` y `Reduce` reunían el 31,15 % de las muestras. El consumidor pasó a resolver directamente el resultado del acceso tipado y a construir el error con su ruta solo al fallar. En el perfil posterior ambos símbolos reunieron el 10,00 %.
- En C2, `Cursor.Scan` concentraba el 47,00 % y `DecimalAt` el 16,08 %. El lector combina el recorrido de campos sin citar con la acumulación provisional de enteros de hasta 18 cifras. El camino general sigue resolviendo signos incompletos, extremos, comillas y cortes. En el perfil posterior el escaneo conservó el mayor peso (46,10 %) y `DecimalAt` dejó de aparecer entre los símbolos con muestras exclusivas positivas. Validar ventanas UTF-8 de varias filas no mostró una mejora consistente. Se mantuvo la validación por registro. La conversión `Slice<U8>.ToText` aún representó un 6,46 % de muestras en C2 y materializa una copia en esta versión de [Nexo](https://github.com/Hackerprod/Nexo/issues/59).
- En C3, antes de optimizar, el sellado que construye y ordena la permutación representaba el 25,18 %. Después, el sellado (`Ranker.Seal`, 25,85 %) y la entrega por bloques de la permutación (`Ranker.Next`, 29,92 %) siguieron siendo los trabajos con mayor peso. La escritura de los identificadores incluye el coste de [reabrir la salida](https://github.com/Hackerprod/Nexo/issues/60).
- En C4, `Cursor.Scan` representó el 49,28 % antes y el 48,90 % después. Reducir la retención a 100 filas sigue requiriendo el escaneo de todo el archivo. Se preservaron las comprobaciones de estructura, UTF-8, nulidad, tipos y límites.

## M · Aplicación de transacciones

El [perfil mixto](../bench/results/mixed-6400000.json) conserva el programa [`otra.n`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/otra.n) como control. La integración cambia únicamente el camino CSV desde la apertura mediante el [adaptador](../bench/adapter.n.in). Cada fila recibe también las comprobaciones de dominio de `Keep`. Se conservan el camino JSONL, los índices, las consultas y la emisión. Por tanto, las consultas miden el efecto indirecto de cambiar la ingesta en ese programa.

Los 64 CSV contienen 3.200.000 filas y 885.892.301 bytes. Los 64 JSONL contienen otras 3.200.000 filas y 1.181.518.362 bytes. Cada CSV pasa por el lector de Data una sola vez en la integración. El contador de filas entregadas por el lector se compara por archivo con los hechos conservados antes de retornar y el programa suma estas longitudes en `ready`. Las 1.200 consultas incluyen 400 búsquedas por identificador con 40 ausencias, 400 consultas de cuenta con 203 intervalos sin resultados y 400 informes.

La primera línea ocupa 62 bytes. El control y la integración, con uno y cuatro trabajadores, reprodujeron los 850.282 bytes del oráculo en una verificación por tubería y en cada muestra por terminal. El medidor original devuelve el prefijo SHA-256 `8934e28967ef9a4f` de las respuestas sin la primera línea. El ensayo por FIFO comprueba que `ready` llega antes de enviar la primera consulta.

### Tiempo total, CPU y memoria por tubería

La fila de [`medir.py`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/medir.py) se conserva íntegra. Los campos `listo` y `consultas` de este medidor pueden desplazarse por el búfer de la tubería. Aquí se usan su tiempo total, CPU y memoria en GiB con el redondeo original.

| Hilos | CSV | Total ± MAD | CPU ± MAD | GiB mediana | GiB máximo |
|---:|---|---:|---:|---:|---:|
| 1 | Original | 10,567 ± 0,323 | 10,53 ± 0,32 | 2,932 | 2,932 |
| 1 | Data | 13,540 ± 0,856 | 13,46 ± 0,84 | 2,880 | 2,880 |
| 4 | Original | 4,345 ± 0,051 | 12,28 ± 0,28 | 3,135 | 3,195 |
| 4 | Data | 4,621 ± 0,241 | 14,40 ± 0,56 | 3,052 | 3,064 |

### Carga y consultas por pseudoterminal crudo

La carga se mide desde el lanzamiento hasta el LF de `ready`. Las consultas incluyen la emisión hasta el LF de la última respuesta. EOF y salida del hijo se miden desde el lanzamiento en esta misma serie. Las dos fases incluyen las escrituras del terminal y se interpretan juntas, separadas del total por tubería.

| Hilos | CSV | Carga ± MAD | Consultas ± MAD | Hasta EOF ± MAD | Proceso ± MAD |
|---:|---|---:|---:|---:|---:|
| 1 | Original | 9,494 ± 0,412 | 0,457 ± 0,002 | 9,956 ± 0,319 | 9,957 ± 0,318 |
| 1 | Data | 12,318 ± 0,358 | 0,406 ± 0,018 | 12,791 ± 0,400 | 12,791 ± 0,401 |
| 4 | Original | 3,654 ± 0,063 | 0,134 ± 0,005 | 3,844 ± 0,028 | 3,845 ± 0,028 |
| 4 | Data | 4,148 ± 0,106 | 0,126 ± 0,013 | 4,333 ± 0,062 | 4,333 ± 0,063 |

Cada tasa se calcula por muestra antes de tomar la mediana y la MAD. Para la carga se dividen 6.400.000 filas y 1.971,636 MiB por su duración. Para las consultas se dividen 1.200 respuestas por el tiempo de la segunda fase.

| Hilos | CSV | Filas/s ± MAD | MiB/s ± MAD | Consultas/s ± MAD |
|---:|---|---:|---:|---:|
| 1 | Original | 674.129 ± 29.479 | 207,7 ± 9,1 | 2.623 ± 14 |
| 1 | Data | 519.573 ± 14.667 | 160,1 ± 4,5 | 2.953 ± 140 |
| 4 | Original | 1.751.447 ± 30.811 | 539,6 ± 9,5 | 8.955 ± 308 |
| 4 | Data | 1.542.792 ± 40.598 | 475,3 ± 12,5 | 9.523 ± 945 |

### Objetivos de M

Cada fila compara las medianas de Data y del control a igual número de hilos. La carga y las consultas proceden del terminal, la memoria y la duración total de la tubería.

| Hilos | Carga (meta 1,5×) | Consultas (meta 1,1×) | Memoria (meta 1,1×) | Total |
|---:|---:|---:|---:|---:|
| 1 | 1,30× | 0,89× | 0,98× | 1,28× |
| 4 | 1,14× | 0,94× | 0,97× | 1,06× |

Se cumplieron las tres metas de M con uno y cuatro trabajadores. Con cuatro, la diferencia mediana de consultas fue de unos 8 ms y la MAD de la integración, 13 ms. La aplicación usa exactamente la misma lógica de consultas en los dos casos. Para atribuir efectos a la integración importan sobre todo los tiempos de carga e indexación y el consumo de memoria de todo el proceso.

Los controles de RSS al principio y al final de cada serie de M fueron de 0,012 GiB en la tubería y 9.088 KiB en el terminal. No hubo repeticiones por contaminación del lanzador. El máximo registrado por el banco al cerrar una serie fue de 3.108.330.988 bytes de archivos de trabajo, dentro del presupuesto de 8 GiB.

### Perfiles del lote mixto

Los [cuatro perfiles de CPU](../bench/results/profile-mixed.json) corresponden al lote entero con salida a archivo. El [script](../tests/profile_mixed.py) verifica de nuevo la referencia, el adaptador y los bytes de salida. Cada porcentaje de esta tabla expresa la fracción de muestras exclusivas del símbolo en la integración.

| Símbolo de la integración | Un hilo | Cuatro hilos |
|---|---:|---:|
| `JsonPart`, lector JSONL de la aplicación | 26,52 % | 29,78 % |
| `Cursor.Scan`, recorrido CSV de Data | 10,82 % | 13,38 % |
| `KeepBlock`, transferencia de columnas a la aplicación | 8,51 % | 7,14 % |
| `IdsOf`, índice de identificadores | 6,12 % | 5,99 % |

En el control, `ReadPart` reúne el 35,77 % de las muestras con un hilo y el 44,85 % con cuatro. El compilador puede integrar en ese símbolo varias etapas de lectura. También hay muestras en símbolos internos de la biblioteca C. Los porcentajes no separan de forma exacta el tiempo de cada lector.

El control abre un archivo entero con `fs.ReadBytes` y su lector específico transfiere campos directamente a `Keep`. La integración añade lectura por fragmentos, comprobación del esquema y construcción de columnas. Después `KeepBlock` lee los valores tipados, materializa los textos y comprueba las conversiones de desplazamientos y longitudes antes de llamar a `Keep`. La diferencia de carga incluye todos esos pasos. Una medida de la aplicación completa incluye además los hechos, el texto y los índices que se mantienen en memoria hasta responder las consultas.
