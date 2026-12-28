# Nexo.Math 0.1.0 · medición de CPU

Paquete `nexomath` con huella `sha256:0908a8227a37a237b386246a4f8daa3f202974bf3191f580b03c19afc62ef1d8`. CPU AMD EPYC 9V74 80-Core Processor. Se publican el [entorno](entorno.json), las [entradas](entradas.json), las [validaciones](validación.json) y la [identidad del controlador](continuación.json).

La [auditoría](auditoría.json) verificó 4460 registros y seleccionó 900 muestras de 20 casos. Se conservan todas las fases. Cada caso usa 15 rondas de una sola campaña y un mismo núcleo.

## Medianas por operación

Los tiempos se expresan en ns. Los cocientes dividen el tiempo de Nexo por el del comparador. Un valor mayor que 1 indica más tiempo en Nexo. En V3 y M4 se procesa un par, en IA una matriz de 256 filas y en LU-16 un lote de 16 cargas. Los otros casos miden una llamada completa.

| Caso | CPU | Operaciones por muestra | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra | Control |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| V3-dot | 2 | 1246625792 | 1,38 | 3,62 | 0,97 | 0,381 | 1,412 | — |
| V3-cross | 1 | 85590016 | 5,60 | 5,66 | 3,15 | 0,990 | 1,778 | — |
| M4-MM | 1 | 11288576 | 17,75 | 17,62 | 19,57 | 1,008 | 0,907 | — |
| M4-MV | 2 | 182108160 | 5,51 | 6,25 | 6,95 | 0,880 | 0,792 | — |
| MV | 0 | 148392 | 25429,41 | 18511,91 | 19402,06 | 1,374 | 1,311 | — |
| MM-32x32x32-reuso | 0 | 750906 | 10312,01 | 5196,18 | 2878,11 | 1,985 | 3,583 | — |
| MM-32x32x32-nueva | 2 | 232194 | 10179,62 | 5227,52 | 2806,38 | 1,947 | 3,627 | — |
| MM-128x128x128-reuso | 0 | 14280 | 441938,56 | 264130,78 | 106475,19 | 1,673 | 4,151 | — |
| MM-128x128x128-nueva | 3 | 7888 | 428001,36 | 268158,30 | 155750,87 | 1,596 | 2,748 | — |
| MM-256x256x256-reuso | 2 | 734 | 4553041,90 | 3237006,71 | 926027,44 | 1,407 | 4,917 | — |
| MM-256x256x256-nueva | 2 | 1116 | 3627244,63 | 2582059,78 | 873648,36 | 1,405 | 4,152 | — |
| MM-63x97x31-reuso | 2 | 56972 | 63532,05 | 28825,39 | 12047,62 | 2,204 | 5,273 | — |
| MM-63x97x31-nueva | 2 | 57240 | 63311,77 | 28018,74 | 12133,48 | 2,260 | 5,218 | — |
| LU-1-64 | 3 | 56586 | 51092,44 | 24594,24 | 23267,06 | 2,077 | 2,196 | LU |
| LU-16-64 | 1 | 14780 | 60604,30 | 23528,55 | 22607,18 | 2,576 | 2,681 | 16 |
| SPD-1-64 | 2 | 41038 | 44302,05 | 15803,73 | 16931,54 | 2,803 | 2,617 | SPD |
| LU-1-128 | 1 | 1202 | 331807,67 | 162422,43 | 166192,64 | 2,043 | 1,997 | LU |
| LU-16-128 | 2 | 12296 | 220258,33 | 70696,78 | 65331,70 | 3,116 | 3,371 | 16 |
| SPD-1-128 | 3 | 18132 | 289790,25 | 78679,08 | 105634,03 | 3,683 | 2,743 | SPD |
| IA | 1 | 686 | 318447,78 | 575372,82 | 623775,18 | 0,553 | 0,511 | fila |

Las comparaciones de sistemas incluyen las validaciones, reservas y liberaciones de cada API. Se presta el factor en LU-16. En LU y SPD se incluyen la copia, la factorización y una resolución. Cada vector solución se materializa, consume y libera dentro del reloj. Las copias de las cargas propias de la API y los controles de cada sustitución también están dentro del intervalo.

