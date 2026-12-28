# Nexo.Math 0.1.0 · medición de CPU

Paquete `nexomath` fijado por [el entorno](entorno.json) con SHA-256 `sha256:e4ec742e8c4fc1cbc798cb0b606b60c5d748cb58d860e9cc8ba46bebbcdfe6bd`.

Se verificaron 20 casos en AMD EPYC 9V74 80-Core Processor. La [auditoría](auditoría.json) recalculó los estadísticos y las sumas de control de los 2284 registros, incluidos calentamientos, calibraciones, comprobaciones de crecimiento y repeticiones.

Cada fila usa una serie completa de 15 rondas. El denominador de los cocientes es el tiempo del comparador. Un valor mayor que 1 indica que Nexo empleó más tiempo. Las cifras de una campaña de confirmación se identifican por el núcleo y nunca se mezclan con la serie inicial.

## Medianas por operación

Los tiempos se indican en ns. En V3 y M4 la operación es un par. En IA incluye las 256 filas. En LU-16 corresponde al lote de 16 vectores independientes. Las demás filas miden una llamada o el recorrido de factorización y solución indicado.

| Caso | Núcleo | Operaciones por muestra | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra | Control |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| V3-dot | 2 | 1265500160 | 1,28 | 3,59 | 0,92 | 0,356 | 1,383 | — |
| V3-cross | 2 | 221773824 | 5,46 | 5,44 | 3,09 | 1,004 | 1,770 | — |
| M4-MM | 2 | 57163776 | 17,98 | 17,47 | 20,11 | 1,029 | 0,894 | — |
| M4-MV | 1 | 56475648 | 5,03 | 6,32 | 6,71 | 0,795 | 0,749 | — |
| MV | 1 | 10680 | 27613,04 | 18951,81 | 19438,41 | 1,457 | 1,421 | — |
| MM-32x32x32-reuso | 2 | 233818 | 10219,62 | 5207,01 | 2844,89 | 1,963 | 3,592 | — |
| MM-32x32x32-nueva | 2 | 365000 | 10123,07 | 5237,69 | 2904,78 | 1,933 | 3,485 | — |
| MM-128x128x128-reuso | 1 | 1872 | 437415,03 | 253679,70 | 104305,54 | 1,724 | 4,194 | — |
| MM-128x128x128-nueva | 1 | 1280 | 449008,99 | 272130,76 | 160683,85 | 1,650 | 2,794 | — |
| MM-256x256x256-reuso | 2 | 792 | 3245440,99 | 2390873,21 | 836101,78 | 1,357 | 3,882 | — |
| MM-256x256x256-nueva | 1 | 224 | 3259049,42 | 2487606,98 | 865730,03 | 1,310 | 3,765 | — |
| MM-63x97x31-reuso | 1 | 12888 | 60348,76 | 28251,59 | 12007,06 | 2,136 | 5,026 | — |
| MM-63x97x31-nueva | 1 | 15322 | 61262,54 | 28085,63 | 12666,19 | 2,181 | 4,837 | — |
| LU-1-64 | 1 | 6822 | 55217,98 | 24999,30 | 23875,52 | 2,209 | 2,313 | LU |
| LU-16-64 | 1 | 13386 | 63613,89 | 24891,72 | 23742,07 | 2,556 | 2,679 | 16 |
| SPD-1-64 | 1 | 12454 | 44263,72 | 16128,75 | 16426,31 | 2,744 | 2,695 | SPD |
| LU-1-128 | 1 | 1844 | 309158,94 | 159940,96 | 165912,23 | 1,933 | 1,863 | LU |
| LU-16-128 | 1 | 3000 | 224924,10 | 67480,56 | 65400,26 | 3,333 | 3,439 | 16 |
| SPD-1-128 | 1 | 1734 | 286374,08 | 75721,09 | 104977,65 | 3,782 | 2,728 | SPD |
| IA | 1 | 658 | 306739,56 | 590942,98 | 612389,41 | 0,519 | 0,501 | fila |

En los cocientes de sistemas se mide la llamada pública completa, con estas garantías y costes.

