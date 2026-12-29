# Nexo.Image · revisión del protocolo complementario de CPU y RAM

**PASS de B sobre `6eb654fc6356e03e454470cf468303f29be02610`, 29 de diciembre de 2026.** La [propuesta de medición](propuesta-medicion.md) permite distinguir la CPU del lote de la preparación y del cotejo final, y observar la memoria residente mientras siguen vivos los respaldos. C puede implementar el complemento por separado. Las series de C y D determinarán qué signos se reproducen. Este dictamen de viabilidad conserva el [protocolo principal](propuesta.md#6-banco-de-cpu-y-ram), sus [resultados](../bench/resultados.md) y los umbrales de 0.1.0.

El SHA-256 de la propuesta revisada es `5e7033d1abfec8dac679928b28b4df87aedb6bd454628f28568eb29d8a3d7154`. Contrasté la motivación con los CSV originales. En las dos series completas las 64 comparaciones L tuvieron dispersión de CPU. El control dominó 47 y 51 de ellas y las 64 de RSS en las dos series. En la primera serie breve, la copia RGBA de Nexo dio 24,642 ms de CPU frente a 21,097 del control y 17.048 KiB de pico en ambos.

## Calendario y trabajo equivalente

Regeneré el orden en Python 3.12.14 con las semillas de la propuesta. Las 252 filas ASCII con LF ocupan 5.238 bytes. Su SHA-256 es `82d7c1d64bec05fda4383edba9656ebc3f1622286867b1d7a37735d5c12ba087`. Verifiqué los 84 bloques de tres motores consecutivos, las dos rondas de descarte y la unicidad de cada combinación de ronda, trabajo y motor. Por trabajo y escala aparecen las seis permutaciones una vez. Cada motor ocupa dos veces cada posición. El [bloqueo por trabajo y ronda](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm) equilibra el orden, aunque puede cambiar la carga dentro de un bloque.

Los seis trabajos pertenecen al perfil completo. Recalculé extensiones, sumas por ciclo y categorías antes de compararlas con [spec.py](../bench/spec.py), [reference.py](../bench/reference.py) y la [matriz de corrección](../bench/results/correction/correction.csv). Las longitudes y capacidades esperadas son iguales. La tabla muestra los respaldos vivos al final, incluidos huecos y extremos.

| Trabajo | Origen, bytes | Destino, bytes | Operaciones con n | Suma con 2n | Go |
|---|---:|---:|---:|---:|---|
| 0 · Subvista | 1.024 | 0 | 1.048.576 | 35.651.584 | L |
| 6 · Traslado | 4.150.453 | 0 | 32 | 5.760 | C |
| 9 · Expansión | 99.731 | 133.528 | 256 | 221.952 | C |
| 11 · Copia | 8.297.653 | 8.301.973 | 32 | 18.944 | L |
| 13 · Primer uso | 0 | 33.177.600 | 2 | 24 | L |
| 14 · Transferencia | 6.220.800 | 0 | 1.048.576 | 802.160.640 | C |

Las 216 muestras medidas corresponden a 180 ejecuciones L y 36 C, con 37.754.532 operaciones medidas por motor. Rust y Nexo aportan seis rutas L cada uno. Go aporta tres L y tres controles por sus bucles manuales de traslado y expansión y su envoltura sin exclusividad. En total hay nueve contrastes entre bibliotecas por escala. La llamada medida incluye los adaptadores, las marcas y el consumo observable de cada interfaz. El coste que pueda introducir `black_box` en Rust y la gestión de memoria de Go forman parte de esas rutas.

El mayor lote tiene 2.048 ciclos, dentro del tope de 16.384. En transferencia, el paso 47 recorre cuatro veces cada valor de un byte por canal y ciclo. La suma por ciclo es `3 × 4 × 255 × 128 = 391680`. En primer uso, incluso si todos los bytes iniciales valieran 255, la suma del lote máximo sería `2 × (2 × 33177600 × 255 + 12) = 33841152024`. Los acumuladores `I64` bastan.

## Instrumentos y barreras

Extraje el paquete y los tres consumidores del SHA revisado a un directorio temporal. Comparé byte a byte la biblioteca, `work`, `model`, dependencias y bloqueos. Solo añadí las importaciones necesarias y las barreras de `One` / `one` en los puntos de entrada. Usé Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, páginas de 4.096 bytes, GCC 14.2.0, Nexo 0.9.0 en `4badaa41d921902731fe644de9a8f8d27aefe680` con `build --no-hot`, Rust 1.99.1 con `cargo build --release --locked --offline` e image 0.25.10 sin opciones por defecto y Go 1.27.5 con `CGO_ENABLED=0`. Fijé los hijos en CPU 2, el coordinador en CPU 0 y las tres variables de concurrencia a 1. Conservé la recolección normal.

- Reproduje `NX-E0101` con `time.ProcessTicks()` de [Nexo#71](https://github.com/Hackerprod/Nexo/issues/71). [Ticks](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L654-L657) usa el reloj monotónico en Linux. Por [Nexo#61](https://github.com/Hackerprod/Nexo/issues/61) comprobé la barrera de tubería. Sin entrada pendiente, `ReadLine` [vacía la salida al pedir datos](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L753-L756). Envié un solo acuse tras cada señal. Rust vació la salida explícitamente. Al responder `NO` a la señal A, Nexo y Rust terminaron con estado 101 y Go con 2, todos antes de B.
- En un proceso testigo independiente contrasté el [reloj del PID](https://man7.org/linux/man-pages/man3/clock_getcpuclockid.3.html) leído con [clock_gettime_ns](https://docs.python.org/3.12/library/time.html#time.clock_gettime_ns) y las lecturas internas. Una espera de 40,398 ms costó 0,188 ms de CPU externa. Un trabajo en otro hilo dio 40,553 ms externos y 40,427 ms internos de proceso, mientras el hilo principal consumió 0,308 ms. El reloj recoge [todos los hilos](https://man7.org/linux/man-pages/man3/clock_gettime.3.html). La resolución nominal fue 1 ns. Después de recoger al hijo, obtener su reloj dio `ESRCH`.
- En ese testigo reservé un mapa privado anónimo de 16 MiB, escribí en toda su extensión y lo liberé. [smaps_rollup](https://docs.kernel.org/filesystems/proc.html) registró +16.384 y −16.384 KiB en `Anonymous`. Comparar solo los extremos habría ocultado esa reserva. Una instantánea incluye también las pilas y la memoria que retiene el asignador. Los valores rápidos de [statm](https://man7.org/linux/man-pages/man5/proc_pid_statm.5.html) pueden ser imprecisos.

## Una ejecución de viabilidad de B

La sonda temporal completó una vez el calendario en **34,27 s**, con oráculo y verificación, frente a 180 s disponibles sin compilar. El máximo por hijo fue 0,626 s frente a 10 s. La carga media de un minuto observada varió de 1,96 a 2,46. Al recibir la señal A conté dos hilos en Nexo, uno en Rust y tres o cuatro en Go. La afinidad de cada hijo se comprobó en CPU 2. [GOMAXPROCS](https://pkg.go.dev/runtime#GOMAXPROCS) limita la ejecución simultánea de código Go, aunque el proceso puede tener otros hilos.

Los 252 procesos terminaron con estado cero. Comprobé las 1.764 señales en orden, las 3.024 lecturas de CPU y las 1.512 consultas de memoria. Coincidieron sumas, longitudes y capacidades. Los tres verificadores recorrieron los respaldos después de F. En la ronda 0 comparé los 18 pares de volcados, **181.148.286 bytes**, con el modelo de Python y un cálculo independiente. Para el traslado, este último copia primero de abajo arriba y luego de arriba abajo en el mismo respaldo. Para la transferencia aplica los 1.024 marcadores en su orden. Las huellas coinciden también con las de la matriz original.

En ensayos aparte usé hijos simulados para enviar una señal desordenada, omitir la respuesta hasta el plazo, falsear suma o capacidad y devolver un estado de error. También simulé un fallo de apertura de `smaps_rollup`. El coordinador de B rechazó y conservó los seis intentos. C y D verificarán el programa de medición y sus registros.

### CPU y tiempo

Computé cada tramo como llegada del extremo final menos salida del inicial. En la ronda 0, E→S incluyó los 20 ms de espera, duró al menos 20,214 ms y consumió como máximo el 4,30 % del tiempo exterior en CPU, por debajo del 25 %. En las rondas medidas la mediana del vacío fue 18,127 µs y su coste máximo relativo al lote fue del 1,75 %. Ninguna lectura de S→F fue nula. Los lotes medidos consumieron entre 3,851 y 568,038 ms de CPU. En todos los hijos, el tiempo monotónico exterior de S→F abarcó tanto el intervalo interno como la CPU del lote.

En la copia RGBA de Nexo con n, la mediana de CPU de preparación B→P fue 9,219 ms. En S→F, las medianas fueron 26,773 ms de CPU y 26,728 ms de tiempo interno para 32 operaciones. La MAD relativa de CPU fue 20,2 %. Mantuve el coste del vacío por separado. El reloj exterior incluye comunicación y esperas y el interior conserva los límites del bucle original.

Conviene conservar **las dos lecturas de cada señal**. En W de Rust, trabajo 11, ronda 11, el contador avanzó 1,346 ms durante una consulta que ocupó 0,504 ms de reloj exterior. Ocurrió fuera del lote. No se puede interpretar la diferencia de dos consultas inmediatas como tiempo exacto de una instrucción. En las rutas L medidas, la variación entre lecturas de una misma S o F fue como máximo el 0,081 % de S→F. En F del control Go de traslado llegó al 3,64 %. No atribuí esos cambios a la operación de imagen.

Las 18 razones de medianas brutas de 2n frente a n quedaron entre 1,306 y 2,593. Inspeccioné el C emitido del traslado de propiedad en Nexo, las llamadas del bucle de Go y las especializaciones de Rust. Los acumulados crecieron según el número de ciclos. **32 de los 36 grupos de ruta y escala superaron el 5 % de MAD relativa**. Los nueve contrastes de CPU quedaron inciertos. En la copia frente a Go, la diferencia Nexo menos Go fue positiva en cuatro de seis pares con n y tres de seis con 2n. Un signo positivo aquí significa más CPU de Nexo.

### Memoria y criterios de decisión

En todas las instantáneas, `Swap` fue cero. Para la copia RGBA, la suma de extensiones es 16.599.626 bytes, equivalentes a 16.210,572 KiB. Comparé la mediana de P−B multiplicada por 1.024 con la referencia en bytes, antes del redondeo. Los seis controles quedaron dentro del 10 %. La tabla muestra medianas de memoria anónima en KiB, en orden n / 2n.

| Motor | Copia P−B | Copia F−S | Primer uso 4K W−P | Primer uso 4K F−S |
|---|---:|---:|---:|---:|
| Nexo | 16.260 / 16.260 | 0 / 0 | 32.404 / 32.404 | 0 / 0 |
| Rust | 16.240 / 16.240 | 0 / 0 | 32.400 / 32.400 | 0 / 0 |
| Go | 16.598 / 16.596 | 64 / 64 | 65.346 / 65.334 | 64.958 / 65.070 |

En primer uso se conserva en W la última salida del calentamiento. Su liberación lógica o pérdida de referencia ocurre al restaurar el estado antes de E. La memoria puede seguir residente. El margen por ruta y escala quedó en 64 KiB en 35 grupos y subió a 68 KiB en Go 4K a 2n por la deriva S−E de la ronda 5. Por tanto, en ese contraste se necesitan más de 132 KiB para contar un signo. Los 4 KiB de diferencia en W−P entre Nexo y Rust en 4K quedaron dentro del margen. Un F−S nulo es compatible con reservas y liberaciones intermedias.

Apliqué las diferencias por bloque, con [cuartiles inclusivos](https://docs.python.org/3.12/library/statistics.html#statistics.quantiles), sin juntar escalas ni descartar pares desfavorables. Tres contrastes de memoria alcanzaron al menos cinco de seis diferencias del mismo signo fuera del margen en ambas escalas. Fueron W−P y F−S de primer uso 4K y F−S de subvista, los tres frente a Go y con signo negativo para Nexo menos Go. Describen el cambio de memoria anónima del proceso durante esta ejecución. La reproducción exige el mismo signo, controles válidos y al menos cinco de seis en **cada** combinación de ejecución de C o D y escala n o 2n.

Verifiqué los límites con datos sintéticos. Si el vacío o la resolución alcanzan el 5 % del lote, se marca la CPU como incierta. Una MAD relativa exactamente del 5 % todavía pasa. Las razones 1,25 y 3 están dentro de la banda. En memoria, un cambio igual al margen cuenta como indistinguible. Con márgenes de 64 y 72 KiB, ±136 queda dentro y ±137 fuera. Cuatro de seis signos, o invertirlos en una de las cuatro combinaciones, impiden declarar reproducción. Se conservan los valores con signo y los ceros en los datos.

**Sin bloqueos para C.** La sonda acredita la viabilidad de observar el proceso por fases. Los datos de B quedan fuera de las series de entrega. Quedan fuera de su alcance una clasificación de bibliotecas, una cota de memoria transitoria y la prueba de `no_alloc`.
