# Serie C de BMP y QOI

Se midió la revisión `237b4d436ce34b039ae99afbf7db50c918718e22` con Nexo 0.9.0 `bc58b9b`, Rust 1.99.1 y GCC 14.2.0 en Linux x86-64, AMD EPYC 9V74, CPU de trabajo 2 y supervisión 0. Los [registros](results/) conservan los 350 procesos, con 1.596 ciclos de lote, sin intentos fallidos. El calendario completo tardó 25,562 s una vez realizados los controles previos. Se descartaron por diseño dos rondas de 25 procesos. El [auditor](README.md#auditoría-sin-red) validó los 300 registros restantes, las 50 agrupaciones por escala, 26 contrastes y las mutaciones del verificador.

**La serie no permite afirmar diferencias reproducibles de CPU.** De 50 grupos, 47 activaron al menos un criterio de incertidumbre. En 46 la MAD relativa superó el 5 %, en 11 el tramo vacío alcanzó el 5 % del lote y en cuatro falló la relación 2n/n. Hay solapamiento entre motivos. Pasaron individualmente dR2, jN1 y lN1. No hubo cambio de signo entre diferencias emparejadas medianas de CPU interior y exterior. Se mantuvieron todos los registros y se excluyeron afirmaciones de superioridad a partir de esta dispersión.

## Coste observado de Nexo

Medianas por operación en ms de CPU de proceso, con ambas lecturas y los dos tamaños de lote. El pico RSS es el máximo absoluto que devuelve `wait4` para cada hijo, resumido por la mediana de seis hijos en KiB. El primer valor de cada par corresponde a n y el segundo a 2n.

| Ruta | Trabajo | CPU exterior | CPU interior | Pico RSS |
|---|---|---:|---:|---:|
| a | Leer BGR24 | 0,828 / 1,061 | 0,806 / 1,045 | 5.528 / 5.528 |
| b | Escribir BGR24 | 1,002 / 1,054 | 0,989 / 1,042 | 5.528 / 5.528 |
| c | Leer paleta de 4 bits | 0,530 / 0,685 | 0,519 / 0,645 | 2.712 / 2.712 |
| d | Leer BGRA V5 | 1,045 / 1,292 | 1,014 / 1,285 | 7.064 / 7.064 |
| e | Leer QOI de ruido | 8,280 / 9,277 | 8,251 / 9,197 | 7.912 / 7.912 |
| f | Escribir QOI de ruido | 11,428 / 10,579 | 11,400 / 10,547 | 7.904 / 7.900 |
| g | Leer QOI de bandas | 8,156 / 9,213 | 8,141 / 9,202 | 7.192 / 7.192 |
| h | Escribir QOI de bandas | 13,730 / 14,156 | 13,717 / 14,150 | 7.184 / 7.064 |
| i | Leer BGR24 byte a byte | 13,162 / 18,549 | 13,078 / 18,522 | 1.176 / 1.176 |
| j | Escribir QOI byte a byte | 9,231 / 11,645 | 9,183 / 11,615 | 1.174 / 1.176 |
| k | Leer RLE8 | 0,708 / 0,436 | 0,521 / 0,425 | 3.224 / 3.218 |
| l | Escribir RGB565 | 30,116 / 26,930 | 30,077 / 26,770 | 4.758 / 4.758 |

El [análisis](results/analysis.json.gz) incluye todas las muestras, cuartiles inclusivos, MAD, duraciones, capacidades, megapíxeles y MiB por segundo de archivo y de ráster. Las razones siguientes son cocientes descriptivos de medianas de CPU exterior por operación. Los signos de los contrastes se calculan sobre diferencias emparejadas por ronda.

| Ruta | N/R, n y 2n | N/Q, n y 2n |
|---|---:|---:|
| a | 0,43 / 0,26 | — |
| b | 0,12 / 0,13 | — |
| c | 0,78 / 0,89 | — |
| d | 0,39 / 0,52 | — |
| e | 1,96 / 2,57 | 1,67 / 2,04 |
| f | 1,48 / 1,76 | 2,31 / 2,58 |
| g | 4,25 / 5,15 | 3,66 / 3,86 |
| h | 3,36 / 3,18 | 3,16 / 3,85 |
| k | 0,85 / 0,42 | — |

## Diagnóstico y decisión

En e, f, g y h se observaron razones superiores a dos en algún contraste. Se investigó el trabajo ejecutado con [contadores separados](diagnosis.py) en el C emitido. Sus resultados están en `build.paths.jobs` de [environment.json](results/environment.json). La sonda ejecutó también un ciclo fuera del calendario y comprobó que sus cuatro volcados eran los correctos. Se descartaron sus tiempos.

- En e y g intervienen una pasada seca y otra al destino. En f y h se mide y se escribe. En cada caso se solicita una sola lista y se inicializa en bloque. Para e y f las dos pasadas calculan 1.572.864 índices de caché por operación en las 786.432 muestras. En e el tramo rápido deja 6.254 aplicaciones individuales de operaciones. En f se procesan 6.890 muestras por la vía individual.
- En g el archivo de 116.847 bytes representa 6.220.800 de RGB. Las dos pasadas procesan 175.234 operaciones individuales y ejecutan 119.624 rellenos de repeticiones, con 3.244 entradas al avance del estado. Se inicializa la lista completa antes de entregar los píxeles. En h se cierran 116.822 tramos RUN y se procesan 58.412 cambios de muestra entre ambas pasadas. El consumidor pide una lista final de sólo 116.847 bytes. Los estados conservan cortes entre filas, el límite de RUN, la posición de errores y el presupuesto de cada operación.
- En i y j los fragmentos de un byte provocan 199.048 y 265.119 entradas al avance. Para producción conviene usar bloques reutilizables mayores. En l se recorren 787.200 muestras por la vía de cuantización, con 784.896 consultas a la vía por lotes. Una futura optimización puede seleccionar una rutina específica de RGB565 antes del bucle y comprobarla contra el barrido completo de palabras.

El recuento localiza operaciones adicionales y no asigna una fracción de tiempo a cada una. La decisión para esta versión es conservar las garantías de las rutas propias y el flujo tipado. Quien ya disponga de destino y acepte resultados provisionales hasta `End` puede usar el flujo de una pasada. Se recomienda investigar en una revisión posterior la reducción del trabajo por tramo RUN y el avance en bloques de RGB565. Una comparación específica de esos cambios requerirá otra serie y el mismo oráculo. No se repite la serie presente para elegir tiempos más favorables.

## Memoria

Pasaron los seis controles de páginas. Las medianas del aumento anónimo al preparar f fueron 3.149.824 bytes en N, 3.158.016 en R y 3.153.920 en Q, iguales en ambas escalas y a menos de 0,4 % de los 3.145.728 previstos. No se registró intercambio. En i y j el RSS inicial alcanza al menos la mitad del pico. Se evita atribuirlos al códec.

En f y h la mediana del pico de R alcanzó 11.832 y 15.288 KiB frente a unos 7.900 y 7.100 KiB en N. La referencia de Rust construye un vector intermedio antes de escribir el vector del cliente. En h, Q solicita hasta 8.294.422 bytes aunque entregue 116.847. La capacidad lógica no representa las páginas que llega a tocar. El aumento anónimo F menos S en h fue 0 KiB en N, 8.100 en R y 112 en Q. Una diferencia instantánea nula puede deberse a reutilización de páginas tras el calentamiento.

Ningún pico interpretable de N superó en un 25 % el del otro motor. Para C, en las dos escalas, el criterio de signos y márgenes dio picos menores de N frente a R en a, b, d, f, h y k, y mayores frente a Q en e, f, g y h. La variación F menos S fue menor frente a R en f y h. Estas son observaciones de un ejecutor. La afirmación de reproducibilidad exige además el consenso con la réplica independiente.

**Decisión sobre los picos.** En e, f, g y h, el pico de N fue entre un 4 % y un 6 % mayor que el de Q en las medianas de C. La línea base B ya difiere. En n se observaron 980 KiB de RSS inicial en N frente a 624–628 KiB en Q. En las mismas cuatro rutas, las diferencias de las medianas W menos P no superaron 36 KiB. Los datos son compatibles con una contribución del arranque y los recursos del proceso. Estas mediciones no separan causalmente el runtime, la pila ni el asignador. Se conserva el comportamiento en 0.3.0, incluida la reserva exacta y la validación previa, y se publican los picos absolutos para dimensionar procesos pequeños. Al comparar ejecuciones con otro compilador se deberá volver a medir la línea base en ese entorno. En particular, no se descuentan dos máximos para estimar la memoria de un algoritmo.
