# Nexo.Math 0.1.0 · medición de CPU

Se verificaron 20 casos en AMD EPYC 9V74 80-Core Processor. La [auditoría](auditoría.json) recalculó los estadísticos y las sumas de control de los 2112 registros, incluidos calentamientos, calibraciones, comprobaciones de crecimiento y repeticiones.

Cada fila usa una serie completa de 15 rondas. El denominador de los cocientes es el tiempo del comparador. Un valor mayor que 1 indica que Nexo empleó más tiempo. Las cifras de una campaña de confirmación se identifican por el núcleo y nunca se mezclan con la serie inicial.

## Medianas por operación

Los tiempos se indican en ns. En V3 y M4 la operación es un par. En IA incluye las 256 filas. En LU-16 corresponde al lote de 16 vectores independientes. Las demás filas miden una llamada o el recorrido de factorización y solución indicado.

| Caso | Núcleo | Operaciones por muestra | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra | Control |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| V3-dot | 4 | 144572416 | 1,35 | 3,84 | 0,97 | 0,350 | 1,388 | — |
| V3-cross | 3 | 164364288 | 5,61 | 5,52 | 2,94 | 1,017 | 1,907 | — |
| M4-MM | 4 | 7077888 | 19,66 | 19,59 | 21,22 | 1,004 | 0,926 | — |
| M4-MV | 4 | 22151168 | 5,28 | 6,92 | 7,27 | 0,763 | 0,727 | — |
| MV | 4 | 6904 | 28342,33 | 20645,79 | 20808,19 | 1,373 | 1,362 | — |
| MM-32x32x32-reuso | 4 | 67516 | 10992,86 | 5542,69 | 3059,50 | 1,983 | 3,593 | — |
| MM-32x32x32-nueva | 3 | 159374 | 10467,04 | 5354,63 | 2954,17 | 1,955 | 3,543 | — |
| MM-128x128x128-reuso | 3 | 3868 | 476458,39 | 290994,49 | 118432,75 | 1,637 | 4,023 | — |
| MM-128x128x128-nueva | 4 | 1318 | 459412,66 | 290316,82 | 171044,86 | 1,582 | 2,686 | — |
| MM-256x256x256-reuso | 4 | 254 | 3451502,78 | 2633213,85 | 892409,44 | 1,311 | 3,868 | — |
| MM-256x256x256-nueva | 4 | 164 | 3470449,79 | 2554283,49 | 932521,49 | 1,359 | 3,722 | — |
| MM-63x97x31-reuso | 4 | 11998 | 57957,49 | 27807,75 | 12089,10 | 2,084 | 4,794 | — |
| MM-63x97x31-nueva | 4 | 11478 | 61232,99 | 28043,28 | 12274,78 | 2,184 | 4,989 | — |
| LU-1-64 | 4 | 10106 | 46001,01 | 24027,63 | 22711,37 | 1,915 | 2,025 | LU |
| LU-16-64 | 4 | 9434 | 63069,86 | 25036,88 | 23163,01 | 2,519 | 2,723 | 16 |
| SPD-1-64 | 3 | 30278 | 47389,02 | 17124,68 | 17549,28 | 2,767 | 2,700 | SPD |
| LU-1-128 | 3 | 2866 | 296363,97 | 174424,27 | 178823,23 | 1,699 | 1,657 | LU |
| LU-16-128 | 4 | 1804 | 234437,17 | 69934,90 | 68268,12 | 3,352 | 3,434 | 16 |
| SPD-1-128 | 4 | 1904 | 290753,93 | 77126,09 | 105613,19 | 3,770 | 2,753 | SPD |
| IA | 4 | 436 | 318802,01 | 610755,07 | 641425,89 | 0,522 | 0,497 | fila |

En los cocientes de sistemas se mide la llamada pública completa, con estas garantías y costes.

| Control | Nexo.Math | Eigen 3.4.0 | nalgebra 0.34.1 |
|---|---|---|---|
| LU | Forma cuadrada, finitud, umbral de pivote y copia interna. | PartialPivLU propietario. Presupone invertibilidad. | Copia con clone y LU parcial. Comprueba Option al resolver. |
| SPD | Ambos triángulos, simetría exacta, positividad y copia interna. | LLT inferior propietario con info(). | Copia con clone, triángulo inferior y Cholesky::new con Option. |
| 16 | Factor prestado, longitud y finitud de cada vector y control de los cocientes. | Factor prestado, solve materializado en un VectorXd por carga. | Factor prestado, LU::solve con Option y DVector por carga. |
| fila | Forma y finitud, máximo, exponenciales, suma de Neumaier y normalización. | Mismos controles, expresión por fila y suma de Neumaier. | Mismos controles y suma de Neumaier por fila. |

