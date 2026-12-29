# Resultados de Nexo.Compression

Código `328d3cf552a71eb3e721624ec01486d3494d26f9`. AMD EPYC 9V74 80-Core Processor, CPU lógica 2, Debian GNU/Linux 13 (trixie) y núcleo 6.18.64. Consultar el [protocolo y la interpretación](../README.md) antes de extrapolar las cifras.

Hay 2.180 configuraciones y 19.620 muestras. Las primeras 2 rondas calientan cada caso. De las 7 restantes se publican mediana y desviación absoluta mediana (±). Cada lote suma al menos 100 ms. El rendimiento cuenta bytes sin comprimir en ambos sentidos. RSS y control se expresan en KiB.

Todas las filas están en [medidas.tsv](medidas.tsv). [mejores.tsv](mejores.tsv) agrupa las comparaciones por tarea, formato, caso y variante. Las [huellas y bloques](cases.json), los [datos de ejecución](system.json) y las [muestras](samples) permiten auditar cada cálculo.

| Fase | Configuraciones | Muestras |
| --- | --- | --- |
| Memoria completa | 500 | 4.500 |
| Destino preasignado | 500 | 4.500 |
| Flujo de 64 KiB | 400 | 3.600 |
| Flujo de 4 KiB | 400 | 3.600 |
| Archivos | 124 | 1.116 |
| Mensajes | 220 | 1.980 |
| Memoria incremental | 36 | 324 |

## Escritura raw en memoria completa

El tamaño se expresa en bytes. La última columna enumera los motores con menor mediana de tiempo y menos bytes que la fila. La comparación usa ambas desigualdades estrictas.

| Caso | Estrategia | Bytes | Tamaño | µs | MiB/s | RSS | Control | Mejoran ambas |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | Fast | 6.708 | 0,64 % | 4.684,6 ± 215,7 | 213,5 | 2.600 | 1.816 | go-1, go-default, libdeflate-1, libdeflate-6, rust-1, rust-6, rust-9, zlib-1, zlib-6, zlib-9 |
| Z | Store | 1.048.736 | 100,02 % | 178,6 ± 42,6 | 5.598,5 | 2.968 | 1.816 | — |
| R | Fast | 1.048.736 | 100,02 % | 36.702,4 ± 2.864,1 | 27,2 | 3.608 | 1.816 | go-1, go-default, libdeflate-1, libdeflate-12, libdeflate-6 |
| R | Store | 1.048.736 | 100,02 % | 152,0 ± 18,5 | 6.580,2 | 2.968 | 1.816 | — |
| L | Fast | 329.048 | 30,43 % | 27.691,0 ± 2.532,8 | 37,2 | 2.968 | 1.816 | go-1, go-default, libdeflate-1, libdeflate-6, rust-1, zlib-1, zlib-6 |
| L | Store | 1.081.509 | 100,02 % | 154,6 ± 20,9 | 6.671,9 | 2.968 | 1.816 | — |
| P | Fast | 11.897 | 1,13 % | 5.213,4 ± 144,0 | 192,0 | 2.604 | 1.816 | go-default, libdeflate-1, libdeflate-6, rust-6, rust-9, zlib-6 |
| P | Store | 1.049.765 | 100,02 % | 163,1 ± 16,8 | 6.136,5 | 2.968 | 1.816 | — |

En los empates de tamaño se da la velocidad y el RSS del más rápido entre los mínimos.

| Caso | Más rápido | MiB/s | Bytes | RSS | Más pequeño | Bytes | MiB/s | RSS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | Store | 5.598,5 | 1.048.736 | 2.968 | rust-6, rust-9, zlib-6, zlib-9 | 1.033 | 412,4 | 2.452 |
| R | Store | 6.580,2 | 1.048.736 | 2.968 | libdeflate-1 | 1.048.661 | 86,9 | 3.016 |
| L | Store | 6.671,9 | 1.081.509 | 2.968 | libdeflate-12 | 150.738 | 3,5 | 7.508 |
| P | Store | 6.136,5 | 1.049.765 | 2.968 | rust-6, rust-9, zlib-9 | 5.755 | 276,1 | 2.580 |