| Control | Nexo.Math | Eigen 3.4.0 | nalgebra 0.34.1 |
|---|---|---|
| LU | Forma cuadrada, finitud, umbral, copia y producto escalado de la diagonal de U. | PartialPivLU propietario, presupone invertibilidad. | clone, LU parcial y Option al resolver. |
| 16 | Longitud y finitud de cada carga, validación de cocientes. | solve materializado en VectorXd por carga. | LU::solve con Option y DVector por carga. |
| SPD | Simetría exacta de ambos triángulos, finitud, positividad y copia. | LLT inferior propietario con info(). | clone, triángulo inferior y Cholesky::new con Option. |
| fila | Forma, finitud, máximo, exponenciales, suma de Neumaier y normalización. | Mismos controles y suma por fila. | Mismos controles y suma por fila. |

## Productos y resoluciones

Los productos MM cuentan 2mkn operaciones de punto flotante. LU-16 divide el tiempo del lote entre 16.

| Caso | Unidad | Nexo | Eigen | nalgebra |
|---|---|---:|---:|---:|
| MM-32x32x32-reuso | GFLOP/s | 6,36 | 12,61 | 22,77 |
| MM-32x32x32-nueva | GFLOP/s | 6,44 | 12,54 | 23,35 |
| MM-128x128x128-reuso | GFLOP/s | 9,49 | 15,88 | 39,39 |
| MM-128x128x128-nueva | GFLOP/s | 9,80 | 15,64 | 26,93 |
| MM-256x256x256-reuso | GFLOP/s | 7,37 | 10,37 | 36,23 |
| MM-256x256x256-nueva | GFLOP/s | 9,25 | 13,00 | 38,41 |
| MM-63x97x31-reuso | GFLOP/s | 5,96 | 13,14 | 31,45 |
| MM-63x97x31-nueva | GFLOP/s | 5,98 | 13,52 | 31,23 |
| LU-16-64 | ns por resolución | 3787,77 | 1470,53 | 1412,95 |
| LU-16-128 | ns por resolución | 13766,15 | 4418,55 | 4083,23 |

## Dispersión y memoria

Cada celda contiene la MAD relativa en porcentaje, p90 en ns por operación y RSS máximo en KiB. El proceso incluye carga de datos y ejecución. El [informe de costes](costes.txt) verifica las reservas de los núcleos por separado. La [selección](selección.json) guarda también la mediana, la MAD y el p90 en ns por muestra.

| Caso | Nexo | Eigen | nalgebra |
|---|---:|---:|---:|
| V3-dot | 4,076 % · 1,52 · 13184 | 1,442 % · 3,67 · 8556 | 1,379 % · 1,03 · 19840 |
| V3-cross | 2,457 % · 6,12 · 13184 | 3,709 % · 5,98 · 8552 | 2,548 % · 3,27 · 19712 |
| M4-MM | 4,885 % · 19,52 · 9088 | 3,647 % · 18,99 · 6248 | 1,915 % · 21,00 · 13584 |
| M4-MV | 3,453 % · 6,32 · 6016 | 1,099 % · 6,55 · 5092 | 2,309 % · 7,20 · 8976 |
| MV | 2,694 % · 26362,26 · 3840 | 1,472 % · 18895,66 · 3208 | 1,830 % · 19704,74 · 5888 |
| MM-32x32x32-reuso | 0,929 % · 10590,95 · 768 | 2,321 % · 5486,89 · 1800 | 2,108 % · 2991,92 · 1420 |
| MM-32x32x32-nueva | 3,048 % · 13343,66 · 896 | 4,394 % · 6216,74 · 1920 | 1,766 % · 3097,67 · 1408 |
| MM-128x128x128-reuso | 1,475 % · 452234,36 · 1920 | 2,103 % · 270490,11 · 2568 | 2,149 % · 112881,50 · 3092 |
| MM-128x128x128-nueva | 1,613 % · 439622,60 · 2048 | 2,230 % · 283937,29 · 2568 | 1,974 % · 163836,72 · 3292 |
| MM-256x256x256-reuso | 4,159 % · 5502960,57 · 5376 | 4,458 % · 3477658,71 · 5236 | 3,343 % · 1119851,17 · 8632 |
| MM-256x256x256-nueva | 4,116 % · 3958422,51 · 5888 | 4,728 % · 2853522,12 · 5352 | 1,721 % · 908990,73 · 9120 |
| MM-63x97x31-reuso | 1,734 % · 66553,44 · 1024 | 1,163 % · 34144,10 · 1928 | 2,633 % · 12905,02 · 1792 |
| MM-63x97x31-nueva | 4,177 % · 67298,05 · 1032 | 3,638 % · 29759,71 · 2048 | 3,839 % · 12786,10 · 1792 |
| LU-1-64 | 1,978 % · 53810,46 · 896 | 2,356 % · 25371,25 · 1804 | 3,531 % · 24348,58 · 1552 |
| LU-16-64 | 1,858 % · 61854,05 · 1024 | 4,725 % · 26189,46 · 1804 | 3,270 % · 23946,66 · 1548 |
| SPD-1-64 | 3,614 % · 46193,51 · 904 | 3,623 % · 17261,21 · 1812 | 3,657 % · 18192,56 · 1392 |
| LU-1-128 | 4,708 % · 358075,47 · 1536 | 3,535 % · 177383,12 · 2192 | 3,792 % · 194662,34 · 2316 |
| LU-16-128 | 0,773 % · 222723,52 · 1664 | 4,251 % · 78403,42 · 2312 | 4,692 % · 78150,96 · 2432 |
| SPD-1-128 | 1,069 % · 294684,90 · 1408 | 3,715 % · 86190,95 · 2064 | 2,070 % · 107428,87 · 2176 |
| IA | 2,893 % · 352769,33 · 2056 | 3,005 % · 621532,16 · 2440 | 2,686 % · 680623,58 · 3104 |