En LU y SPD se incluyen reservas y copia del factor, una resolución y liberación. En las tres modalidades de sistemas se incluye crear, consumir y liberar cada vector solución, las copias de los segundos miembros propias de la API y las validaciones correspondientes. Nexo controla la finitud y los cocientes en cada sustitución. Los factores de LU-16 se preparan fuera del intervalo.

## Trabajo por lote y producto

| Caso | Unidad | Nexo | Eigen | nalgebra |
|---|---|---:|---:|---:|
| MM-32x32x32-reuso | GFLOP/s | 5,96 | 11,82 | 21,42 |
| MM-32x32x32-nueva | GFLOP/s | 6,26 | 12,24 | 22,18 |
| MM-128x128x128-reuso | GFLOP/s | 8,80 | 14,41 | 35,42 |
| MM-128x128x128-nueva | GFLOP/s | 9,13 | 14,45 | 24,52 |
| MM-256x256x256-reuso | GFLOP/s | 9,72 | 12,74 | 37,60 |
| MM-256x256x256-nueva | GFLOP/s | 9,67 | 13,14 | 35,98 |
| MM-63x97x31-reuso | GFLOP/s | 6,54 | 13,63 | 31,34 |
| MM-63x97x31-nueva | GFLOP/s | 6,19 | 13,51 | 30,87 |
| LU-16-64 | ns por resolución | 3941,87 | 1564,80 | 1447,69 |
| LU-16-128 | ns por resolución | 14652,32 | 4370,93 | 4266,76 |

Para MM se cuentan 2mkn operaciones de punto flotante por producto.

## Dispersión y memoria del proceso

Cada celda contiene MAD en porcentaje de la mediana, p90 en ns por operación y RSS máximo en KiB. El RSS incluye carga de datos y ejecución. Las garantías del núcleo se revisan por separado en [costes](costes.txt). [Selección](selección.json) contiene también la MAD y el p90 en ns por muestra.

| Caso | Nexo | Eigen | nalgebra |
|---|---:|---:|---:|
| V3-dot | 3,66 % · 1,47 · 13184 | 3,55 % · 5,41 · 8552 | 3,52 % · 1,55 · 19736 |
| V3-cross | 3,07 % · 5,78 · 13184 | 2,10 % · 5,74 · 8672 | 2,22 % · 3,26 · 19712 |
| M4-MM | 3,26 % · 21,75 · 9088 | 3,59 % · 22,54 · 6248 | 3,83 % · 23,99 · 13588 |
| M4-MV | 3,71 % · 5,87 · 6016 | 4,71 % · 8,31 · 5088 | 3,59 % · 8,34 · 8972 |
| MV | 3,46 % · 30421,91 · 3840 | 4,43 % · 25762,31 · 3208 | 1,51 % · 21923,64 · 5884 |
| MM-32x32x32-reuso | 2,67 % · 11447,55 · 768 | 2,93 % · 6042,53 · 1800 | 3,03 % · 3428,27 · 1456 |
| MM-32x32x32-nueva | 2,52 % · 10860,22 · 896 | 3,19 % · 5667,87 · 1920 | 4,14 % · 3118,04 · 1408 |
| MM-128x128x128-reuso | 3,16 % · 517536,49 · 1920 | 2,31 % · 305212,47 · 2568 | 2,85 % · 124065,85 · 3056 |
| MM-128x128x128-nueva | 3,48 % · 478058,91 · 2048 | 3,25 % · 299964,53 · 2568 | 3,94 % · 184593,33 · 3252 |
| MM-256x256x256-reuso | 0,84 % · 3477124,46 · 5376 | 3,91 % · 2765265,29 · 5352 | 2,59 % · 987243,60 · 8608 |
| MM-256x256x256-nueva | 4,14 % · 3727514,49 · 5892 | 2,95 % · 2862995,61 · 5232 | 4,74 % · 963645,72 · 9140 |
| MM-63x97x31-reuso | 1,36 % · 60235,76 · 1024 | 2,37 % · 29420,12 · 2048 | 2,82 % · 12360,73 · 1804 |
| MM-63x97x31-nueva | 4,16 % · 66887,28 · 1024 | 3,00 % · 30379,82 · 1928 | 2,43 % · 12868,84 · 1792 |
| LU-1-64 | 1,76 % · 52006,75 · 896 | 1,75 % · 24615,98 · 1804 | 1,35 % · 23746,80 · 1532 |
| LU-16-64 | 1,53 % · 65244,41 · 1024 | 2,84 % · 25989,49 · 1804 | 2,24 % · 24420,48 · 1536 |
| SPD-1-64 | 2,14 % · 50811,41 · 896 | 1,98 % · 18199,23 · 1804 | 3,96 % · 19727,79 · 1400 |
| LU-1-128 | 2,76 % · 309381,50 · 1536 | 1,68 % · 187032,20 · 2192 | 2,82 % · 195444,36 · 2284 |
| LU-16-128 | 2,35 % · 240112,54 · 1664 | 2,55 % · 74885,22 · 2312 | 3,59 % · 72256,21 · 2428 |
| SPD-1-128 | 2,08 % · 304523,65 · 1408 | 3,80 % · 82903,07 · 2064 | 4,17 % · 112748,89 · 2172 |
| IA | 3,45 % · 342541,67 · 2048 | 1,44 % · 704317,56 · 2440 | 3,51 % · 687574,80 · 3072 |