### Salidas de tamaño más cercano a Fast

Se elige la opción externa con menor diferencia absoluta de bytes. El desempate favorece el menor tiempo. El cambio de tamaño resta los bytes de Fast a los de esa opción. [cercanos.tsv](cercanos.tsv) aplica la misma regla a todas las tareas comparables.

| Caso | Fast bytes | MiB/s | RSS | Opción externa | Bytes | Cambio | MiB/s | RSS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | 6.708 | 213,5 | 2.600 | rust-1 | 4.816 | -1.892 | 3.636,0 | 2.580 |
| R | 1.048.736 | 27,2 | 3.608 | go-9 | 1.048.738 | 2 | 71,3 | 11.784 |
| L | 329.048 | 37,2 | 2.968 | zlib-1-fijo | 351.452 | 22.404 | 143,6 | 2.332 |
| P | 11.897 | 192,0 | 2.604 | go-default | 9.057 | -2.840 | 250,9 | 7.304 |

## Lectura raw en memoria completa

Cada fila comparte una huella de entrada entre cinco lectores. En R, las variantes fija y dinámica contienen solo literales para forzar el tipo de bloque.

| Caso | Variante | Bytes | Nexo µs | MiB/s | RSS | Control | Más rápido | MiB/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | stored | 1.048.661 | 109,9 ± 9,1 | 9.097,9 | 2.968 | 1.816 | libdeflate | 26.656,5 |
| Z | fixed | 10.166 | 230,2 ± 16,0 | 4.344,1 | 1.980 | 912 | libdeflate | 16.509,1 |
| Z | dynamic | 1.033 | 221,4 ± 26,0 | 4.516,9 | 1.976 | 920 | libdeflate | 5.913,5 |
| Z | store | 1.048.736 | 102,6 ± 13,6 | 9.749,2 | 2.968 | 1.816 | libdeflate | 25.254,4 |
| Z | fast | 6.708 | 245,7 ± 36,9 | 4.069,2 | 1.976 | 920 | libdeflate | 10.216,2 |
| R | stored | 1.048.661 | 119,5 ± 16,5 | 8.368,1 | 2.968 | 1.816 | libdeflate | 23.994,8 |
| R | fixed | 1.106.019 | 10.609,1 ± 1.162,9 | 94,3 | 2.968 | 1.816 | libdeflate | 260,8 |
| R | dynamic | 1.049.227 | 13.198,8 ± 1.271,8 | 75,8 | 2.968 | 1.816 | libdeflate | 295,4 |
| R | store | 1.048.736 | 109,6 ± 6,4 | 9.124,3 | 2.968 | 1.816 | libdeflate | 25.470,1 |
| R | fast | 1.048.736 | 104,5 ± 8,8 | 9.573,7 | 2.968 | 1.816 | libdeflate | 25.619,9 |
| L | stored | 1.081.434 | 111,5 ± 10,5 | 9.247,8 | 2.968 | 1.816 | libdeflate | 26.676,4 |
| L | fixed | 351.452 | 5.656,2 ± 168,8 | 182,3 | 2.328 | 1.048 | libdeflate | 1.056,8 |
| L | dynamic | 221.896 | 5.193,4 ± 397,6 | 198,6 | 2.200 | 1.048 | libdeflate | 1.561,7 |
| L | store | 1.081.509 | 104,2 ± 9,5 | 9.896,0 | 2.968 | 1.816 | libdeflate | 26.507,7 |
| L | fast | 329.048 | 6.054,4 ± 883,2 | 170,3 | 2.328 | 1.048 | libdeflate | 1.020,6 |
| P | stored | 1.049.685 | 131,6 ± 10,1 | 7.606,2 | 2.968 | 1.816 | libdeflate | 25.880,2 |
| P | fixed | 19.302 | 353,5 ± 11,2 | 2.831,5 | 1.992 | 920 | libdeflate | 14.301,7 |
| P | dynamic | 7.033 | 901,3 ± 98,0 | 1.110,6 | 1.980 | 920 | libdeflate | 17.560,2 |
| P | store | 1.049.765 | 104,7 ± 10,5 | 9.558,4 | 2.968 | 1.816 | libdeflate | 24.971,4 |
| P | fast | 11.897 | 857,4 ± 82,2 | 1.167,4 | 1.984 | 920 | libdeflate | 18.076,1 |

