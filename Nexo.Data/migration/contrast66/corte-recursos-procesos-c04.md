# C04 · recursos, errores concurrentes y diagnóstico de instrucciones

Este corte añade controles funcionales a C01–C03. No contiene una serie formal de tiempos ni inferencias de RSS entre variantes. Las evidencias de C01–C03 se conservan sin cambios; C03 está publicado y verifica 607 capturas.

## Identidad y alcance

Se usaron copias aisladas del árbol certificado de Nexo.Data (`302f8f0bb8cb272dc9fbc3e8fd34c082334cec05`, árbol `ae5171ba652fef00430cc573dc1e80b67b2384a1`) para ambos lados. Las fuentes ejecutadas fueron los archivos originales `tests/resources.py`, `tests/parallel_errors.py` y `tests/verification.py`; no se alteró el producto. Base: 4badaa41, compilador SHA-256 `42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0`. Pin: 66b077bf, compilador SHA-256 `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`. La base usó su C por omisión y el pin su generador propio por omisión, según los builds ligados en C01. Para el diagnóstico se creó una tercera compilación del pin con `build --no-hot --cc gcc`; es una serie separada y no reemplaza ninguna salida original.

## Sonda original de recursos

`tests/resources.py` terminó con código 0 bajo base y pin. Cada lado generó sus binarios normal y trazado en su propio temporal. La prueba comprobó seis formas de clasificación, los límites de memoria y los extremos de cinco campos largos, incluidos el descarte de la nota de 1 MiB, los contadores de entrada, texto retenido, crecimiento, validación y materializaciones. También comparó las salidas observables del binario normal y el trazado.

La receta es ejecutar la fuente intacta `tests/resources.py` con `NEXO_DATA_WORK` nuevo, el directorio del compilador correspondiente al principio de `PATH`, y `NEXO_CACHE=no`; las capturas y su stdout/stderr/estado quedaron separadas por lado. SHA-256 de la fuente: `f738685f0b6d1f0ddc9d2e8c59159aecdd2fa5baa31b68110d0bd58b5eeb6804`. Los cuatro ELF de probe se excluyeron de C04 pero sus identidades se conservaron:

| probe | bytes | SHA-256 |
|---|---:|---|
| base normal | 225.704 | `f0d20ba892f33b43228124c7b77a04fe850676ebe1056a852ac8b12f51922672` |
| base trazado | 225.552 | `f80885a413d74a197909bc246813e8b547264b109ced46fc90b94841cf8454af` |
| pin normal | 254.600 | `709bc68feb0d691fefb1f2dc064976d6c2f30c1fbdde45b4a0b0dc0be106b405` |
| pin trazado | 254.600 | `3d8f69bb2d78a4790fe434672cd66847432d6fc6b96d3ca680413f4a44e6037a` |
| pin GCC diagnóstico normal | 235.752 | `0bf80e1285e58b48b0e10c0ba18addbace5e3b8a5999f086fdeadc12a4110ecb` |

Los binarios normales de `tests/parallel_errors.py` coinciden con C01: base `5930f15a712e4b10cd8152da906ed99fc6299e6cfdc50073cbe48d6602779b83` y pin `068c9306bc501c88782aa3ba94eb73d1b309f85ba7a40b90fcbf00e6c4371565`. La fuente intacta `tests/parallel_errors.py` tiene SHA-256 `1ec77f53f1879d9e83d4c2f033c8d61be4a608a4ca561dfb931b4a2664821429`. El control de verificación es la fuente intacta `tests/verification.py` (SHA-256 `bbf6e33825c083bd5f510373983139708ad3ffb66d730d67751bf86de8a4247c`).

Los resúmenes completos quedan en los temporales de cada ejecución. Las columnas discretas y contadores coinciden, pero los cinco `fields[].ns` son distintos. No se usan para comparar rendimiento porque son ejecuciones individuales, no series pareadas. Los RSS de control y sonda fueron 9.088 KiB; la muestra queda dominada por el lanzador para los cocientes de memoria.

| bytes del campo | base `ns` | pin propio `ns` | pin `--cc gcc` repetido `ns` | descartado |
|---:|---:|---:|---:|:---:|
| 65.536 | 1.064.799 | 4.533.986 | 2.744.991 | no |
| 131.072 | 2.089.709 | 8.679.440 | 3.407.508 | no |
| 262.144 | 4.417.303 | 20.117.515 | 8.366.707 | no |
| 524.288 | 10.470.327 | 38.773.431 | 23.381.549 | no |
| 1.048.576 | 28.196.198 | 90.562.285 | 48.529.030 | sí |

El ejecutable propio repetido con controles marcó 3.844.999, 17.814.199, 26.370.072, 55.659.927 y 118.921.547 ns. Esa variación forma parte de los crudos y refuerza que una muestra no identifica desempeño. El contraste `--cc gcc` redujo el `ns` observado en esa repetición, pero no se convierte en una conclusión ni elimina la señal del generador propio. Compilador C del diagnóstico: GCC 14.2.0, `x86_64-linux-gnu`; SHA-256 del ejecutable `gcc`: `a23ecab8ff08f09ad8c80602c2c5df7f49e09c25905cb8975902e101bf72635f`.

Se perfilaron con Callgrind los dos binarios pin del caso `long`, sin recompilar, con las cinco filas, tamaños y banderas de la prueba. `summary` y `totals` coinciden en ambos archivos: 978.805.320 Ir para el pin propio y 499.328.892 Ir para `--cc gcc`. Esto documenta una diferencia reproducible de instrucciones para estas dos compilaciones. No se atribuye a funciones ni se interpreta como tiempo.

