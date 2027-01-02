# Coste de preparar el estado zlib en 0.2.0

Se comparan tres rutas, con el mismo compilador y las mismas entradas en cada terna.

| Ruta | Producto | Constructor |
|---|---|---|
| `base` | [0.1.0](../../docs/propuesta.md) en `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` | `NewDecoder` o `NewEncoder` |
| `classic` | [0.2.0](../../docs/propuesta-02.md) en `1147d95239b5227ffa0959d5795058f60c9c80f6` | `NewDecoder` o `NewEncoder` |
| `checked` | Misma 0.2.0 | `TryNewDecoder` o `TryNewEncoder` |

Cada ruta usa un ejecutable propio del [mismo consumidor en Nexo](worker.n.in). Se sustituye el programa del banco histórico dentro de una extracción temporal por SHA. Los archivos del producto y sus bloqueos se conservan intactos. Entre los clientes de la ruta clásica y la recuperable solo cambian los dos nombres de constructor.

## Entradas y salidas

D lee en `First`. S y F escriben en `Store` y `Fast`. La tarea `create` construye el estado, comprueba el resultado y lo libera. La tarea `empty` procesa un mensaje de cero bytes hasta `End`. P procesa 1.024 filas de 1.024 muestras de gris, cada una precedida por el filtro cero. La muestra en la columna x de la fila y vale `(x + 3*y) % 256`, contando desde cero. Su [generador](../corpus.py) produce 1.049.600 bytes con SHA-256 `efd6be7107d622bbdb37fd3daf10a7fc3a34ff2831aed8c3aecdb96083e9e73a`.

Se conservan los dos flujos externos, generados con `zlib.compress(datos, level=6)` en Python 3.12.14 y zlib 1.3.2. La longitud por sí sola no identifica la entrada. El zlib histórico de nivel 6 para P se generó con otra versión.

| Fuente | zlib para lectura en bytes | SHA-256 de la entrada de D | Store en bytes | Fast en bytes |
|---|---:|---|---:|---:|
| [Vacía](samples/empty.zlib) | 8 | `aca503def43dc086a5aaa5c3d6f86bcbbc2aa6a80007ddea4a81bce2b376fceb` | 11 | 8 |
| [P](samples/P.zlib) | 7.039 | `65e7a6eea3e2ecbbbb07e8c5f047356b5a175e367992239e4c949c41a43662ba` | 1.049.771 | 11.903 |

[Los nueve casos](results/cases.json) incluyen los tamaños, las huellas y las llamadas de avance esperadas. En la preparación se guarda la salida completa de la base y se comparan ambas salidas candidatas. También se comprueba la descompresión con zlib, el fin sin sobrante y el Adler-32. Las dos escrituras de P coinciden por SHA-256 con el [banco anterior](../results/cases.json).

## Resultados del 30 de diciembre de 2026

[Entorno](results/system.json) de Linux x86-64 6.18.64 con glibc 2.41 en la CPU lógica 2 de un AMD EPYC 9V74. Los procesos usaron el asignador normal. Se reservó una ventana exclusiva para el banco. La actividad del anfitrión y la planificación de la máquina virtual pueden variar entre lotes. La [identificación de compilaciones](results/build.json) incluye las huellas del compilador, de las dependencias, de los fuentes y de los tres binarios.

Las medianas de la primera serie se expresan en microsegundos para crear y liberar, y en MiB/s sin comprimir para P. Cada columna sigue el orden de rutas de la tabla inicial.

| Estado | Crear base, µs | Crear clásica, µs | Crear recuperable, µs | P base, MiB/s | P clásica, MiB/s | P recuperable, MiB/s |
|---|---:|---:|---:|---:|---:|---:|
| Lector | 1,04 | 1,06 | 1,14 | 295,83 | 234,58 | 231,78 |
| Store | 1,17 | 1,11 | 1,09 | 306,05 | 330,90 | 299,40 |
| Fast | 12,36 | 12,92 | 11,08 | 134,15 | 111,25 | 132,80 |

El [resumen completo](results/summary.tsv) incluye el flujo vacío, medianas, desviaciones absolutas medianas (MAD), mínimos y máximos residentes y los controles. Los [cocientes](results/ratios.tsv) se calculan por ronda sobre nanosegundos por operación. Un valor mayor que uno indica más tiempo en la primera ruta del par. Las cinco comparaciones que superaron 1,10 en la [serie principal](results/samples.tsv) volvieron a medirse en una [réplica](results/replica.tsv).