## Mensajes raw y cadenas de búsqueda

Los mensajes son prefijos de L. C contiene 128 KiB con prefijos ABC y continuaciones distintas. La lectura recibe el mismo flujo zlib de nivel 6 sin envoltura. Todas las latencias están en µs.

| Caso | Original | Fast bytes | Fast µs | Store bytes | Store µs | Leer µs |
| --- | --- | --- | --- | --- | --- | --- |
| m0 | 0 | 2 | 16,54 ± 2,58 | 5 | 1,423 ± 0,178 | 1,460 ± 0,246 |
| m1 | 1 | 3 | 11,38 ± 1,16 | 6 | 1,516 ± 0,151 | 1,441 ± 0,270 |
| m32 | 32 | 22 | 13,44 ± 1,43 | 37 | 1,438 ± 0,110 | 1,822 ± 0,350 |
| m256 | 256 | 86 | 14,69 ± 1,18 | 261 | 1,749 ± 0,498 | 5,134 ± 0,305 |
| m4096 | 4.096 | 1.212 | 78,45 ± 28,63 | 4.101 | 2,161 ± 0,345 | 24,38 ± 3,59 |
| m32767 | 32.767 | 9.248 | 583,7 ± 63,8 | 32.772 | 8,354 ± 0,977 | 173,0 ± 30,4 |
| m32768 | 32.768 | 9.248 | 700,7 ± 70,8 | 32.773 | 8,988 ± 1,217 | 156,3 ± 4,5 |
| m32769 | 32.769 | 9.250 | 654,3 ± 48,7 | 32.779 | 7,523 ± 0,823 | 164,4 ± 26,8 |
| m65535 | 65.535 | 18.453 | 1.462,6 ± 146,7 | 65.545 | 16,16 ± 2,56 | 335,0 ± 36,3 |
| m65536 | 65.536 | 18.454 | 1.506,1 ± 125,2 | 65.546 | 16,84 ± 1,01 | 368,2 ± 76,4 |
| C | 131.072 | 50.303 | 3.185,7 ± 222,7 | 131.092 | 17,78 ± 3,48 | 954,6 ± 166,7 |

## Destinos y flujos gzip

Velocidad de Nexo en MiB/s. Cada tiempo de flujo incluye la validación FNV-1a. El tiempo de esa validación sobre bytes ya disponibles figura aparte, en µs. La lectura multi recorre dos miembros.

| Caso | Operación | Bytes | Completo | Destino | 64 KiB | FNV µs | 4 KiB | FNV µs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | Fast | 6.726 | 156,1 | 157,4 | 156,3 | 13,2 | 167,8 | 12,2 |
| Z | Lectura dinámica | 1.051 | 649,5 | 610,9 | 303,7 | 1.875,7 | 284,3 | 2.135,7 |
| Z | Lectura multi | 1.086 | 696,1 | 556,7 | 279,2 | 1.875,7 | 310,0 | 2.135,7 |
| R | Fast | 1.048.754 | 25,7 | 23,6 | 25,4 | 2.495,1 | 23,4 | 1.927,7 |
| R | Lectura dinámica | 1.049.245 | 68,4 | 64,2 | 48,3 | 1.942,1 | 58,6 | 1.965,4 |
| R | Lectura multi | 1.048.932 | 639,8 | 654,8 | 245,3 | 1.942,1 | 259,9 | 1.965,4 |
| L | Fast | 329.066 | 34,1 | 33,0 | 27,6 | 621,0 | 33,9 | 607,0 |
| L | Lectura dinámica | 221.914 | 147,8 | 159,1 | 116,5 | 1.700,6 | 127,3 | 1.871,3 |
| L | Lectura multi | 222.108 | 166,9 | 154,6 | 106,6 | 1.700,6 | 127,3 | 1.871,3 |
| P | Fast | 11.915 | 136,1 | 144,5 | 112,8 | 23,3 | 133,1 | 21,5 |
| P | Lectura dinámica | 7.051 | 415,6 | 387,5 | 241,4 | 1.897,4 | 243,8 | 2.152,4 |
| P | Lectura multi | 7.450 | 438,8 | 466,2 | 233,8 | 1.897,4 | 240,1 | 2.152,4 |

