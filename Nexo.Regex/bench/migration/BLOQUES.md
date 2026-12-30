# Confirmación de compiladores por tramos

Este instrumental ejecuta el [apéndice](../../docs/propuesta-confirmacion-migracion.md) y sus [criterios de validación](../../docs/validacion-propuesta-confirmacion-migracion.md). Se aplica al [corte común](../../docs/migracion-comparacion.md) de los compiladores b87b8031 y 07ac8865 sobre el mismo producto. Requiere la revisión del instrumento por D antes de medir. Los tres planes y el piloto de C se leen sin modificaciones. La elección de procesos se almacena en un [manifiesto adicional](../../docs/evidencia-migracion/controlador-confirmacion/manifest.json).

## Antes de reservar una ventana

Trabajar desde la raíz de Nexo.Regex en Linux. Conservar el entorno de [preparación](README.md#preparación), Python 3.12 con aserciones, `taskset` y los compiladores y bibliotecas del piloto. El análisis posterior y sus pruebas sintéticas requieren NumPy 2.3.5. Permite procesar por lotes las 16 384 permutaciones y remuestras de cada serie con las mismas extracciones para los cuatro escenarios. El controlador de medida y la elección de tamaños no lo importan. El paquete de producto no incorpora dependencias. Definir un directorio `W` nuevo y privado para D fuera de la copia de trabajo. Mantener los directorios de evidencia `D` y `S` también fuera del árbol hasta verificar y publicar cada corte.

```sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
T=bench/migration
C=docs/evidencia-migracion/compiladores
P=docs/evidencia-migracion/controlador-confirmacion
D="$W/confirmation"
S="$W/supplement"
python3 -B "$T/power.py"
python3 -B "$T/check_design.py" --simulate
python3 -B "$T/check_blocks.py" --calendar "$C" "$P"
python3 -B "$T/block_plan.py" "$C" "$P"
```

La última orden comprueba el [piloto](../../docs/evidencia-migracion/compiladores/sha256.json), reconstruye los controles y las tablas de C con las once pruebas negativas del verificador e iguala las huellas de la planificación regenerada. Para publicar el manifiesto inicial en una ruta nueva se usa `block_plan.py "$C" "$DESTINO" --emit`. La comprobación posterior se hace sobre la ruta publicada sin `--emit`. La identidad incluye los scripts del banco y del controlador. Si difieren, resolver el cambio antes de continuar.

D reconstruye sus propias extracciones, entradas y binarios con [la preparación del banco](README.md#preparación), incluido `--history`. Ejecuta los [controles funcionales](CONTROLES.md#reproducción-funcional), incluidas las sondas adicionales y `storage.py build`, en los dos lados. Se conservan los negativos de instrumentación, límites, reservas, copias, capacidades, trabajo y contenido, los oráculos externos, las variantes y LangArena. Los diez casos de sujeto y las referencias externas se verifican en la evidencia de C. Los tiempos históricos y el piloto permanecen cerrados. Para esta confirmación se usan las siguientes órdenes.

```sh
python3 -B "$T/blockctl.py" prepare "$C" "$P" "$W" "$D"
python3 -B "$T/blockctl.py" status "$D"
```

La preparación copia a `D` los controles de la extracción de D, comprueba toda la evidencia y congela el orden. Revisar `binaries-changed.json`, incluso cuando todos los controles coincidan. El directorio de destino de `prepare` debe ser nuevo. Conservar la máscara de CPU disponible del piloto al invocar cada orden. El programa fija la CPU 3 para la medición y restaura la máscara al cerrar el tramo.

## Orden fijado y coste

[block_plan.py](block_plan.py) coteja las tres huellas publicadas y reconstruye los signos orientados y las fases desde C. Mantiene 140 series de tiempo, 136 de RSS y 68 de almacenamiento. Las cuatro series de LangArena aportan también su RSS. En total son 348 comparaciones. Se conservan los casos y tamaños de V2, incluidas las series indeterminadas. El índice local parte de cero dentro del plan original de cada clase. En el suplemento se conserva el índice del plan original de tiempo.

El [calendario](../../docs/evidencia-migracion/controlador-confirmacion/calendar.tsv) codifica 136 líneas de operaciones y primitivas y su huella es `81a2983a28e287b1ebea4a3d2c70a183940c36eaf3deecc476dd90c6239313cd`. Las capacidades una, dos y cuatro corresponden a 59, 9 y 68 series. Son 20 716 parejas útiles, 11 365 pares de trabajadores de medida y 22 730 parejas de calentamiento, antes de descartes. Las otras 316 parejas de tiempo son programas completos. Se añaden 4 298 parejas de RSS y 1 034 de almacenamiento en procesos propios.

El [control de fases](../../docs/evidencia-migracion/controlador-confirmacion/phases.csv) publica la convolución con pesos enteros, la decisión exacta y los controles Monte Carlo de la primera capacidad admisible. Se reinicia `random.Random(20261231)` por distribución, se agrupan quíntuplas en orden lexicográfico y se reparten las multiplicidades por binomiales condicionales. Las distribuciones idénticas se reutilizan. Los cálculos de V2 siguen en [power.py](power.py) y [design.py](design.py). Las comprobaciones de la planificación usan exclusivamente Python 3.12. La simulación se coteja con la distribución exacta. La decisión de n queda congelada.

Los tramos son contiguos. Se añade la serie siguiente si es de la misma clase y el total previsto con descartes no supera 1 200 s. Una serie que sobrepase por sí sola esa proyección ocupa un tramo completo. El campo `stop` es exclusivo. Ninguna duración estimada es un tope que corte la serie. `seconds` estima el coste sin descartes y `with_discards` aplica la proporción del caso en C. El arranque y cierre de cada par adicional se carga al coste medido en el piloto. Las estimaciones de 24 404 y 28 330 s excluyen las pausas y verificaciones externas. Los reintentos pueden variar al cambiar n.

## Durante una ventana autorizada

La orden ordinaria recorre un tramo. La opción `--segments N` recorre hasta N tramos consecutivos, con la comprobación completa de identidad y prefijos en cada transición. No se indican índices ni se seleccionan series. No compilar, derivar informes, simular ni ejecutar otra campaña en la ventana.

```sh
python3 -B "$T/blockctl.py" run "$C" "$P" "$W" "$D"
```

Para adelantar la pausa, crear `"$D/STOP"` con `touch` desde otra terminal. Se completa la serie en curso y se sella el prefijo. Tras la pausa, retirar únicamente ese archivo y repetir la orden `run` en la siguiente ventana autorizada. La consulta `status` se hace entre tramos. El bloqueo exclusivo del directorio impide dos invocaciones simultáneas sobre el mismo destino. Se respetan siempre los límites de tramo ya fijados. Si se hizo una pausa anticipada, la siguiente invocación empieza por el resto de ese tramo.

[block_run.py](block_run.py) abre los procesos en serie, calibra por lado a 140 ms y cierra los dos trabajadores de calibración. En un bloque de longitud l, la ronda j incluye dos calentamientos desde j = 0 y sigue con l parejas útiles. El primer lado es A si `índice original + intento + parejas útiles previas + j` es par. Las primitivas conservan `loop` e `index`. Una respuesta de exactamente 100 000 000 ns es válida. Por debajo se completa la pareja, se guarda todo el intento, se cierran los procesos y se ajustan solo los lados cortos. Se vuelve al primer bloque, con un máximo de nueve intentos. El tiempo de espera es de 90 s por respuesta o ejecución de almacenamiento y de 300 s por programa LangArena. Las verificaciones y lecturas de contenido quedan fuera de los relojes de Nexo. Cada pico en KiB procede del proceso correspondiente mediante el mismo monitor del piloto.

### Integridad y pausa

- `identity.json` vincula las huellas de C, del manifiesto y de la planificación local con la versión del controlador, binarios, entradas, fuentes de ambas variantes, compiladores, herramientas, opciones y controles funcionales. Incluye plataforma, modelo de procesador, cuota, memoria, máscara disponible, CPU usada y huella del arranque. [blockctl.py](blockctl.py) las vuelve a calcular antes y después del tramo. Un cambio deja constancia en `differences/` y bloquea la combinación. Conservar ambas evidencias para revisión.
- [block_log.py](block_log.py) registra en `attempts.jsonl` la apertura y el cierre de cada tramo, serie e intento, incluida la calibración. La apertura se escribe antes de arrancar procesos. La cadena enlaza número de entrada, evento, instante y SHA‑256 anterior. El cierre de intento incluye la huella de su segmento de respuestas. El cierre de serie incluye la del archivo completo. `head.json` conserva el cursor y la cabeza de la cadena. Al terminar cada tramo, incluso en pausa o fallo, se conserva una copia en `prefixes/`. Este registro es independiente del índice de errores de V2.
- Cada serie válida ocupa un único `records/NNNN.json.gz`, con la posición global NNNN. La traza identifica cada proceso por el identificador único de la serie y el ordinal de apertura. Se registra también el PID del monitor. Se conservan los tiempos de pared y monotónicos, lado, bloque, turno, etapa, repeticiones, nanosegundos, controles y pico al cerrar. Los resultados válidos se comprimen después de cerrar los procesos de esa serie. [block_trace.py](block_trace.py) reconstruye la alternancia, la calibración, los calentamientos, la invalidación y las observaciones. Los máximos de trabajadores de tiempo se mantienen separados de la muestra de RSS.
- Un fallo, tiempo agotado o interrupción controlada conserva la traza parcial en `error-*.json` y en `failures.jsonl`, además de la cadena. Una interrupción por señal se atiende entre operaciones de E/S para poder cerrar los procesos. Se interrumpe el tramo. Revisar el fallo antes de volver a invocar la orden. La serie fallida no adelanta el cursor. El siguiente intento de esa serie vuelve a calibrar y empieza de cero. Nunca se rescata una parte de un intento ni se repite una serie válida.
- Una terminación abrupta que impida cerrar la cadena deja un prefijo incompleto o `current.part`. El verificador lo detecta y detiene la reanudación automática. Conservar el directorio íntegro para resolver el incidente. Las huellas controlan consistencia y pérdidas accidentales. La referencia publicada del corte permite comprobar posteriormente la copia.

## Sellado y decisión fuera de la ventana

Una vez completadas las 344 series, retirar `STOP` si quedó activo. La primera orden sella la traza en `raw-seal.json` antes de calcular los diagnósticos. Regenera los controles de ambas extracciones y reconstruye los resultados desde los registros. El sello final `sha256.json` comprende los originales, la bitácora, los prefijos y las tablas derivadas. La segunda orden verifica una copia sin volver a medir.

```sh
python3 -B "$T/block_review.py" "$C" "$P" "$D" --derive
python3 -B "$T/block_review.py" "$C" "$P" "$D"
```

[block_review.py](block_review.py) publica las tablas de V2 en `derived/`. `windows.csv` da el tramo, inicio y fin en UTC, resultados y discontinuidad en ns. `attempts.csv` informa por intento de inicios de proceso, lotes, vueltas, tiempos internos y duración de pared. `processes.csv` conserva por bloque y lado los dos calentamientos, primer y último puesto útil, cociente, tendencias y pico. `summary.csv`, `independent-rss.csv` y `storage.csv` distinguen vueltas, trabajadores, parejas, medianas, MAD, tasas y máximos. `ratios.csv` y `memory-ratios.csv` conservan intervalos y resultados exactos por orden. `both.csv` mantiene el contraste de V2 entre C y D. Las puertas adicionales del apéndice están en `decisions.json` y `diagnostics.json`. Un indicador aislado de `both.csv` no basta para cerrar la revisión.

### Secuencia fija del análisis

1. Conservar para todas las series los modelos circulares de dos y cuatro rondas, `post_doubt`, los cuatro escenarios y los objetivos de [V2](CONTROLES.md). La mediana de cocientes, la MAD, los extremos por signos y las comparaciones de umbral usan fracciones exactas. Los empates se conservan para las puertas y se excluyen solo del contraste complementario `sign_p`. Únicamente los residuos logarítmicos modelados usan la tolerancia de V2.
2. En los 77 casos agrupados y en sus eventuales suplementos, [block_stats.py](block_stats.py) inicia por caso dos generadores independientes de uso, ambos `numpy.random.Generator(numpy.random.PCG64(20261231))`. Uno sirve al remuestreo y otro a las permutaciones. Cada generador empieza de nuevo por caso. Se recorren 32 lotes consecutivos de 512 réplicas. Dentro de cada lote se recorren los estratos en orden creciente de longitud y luego de fase, AB antes de BA. Los bloques de cada estrato se numeran en orden cronológico. En un estrato con m bloques, `integers(m, size=(512, m), dtype=int32)` elige para cada destino el bloque completo que se copia con reemplazo. Las mismas extracciones producen los cuatro escenarios y la mediana central exacta. Los percentiles ocupan las posiciones 410 y 15 975. Una conclusión distinta del intervalo de signos sobre 1 o 1,05, tanto por arriba como por abajo, activa la señal. Se señalan los estratos de un bloque. No estiman variación propia.
3. Para el modelo nulo se suman ambas colas estrictas. Para los objetivos se usa la dirección prevista. Se marca si el límite inferior de Wilson del nulo bilateral supera 0,05 o el superior de potencia queda por debajo de 0,80 para una dirección exigida. Se indica cuándo las alertas son exclusivamente de potencia. Dentro de cada orden se calculan los tiempos por lado y los cocientes por posición en bloques de capacidad completa. Se marca una separación de medianas de al menos 1,05 entre posiciones o entre órdenes. La posición útil solo se contrasta en bloques de varias parejas.
4. Para permutar se recorren los mismos lotes y estratos, y dentro de cada estrato las posiciones útiles de menor a mayor. En cada posición se replican los m índices cronológicos en 512 filas y se aplica `permuted(..., axis=1)` independientemente en cada fila. Se calculan los retardos uno a cuatro de los residuos logarítmicos centrados por la mediana de su orden y el retardo uno de las medianas por bloque. Cada autocorrelación divide la suma de productos centrados por la suma de cuadrados centrados de la secuencia completa. Se compara el máximo de los cinco valores absolutos. Cuenta la igualdad. Se marca duda si `20 × (1 + recuento) ≤ 16 385`, si hay varianza cero o si no se puede estimar el diagnóstico completo. Las extracciones de una distribución no aportan observaciones independientes entre casos.

### Una única repetición donde corresponda

Tras sellar D, publicar el corte y su lista completa `derived/supplement.json` antes de abrir cualquier repetición. La lista incluye cada caso agrupado con una alerta de V2, una adicional o diagnóstico insuficiente, sin filtrar por dirección. Si está vacía se omiten las órdenes de suplemento. En caso contrario conservar el mismo entorno de D. Preparar y verificar fuera de las ventanas. Ejecutar únicamente `run` en otra ventana reservada, por los tramos ya fijados y con la misma pauta de pausas.

```sh
python3 -B "$T/blockctl.py" prepare "$C" "$P" "$W" "$S" --primary "$D"
python3 -B "$T/blockctl.py" run "$C" "$P" "$W" "$S" --primary "$D"
python3 -B "$T/block_review.py" "$C" "$P" "$S" --primary "$D" --derive
python3 -B "$T/block_review.py" "$C" "$P" "$S" --primary "$D"
```

Cada suplemento conserva n y usa un par de trabajadores nuevos por pareja, con dos calentamientos por proceso. Se aplica una sola vez. Se publican ambas series por separado. Las discrepancias con C o entre D y el suplemento quedan para investigación, incluidos los deterioros pequeños. Los resultados con alertas pendientes, potencia insuficiente o indeterminación conservan alcance descriptivo. El número de trabajadores y de vueltas internas no aumenta el número de observaciones independientes.

Para excluir un deterioro del 5 % se exige extremo superior estrictamente menor que 1,05 después de confirmar y ausencia de dudas pendientes. La ganancia exige mediana ≤ 0,95, extremo superior < 1 y ambos órdenes por debajo de 1 en C, D y el suplemento cuando corresponda. Los indicadores son ayudas a la revisión. Las alternativas de API necesitan su propio piloto y controles contemporáneos. Este corte solo compara compiladores.

## Pruebas sin medir

[check_blocks.py](check_blocks.py) simula los trabajadores y el adaptador, incluidos LangArena, primitivas, almacenamiento, RSS separado y controladores con varias ventanas. Compara pausa y continuidad, inyecta respuestas de 99 999 999 ns en ambos calentamientos y al final, exige conservar los nueve descartes y los fallos de control, interrupción o tiempo agotado. Comprueba las alteraciones de trazas, archivos, identidades, huellas, turnos y procesos. Retira también simultáneamente el error y su índice. Prueba los dos sentidos de las conclusiones, empates, potencia, varianza cero, dependencia inducida y derivación reproducible de un suplemento. La opción `--calendar` reconstruye el manifiesto y comprueba el modelo extremo de dependencia del dictamen B sobre las 136 particiones. Ninguna de estas órdenes inicia las mediciones de D.


### Resultado del control previo de C

En la preparación del instrumento se ejecutaron `power.py`, `check_design.py --simulate`, `check_blocks.py`, la generación con `block_plan.py --emit` y una segunda reconstrucción mediante `check_blocks.py --calendar`. Se usaron Python 3.12.14 y NumPy 2.3.5 en un solo núcleo. La validación V2 rechazó las once alteraciones. La copia del piloto conservó sus huellas y la comprobación de reanudación rechazó la máscara de CPU distinta. No se ejecutaron series de confirmación.

- Se reprodujeron 18 reinicios completos por lote corto y ocho fracasos de serie en ambas fases. Se rechazaron 24 alteraciones por pérdida de archivos de error, del índice o de ambos a la vez y otras ocho reescrituras del error con su índice actualizado.
- La secuencia de controles y turnos fue idéntica con y sin pausa. Se comprobaron tres ventanas simuladas, cinco series del adaptador con entradas y salidas simuladas y dos derivaciones idénticas de una repetición sintética. Las pruebas de dependencia extrema señalaron las 77 particiones agrupadas y ninguna de las otras 59.
- Ambas derivaciones del calendario coincidieron. Hubo 622 comprobaciones de fase, de las que se simularon las 344 de objetivos y 154 de nulo seleccionadas. La menor potencia exacta fue 0,822656, el menor extremo inferior de Wilson fue 0,813494 y la mayor probabilidad bilateral nula exacta fue 0,048978. La huella SHA‑256 del [índice de archivos](../../docs/evidencia-migracion/controlador-confirmacion/sha256.json) es `08c2848ab70ade4fd0041fcb8432f201998998a64d1ff381d6e0af6ed5d2ba98`.

La lista tiene 26 tramos. Los índices 0 a 23 corresponden a tiempo, el 24 a RSS independiente y el 25 a almacenamiento. Tres series completas de LangArena exceden la duración orientativa y ocupan un tramo cada una.

| Tramo desde cero | Serie | Parejas | Proyección con descartes |
|---|---|---:|---:|
| 0 | `nexo/arena.log` | 210 | 2 493,1 s |
| 11 | `general/arena.log` | 26 | 1 388,5 s |
| 12 | `general/arena.template` | 54 | 1 350,1 s |
