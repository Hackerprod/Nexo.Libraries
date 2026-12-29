# Resultados de Nexo.Image 0.1.0 en Linux x86-64

**Los datos no permiten clasificar las bibliotecas por velocidad.** En ambas series completas, los 64 trabajos con una biblioteca comparable superaron el umbral de dispersión de CPU en al menos un motor de cada par. En diez trabajos la CPU de ambos procesos superó el doble de sus controles en las dos series. En RSS dominó el control de páginas en todas las comparaciones. Quedan disponibles las medianas brutas, los tiempos internos y las latencias de aplicación para examinar casos concretos.

Se midió el núcleo de píxeles en memoria de `9c67229`, con programas y protocolo de `1464a40`. Las versiones fueron Nexo 0.9.0 (`4badaa41`), GCC 14.2.0, Rust 1.99.1 con image 0.25.10, Go 1.27.5 y Python 3.12.14. La matriz funcional previa cubrió los 1.296 identificadores de la [propuesta](../docs/propuesta.md), sus 3.960 rutas y los centinelas. El [CSV de corrección](results/correction/correction.csv) coincide antes y después de las [optimizaciones](experimentos.md).

## Reproducción y alcance

Los perfiles se ejecutaron en Linux 6.18.64, glibc 2.41, AMD EPYC 9V74, dentro de un entorno con cinco CPU lógicas habilitadas (0 a 4), cuota de cuatro y 16 GiB de memoria. Se reservó la CPU 2 para los hijos de medida. Los cuatro procesos simultáneos de servidor usaron las CPU 0, 1, 2 y 3. La afinidad reduce la competencia entre las propias pruebas, pero la frecuencia y la carga del anfitrión pueden variar. Se registró la carga en cada ronda y el sistema no expuso el regulador de frecuencia.

- La [guía del banco](README.md) permite regenerar entradas, compilar, comprobar todos los bytes y repetir íntegramente los perfiles.
- `python -B bench/audit.py` desde `Nexo.Image/` verifica con Python 3.12.14 y su biblioteca estándar las huellas, fuentes, identificadores, acumulados, lotes, mediciones, estadísticas y aplicaciones de esta publicación. Los datos nuevos de una ejecución independiente se validan con `report.py`.
- `python -B bench/replay.py "$work/bin"` imprime las órdenes de examen de cada identificador que supera un umbral. Como no hubo excedencias en esta campaña, por defecto solo emite la configuración. Para ver las órdenes se puede indicar un trabajo concreto, por ejemplo `python -B bench/replay.py "$work/bin" 11,3,2,1,0`. El programa comprueba las fuentes y versiones y conserva los lotes comunes originales. Las órdenes incluyen las otras bibliotecas, controles directos cuando proceda, páginas y procesos vacíos. Una ejecución aislada sirve para investigar el mecanismo. Para reproducir los estadísticos hay que repetir el perfil completo con sus rondas intercaladas.

Para leer un identificador `j,f,t,d,a`, `j` indica la operación, `f` el formato (0 gris, 1 gris con alfa, 2 RGB, 3 RGBA) y `t` el tamaño. Los seis tamaños, desde 0, son 32 × 32, 257 × 129, 1.920 × 1.080, 3.840 × 2.160, 1 × 4.096 y 4.096 × 1. La disposición `d` es compacta (0) o desplazada con huecos entre filas (1). El patrón `a` es uniforme (0) o varía con la posición (1), cuando hay entrada.

Los tiempos internos se expresan por operación, con el tamaño y el consumo observable del identificador. CPU y RSS corresponden al **proceso entero con trabajo común** y se informan por separado. Las celdas con `base`, `dispersion`, `cero` o `sin_L` en la comparación conservan las medianas brutas sin calcular un cociente del núcleo.

## Perfil breve

La ejecución de 72,70 s incluyó **3.870 procesos** dentro del presupuesto de 180 s. Se conservan 48 pilotos, 588 descartes y 3.234 registros de rondas medidas. Las dos series dieron 146 y 142 avisos de dispersión. En 98 muestras de tiempo se llegó al tope de ciclos sin alcanzar 20 ms. Las longitudes y capacidades coincidieron, también al cotejar las pasadas de trabajo común, tiempo y páginas.

