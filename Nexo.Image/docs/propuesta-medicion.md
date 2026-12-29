# Nexo.Image · CPU y RAM de un lote en memoria

**Propuesta de A para revisión de B.** Se conservan el [protocolo de 0.1.0, §6](propuesta.md#6-banco-de-cpu-y-ram), sus umbrales y resultados. En ambas series del [perfil completo](../bench/resultados.md#perfil-completo) hubo dispersión de CPU en las 64 comparaciones entre bibliotecas. La base dominó 47 y 51, respectivamente, y las 64 de RSS en ambas. En la primera serie [breve](../bench/results/breve/comparisons.csv), la copia RGBA de Nexo consumió 24,642 ms de CPU frente a 21,097 ms del control, con 17.048 KiB de pico en ambos.

Propongo **leer la CPU del hijo entre señales y observar su RAM con las imágenes vivas**. Así separamos preparación, trabajo y comprobación sin restar máximos. El intervalo incluye la llamada al motor, adaptadores, marcadores, consumo observable, gestión de memoria y sincronización.

## Muestra y orden fijados antes de la serie

Tomar las tres vías principales de [cada trabajo](../bench/spec.py) del §6. Nexo y Rust son bibliotecas L en las seis filas. Go es control C donde usa un bucle manual o carece de transferencia exclusiva. Los controles directos de bytes ya están en el banco original.

| `j,f,t,d,a` | Trabajo | Go | Ciclos n | Suma por ciclo |
|---|---|---|---:|---:|
| `0,0,0,0,0` | Subvista con lectura, Gray 32 × 32 | L | 1.024 | 17.408 |
| `6,1,2,1,1` | Traslado solapado, GrayAlpha 1080p | C | 16 | 180 |
| `9,2,1,1,1` | Expansión RGB a RGBA preasignado, 257 × 129 | C | 128 | 867 |
| `11,3,2,1,0` | Copia RGBA entre pasos distintos, 1080p | L | 16 | 592 |
| `13,3,3,0,0` | Creación y primer uso completo, RGBA 4K | L | 1 | 12 |
| `14,2,2,0,0` | Adoptar y extraer, RGB 1080p | C | 1.024 | 391.680 |

Los cuatro formatos cubren vistas, propiedad, escritura y reserva. Hay 1.024 operaciones por ciclo en 0 y 14, dos en el resto. Fijé n con los [tiempos publicados](../bench/results/completo/summary.csv) para alcanzar varios ms incluso en las vías rápidas. Comparar n y 2n ciclos, iguales en los tres motores.

- **Un bloque por trabajo y ronda.** Ejecutar los tres motores consecutivos en hijos nuevos, uno a la vez. Descartar la ronda 0 con n en orden Nexo, Rust, Go y la 1 con 2n en orden inverso. Por trabajo generar en Python 3.12.14 `list(product((1,2), permutations(("nexo","rust","go"))))` y barajar con `Random(8400+j).shuffle`. Para cada ronda 2 a 13 usar el elemento de índice `ronda−2` como factor de n y orden. En las 14 rondas barajar una copia de la tabla original con `Random(8500+ronda).shuffle`. El [diseño por bloques](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm) limita el sesgo por orden y cambios de carga.
- **252 hijos** de los cuales 36 son descartes. Fijar el manifiesto antes de lanzar. SHA-256 de las filas ASCII `ronda,j,f,t,d,a,motor,ciclos` en orden de ejecución, sin cabecera, sin espacios y con LF final por fila, `82d7c1d64bec05fda4383edba9656ebc3f1622286867b1d7a37735d5c12ba087`.

## Señales e instrumentos

Compilar copias temporales de los consumidores con las [versiones y opciones del banco](../bench/README.md). Añadir señales solo en `One` / `one` de los puntos de entrada. Conservar `work`, `model`, dependencias y biblioteca idénticos. En Linux usar `taskset` para el hijo en una CPU y el coordinador en otra. Fijar `GOMAXPROCS=1`, `OMP_NUM_THREADS=1` y `RAYON_NUM_THREADS=1`. No forzar la recolección.

Por tubería el hijo emite una letra y LF y espera a que el padre termine de medir y responda `GO` y LF. En Nexo usar [la barrera de aplicaciones](../bench/apps/main.n). Sin datos pendientes, la lectura [vacía la salida antes de esperar](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L753-L756), importante por [#61](https://github.com/Hackerprod/Nexo/issues/61). Vaciar explícitamente la salida de Rust.

| Señal | Momento en el hijo |
|---|---|
| A, B | Tras interpretar argumentos. A inicializa la comunicación. B llega inmediatamente después del primer acuse. |
| P | Tras preparar y tocar los respaldos de entrada y destinos preasignados. |
| W | Al volver del primer ciclo de calentamiento, con su salida aún viva. |
| E, S | Tras comprobar la suma del calentamiento y restaurar entradas y destinos. Ninguna operación de imagen entre ambas señales. |
| F | Al volver del lote de n o 2n ciclos, antes de verificar o soltar los respaldos. |

**CPU.** El padre obtiene el reloj del PID con [`clock_getcpuclockid`](https://man7.org/linux/man-pages/man3/clock_getcpuclockid.3.html) de libc y lo lee con [`clock_gettime_ns`](https://docs.python.org/3.12/library/time.html#time.clock_gettime_ns). Incluye [todos los hilos del hijo](https://man7.org/linux/man-pages/man3/clock_gettime.3.html). En Nexo, [`time.Ticks`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/time.n#L1-L7) mide tiempo transcurrido. Confirmé `NX-E0101` con el [ejemplo de #71](https://github.com/Hackerprod/Nexo/issues/71).

De B a F leer CPU al recibir LF (llegada), tomar la instantánea de RAM y releer CPU antes del acuse (salida). Para X→Y usar llegada de Y menos salida de X. Publicar S→F bruto y por operación, y E→S vacío sin descontarlo. Guardar resolución nominal, tiempos monotónicos externos e intervalo interno original. Solo en ronda 0 esperar 20 ms entre la segunda lectura de E y su acuse. Si el vacío consume al menos un cuarto del tiempo exterior en esa ronda, investigar el reloj y marcar incierta esa ruta de CPU.

**RAM.** Leer `Rss`, `Anonymous` y `Swap` en KiB de [`/proc/PID/smaps_rollup`](https://docs.kernel.org/filesystems/proc.html). [Los contadores rápidos de RSS pueden ser imprecisos](https://man7.org/linux/man-pages/man5/proc_pid_statm.5.html). Publicar valores absolutos y cambios de memoria anónima por hijo. P−B mide preparación, W−P el primer ciclo, F−S el lote caliente y S−E la deriva sin trabajo. Incluyen pilas, asignador y memoria retenida. No descartan reservas transitorias ni demuestran `no_alloc`. El pico sigue en el banco original.

## Comparación y revisión

1. Tras F exigir salida cero, suma esperada, longitudes y capacidades de la [matriz](../bench/results/correction/correction.csv) y verificación de todos los bytes y centinelas. Usar `comun` salvo en ronda 0, con `correccion` y ambos volcados cotejados contra [`reference.final_bytes`](../bench/reference.py). Registrar entorno, carga, huellas, orden, argumentos, señales, lecturas y valores esperados y reales por hijo, incluidos descartes. Ante señal incorrecta, instrumento ausente, plazo agotado o divergencia guardar el intento, diagnosticar y declarar la ejecución incompleta.
2. Por ruta y escala publicar las seis observaciones, mediana, cuartiles inclusivos y MAD, relativa como en §6 para CPU. Por bloque restar a Nexo cada otra L en ns de CPU por operación y en KiB para W−P y F−S. Dar mediana, cuartiles y recuento de signos de esas diferencias, incluso si perjudican a Nexo. Separar los controles C.
3. **CPU incierta** si S→F es nulo, el vacío o la resolución nominal alcanzan el 5 % de S→F en alguna muestra medida, la MAD relativa de S→F supera el 5 % o la mediana de CPU bruta a 2n queda por debajo de 1,25 o por encima de 3 veces la de n. Revisar sumas y bucle emitido ante anomalías de escala.
4. **RAM incierta** en una ruta con `Swap` positivo o en todo el motor a esa escala si la mediana de P−B en copia RGBA se aparta más del 10 % de los 16.599.626 bytes preparados. Por ruta y escala tomar como margen el máximo de 64 KiB y el mayor cambio absoluto S−E. Dentro del margen declarar el cambio indistinguible de la base. Para diferencias entre motores sumar sus márgenes. Conservar ceros y negativos.
5. Para cada contraste solo considerar reproducido un signo con controles válidos y al menos cinco de seis pares del mismo signo en ambas escalas y en ambas ejecuciones, fuera del margen en RAM. En otro caso declararlo inconcluyente. El criterio es descriptivo, sin inferir superioridad ni alterar los umbrales de 0.1.0.

**B revisará el manifiesto, los límites y los instrumentos antes de C y D.** Tras su aprobación C entregará el complemento separado, órdenes, registros y resumen regenerable. D repetirá en limpio y contrastará las diferencias. Presupuesto de 180 s por ejecución sin compilar, 10 s por hijo y una serie fija, sin repetir por ruido. Para otro hito se podrá revisar la tabla y los controles.

## Piloto de factibilidad de A

En `5e99491`, Linux x86-64, AMD EPYC 9V74, entorno del banco, CPU 2 y coordinador en 0, ejecuté las dos rondas de descarte con copias temporales de los tres consumidores. Las 252 señales de 36 hijos llegaron en orden y coincidieron sumas, longitudes, capacidades, bytes y los 18 pares de volcados. Duración conjunta de 6,05 s, máximo de 0,812 s por hijo. Extrapolando las dos rondas a catorce, unos 42 s por ejecución. Con la espera, el control vacío consumió como máximo el 8,70 % del intervalo exterior. Sin espera, la mediana del vacío fue 17,46 µs y su máximo relativo al lote, 0,40 %. La mayor deriva absoluta S−E fue 40 KiB, por debajo del margen de 64 KiB.

En la ronda con n, la copia RGBA de 32 operaciones consumió 25,636 ms de CPU en Nexo, 193,232 en Rust y 29,907 en Go. La preparación añadió respectivamente 16.260, 16.244 y 16.584 KiB anónimos. El lote posterior añadió 0 KiB en los tres. En primer uso 4K, W−P dio 32.400, 32.400 y 65.344 KiB. Son observaciones individuales. En cinco de las 18 rutas el cambio de CPU al duplicar quedó fuera de la banda indicada. En el traslado Nexo pasó de 30,392 a 17,803 ms. Esta inversión justifica conservar ambos tamaños y la incertidumbre.