## Historial por caso

Se recalibra si una muestra dura menos de 100 ms. Una MAD relativa superior al 5 % requiere repetir la serie completa. Un segundo exceso deja esa campaña inconclusa para el caso. Se conserva cada registro y el caso pasa a una CPU distinta con muestras más largas. Los enlaces llevan a los CSV.

| Caso | [inicial](muestras.csv) | [confirmación](confirmación/muestras.csv) | [ampliación](ampliación/muestras.csv) | [confirmación-larga](confirmación-larga/muestras.csv) |
| --- | --- | --- | --- | --- |
| V3-dot | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — | — |
| V3-cross | recalibrar → verificado | — | — | — |
| M4-MM | verificado | — | — | — |
| M4-MV | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — | — |
| MV | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | verificado |
| MM-32x32x32-reuso | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | verificado |
| MM-32x32x32-nueva | repetir por dispersión → inconcluso | verificado | — | — |
| MM-128x128x128-reuso | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | verificado |
| MM-128x128x128-nueva | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | verificado | — |
| MM-256x256x256-reuso | repetir por dispersión → inconcluso | verificado | — | — |
| MM-256x256x256-nueva | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — | — |
| MM-63x97x31-reuso | repetir por dispersión → inconcluso | verificado | — | — |
| MM-63x97x31-nueva | repetir por dispersión → inconcluso | verificado | — | — |
| LU-1-64 | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | verificado | — |
| LU-16-64 | repetir por dispersión → verificado | — | — | — |
| SPD-1-64 | repetir por dispersión → inconcluso | verificado | — | — |
| LU-1-128 | verificado | — | — | — |
| LU-16-128 | repetir por dispersión → inconcluso | repetir por dispersión → verificado | — | — |
| SPD-1-128 | repetir por dispersión → inconcluso | repetir por dispersión → inconcluso | verificado | — |
| IA | verificado | — | — | — |

## Control de vectorización

Se diagnosticaron 14 casos con al menos un cociente superior a 2. Se muestra el tiempo de la variante de control dividido por el de la original, con siete pares tras el calentamiento. Las [opciones](diagnóstico/compilación.json) identifican la compilación y el [contraste](contraste.json) verifica la equivalencia numérica. El cambio de tiempo mide el efecto conjunto de cada variante. No se separan las contribuciones de la disposición, copias, validaciones o bloqueo por teselas.

| Caso | Nexo sin vectorización | Eigen sin SIMD ni vectorización | nalgebra con ruta base sin autovectorización |
|---|---:|---:|---:|
| MM-32x32x32-reuso | 1,525 | 1,819 | 3,614 |
| MM-32x32x32-nueva | 1,579 | 1,451 | 3,650 |
| MM-128x128x128-reuso | 1,916 | 1,869 | 4,917 |
| MM-128x128x128-nueva | 1,963 | 1,791 | 3,786 |
| MM-256x256x256-reuso | 1,956 | 1,493 | 5,135 |
| MM-256x256x256-nueva | 1,844 | 1,713 | 5,672 |
| MM-63x97x31-reuso | 1,480 | 1,532 | 4,776 |
| MM-63x97x31-nueva | 1,416 | 1,818 | 4,659 |
| LU-1-64 | 1,348 | 1,724 | 1,402 |
| LU-16-64 | 1,037 | 1,315 | 1,345 |
| SPD-1-64 | 1,079 | 1,592 | 1,316 |
| LU-1-128 | 1,761 | 1,611 | 1,692 |
| LU-16-128 | 0,973 | 1,294 | 1,428 |
| SPD-1-128 | 1,190 | 1,510 | 1,292 |