- De las 48 rutas, 48 y 44 superaron el 5 % de MAD relativa en ns por operación. En CPU común superaron el umbral 47 y 47. Todas las medianas de CPU vacía presentaron una MAD relativa de entre el 16 % y el 27 %.
- De los 15 identificadores por serie, once admiten otra biblioteca L. En ocho y nueve de esos once, el control de alguno de los dos motores alcanzó al menos la mitad de su CPU mediana. La base de RSS dominó las once comparaciones en ambas series. Ninguna mediana común superó los umbrales de investigación.
- Solo `Get` RGB 32 × 32 y `ToBuffer` GrayAlpha 1 × 4.096 evitaron el predominio de la base de CPU en las dos series para ambos motores. Por ejemplo, en `Get` las medianas completas de Nexo fueron 6,479 y 5,669 ms, con sus mayores controles en 1,625 y 1,568 ms. Incluso en este caso las MAD relativas del trabajo común de Nexo fueron del 17,1 % y 19,0 %. Este perfil no permite ordenar bibliotecas.

[Registro bruto](results/breve/records.jsonl.gz) · [Series y controles](results/breve/summary.csv) · [Comparaciones](results/breve/comparisons.csv) · [Totales](results/breve/totals.json) · [Historial](results/breve/history.jsonl)

## Perfil completo

La [calibración](results/completo/lots.json) fijó una única vuelta de trabajo común en 20 de las 80 celdas. Todas corresponden a superficies de 1.920 × 1.080 o 3.840 × 2.160. En esos casos la preparación, el calentamiento y el cotejo de todos los bytes pueden pesar mucho frente a solo dos operaciones masivas. En el otro extremo, el trabajo común llegó a 16.384 ciclos en `11,1,5,0,0`, copia compacta de GrayAlpha 4.096 × 1. El recuento de la pasada de tiempo se calcula por ruta y alcanzó ese tope en 40 de las 258.

[Registro bruto](results/completo/records.jsonl.gz) · [Series y controles](results/completo/summary.csv) · [Comparaciones](results/completo/comparisons.csv) · [Totales](results/completo/totals.json) · [Historial](results/completo/history.jsonl)

La campaña terminó en **771,94 s** frente a 2.700 s de presupuesto. Se ejecutaron los 20.460 hijos previstos para dos series, incluidos 258 pilotos, 3.108 descartes y 17.094 procesos de rondas medidas. Hubo 767 avisos de dispersión en la primera serie y 774 en la segunda. Se registraron 819 muestras de tiempo que tocaron el tope de ciclos y duraron menos de 20 ms. No hubo salidas anómalas ni reanudaciones en ninguno de los perfiles.

| Observación en el perfil completo | Serie 0 | Serie 1 |
|---|---:|---:|
| Rutas con MAD relativa del tiempo interno mayor del 5 % | 254 de 258 | 255 de 258 |
| Rutas con MAD relativa de CPU común mayor del 5 % | 255 de 258 | 257 de 258 |
| Controles de páginas con MAD relativa de CPU mayor del 5 % | 255 de 258 | 258 de 258 |
| Rutas con MAD relativa de RSS común mayor del 5 % | 0 de 258 | 1 de 258 |
| Trabajos comparables con control dominante en CPU de Nexo o de la referencia | 47 de 64 | 51 de 64 |
| Trabajos comparables con control dominante en RSS | 64 de 64 | 64 de 64 |
| Trabajos comparables que superan los umbrales brutos de investigación de CPU o RSS | 0 de 64 | 0 de 64 |

El orden de los dos valores en las tablas siguientes es siempre serie 0 / serie 1. Se conservan los dos resultados, incluidos los desfavorables.

### Tiempos internos por operación