| Control | Nexo.Math | Eigen 3.4.0 | nalgebra 0.34.1 |
|---|---|---|---|
| LU | Forma cuadrada, finitud, umbral de pivote, copia interna y producto escalado de la diagonal de U. | PartialPivLU propietario. Presupone invertibilidad. | Copia con clone y LU parcial. Comprueba Option al resolver. |
| SPD | Ambos triángulos, simetría exacta, positividad y copia interna. | LLT inferior propietario con info(). | Copia con clone, triángulo inferior y Cholesky::new con Option. |
| 16 | Factor prestado, longitud y finitud de cada vector y control de los cocientes. | Factor prestado, solve materializado en un VectorXd por carga. | Factor prestado, LU::solve con Option y DVector por carga. |
| fila | Forma y finitud, máximo, exponenciales, suma de Neumaier y normalización. | Mismos controles, expresión por fila y suma de Neumaier. | Mismos controles y suma de Neumaier por fila. |

En LU y SPD se incluyen reservas y copia del factor, una resolución y liberación. En las tres modalidades de sistemas se incluye crear, consumir y liberar cada vector solución, las copias de los segundos miembros propias de la API y las validaciones correspondientes. Nexo controla la finitud y los cocientes en cada sustitución. Los factores de LU-16 se preparan fuera del intervalo.

## Trabajo por lote y producto

| Caso | Unidad | Nexo | Eigen | nalgebra |
|---|---|---:|---:|---:|
| MM-32x32x32-reuso | GFLOP/s | 6,41 | 12,59 | 23,04 |
| MM-32x32x32-nueva | GFLOP/s | 6,47 | 12,51 | 22,56 |
| MM-128x128x128-reuso | GFLOP/s | 9,59 | 16,53 | 40,21 |
| MM-128x128x128-nueva | GFLOP/s | 9,34 | 15,41 | 26,10 |
| MM-256x256x256-reuso | GFLOP/s | 10,34 | 14,03 | 40,13 |
| MM-256x256x256-nueva | GFLOP/s | 10,30 | 13,49 | 38,76 |
| MM-63x97x31-reuso | GFLOP/s | 6,28 | 13,41 | 31,55 |
| MM-63x97x31-nueva | GFLOP/s | 6,18 | 13,49 | 29,91 |
| LU-16-64 | ns por resolución | 3975,87 | 1555,73 | 1483,88 |
| LU-16-128 | ns por resolución | 14057,76 | 4217,53 | 4087,52 |

Para MM se cuentan 2mkn operaciones de punto flotante por producto.

## Dispersión y memoria del proceso

Cada celda contiene MAD en porcentaje de la mediana, p90 en ns por operación y RSS máximo en KiB. El RSS incluye carga de datos y ejecución. Las garantías del núcleo se revisan por separado en [costes](costes.txt). [Selección](selección.json) contiene también la MAD y el p90 en ns por muestra.

| Caso | Nexo | Eigen | nalgebra |
|---|---:|---:|---:|
| V3-dot | 3,62 % · 1,35 · 13184 | 1,31 % · 3,80 · 8556 | 4,12 % · 0,98 · 19840 |
| V3-cross | 2,45 % · 5,75 · 13192 | 2,82 % · 5,88 · 8676 | 2,89 % · 3,16 · 19852 |
| M4-MM | 2,75 % · 19,53 · 9088 | 2,96 % · 19,09 · 6252 | 2,01 % · 21,24 · 13568 |
| M4-MV | 3,17 % · 5,16 · 6024 | 2,39 % · 6,62 · 5088 | 2,41 % · 7,09 · 8960 |
| MV | 3,40 % · 28976,76 · 3848 | 3,09 % · 22539,00 · 3208 | 3,12 % · 20486,94 · 5936 |
| MM-32x32x32-reuso | 2,29 % · 10707,25 · 768 | 3,39 % · 5619,16 · 1920 | 2,39 % · 3105,43 · 1424 |
| MM-32x32x32-nueva | 1,41 % · 10338,89 · 896 | 1,15 % · 5386,73 · 1800 | 2,48 % · 3009,39 · 1404 |
| MM-128x128x128-reuso | 4,60 % · 499523,36 · 1920 | 3,30 % · 288042,42 · 2568 | 1,92 % · 142230,16 · 3072 |
| MM-128x128x128-nueva | 2,11 % · 475623,96 · 2056 | 4,84 % · 287552,84 · 2568 | 4,36 % · 172320,90 · 3260 |
| MM-256x256x256-reuso | 1,45 % · 3457096,41 · 5376 | 2,60 % · 2546808,51 · 5360 | 2,22 % · 882026,10 · 8616 |
| MM-256x256x256-nueva | 2,73 % · 3474411,04 · 5896 | 2,72 % · 2788991,89 · 5232 | 2,97 % · 916964,94 · 9144 |
| MM-63x97x31-reuso | 2,58 % · 63008,14 · 1032 | 1,17 % · 28602,44 · 1928 | 3,40 % · 13151,10 · 1804 |
| MM-63x97x31-nueva | 2,19 % · 62531,46 · 1032 | 1,00 % · 29370,79 · 2048 | 3,87 % · 13412,15 · 1784 |
| LU-1-64 | 4,67 % · 69700,33 · 896 | 3,79 % · 29264,36 · 1804 | 3,85 % · 29135,87 · 1552 |
| LU-16-64 | 2,87 % · 67018,77 · 1024 | 3,76 % · 25985,92 · 1804 | 3,82 % · 26046,34 · 1536 |
| SPD-1-64 | 2,86 % · 47225,31 · 896 | 4,88 % · 18091,29 · 1812 | 4,43 % · 17772,95 · 1404 |
| LU-1-128 | 1,80 % · 326374,51 · 1536 | 1,14 % · 164351,38 · 2192 | 3,53 % · 173174,19 · 2348 |
| LU-16-128 | 2,26 % · 232061,66 · 1664 | 1,74 % · 73883,40 · 2320 | 2,39 % · 69734,06 · 2444 |
| SPD-1-128 | 1,50 % · 294238,39 · 1416 | 1,88 % · 79807,56 · 2064 | 3,28 % · 109878,48 · 2188 |
| IA | 3,59 % · 345953,94 · 2048 | 2,59 % · 674873,67 · 2440 | 2,06 % · 664421,81 · 3072 |

