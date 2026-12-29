# CPU del lote y memoria residente en Nexo.Image 0.1.0

**El coste de preparar los respaldos se distingue del trabajo del lote. La CPU sigue mostrando demasiada dispersión para clasificar las bibliotecas.** Al copiar RGBA 1080p entre pasos distintos, Nexo consumió medianas de 11,528 ms de CPU en la preparación y 29,667 ms durante 32 copias. La memoria anónima aumentó 16.260 KiB en la preparación. Entre el inicio y el final del lote la mediana del cambio fue 0 KiB.

En [31 de 36 grupos](results/routes.csv) la desviación absoluta mediana (MAD) de CPU superó el 5 % de la mediana. Los nueve contrastes entre bibliotecas quedaron inconcluyentes a ambas escalas. En memoria, tres diferencias frente a Go conservaron el signo más allá del margen en todos los pares de las dos escalas. Para considerar reproducido un signo se requiere además el resultado de la ejecución independiente de D.

[Ejecutar la serie](ejecucion.md) · [Verificar y comparar](verificacion.md) · [Registros originales](results/records.jsonl.gz) · [Muestras por hijo](results/samples.csv) · [Estadísticos](results/statistics.csv) · [Pares](results/pairs.csv)

## Alcance y controles

Serie única de C del 29 de diciembre de 2026, con [instrumental de `9f11a56`](instrument.py) y la [propuesta validada](../../docs/validacion-propuesta-medicion.md). El [banco principal](../resultados.md) conserva los costes del proceso completo, incluidos sus picos de RSS y los umbrales de 0.1.0. Este complemento cubre las tres rutas principales de seis trabajos. Una operación incluye las adaptaciones, marcadores y lecturas que especifica el [apartado 6](../../docs/propuesta.md#6-banco-de-cpu-y-ram).

El [entorno](results/environment.json) fue Linux 6.18.64 x86-64, glibc 2.41 y AMD EPYC 9V74, con páginas de 4.096 bytes, cuota de cuatro CPU y límite de 16 GiB. Se usaron Nexo 0.9.0 en `4badaa41`, GCC 14.2.0, Rust 1.99.1 con image 0.25.10, Go 1.27.5 y Python 3.12.14. El coordinador ocupó la CPU 0 y cada hijo la 2. Al recibir A había dos hilos en Nexo, uno en Rust y tres en Go. La carga de un minuto registrada por hijo varió de 0,01 a 0,56. La afinidad no impide cambios de carga o de frecuencia.

- Se ejecutaron los [252 procesos previstos](results/manifest.csv) en **39,768 s** de los 180 disponibles, con un máximo individual de 0,765 s frente a 10 s. Las rondas 0 y 1 se conservaron como descartes. En las otras doce, cada trabajo tuvo seis bloques con n y seis con 2n. Cada orden de los tres motores apareció una vez por escala.
- [Las 216 muestras medidas](results/totals.json) comprendieron 180 observaciones de rutas de biblioteca L y 36 de controles C, con 37.754.532 operaciones por motor. En Go se separan los bucles manuales de traslado y expansión, y la envoltura de transferencia sin exclusividad. Ninguno decide un contraste L.
- Los hijos terminaron con estado cero. Se cotejaron sumas, tamaños, capacidades y todos los bytes, incluidos los centinelas. La ronda 0 añadió la comparación de **18 pares de volcados** con el [modelo independiente](../reference.py), 181.148.286 bytes. Sus huellas coincidieron con la [matriz](../results/correction/correction.csv).
- Las 1.764 señales llegaron en el orden A, B, P, W, E, S, F. Desde B se leyó dos veces por señal el reloj de CPU del proceso hijo, antes y después de cada instantánea de memoria. Son 3.024 lecturas y 1.512 instantáneas. Para X→Y se resta a la llegada de Y la salida de X. El intervalo interno original se conserva por separado.

## CPU entre S y F

B→P cubre la preparación. P→W incluye una vuelta de calentamiento. W→E abarca su comprobación y la restauración de los respaldos. E→S sirve de control vacío. S→F incluye la llamada al motor, los ciclos, su consumo observable, la gestión de memoria y la comunicación hasta F. La comprobación final empieza después de F. Se conserva el coste bruto de cada tramo.

Las celdas muestran **n / 2n**. La primera columna da el número de operaciones con n. Las cifras son medianas por lote y por operación y MAD relativa. Cada fila del [CSV estadístico](results/statistics.csv) contiene las seis observaciones en orden de ronda, ambos cuartiles inclusivos, mediana y MAD.

| Trabajo y operaciones con n | Motor | CPU del lote, ms | CPU por operación, ns | MAD, % |
|---|---|---:|---:|---:|
| 0 · Subvista Gray 32 × 32, 1.048.576 | Nexo L | 14,066 / 26,883 | 13,41 / 12,82 | 13,1 / 27,9 |
| 0 | Rust L | 8,530 / 14,280 | 8,13 / 6,81 | 16,6 / 14,1 |
| 0 | Go L | 107,367 / 211,723 | 102,39 / 100,96 | 6,8 / 16,7 |
| 6 · Traslado GrayAlpha 1080p, 32 | Nexo L | 7,065 / 12,891 | 220.778,70 / 201.418,32 | 7,9 / 10,5 |
| 6 | Rust L | 173,447 / 326,145 | 5.420.209,12 / 5.096.014,23 | 11,5 / 11,0 |
| 6 | Go C | 3,895 / 11,295 | 121.733,80 / 176.482,70 | 20,5 / 39,4 |
| 9 · Expandir RGB 257 × 129, 256 | Nexo L | 14,996 / 24,508 | 58.577,04 / 47.867,73 | 14,9 / 9,3 |
| 9 | Rust L | 45,228 / 105,209 | 176.670,49 / 205.485,75 | 16,6 / 11,1 |
| 9 | Go C | 215,429 / 401,145 | 841.519,73 / 783.486,10 | 4,9 / 8,1 |
| 11 · Copiar RGBA 1080p, 32 | Nexo L | 29,667 / 46,631 | 927.101,64 / 728.615,92 | 32,6 / 10,9 |
| 11 | Rust L | 224,847 / 436,170 | 7.026.470,47 / 6.815.162,79 | 9,7 / 3,4 |
| 11 | Go L | 34,918 / 45,852 | 1.091.183,92 / 716.434,15 | 49,3 / 20,3 |
| 13 · Primer uso RGBA 4K, 2 | Nexo L | 21,285 / 40,819 | 10.642.554,50 / 10.204.737,38 | 12,2 / 17,2 |
| 13 | Rust L | 28,659 / 56,825 | 14.329.558,50 / 14.206.270,00 | 12,1 / 4,2 |
| 13 | Go L | 111,165 / 207,423 | 55.582.579,00 / 51.855.626,38 | 3,1 / 16,7 |
| 14 · Transferir RGB 1080p, 1.048.576 | Nexo L | 21,377 / 44,833 | 20,39 / 21,38 | 25,4 / 9,9 |
| 14 | Rust L | 41,320 / 85,619 | 39,41 / 40,83 | 11,2 / 19,0 |
| 14 | Go C | 40,556 / 71,961 | 38,68 / 34,31 | 4,9 / 22,3 |

**Qué cambió de un bloque a otro.** En subvista, Nexo menos Rust fue positivo en los doce pares, con medianas de +6,36 y +4,87 ns por operación. En copia frente a Go, la mediana pasó de −131.874,59 a +27.010,59 ns, con dos y tres signos positivos de seis. En primer uso frente a Rust hubo uno y dos signos positivos de seis. Los [pares completos](results/pairs.csv) incluyen todas las diferencias favorables y desfavorables. Incluso cuando coincidieron los seis signos, en cada contraste al menos una de sus rutas superó el límite de dispersión.

**Control del reloj.** La resolución nominal fue 1 ns. En la ronda 0 se esperaron 20 ms antes de acusar E. La duración exterior mínima del vacío fue 20,268 ms y el máximo relativo de CPU llegó al 1,88 % de la duración exterior, por debajo del 25 %. En las rondas medidas la mediana del vacío fue 21,312 µs. Su máximo relativo a S→F fue el 3,28 %, por debajo del 5 %. Ningún lote dio cero. Al duplicar los ciclos las sumas se duplicaron y las 18 razones de medianas de CPU quedaron entre 1,313 y 2,899, dentro de la banda de 1,25 a 3.

En el C emitido, la especialización RGB de Nexo llama al bucle para el calentamiento y para el lote. En el binario hay llamadas a la adopción RGB dentro de ese bucle. En los binarios de Go y Rust se observan dos llamadas a `main.job.run` e `image_check::dispatch`, respectivamente. Las cuatro especializaciones de píxel de Rust están presentes.

El tiempo exterior de S→F abarcó el intervalo interno en todos los hijos. En el control Go del traslado de la ronda 10, índice 182, el reloj del proceso avanzó **23,926304 ms** frente a **23,797041 ms** exteriores y 23,448995 ms internos. Fue el único exceso de CPU sobre el tramo exterior. En ese mismo control, ronda 12, el avance durante la consulta de F llegó al 5,22 % de S→F. En las rutas L el máximo durante S o F fue el 0,146 %. El registro conserva las dos lecturas y excluye de S→F el avance entre lecturas de la misma señal. La resolución nominal no implica esa precisión en tramos cortos. Se mantuvieron ambas muestras del control, ya incierto por dispersión.

## RAM con las imágenes vivas

Las [instantáneas](results/samples.csv) recogen `Rss`, `Anonymous` y `Swap` de `smaps_rollup`. La tabla da medianas de cambios de memoria anónima en KiB con **n / 2n**. En W sigue viva la última salida del calentamiento. La restauración ocurre antes de E. En F se conservan los respaldos del lote hasta recibir el acuse.

| Trabajo | Motor | Preparación P−B | Calentamiento W−P | Lote F−S |
|---|---|---:|---:|---:|
| Subvista | Nexo L | 56 / 56 | 0 / 0 | 0 / 0 |
| Subvista | Rust L | 32 / 32 | 0 / 0 | 0 / 0 |
| Subvista | Go L | 40 / 40 | 72 / 72 | 4.686 / 4.608 |
| Traslado | Nexo L | 4.104 / 4.104 | 0 / 0 | 0 / 0 |
| Traslado | Rust L | 4.086 / 4.084 | 0 / 0 | 0 / 0 |
| Traslado | Go C | 4.344 / 4.344 | 0 / 0 | 0 / 4 |
| Expansión | Nexo L | 280 / 280 | 0 / 0 | 0 / 0 |
| Expansión | Rust L | 260 / 264 | 0 / 0 | 0 / 0 |
| Expansión | Go C | 276 / 278 | 0 / 0 | 8 / 8 |
| Copia | Nexo L | 16.260 / 16.260 | 0 / 0 | 0 / 0 |
| Copia | Rust L | 16.240 / 16.244 | 0 / 0 | 0 / 0 |
| Copia | Go L | 16.582 / 16.572 | 0 / 0 | 44 / 62 |
| Primer uso 4K | Nexo L | 4 / 4 | 32.400 / 32.400 | 0 / 0 |
| Primer uso 4K | Rust L | 28 / 28 | 32.400 / 32.400 | 0 / 0 |
| Primer uso 4K | Go L | 4 / 4 | 65.332 / 65.342 | 64.964 / 65.062 |
| Transferencia | Nexo L | 6.124 / 6.124 | 0 / 0 | 0 / 0 |
| Transferencia | Rust L | 6.106 / 6.104 | 0 / 0 | 0 / 0 |
| Transferencia | Go C | 6.296 / 6.366 | 72 / 0 | 8 / 12 |

Las 1.512 lecturas de `Swap` fueron cero. Los seis controles P−B de la copia quedaron dentro del 10 % de los 16.599.626 bytes preparados. El margen se fijó por grupo en el máximo de 64 KiB y la mayor deriva absoluta S−E. Fue 64 KiB en 35 grupos. Subió a 72 KiB en la copia Go con 2n por la deriva de la ronda 7.

En las diferencias se suman ambos márgenes. Así, el cambio de 72 KiB en W−P de la subvista Go supera su margen individual. La diferencia de −72 KiB frente a Nexo queda dentro del margen combinado de ±128 KiB. También quedaron dentro las doce diferencias F−S de la copia frente a Go, con márgenes de ±128 y ±136 KiB.

**Tres contrastes para la réplica.** En todos los casos siguientes las seis diferencias Nexo menos Go quedaron por debajo de −128 KiB tanto con n como con 2n. Los otros 15 contrastes de memoria quedaron dentro del margen en ambas escalas.

| Cambio observado | Diferencia mediana en KiB, n / 2n | Pares por debajo del margen, n / 2n |
|---|---:|---:|
| Subvista F−S | −4.686 / −4.608 | 6 / 6 |
| Primer uso 4K W−P | −32.932 / −32.942 | 6 / 6 |
| Primer uso 4K F−S | −64.964 / −65.062 | 6 / 6 |

En primer uso 4K con n, la mediana absoluta de RSS de Nexo fue 980 KiB en P y 33.384 KiB en W, S y F. En Rust fue 1.314 KiB en P y 33.714 KiB en W, S y F. En Go fue 2.138 KiB en P, 67.470 KiB en W, 67.480 KiB en S y 132.446 KiB en F. Las instantáneas incluyen las pilas, el asignador y la memoria retenida por cada proceso. Entre dos lecturas pueden producirse reservas y liberaciones invisibles en los extremos. En particular, **un F−S nulo no acredita `no_alloc`**. La [comprobación de espacio del producto](../../tests/README.md#controles-de-espacio) es independiente.