## Archivos gzip

Tiempo desde la apertura hasta el cierre, con caché del sistema. Las aperturas y las copias de prefijos pertenecen al trabajador Nexo. La escritura usa Fast en Nexo y el nivel 6 en GNU gzip. La referencia de GNU gzip incluye crear el proceso.

| Caso | Operación | Nexo bytes | Nexo µs | MiB/s | Aperturas | Copias | Bytes copiados | GNU bytes | GNU µs | MiB/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | Escritura | 6.726 | 9.150,5 ± 860,5 | 109,3 | 19 | 17 | 6.726 | 1.051 | 10.129,4 ± 1.151,0 | 98,7 |
| Z | Lectura dinámica | 1.051 | 2.665,2 ± 339,4 | 375,2 | 18 | 0 | 0 | 1.051 | 11.760,6 ± 2.381,2 | 85,0 |
| Z | Lectura multi | 1.086 | 1.987,7 ± 213,9 | 503,1 | 18 | 0 | 0 | 1.086 | 11.316,7 ± 457,0 | 88,4 |
| R | Escritura | 1.048.754 | 57.013,9 ± 12.438,6 | 17,5 | 34 | 17 | 65.714 | 1.048.754 | 60.362,1 ± 7.334,1 | 16,6 |
| R | Lectura dinámica | 1.049.245 | 15.441,0 ± 1.456,2 | 64,8 | 19 | 17 | 1.048.576 | 1.049.245 | 13.683,9 ± 2.533,4 | 73,1 |
| R | Lectura multi | 1.048.932 | 2.281,1 ± 195,6 | 438,4 | 19 | 17 | 1.048.576 | 1.048.932 | 10.054,2 ± 1.564,4 | 99,5 |
| L | Escritura | 329.066 | 33.412,4 ± 7.746,5 | 30,9 | 20 | 18 | 329.066 | 221.924 | 42.435,7 ± 5.934,5 | 24,3 |
| L | Lectura dinámica | 221.914 | 8.877,4 ± 1.428,6 | 116,2 | 19 | 4 | 229.376 | 221.914 | 10.201,9 ± 1.394,1 | 101,1 |
| L | Lectura multi | 222.108 | 8.050,8 ± 764,0 | 128,1 | 19 | 4 | 229.376 | 222.108 | 10.193,9 ± 1.608,7 | 101,2 |
| P | Escritura | 11.915 | 7.886,7 ± 580,7 | 126,9 | 20 | 18 | 11.915 | 7.051 | 9.426,6 ± 1.067,0 | 106,2 |
| P | Lectura dinámica | 7.051 | 2.756,7 ± 285,9 | 363,1 | 19 | 1 | 1.024 | 7.051 | 9.269,2 ± 1.662,2 | 108,0 |
| P | Lectura multi | 7.450 | 3.290,6 ± 664,7 | 304,2 | 19 | 1 | 1.024 | 7.450 | 9.154,0 ± 1.219,9 | 109,3 |

## Memoria incremental con gzip

El control toca los búferes de la aplicación en un proceso independiente. La última columna toma el mínimo de 128 MiB menos el máximo de 8 MiB. Un valor positivo indica que las siete medidas mayores de entrada también tuvieron un RSS superior a todas las medidas menores. Los máximos de proceso incluyen el entorno de ejecución.