El mínimo sin Nexo.Data descrito en [`resource-byte-append-probe.md`](resource-byte-append-probe.md) se ejecutó con pin propio y `--cc gcc`, usando `append` y control sin acumulación en 65.536 y 131.072 bytes. Los cuatro resultados nativos por binario terminaron con estado 0, stderr vacío y stdout idéntico. Los ocho perfiles Callgrind terminaron con estado 0; `summary` y `totals` coinciden dentro de cada perfil. Son conteos de instrucciones, no tiempos. La llamada `reader.Feed` por cada fragmento de un byte en `Long` motiva el candidato, pero no hay atribución causal por función ni se atribuye al mínimo toda la diferencia observada en Data. Véase el diagnóstico separado en [issue #102](https://github.com/Hackerprod/Nexo/issues/102).

## Errores concurrentes

`tests/parallel_errors.py` terminó con código 0 tanto en base como en pin, con un trabajador y cuatro. Los dos resúmenes coinciden exactamente: `data_race=100`, `missing_race=20`, `stop_after_first_read=1`, `io_after_prefix=1`, `late_data=2`, `late_eof=2` y `both_missing=2`. El control conserva errores de datos que compiten por orden de archivo, archivos ausentes, parada tras el primer fragmento, EIO inyectado en lectura, errores tardíos y ambos archivos ausentes. `trace.log` registra la lectura de 65.536 bytes, el error inyectado y el cierre.

## Daños al verificador

`tests/verification.py` rechazó las 48 alteraciones de control con base y pin. Incluye pérdidas de campos, límites, RSS, conteos, indicadores de descarte, huellas, oráculos y controles. Se ejecutó sobre las copias de evidencia ya conservadas; no se modificaron las fuentes ni los resultados de prueba.

La primera ejecución no dejó archivos stdout/stderr en disco. Para hacer reproducible su dictamen, se volvió a ejecutar cada copia exacta con su directorio de trabajo aislado y se guardaron salidas y rc. Ambas repeticiones terminaron con rc 0, stderr vacío y stdout `Rechazadas las 48 alteraciones de control.`. Las capturas de esta repetición están en C04 y se etiquetan como replay, no como los crudos iniciales.

## Preflight del auditor de series

El preflight sintético C/D generó y validó 33 celdas por rol, cada una con 2 warmups y 6 parejas balanceadas. El verificador aceptó fixtures C y D bajo Python normal y `-O`. Rechazó 16 mutaciones por rol en ambos modos: 32 casos × 2 interpretaciones. Incluyen identidad de binario, orden, cobertura, capturas faltantes o alteradas, estado timeout, exceso de RSS, desajuste de contenido/oráculo, identidad de instrumentos, escala de `ready`, 1.200 consultas, falsa afirmación de igualdad byte a byte para la tubería M, y tiempo cero conservado como par irresoluble. Los intentos anteriores quedaron en el temporal con sus fallos documentados: v1 encontró un selector M ambiguo y v2 detectó campos `listo`/`consultas` ausentes del JSON sintético; el v3 incluido es el que pasó. Esto no ejecutó muestras formales.

El preflight real de encaje comprobó el `M` de 6.400 filas y sus 1.200 consultas, luego llamó a `medir.py` con `/bin/true` y probó `bench/launch.py` en canales file y PTY, siempre con el timeout completo de 300 s. Los tres controles terminaron con rc 0, stderr vacío y JSON válido. Después, el propio `sample_once` aceptó 12 ejecuciones reales de salida a 6.400 filas: C1 y C2one; M original e integrado por tubería y PTY; ambos binarios A/B. Se comparó la salida CSV completa contra su oráculo y la salida PTY M byte por byte; la tubería M validó el resumen del medidor y conserva explícitamente `matched_oracle=null`. No se calcularon estadísticas ni parejas.

El primer intento de ese `sample_once` paró por `UnboundLocalError` del instrumento al serializar M/PTy, después de que C1-A ya hubiese producido y cotejado su salida. Se conservó como `measurement-sample-preflight-c04-v1`. El instrumento inicializa ahora `witness_identity` para todos los canales y la repetición v2 terminó con 12/12 casos aceptados.

## Reproducción y evidencia

Para reproducir desde una copia local, define `LIBS_REPO`, `DATA_WORKTREE`, `AGENT_TMP`, `BASE_NEXO` y `PIN_NEXO` con rutas del entorno propio. Los compiladores y binarios de Data ya están ligados a C01. El paquete [evidence-functional-c04](evidence-functional-c04/) conserva 531 archivos portables; el índice `integrity.json` tiene SHA-256 `d162a7d54698e9544d4e9976aae427800ebf79575b27a5da4fc1489343428178`. `verify_c04.py` comprobó 531 huellas y 7 identidades de ELF excluidos. Los ELF no se publican; sus hashes permanecen en el índice. Las recetas y generadores se describen arriba y en C01. Los intentos completos de preflight (v1–v3) se conservaron en `$AGENT_TMP/measurement-preflight-c04-v1-v3.tar.gz` (9.764.395 bytes, SHA-256 `d18423db1ae8780cee70d16732ae2015f4ba1969deba8a81c51c01894047ae8e`); `tar -dzf` los cotejó contra las carpetas originales antes de retirarlas. La autorización de series formales C/D sigue siendo independiente.

Una serie por rol requiere 33 celdas × 18 procesos (2 warmups, 12 muestras y 4 controles): 594 invocaciones totales, con 396 muestras útiles. Sugiero reservar aproximadamente 45–60 minutos por rol, sujeto a los casos M grandes y al límite íntegro de 300 s por proceso.