Muestra de los **quince identificadores predefinidos** en el perfil breve, aquí con las medianas de las series del completo en ns por operación. Cada fila incluye el trabajo observable del [apartado 6 de la propuesta](../docs/propuesta.md), por ejemplo la lectura de vuelta de `Set`. L identifica una ruta de biblioteca y C un control. La mediana de las 258 MAD relativas de tiempo fue del 15,05 % y 16,20 %. Ninguna ruta quedó por debajo o en el 5 % en ambas series. Los valores muestran la escala de cada trabajo en este equipo y admiten variaciones grandes entre ejecuciones.

| Identificador y operación | Nexo, ns | Rust, ns | Go, ns |
|---|---:|---:|---:|
| `0,0,0,0,0` Sub | 11,89 / 12,89 L | 6,93 / 6,48 L | 91,52 / 99,53 L |
| `1,3,1,0,1` Row | 12,10 / 11,06 L | 9,38 / 8,95 C | 17,67 / 15,99 C |
| `2,2,0,0,1` Get | 9,98 / 9,87 L | 7,97 / 9,14 L | 22,90 / 25,73 C |
| `3,1,5,0,0` Set | 8,32 / 8,94 L | 10,07 / 8,70 L | 59,15 / 53,53 C |
| `4,3,4,1,1` Fill | 29.823,01 / 29.645,06 L | 19.087,02 / 19.332,57 C | 44.485,08 / 42.659,89 C |
| `5,1,1,0,0` FillRect | 843,07 / 898,59 L | 34.484,59 / 34.430,30 C | 28.574,41 / 31.458,87 C |
| `6,3,0,1,1` CopyWithin | 405,55 / 386,79 L | 5.527,72 / 5.763,94 L | 392,53 / 430,24 L |
| `7,0,1,1,0` EditRows | 1.716,71 / 1.642,82 L | 1.149,30 / 1.194,00 C | 22.533,30 / 18.757,08 C |
| `8,1,4,1,0` ToBuffer | 23.252,25 / 23.081,29 L | 20.150,58 / 22.997,11 L | 35.918,16 / 28.868,24 C |
| `9,2,1,1,1` ExpandInto | 51.521,66 / 60.126,02 L | 156.303,30 / 167.687,06 L | 733.807,28 / 842.623,53 C |
| `10,1,0,1,0` ToRgba8 | 746,82 / 630,65 L | 4.297,17 / 2.992,66 L | 27.698,88 / 26.616,60 C |
| `11,3,2,1,0` CopyFrom | 815.519,00 / 716.069,05 L | 6.842.855,75 / 6.750.946,50 L | 987.209,71 / 782.908,07 L |
| `12,0,0,0,0` New | 68,39 / 74,96 L | 26,05 / 40,51 L | 525,12 / 472,14 L |
| `13,1,1,0,0` FirstUse | 14.277,12 / 15.851,73 L | 22.658,23 / 27.840,19 L | 114.441,41 / 119.986,91 C |
| `14,2,2,0,0` Adopt | 18,52 / 18,58 L | 42,29 / 38,44 L | 41,81 / 35,09 C |

En la creación lógica de Gray 32 × 32, las dos medianas internas de Nexo quedaron por encima de las de Rust. La operación incluye comprobar tamaños y presupuesto, obtener la lista inicializada y leer los píxeles extremos. En este binario se ven llamadas a la validación, el asignador y la carga de píxel en la función cuyo nombre termina en `_Create_Gray8`. El coste fijo puede influir especialmente en tamaños pequeños. El trabajo 13 fuerza la lectura y reescritura completa tras la creación y se publica por separado. Las diferencias de tiempo interno no activan por sí solas un umbral del proceso de trabajo común.

### Copiar RGBA8, con el control directo al lado

Estas son las seis celdas de copia RGBA en GiB/s de destino activo. Las columnas de control C hacen una copia por respaldo compacto o una por fila con paso desplazado. Marcan la fuente y leen el mismo píxel de destino que la operación pública.