| Caso | Operación | Motor | RSS 8 | Control 8 | RSS 128 | Control 128 | Cambio | Separación |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R | Escribir | go-1 | 6.280 ± 128 | 3.184 | 3.976 ± 0 | 3.184 | -2.304 | -2.432 |
| R | Escribir | Store | 1.944 ± 0 | 1.816 | 1.944 ± 0 | 1.816 | 0 | 0 |
| R | Escribir | Fast | 2.584 ± 0 | 1.816 | 2.584 ± 0 | 1.816 | 0 | 0 |
| R | Escribir | rust-1 | 2.580 ± 0 | 2.196 | 2.580 ± 0 | 2.196 | 0 | 0 |
| R | Escribir | zlib-1-fijo | 2.064 ± 0 | 1.808 | 2.064 ± 0 | 1.808 | 0 | -4 |
| Z | Escribir | go-1 | 7.304 ± 60 | 3.184 | 4.616 ± 0 | 3.184 | -2.688 | -2.816 |
| Z | Escribir | Store | 1.944 ± 0 | 1.816 | 1.944 ± 0 | 1.816 | 0 | -12 |
| Z | Escribir | Fast | 2.652 ± 0 | 1.816 | 2.584 ± 0 | 1.816 | -68 | -80 |
| Z | Escribir | rust-1 | 2.580 ± 0 | 2.196 | 2.580 ± 0 | 2.196 | 0 | 0 |
| Z | Escribir | zlib-1-fijo | 2.064 ± 0 | 1.808 | 2.064 ± 0 | 1.808 | 0 | -4 |
| R | Leer | go | 4.104 ± 0 | 3.184 | 3.592 ± 0 | 3.184 | -512 | -640 |
| R | Leer | nexo | 1.944 ± 0 | 1.816 | 1.944 ± 0 | 1.816 | 0 | -8 |
| R | Leer | rust | 2.324 ± 0 | 2.196 | 2.264 ± 12 | 2.196 | -60 | -76 |
| R | Leer | zlib | 1.808 ± 0 | 1.808 | 1.808 ± 0 | 1.808 | 0 | -4 |
| Z | Leer | go | 2.696 ± 0 | 2.160 | 2.440 ± 0 | 2.160 | -256 | -256 |
| Z | Leer | nexo | 1.048 ± 0 | 916 | 1.048 ± 0 | 912 | 0 | -8 |
| Z | Leer | rust | 1.300 ± 0 | 1.172 | 1.300 ± 0 | 1.172 | 0 | -68 |
| Z | Leer | zlib | 804 ± 20 | 784 | 836 ± 0 | 784 | 32 | -52 |

### Réplica de la lectura zlib sobre Z

El par se repitió aparte después de observar una subida de mediana con intervalos solapados. Los controles y las muestras de ambos tamaños se conservan en [replica.tsv](samples/replica.tsv). La serie inicial conserva su resultado.

| Serie | RSS 8 | MAD 8 | RSS 128 | MAD 128 | Cambio |
| --- | --- | --- | --- | --- | --- |
| Principal | 804 | 20 | 836 | 0 | 32 |
| Réplica | 804 | 20 | 804 | 32 | 0 |

### Control de los búferes residentes

Al leer la variante externa almacenada de R en raw, la entrada es igual en ambas fases. El control con destino añade un MiB útil más el byte de comprobación del fin. Las columnas muestran las medianas de control en KiB.

| Motor | Entrada residente | Entrada y destino | Diferencia |
| --- | --- | --- | --- |
| nexo | 1.816 | 2.840 | 1.024 |
| zlib | 1.680 | 2.704 | 1.024 |
| libdeflate | 1.680 | 2.704 | 1.024 |
| go | 3.184 | 4.208 | 1.024 |
| rust | 2.196 | 3.220 | 1.024 |

### Capacidad del estado Nexo

En la prueba separada se cotejó la capacidad de todas las listas tras cada llamada, incluido el cierre. Los elementos U8, U32 e I64 ocuparon 1, 4 y 8 bytes. El tamaño del estado en línea incluye los descriptores de lista. La columna de listas incluye únicamente los elementos reservados.