| Caso | Par | Mediana inicial | MAD inicial | Mediana réplica | MAD réplica |
|---|---|---:|---:|---:|---:|
| Lector, P | clásica/base | 1,312 | 0,307 | 0,908 | 0,067 |
| Fast, P | clásica/base | 1,165 | 0,237 | 1,028 | 0,036 |
| Fast, vacío | recuperable/clásica | 1,115 | 0,160 | 0,951 | 0,040 |
| Store, P | recuperable/clásica | 1,104 | 0,191 | 0,871 | 0,150 |
| Store, vacío | recuperable/clásica | 1,144 | 0,069 | 1,080 | 0,085 |

**Ningún exceso superior al 10 % se reprodujo en el mismo par y caso.** En la réplica de Store para P, el otro par, clásica/base, dio 1,138 con MAD 0,240 frente a 1,050 con MAD 0,116 inicialmente. Se conservaron las dos comparaciones de cada terna. La dispersión impide atribuir una ventaja pequeña a un constructor.

Los [perfiles separados](results/profile) de las cinco ternas se hicieron sobre el C emitido, con GCC `-O2 -std=gnu11 -pg` y `gprof -b -p`. El lector y Store sobre P acumularon muestras en `Adler32` y `Work`, que incluye código integrado por el compilador. Fast sobre P concentró entre el 69,7 % y el 86,1 % de las muestras atribuidas en `Writer_Seal`. En los mensajes vacíos la resolución de 10 ms aporta pocas muestras. El [perfil breve](results/profile/F-empty-checked.txt) de Fast recuperable solo dio recuentos. Se mantuvo y se agregó un [perfil de cinco segundos](results/profile/extended-F-empty-checked.txt) que registró 1.605.004 llamadas a `nx_array_try` en 401.251 operaciones, cuatro por estado. Estos perfiles tienen instrumentación propia y sus tiempos quedan fuera de las comparaciones.

### Memoria y coste por paso

En cada ruta el [control de capacidad](results/capacity.tsv) inspeccionó el estado al crear y soltar, al finalizar un flujo vacío y al procesar P con tramos de 4.096 y 7 bytes. La [sonda C](audit.c) incluye sin editar el código emitido por Nexo. Comprueba los valores iniciales, las longitudes, las capacidades y el contador `nx_allocs` tras cada avance. También llama a `Work` con la captura desactivada para contrastar sus reservas. Se ejecutó con `NX_AUDIT` a `-O2` y de nuevo a `-O1` con AddressSanitizer y UndefinedBehaviorSanitizer. Ambas series dieron las mismas 36 filas sin diagnósticos. Las 36 construcciones inspeccionadas sumaron 132 reservas. Se conservaron las capacidades sin reservas nuevas en 1.809.243 llamadas de avance por serie.

| Estado | Listas y elementos | Bytes de las listas | En línea, bytes | RSS mediano de P, KiB | Control de P, KiB |
|---|---|---:|---:|---:|---:|
| Lector | U8 × 32.768, I64 × 1.084, 128 y 166, U8 × 318 | 44.110 | 504 | 896 | 788–896 |
| Store | U8 × 32.768 y 32.774 | 65.542 | 248 | 1.792 | 1.792 |
| Fast | U8 × 65.536, U32 × 32.768, I64 × 65.536, U8 × 32.774 | 753.670 | 248 | 2.560 | 1.792 |

Para P, las tres rutas dieron la misma mediana de máximo residente en la serie principal. La columna de control recoge el intervalo de las tres medianas. En la réplica de Fast vacío los máximos medianos fueron 1.556, 1.652 y 1.656 KiB. En la serie inicial fueron 1.656 KiB en las tres rutas. El control sin códec también fluctúa entre lotes. Las capacidades, los tamaños de los estados y las cuentas de reserva coincidieron por tipo en las tres rutas. El RSS incluye además el programa, el asignador, la pila y los datos residentes. La [prueba bajo presión](../../tests/init/README.md) comprueba las liberaciones parciales en un entorno separado.

## Protocolo