| Identificador | Nexo L | Rust L | Go L | Nexo C | Rust C | Go C |
|---|---:|---:|---:|---:|---:|---:|
| `11,3,0,1,1` | 11,00 / 7,76 | 1,29 / 1,26 | 10,56 / 13,08 | 11,87 / 13,52 | 21,67 / 17,60 | 13,78 / 10,75 |
| `11,3,1,0,1` | 31,88 / 37,73 | 29,81 / 32,56 | 26,60 / 22,21 | 30,90 / 33,80 | 34,48 / 29,10 | 24,90 / 26,29 |
| `11,3,2,1,0` | 9,47 / 10,79 | 1,13 / 1,14 | 7,82 / 9,87 | 8,89 / 10,90 | 6,41 / 9,29 | 9,56 / 11,76 |
| `11,3,3,0,0` | 7,01 / 6,43 | 3,83 / 3,59 | 5,67 / 4,79 | 5,76 / 5,68 | 6,37 / 6,92 | 10,63 / 9,60 |
| `11,3,4,1,1` | 0,56 / 0,61 | 0,88 / 0,82 | 0,85 / 0,77 | 0,61 / 0,55 | 0,69 / 0,58 | 0,65 / 0,64 |
| `11,3,5,0,1` | 29,06 / 26,85 | 37,91 / 41,86 | 30,42 / 31,16 | 29,62 / 25,97 | 51,79 / 52,20 | 45,14 / 42,03 |

En `11,3,4,1,1` se copian 4.096 filas de cuatro bytes con huecos. En `11,3,5,0,1` se copian los mismos 16.384 bytes en una fila compacta. En la primera disposición la operación y su control Nexo tienen medianas en torno a 0,6 GiB/s y en la segunda superan 25 GiB/s. Cambian en conjunto el paso, la forma y el número de tramos. [Copy](../rows.n) calcula dos posiciones y crea dos cortes prestados por fila cuando las regiones tienen huecos. En la versión contigua hace una sola llamada a `CopyRow`. El ensamblado de la función cuyo nombre termina en `_Copy.isra.0` contiene cargas y escrituras de 16 bytes (`movdqu` y `movups`) y un camino por byte que cubre tramos pequeños.