| Estado | En línea, bytes | Listas al inicio | Listas al final | Llamadas verificadas |
| --- | --- | --- | --- | --- |
| reader | 504 | 44.110 | 44.110 | 4.628 |
| fast | 248 | 753.670 | 753.670 | 6.530 |
| store | 248 | 65.542 | 65.542 | 8.704 |

## Perfil separado

Cada fila aísla una operación sobre entradas ya residentes. La búsqueda incluye la selección de parejas, sus costes y la producción de tokens. Los tiempos de este perfil se miden en otro proceso y pueden solaparse con otros costes de una operación completa.

| Operación | Caso | Bytes | µs | MiB/s |
| --- | --- | --- | --- | --- |
| Inicializar lector | - | — | 1,177 ± 0,062 | — |
| Inicializar Store | - | — | 1,265 ± 0,170 | — |
| Inicializar Fast | - | — | 12,91 ± 0,60 | — |
| Copia contigua | R | 1.048.576 | 36,51 ± 4,32 | 27.391,3 |
| Adler-32 | R | 1.048.576 | 1.225,4 ± 58,7 | 816,1 |
| CRC-32 | R | 1.048.576 | 1.276,8 ± 24,1 | 783,2 |
| Lectura de códigos fijos | R | 1.048.576 | 20.980,8 ± 904,9 | 47,7 |
| Búsqueda y coste de tokens | Z | 1.048.576 | 4.469,1 ± 521,6 | 223,8 |
| Búsqueda y coste de tokens | R | 1.048.576 | 34.089,7 ± 4.957,1 | 29,3 |
| Búsqueda y coste de tokens | L | 1.081.344 | 25.298,4 ± 2.348,5 | 40,8 |
| Búsqueda y coste de tokens | P | 1.049.600 | 5.099,1 ± 482,5 | 196,3 |
| Búsqueda y coste de tokens | C | 131.072 | 2.726,9 ± 253,2 | 45,8 |

## Piloto de optimización

El factor divide la mediana anterior entre la posterior. Un valor menor que uno indica que el tiempo mediano aumentó. La serie principal conserva los tiempos de su propia ejecución.

| Caso | Antes µs | Después µs | Factor |
| --- | --- | --- | --- |
| `mensajes.c.raw.m1.-.nexo.1` | 126,1 ± 12,8 | 12,42 ± 0,84 | 10,16 |
| `mensajes.c.raw.m4096.-.nexo.1` | 214,5 ± 6,3 | 66,40 ± 1,62 | 3,23 |
| `conocido.c.raw.R.-.nexo.0` | 2.886,0 ± 81,2 | 122,3 ± 6,3 | 23,60 |
| `conocido.c.raw.R.-.nexo.1` | 33.723,7 ± 1.129,6 | 32.972,3 ± 1.038,9 | 1,02 |
| `conocido.c.raw.L.-.nexo.1` | 25.550,9 ± 348,1 | 26.072,7 ± 936,2 | 0,98 |
| `conocido.c.gzip.Z.-.nexo.0` | 5.569,1 ± 91,4 | 1.189,0 ± 27,4 | 4,68 |
| `conocido.d.raw.Z.dynamic.nexo.-` | 2.303,1 ± 45,3 | 202,0 ± 7,1 | 11,40 |
| `conocido.d.raw.R.stored.nexo.-` | 1.450,2 ± 45,1 | 78,77 ± 4,27 | 18,41 |
| `conocido.d.raw.R.fixed.nexo.-` | 19.160,7 ± 2.192,2 | 11.474,7 ± 1.317,0 | 1,67 |
| `conocido.d.raw.L.dynamic.nexo.-` | 6.709,9 ± 241,8 | 6.146,5 ± 107,1 | 1,09 |
| `conocido.d.raw.P.fixed.nexo.-` | 1.803,8 ± 20,7 | 322,8 ± 9,9 | 5,59 |