1. [prepare.py](prepare.py) compila sin recarga con `nexo build --no-hot`. Cada una de las 27 configuraciones se contrasta primero sin reloj. [audit.py](audit.py) comprueba después con `strace` tres secuencias contiguas de reserva y liberación en el propio binario que se va a medir. Este control aislado usa `MALLOC_ARENA_MAX=1`, `MALLOC_MMAP_THRESHOLD_=1` y espacio de direcciones limitado a 512 MiB.
2. [run.py](run.py) verifica huellas antes de medir. Ejecuta en serie procesos nuevos, con afinidad fija, sin trazas ni límites artificiales. El [lanzador](../launch.c) obtiene el máximo residente por `wait4` en KiB. Para cada lote ejecuta antes un control con los mismos datos residentes y el mismo destino, sin construir el códec. El lanzador vacío registró 384 KiB.
3. El reloj `time.Ticks` cubre cada operación completa, con la creación, el avance si procede y la liberación. La entrada ya reside en memoria. Los flujos usan vistas de entrada y un destino de hasta 4.096 bytes y consumen todos los bytes de salida mediante FNV-1a de 32 bits con semilla 2166136261. La creación aislada comprueba el éxito y aporta uno al acumulador. Se verifican fuera del intervalo el estado final, el consumo, el tamaño y la huella de cada operación. `probe` suma la huella y el número de pasos de cada operación módulo 2³².
4. Se ordenan las nueve claves, se barajan con `random.Random(0x1951c3 + ronda)` y se ejecutan las tres rutas contiguas. Las seis permutaciones rotan según el índice de la clave y la ronda. Las rondas 0 y 1 son de calentamiento. Las rondas 2 a 8 constituyen la muestra. Cada lote dura al menos 250 ms de operaciones, por encima del mínimo de 100 ms. La serie principal contiene 243 lotes, 189 de ellos medidos.
5. Para cada ronda se calcula `ns / calls`. El rendimiento usa `bytes originales × 10⁹ × calls / (2²⁰ × ns)`. Solo se publica tasa cuando hay bytes originales. Para cada par se dividen los tiempos normalizados de cada ronda y se toma la mediana de los siete cocientes. Si supera 1,10 se repite la terna entera con semilla desplazada en 1.000 y otra rotación, y se perfila aparte. Un exceso que reaparece para el mismo par y caso bloquea el cierre. Esta vez se añadieron 135 lotes, 105 de ellos medidos.

## Auditar o repetir

Desde la raíz de `Nexo.Compression`, con Python 3.12.14, el [verificador independiente](verify.py) reconstruye P, las salidas Store, las huellas de las demás salidas, el orden, los controles, los umbrales y las tablas. No importa el planificador ni necesita compilar. Añade `--git` para comprobar los tres SHA del historial. [Los controles negativos](test_verify.py) alteran una copia en memoria y exigen el rechazo de filas ausentes o desordenadas, un lote corto, cero operaciones, consumo incorrecto y valores inválidos de RSS y control.

```sh
python3 -B bench/init/verify.py
python3 -B bench/init/test_verify.py
(cd bench/init/results && sha256sum --check SHA256SUMS)
```

Para repetir, usa el historial completo de Git, la revisión de Nexo `bc58b9b20bae1bdea09893579591d61b54f5f867`, Python con zlib 1.3.2, GCC 14.2.0 con sanitizadores, GNU gprof, strace y prlimit en Linux x86-64 con glibc 2.41. Usa una CPU lógica disponible y libre durante toda la medida. No ejecutes campañas simultáneas. El [perfil adicional](extend_profile.py) solo se ejecuta si alguno de los perfiles iniciales carece de muestras de tiempo.

```sh
nexo version --verbose
work=$(mktemp -d)
cpu=2
python3 -B bench/init/prepare.py "$work"
python3 -B bench/init/run.py "$work" --cpu "$cpu" --check
python3 -B bench/init/run.py "$work" --cpu "$cpu"
python3 -B bench/init/extend_profile.py "$work"
python3 -B bench/init/verify.py "$work/results" --git --work "$work" --write
python3 -B bench/init/verify.py "$work/results" --git --work "$work"
```

Los tiempos, binarios y trazas se guardan en el directorio de trabajo. La opción `--write` reconstruye únicamente las tablas derivadas y el manifiesto de la nueva serie. La serie publicada usa el [arnés en la revisión 0d579a2](results/system.json). Si cambia el entorno, conserva la nueva serie por separado.