## Series repetidas

Se conservaron las muestras lentas. El estado «recalibrar» indica que hubo al menos una muestra inferior a 100 ms. «Repetir por dispersión» indica una MAD relativa superior al 5 %. Si se repitió la dispersión, esa serie quedó inconclusa. Cada campaña posterior usa otro núcleo con una duración objetivo inicial 3,5 o 7 veces mayor. Solo se repiten los casos pendientes.

| Caso | Serie inicial | Confirmación | Ampliación |
|---|---|---|---|
| V3-dot | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — |
| V3-cross | repetir por dispersión → inconcluso | verificado | — |
| M4-MM | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — |
| M4-MV | repetir por dispersión → verificado | — | — |
| MM-32x32x32-reuso | repetir por dispersión → inconcluso | verificado | — |
| MM-32x32x32-nueva | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — |
| MM-256x256x256-reuso | repetir por dispersión → inconcluso | verificado | — |
| LU-16-64 | repetir por dispersión → verificado | — | — |
| LU-1-128 | repetir por dispersión → verificado | — | — |

## Ensayo dirigido de vectorización

En 13 casos el cociente excedió 2 frente a algún comparador. Cada cifra siguiente es el tiempo de la variante de control dividido por el de su binario original, en pares alternados. Se verifican todas las salidas de las variantes. Son mediciones auxiliares con siete repeticiones tras el calentamiento. No sustituyen las rondas de la tabla principal.

| Caso | Nexo sin vectorización de GCC | Eigen sin SIMD ni vectorización de GCC | nalgebra con ruta base y sin autovectorización |
|---|---:|---:|---:|
| MM-32x32x32-reuso | 1,52 | 1,65 | 3,64 |
| MM-32x32x32-nueva | 1,63 | 1,62 | 3,71 |
| MM-128x128x128-reuso | 1,43 | 1,78 | 5,44 |
| MM-128x128x128-nueva | 1,78 | 1,90 | 3,98 |
| MM-256x256x256-reuso | 1,96 | 1,55 | 5,33 |
| MM-256x256x256-nueva | 1,86 | 1,69 | 4,80 |
| MM-63x97x31-reuso | 1,42 | 1,88 | 4,44 |
| MM-63x97x31-nueva | 1,45 | 1,86 | 4,59 |
| LU-1-64 | 1,48 | 1,59 | 1,46 |
| LU-16-64 | 0,85 | 1,25 | 1,30 |
| SPD-1-64 | 1,11 | 1,58 | 1,34 |
| LU-16-128 | 1,00 | 1,29 | 1,54 |
| SPD-1-128 | 1,16 | 1,75 | 1,35 |

Los cambios de tiempo miden el efecto conjunto de cada variante dentro de su propio programa. No separan el coste de la disposición, el bloqueo por teselas, las comprobaciones y las copias entre bibliotecas. El [registro de compilación](diagnóstico/compilación.json) identifica el C emitido, los bucles y las opciones de control. Los recuentos estáticos de índices incluyen las rutas de respaldo y no representan comprobaciones por operación.
