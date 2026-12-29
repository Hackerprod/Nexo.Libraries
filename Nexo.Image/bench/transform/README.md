# Banco de transformaciones de Nexo.Image 0.2.0

La [serie de C](resultados.md) consta de 406 procesos de Linux y compara la API pública de Nexo con Rust image y OpenCV en los [14 trabajos acordados](../../docs/propuesta-02.md#trabajos-y-equivalencia). El producto y los instrumentos corresponden a `6716196dc33609c3463b06a413426bb8f680ae84`. Los datos posteriores se guardan en [results](results/). Rust, C++, Python y el lanzador sirven sólo para pruebas y mediciones.

## Auditar sin compilar

Desde `Nexo.Image`, con Python 3.12.14 y sin `-O`, ejecuta lo siguiente.

```sh
python -B bench/transform/verify.py bench/transform/results
(cd bench/transform/results && sha256sum -c SHA256SUMS)
```

El índice de C tiene SHA-256 `d10670a406665f1f3cb3274731a9b71e6cf2f0f551f4ea397a05f454989d4508`. El verificador reconstruye el calendario, las cifras de cada grupo, las diferencias por pares y los umbrales desde las observaciones originales. Exige integridad de archivos, señales ordenadas, acuses posteriores a las lecturas, reloj del PID anunciado, fechas compatibles, huellas de los respaldos, capacidades y controles. Prueba mutaciones de duplicado, hueco, tiempo, huella y orden, además de una repetición de lecturas con el identificador y fecha alterados.

La [auditoría anterior](archive.py) se ejecuta por separado con `python -B bench/transform/archive.py`. Comprueba las huellas de los dos índices y sus archivos contra `05bb3698cb5275b26b578b223573c4d8287f38d5`, y usa los verificadores de esa revisión en una exportación aislada.

## Producir una réplica independiente

Requiere las interfaces Linux `sched_setaffinity`, `clock_getcpuclockid`, `wait4`, `/proc/PID/task` y `/proc/PID/smaps_rollup` sobre los procesos propios. Dos CPU distintas deben estar disponibles. En esta serie se usaron la 2 para el motor y la 0 para el coordinador. Evita otras cargas en esos núcleos. Un directorio temporal fuera del paquete contiene los binarios, archivos C emitidos, exportaciones y volcados.

- Usa el binario de Nexo 0.9.0 construido de [4badaa41](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador). `NEXO_REF` debe apuntar a la raíz de esa copia Git. La compilación registra tanto la revisión como el SHA-256 del ejecutable de Nexo.
- GCC y g++ 14.2.0, Rust y Cargo 1.99.1. [Cargo.lock](rust/Cargo.lock) es idéntico al del banco anterior y exige image 0.25.10 sin características opcionales. El nombre interno del paquete auxiliar es `image-check`, versión 0.1.0, y el ejecutable de esta etapa se llama `transform-check`. Las salidas de Cargo van al subdirectorio `transform` para aislarlas de la etapa previa.
- OpenCV 4.10.0+dfsg-5 de Debian. Se necesitan las bibliotecas compartidas `libopencv_core.so.410` y `libopencv_imgproc.so.410`. Para las cabeceras se puede indicar el directorio que contiene `opencv2` con `--include`. Las [instrucciones de extracción y huellas](../../docs/propuesta-02.md#7-banco-de-cpu-y-ram-de-020) permiten usar cabeceras sin instalarlas globalmente. La prueba exige `cv::getNumThreads() == 1` y OpenCL desactivado.

En un árbol Git que contiene las revisiones citadas, desde `Nexo.Image` y con `NEXO_REF` ya definido, ejecuta las órdenes siguientes. Cambia la ruta de las cabeceras si las extrajiste en otro lugar. En una exportación sin Git, la carpeta del paquete ha de proceder de la revisión indicada. `--revision` declara esa procedencia. El verificador vuelve a contrastar las huellas locales y la comparación con la serie de C se realiza usando las mismas fuentes.

```sh
work=$(mktemp -d)
rev=6716196dc33609c3463b06a413426bb8f680ae84
python3.12 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -m pip install -r tests/requirements.txt
export CARGO_TARGET_DIR="$work/target"
(cd bench/transform/rust && cargo fetch --locked)
"$py" -B bench/transform/build.py "$work/bin" --revision "$rev" --include /usr/include/opencv4
"$py" -B bench/transform/run.py "$work/bin" "$work/replica" --cpu 2 --coordinator 0 --owner D
"$py" -B bench/transform/verify.py "$work/replica" --publish
"$py" -B bench/transform/verify.py bench/transform/results --replica "$work/replica"
```

`--publish` sólo escribe los resúmenes y el índice en el directorio local indicado. La última orden requiere también los datos publicados de C. Devuelve por métrica el signo de Nexo menos el otro motor cuando supera los controles en ambas escalas y en ambos ejecutores. Cero indica que falta evidencia para una dirección, aunque los valores individuales difieran.

El [diagnóstico](diagnosis.py) permite repetir por separado el control de las cinco optimizaciones en Nexo. Compara `04076a2f8702f7ecdd0e63fd2e3c9bab77e3662f` con el binario de la campaña. Usa el mismo adaptador de Nexo en los dos casos y comprueba la igualdad íntegra de los volcados y sus sumas. Para una copia sin Git añade `--export` seguido de la ruta a `Nexo.Image` de la revisión anterior a las optimizaciones.

```sh
"$py" -B bench/transform/diagnosis.py "$work/bin" "$work/diagnosis.json" --cpu 2
```

## Qué se valida y cuándo

[build.py](build.py) construye los tres motores y el lanzador y comprueba el consumidor en intérprete y nativo. Verifica el C de Nexo entre relojes. Exige una vuelta al cuerpo, la llamada a la API y el consumo de la salida en los cuatro formatos, además de la llamada local en la inversión. Registra el código emitido mediante huellas. [model.py](model.py) reconstruye los patrones y las operaciones antes del primer proceso de la serie. Contrasta **cada byte**, incluidos los prefijos, huecos y sufijos, y cada bit F32. Las cuatro salidas intermedias de `h` se examinan por separado. En la composición se cotejan dos modelos, la razón exacta y la aritmética F32 truncada de Rust.

Los adaptadores [Nexo](nexo/main.n), [Rust](rust/src/main.rs) y [OpenCV](opencv.cpp) reciben identificador, ciclos y modo. El modo `check` permite volcar sin señales y se usa para los modelos y el diagnóstico. El modo `measure` ejecuta una sola fila del [calendario](results/manifest.csv). La entrada es fija salvo en `i`, donde otra inversión deshace el calentamiento y cada ciclo alterna los bytes. En salida nueva se libera el resultado anterior antes del siguiente ciclo. Los destinos y los auxiliares declarados se preparan fuera del lote. En `h` Rust suelta el resultado de cada etapa en cuanto la siguiente lo ha consumido.

| Señal | Estado al detenerse el motor |
|---|---|
| A | El lanzador ya informó del PID del motor por un conducto separado. Se corroboran ejecutable, afinidad de todos los hilos, cantidad de hilos, reloj de proceso y resolución. |
| B | El motor está iniciado y acepta órdenes. No se han creado los respaldos de la petición. |
| P | Entrada y capa tocadas, con destino y auxiliares preasignados cuando corresponde. |
| W | Un calentamiento completo conserva su salida. Tras el acuse se vuelcan los respaldos y se libera el resultado nuevo o se restauran los datos reutilizados. |
| E | Estado preparado para medir. El coordinador contrasta el volcado del calentamiento antes del acuse. En ronda 0 deja 20 ms entre la lectura final y el acuse. |
| S | Señal consecutiva a E, sin operación de imagen. El motor recibe el acuse e inicia el lote. |
| F | El lote terminó y la salida final sigue viva. Tras el acuse se vuelcan los respaldos, se emiten sumas y longitudes y se cierra el proceso. |

El coordinador mide CPU al recibir cada señal de B a F y otra vez tras leer `Rss`, `Anonymous` y `Swap`. Para un intervalo X→Y toma la primera CPU de Y menos la última CPU de X, incluidos todos los hilos. El reloj monotónico interno rodea las llamadas y la suma de consumo. El tiempo externo incorpora los acuses y la comunicación. El lote suma el byte de posición `(31j + 7) mod longitudActiva` de cada ciclo desde cero, sin huecos. En `t` usa la posición equivalente en valores y suma sus bits U32. Se compara por separado el primer valor del calentamiento. El proceso completo incluye ambos volcados, las restauraciones y el cierre. El padre comprueba la huella de cada archivo frente al control previo. Para `t` Nexo escribe bloques de hasta 16 KiB.

## Calendario, datos y recuperación

[design.py](design.py) reproduce las permutaciones por fila y por ronda. Las semillas son 9200 más el índice de la fila y 9300 más la ronda. Hay dos descartes iniciales por ruta y doce observaciones útiles por ruta. Cada escala recibe seis valores. El manifiesto ASCII con LF tiene SHA-256 `1ee8d863335be332b2e2c7d72ebb9cd02e497fb1233230610e10e818672b23bb`.

| Archivo | Lectura |
|---|---|
| [build.json](results/build.json) y [environment.json](results/environment.json) | Fuentes, compilador, dependencias, huellas, binarios, versión de instrucciones de OpenCV, CPU y variables. Cada registro enlaza su entorno mediante `series`. |
| [check.json](results/check.json) | Modelos, máximos, cantidades por canal, SHA-256 de respaldos, controles de cada lote y longitudes. En `t` longitud y capacidad se expresan en valores F32. En OpenCV la capacidad de una salida nueva representa el intervalo direccionable de Mat. |
| [records.jsonl.gz](results/records.jsonl.gz) y [status.json](results/status.json) | Una línea JSON por proceso en orden, con descartes e intentos fallidos conservados en el estado. Los tiempos de las señales son nanosegundos. `user_us` y `system_us` son microsegundos del proceso completo. |
| [groups.csv](results/groups.csv) | Seis cifras por motor, trabajo y escala, mediana, cuartiles inclusivos y desviación absoluta mediana, MAD. `scale` vale 1 para n y 2 para 2n. |
| [contrasts.csv](results/contrasts.csv) | Nexo menos el motor indicado en el mismo bloque. Se publican los signos y las causas que impiden aceptarlos. |
| [summary.json.gz](results/summary.json.gz) | Toda la tabla de métricas, controles de espera y páginas, estimaciones lógicas, márgenes y decisiones por escala. |
| [diagnosis.json](results/diagnosis.json) | Los 60 procesos adicionales del diagnóstico interno de C se conservan aparte del calendario de comparación. |

Cada hijo dispone de 20 s. Una interrupción comprobada deja `status.json` con el intento fallido y `records.jsonl` con los éxitos previos. Para reanudar, corrige la causa ambiental sin cambiar fuentes, ejecutables, calendario ni entorno y añade `--resume` a la misma orden de `run.py`. El programa revalida la parte terminada y sólo continúa por los identificadores pendientes. Si cambiaron los instrumentos, la serie anterior se conserva incompleta. Para desarrollo se puede compilar con `--development` y ejecutar `--quick` sobre otra carpeta. Esos descartes no se admiten como publicación.