En Rust también importa la elección de ruta. Para el destino desplazado, [el adaptador](rust/src/work.rs) usa una vista mutable. En image 0.25.10, [la implementación genérica](https://docs.rs/crate/image/0.25.10/source/src/images/generic_image.rs#262) de `copy_from_samples` recorre píxeles y [la de ImageBuffer](https://docs.rs/crate/image/0.25.10/source/src/images/buffer.rs#1284) admite copias por fila. `copy_from_slice` en el control directo usa tramos de bytes. Esta diferencia de trabajo interno es una posible explicación de la separación entre las vías de Rust en 1.920 × 1.080 desplazado. Una ruta concreta de un adaptador no representa todas las opciones del lenguaje.

### CPU con recuento común y controles

Hay **64 identificadores con otra biblioteca L** y 16 con solo controles externos (`Row`, `Fill`, `FillRect` y `EditRows`). Para CPU se toma la menor mediana de las vías externas L de cada trabajo y serie. En cada par se considera dominante la base si las páginas o el vacío alcanzan al menos la mitad de la CPU mediana en alguno de los dos motores. En Nexo ocurrió en 41 y 48 de los 64 trabajos. Entre las referencias seleccionadas, en 33 y 31. Los vacíos de Nexo tuvieron medianas de 1,280 / 2,159 ms, con MAD relativa del 13,12 % / 35,29 %. La variación aparece también sin operaciones de imagen.

En 44 de los 64 identificadores la base dominó las dos series. En diez lo hizo en una de ellas. En los diez restantes, los que aparecen a continuación, **el trabajo común de ambos motores superó el doble de cada uno de sus controles en las dos series**. Se muestran la CPU mediana del proceso en ms y, por separado, el mayor de los dos controles. Los ciclos se mantienen entre series y entre motores. La referencia puede cambiar entre series.

| Trabajo | Ciclos | Referencia L | Nexo, ms | Control Nexo, ms | Referencia, ms | Control referencia, ms |
|---|---:|---|---:|---:|---:|---:|
| `3,2,1,1,1` Set | 246 | Rust | 5,368 / 5,553 | 1,488 / 2,159 | 5,796 / 5,634 | 1,542 / 1,809 |
| `6,2,4,0,1` CopyWithin | 256 | Rust | 13,110 / 12,350 | 1,480 / 2,159 | 10,022 / 10,933 | 1,983 / 3,277 |
| `8,1,4,1,0` ToBuffer | 99 | Rust | 7,074 / 5,885 | 1,383 / 2,159 | 5,677 / 6,112 | 2,115 / 1,696 |
| `10,3,4,1,1` ToRgba8 | 108 | Rust | 6,546 / 6,796 | 1,708 / 2,159 | 6,569 / 6,505 | 1,756 / 1,838 |
| `11,1,1,0,0` CopyFrom | 2.204 | Rust | 11,635 / 12,691 | 1,688 / 2,159 | 14,328 / 14,545 | 1,578 / 2,707 |
| `11,1,4,1,0` CopyFrom | 126 | Rust | 6,417 / 7,970 | 1,584 / 2,700 | 5,925 / 4,993 | 1,637 / 1,741 |
| `11,1,5,0,0` CopyFrom | 16.384 | Rust | 12,611 / 13,288 | 1,762 / 2,159 | 8,690 / 7,777 | 1,475 / 1,570 |
| `11,3,4,1,1` CopyFrom | 95 | Rust / Go | 8,005 / 6,867 | 2,226 / 2,240 | 5,472 / 5,913 | 1,588 / 1,522 |
| `13,3,3,0,0` FirstUse | 1 | Rust | 85,301 / 85,915 | 38,128 / 39,331 | 119,163 / 127,573 | 54,493 / 62,498 |
| `14,1,1,0,0` Adopt | 262 | Rust | 6,703 / 6,689 | 2,228 / 2,159 | 11,243 / 11,708 | 1,295 / 1,667 |

Incluso en estas diez celdas hay dispersión. Por ejemplo, en la copia compacta de GrayAlpha 4.096 × 1 (`11,1,5,0,0`) las medianas de proceso de Nexo son mayores que las de Rust en las dos series. Las MAD relativas de CPU común son 22,10 % y 18,72 % en Nexo, 20,07 % y 16,72 % en Rust. El [bucle de Nexo](../rows.n) sobre cortes y la copia por fila especializada de Rust son caminos de generación de código distintos. En esta celda las medianas internas fueron 286,83 / 273,15 ns en Nexo y 183,57 / 182,13 ns en Rust. Los dos programas superaron el 5 % de dispersión de tiempo en ambas series. Queda abierta la contribución de la copia frente a la preparación y al consumo de resultados. Se puede inspeccionar con `python -B bench/replay.py "$work/bin" 11,1,5,0,0` después de compilar en una carpeta de trabajo.

En los 64 identificadores y ambas series se superó el límite de dispersión de CPU en al menos una vía común del par, incluso sin contar el ruido de los controles. **Ninguna mediana de proceso de Nexo superó el doble de la menor mediana L equivalente**. Esto describe las muestras obtenidas y no demuestra equivalencia de velocidad ni permite publicar un cociente fiable del núcleo.

### RSS, capacidad y almacenamiento

Las medidas de RSS son picos absolutos del proceso en KiB. En las pasadas comunes de las 258 rutas, la longitud y la capacidad de cada respaldo coincidieron. El registro de capacidades fue el mismo en las pasadas de tiempo y páginas. Se usaron en cada comprobación una tabla de 17.408 bytes y una fila de 16.384, además de los descriptores y escalares del verificador. Esas estructuras pertenecen al banco.

| Trabajo Nexo | RSS común, KiB | CPU común, ms | RSS páginas, KiB | CPU páginas, ms |
|---|---:|---:|---:|---:|
| `0,0,0,0,0` Sub | 920 / 920 | 3,950 / 2,665 | 920 / 920 | 1,579 / 1,379 |
| `11,3,2,1,0` CopyFrom | 17.048 / 17.048 | 28,217 / 25,629 | 17.048 / 17.048 | 24,818 / 23,246 |
| `11,3,3,0,0` CopyFrom | 65.560 / 65.560 | 110,594 / 118,294 | 65.560 / 65.560 | 82,069 / 93,474 |
| `12,3,3,0,0` New | 33.336 / 33.332 | 55,987 / 57,277 | 33.176 / 33.176 | 38,394 / 42,164 |
| `13,3,3,0,0` FirstUse | 33.332 / 33.332 | 85,301 / 85,915 | 33.176 / 33.176 | 38,128 / 39,331 |
| `14,3,3,0,0` Adopt | 33.176 / 33.176 | 54,945 / 50,266 | 33.176 / 33.176 | 39,475 / 40,988 |

Para `11,3,3,0,0`, cada uno de los dos respaldos compactos mide 32.400 KiB. En el traslado de propiedad `14,3,3,0,0` se conserva un único respaldo de ese tamaño. Los picos observados incluyen los ejecutables y los gastos del proceso. Los controles de páginas alcanzaron al menos la mitad del RSS mediano en todas las comparaciones. Ningún pico mediano de Nexo excedió en más del 25 % la menor mediana de una vía L equivalente. La única MAD relativa superior al 5 % en RSS común fue la del control Go de primer uso RGB 1.920 × 1.080, 29,07 % en la segunda serie.

El RSS por sí solo no distingue una reserva pequeña. La conclusión sobre almacenamiento se apoya en los contratos `no_alloc`, las [pruebas con límite de memoria](../tests/README.md#controles-de-espacio) y la [verificación funcional independiente](../docs/validacion-implementacion.md). Con 64 MiB de datos, 64 transferencias tuvieron un pico de 66.176 KiB y una duplicación deliberada alcanzó 131.712 KiB. Bajo un límite de direcciones de 96 MiB solo la duplicación falló. La prueba separa una copia del tamaño de la imagen del trabajo con una lista transferida.

## Latencias de aplicación

Se usaron seis procesos adicionales después del completo. Cada uno hizo ocho calentamientos. Se cotejaron las observaciones de las [512 muestras individuales](results/completo/applications.json) y los píxeles de salida finales. En `bench/apps`, `nexo check --costs` certificó `never` y `verified` en `Frame` y `Request`, con las cuatro promesas de efectos. El coste de crear el atlas o reservar el destino queda fuera del intervalo interno y dentro del proceso.

| Carga | Llamadas medidas | Mediana | p95 |
|---|---:|---:|---:|
| Ficha de 32 × 32 sobre atlas RGBA 4.096 × 4.096 | 128 | 1.082 ns | 1.783 ns |
| Cuadro RGBA 1.920 × 1.080 a destino existente | 128 | 443.319 ns | 1.542.988 ns |
| Servidor, expansión RGB 257 × 129 a RGBA | 256 | 53.545,5 ns | 84.558 ns |

En servidores la primera y la última señal de salida de la barrera estuvieron separadas por 143.056 ns. Los cuatro trabajadores procesaron en paralelo 64 solicitudes cada uno, con datos privados. El p95 conjunto es el elemento 244 de las 256 duraciones ordenadas. Para ficha y cuadro es el elemento 122 de 128. Los tiempos del servidor incluyen validar y vincular la entrada y observar el último píxel. Excluyen la cola y la red.

| Carga | CPU lógica | Llamadas | Usuario, ms | Sistema, ms | CPU total, ms | RSS, KiB |
|---|---:|---:|---:|---:|---:|---:|
| ficha | 2 | 128 | 55,882 | 25,268 | 81,150 | 66.176 |
| cuadro | 2 | 128 | 98,542 | 8,178 | 106,720 | 16.768 |
| servidor | 0 | 64 | 4,550 | 0,000 | 4,550 | 1.024 |
| servidor | 1 | 64 | 0,000 | 5,288 | 5,288 | 1.024 |
| servidor | 2 | 64 | 6,043 | 0,000 | 6,043 | 1.024 |
| servidor | 3 | 64 | 7,058 | 0,000 | 7,058 | 1.024 |

Cada pico corresponde a un hijo. Los valores de CPU son los de `wait4` en la ejecución individual. Estas tres cargas tuvieron una sola ejecución según el protocolo, con 60 segundos de límite por carga. Los percentiles caracterizan esa ejecución concreta.