## Series repetidas

Se conservaron las muestras lentas. El estado «recalibrar» indica que hubo al menos una muestra inferior a 100 ms. «Repetir por dispersión» indica una MAD relativa superior al 5 %. Si se repitió la dispersión, la serie inicial quedó inconclusa. La confirmación utilizó otro núcleo y una duración objetivo inicial 3,5 veces mayor.

| Caso | Serie inicial | Confirmación |
|---|---|---|
| V3-cross | repetir por dispersión → inconcluso | verificado |
| MM-32x32x32-reuso | recalibrar → verificado | — |
| MM-32x32x32-nueva | repetir por dispersión → inconcluso | verificado |
| MM-128x128x128-reuso | repetir por dispersión → inconcluso | verificado |
| MM-128x128x128-nueva | repetir por dispersión → verificado | — |
| MM-256x256x256-reuso | repetir por dispersión → verificado | — |
| LU-1-64 | repetir por dispersión → verificado | — |
| LU-16-64 | repetir por dispersión → verificado | — |
| SPD-1-64 | repetir por dispersión → inconcluso | verificado |
| LU-1-128 | repetir por dispersión → inconcluso | verificado |

## Ensayo dirigido de vectorización

En 13 casos el cociente excedió 2 frente a algún comparador. Cada cifra siguiente es el tiempo de la variante de control dividido por el de su binario original, en pares alternados. Se verifican todas las salidas de las variantes. Son mediciones auxiliares con siete repeticiones tras el calentamiento. No sustituyen las rondas de la tabla principal.

| Caso | Nexo sin vectorización de GCC | Eigen sin SIMD ni vectorización de GCC | nalgebra con ruta base y sin autovectorización |
|---|---:|---:|---:|
| MM-32x32x32-reuso | 2,25 | 1,71 | 4,08 |
| MM-32x32x32-nueva | 1,75 | 2,30 | 3,72 |
| MM-128x128x128-reuso | 2,70 | 1,52 | 5,92 |
| MM-128x128x128-nueva | 3,13 | 1,90 | 4,37 |
| MM-256x256x256-reuso | 4,72 | 1,38 | 5,46 |
| MM-256x256x256-nueva | 3,25 | 1,88 | 5,73 |
| MM-63x97x31-reuso | 2,45 | 1,70 | 4,70 |
| MM-63x97x31-nueva | 2,82 | 1,97 | 5,39 |
| LU-1-64 | 2,01 | 1,66 | 1,55 |
| LU-16-64 | 0,91 | 1,21 | 1,30 |
| SPD-1-64 | 1,13 | 1,64 | 1,39 |
| LU-16-128 | 1,00 | 1,32 | 1,53 |
| SPD-1-128 | 1,10 | 1,88 | 1,17 |

Los cambios de tiempo miden el efecto conjunto de cada variante dentro de su propio programa. No separan el coste de la disposición, el bloqueo por teselas, las comprobaciones y las copias entre bibliotecas. El [registro de compilación](diagnóstico/compilación.json) identifica el C emitido, los bucles y las opciones de control. Los recuentos estáticos de índices incluyen las rutas de respaldo y no representan comprobaciones por operación.
