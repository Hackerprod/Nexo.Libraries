# Validación de Nexo.UI

## Ajuste de la memoria retenida por los lectores de texto

### Ejecución de C

La base presentó vínculos con la entrada o capacidad sobrante en 485 de 1 527 casos. La candidata corrigió los 485 y mantuvo las altas manuales que comparten un valor íntegro. Las dos series de comparación con AetherUI conservaron todos los bytes. Las ocho confirmaciones de tiempo descartaron un exceso uniforme a la resolución de cada carga. Se detallan más abajo la dispersión, los costes de las copias y los límites de esa conclusión.

[Plan aprobado por B](docs/etapas/10-retencion-texto-plan.md), SHA-256 `7917e31dca4a6f3a6534122e33eeaaef08e6f4bb97614752c31162ad67093c5f`. La base publicada de la etapa 10 fue `9f4922c6aee82333dde27c1e95512641d2f77a2a`. En [el bloqueo](tests/nexo.lock) solo cambió el SHA-256 de `ui`, de `23f692d4cbfc8612532ed0727667b2c1736c3af2ff5d33117c7775616be13555` a `8b888fc1622bd97fa9a4e12977bb0f1b3ac19c325aa7d2031b610e9a48f28f09`.

La primera candidata, paquete `7d2b934e4725c2ea92910bd075c66b9f21878e116495a4d542d28ef7d468650a`, siguió el plan `bf09254c799a9a094337a9b7746fc4bad3cc39c6ab44a1222763e79272fc9515`. En la repetición compilada, `Compile` sobre 256 KiB tardó 1,103 veces el tiempo de materialización y `StripImportant`, 1,030. Las medianas de ambos órdenes superaron uno en las dos series. En directo ocurrió lo mismo con HTML con entidades, con cociente 1,019 en la repetición. Se volvió a A y B con las muestras. La segunda candidata localizó el primer NUL con `IndexOf` en [el selector](selector/parser.n), tras rechazar el exceso de longitud del perfil estricto y antes de construir el índice.

El segundo paquete `dadac9ca9af3926b51a0c38f71fcf2f1c384f567dd43cb59e074d4038fb333e9` siguió el plan `94e598472f8a621fd2d10d6b7b50b091c5b0c2823e7ae25cf19b073a031c1579`. Tras las dos series y el desempate hubo 38 comparaciones sin señal sostenida y cinco pendientes. En `build` quedaron pendientes las tres divisiones válidas y en `run`, los bloques de nombres plegados y de campos de 23 bytes. En `run entities-256k` se midió deterioro con tres de cuatro pérdidas simultáneas por orden. El [plan ratificado](docs/etapas/10-retencion-texto-plan.md#segundo-diagnóstico-y-corrección-acotada) conserva las razones por cada orden y las decisiones de las dos primeras candidatas. Se volvió a A y B antes de modificar la biblioteca y se conservaron las muestras de cada paquete por separado.

La tercera candidata mantiene la búsqueda de NUL y ajusta la búsqueda inicial de entidades HTML, la publicación de `Split` y la lectura de nombres de declaraciones ya validados. Su `tests/nexo.lock` tiene SHA-256 `717a2d51ad9cb8c96f61fb5079d948cdc71966f9968480efd027782b8bb25dc3`.

Nexo 0.9.0 `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` del seguimiento independiente actualizado por coordinación. Ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`. AetherUI `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Originales limpios. Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, GCC y G++ 14.2.0, CMake 3.31.6 y Python 3.12.14, cuota de cuatro CPU y 16 GiB.

```bash
export PATH=/workspace/scratch/target/release:$PATH
export NEXO_REPO=/workspace/Nexo-seguimiento AETHER=/workspace/AetherUI CXX=g++
export TMPDIR="$(mktemp -d /workspace/scratch/texto.XXXXXXXX)"
bash scripts/upstream.sh
git -C "$NEXO_REPO" rev-parse origin/main
nexo version
sha256sum "$(command -v nexo)" docs/etapas/10-retencion-texto-plan.md
(cd tests && nexo lock --check && nexo check && nexo doc ui --json)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check
nexo test --timeout 240 --json
nexo check --costs --json
nexo check --trust --json
bash scripts/check.sh --both
CMAKE_BUILD_PARALLEL_LEVEL=1 bash scripts/check-variable-runtime.sh
git diff --check
git -C ../Nexo status --porcelain
git -C "$AETHER" status --porcelain
```

Coordinación actualizó el clon de seguimiento. Se generó el bloqueo de cada candidata con `(cd tests && nexo lock)` después de comprobar el cambio pendiente. El bloqueo pasó la comprobación en la base y la candidata. El formato final abarcó 61 archivos. Las 30 pruebas internas conservaron sus nombres y pasaron sin errores. El JSON de `nexo doc ui` obtenido en ambos consumidores coincidió al excluir el número de línea. Contiene ocho módulos públicos, 115 funciones, 34 estructuras, 23 constantes y 22 enumeraciones. Se conservaron contratos, firmas, miembros, visibilidad y documentación. La huella SHA-256 del JSON de API normalizado fue `943b0e21d2115169e8807cad8de5740523cbfbc4dd8782b47217130c9b993e6b`.

En [el control de costes](scripts/internal.py), las 95 funciones de DOM y selectores que prometían `no_alloc`, junto con `TokenAt`, `HasVariable`, `Defaults` y `LocalCount`, conservaron `allocates=never`, `certainty=verified`, cero sitios, máximo cero y promesas `no_alloc` y `no_io`. La confianza mantuvo los 17 símbolos de `std.prelude` y `std.arena`, sin enlaces nuevos. Los sitios estáticos de `block.Effective` pasaron de tres a dos y los de `selector.parser.Parse` de cinco a cuatro. En `entities.Read` se pasó de siete a ocho, en `block.Publish` de nueve a doce, en `components.Single` de dos a tres y en `components.Split` de cinco a nueve. En la división, la construcción de una lista de una sola pieza y el crecimiento de la lista de varias piezas son caminos mutuamente excluyentes. Los sitios estáticos cuentan ambas posibilidades. `StripImportant`, `DecodeIdentifier` y `SingleIdentifier` añadieron un sitio cada una. Las rutas sin publicación de texto conservaron sus cuentas.

### Comparación con AetherUI

Se verificaron las ocho huellas completas de `input`, `expected`, `run` y `build` de las dos series de la [etapa 10](#etapa-10--propiedades-personalizadas-y-sustitución-de-var-por-ámbito). [El verificador](scripts/check.sh) exige ahora los valores exactos. Hubo cero discrepancias por modo. El tiempo del consumidor completo incluye arranque y E/S. Se ejecutaban otras comprobaciones en el equipo. Se excluyen sus máximos de `RUSAGE_CHILDREN` para las conclusiones de memoria, por el efecto del lanzador Python explicado más abajo.

| Serie | Filas por modo | `run`, s | `build`, s |
| --- | ---: | ---: | ---: |
| Habitual | 289 133 | 58,407 | 0,652 |
| Ampliada | 1 521 186 | 420,853 | 4,004 |

Por serie se rechazaron 80 alteraciones de filas y las 40, 80 y 171 copias inválidas de las etapas 8, 9 y 10. Los tres lectores rechazaron 19 presupuestos y 13 recetas inválidas cada uno. Pasaron los diez ejemplos del README en ambos modos y los seis rechazos de propiedad y privacidad. La prueba anterior de variables confirmó 12 orígenes liberados y 36 resultados compactos. El [control independiente del motor](scripts/check-variable-runtime.sh) superó los mismos ocho objetivos nativos de la etapa 10. Se enlazaron los 109 objetos de `aether_core` y la auditoría confirmó 14 casos, 28 ámbitos, 21 valores y cinco resultados de backdrop, cuatro distintos.

### Qué sobrevive al propietario

[El consumidor](tests/textmemory.n) genera valores de 0, 1, 22, 23, 24, 25 y 4 096 bytes, incluidos escalares de dos a cuatro bytes. Distingue origen compacto, `Replace`, prefijo, corte interior, sufijo, intervalo completo de `Replace` y cola tras NUL. El relleno mide al menos 1 MiB. Comprueba por separado el argumento, el contenedor tras soltar la entrada, el campo aislado y la liberación final. Incluye altas manuales, sustituciones, nodos rechazados, HTML en sus dos entradas, selectores únicos y listas, bloques directos e inline, máscaras y originales grandes, prioridades, escapes, valores sin cambios y las dos divisiones. [El catálogo independiente](scripts/text_memory.py) exige presencia y unicidad de los casos, sucesión de accesos, longitudes, identidad, capacidad y liberaciones.

Fuera de las huellas diferenciales se comprobaron además 14 entradas de selectores en los cuatro modos. Se compararon los tres que truncan con el prefijo solo, incluidos los descartes. Se probaron el vacío, NUL inicial, final, repetido y tras un escalar de dos bytes, una cola inválida, un NUL fuera del intervalo visible de un corte y las longitudes 65 535, 65 536 y 65 537 con y sin NUL. Se conservaron los niveles 31, 32 y 33.

Se ejecutaron `nexo run --no-hot`, `nexo build --no-hot` y una copia de `nexo build --no-hot --emit-c` con [la sonda](scripts/text_probe.py). La copia se compiló mediante `gcc -std=gnu11 -O2 -fno-strict-aliasing -ffp-contract=off -pthread` y `-lm -ldl`. Cada sustitución de código exigió una única coincidencia. En ambas revisiones las seis salidas completas coincidieron, SHA-256 `58b8444ee0ef97581a29ae7499abf279079856b43a16ff6c950651361c659702`. El intérprete confirmó los mismos bytes y vidas observables. Las capacidades y el límite de 23 bytes corresponden exclusivamente al ejecutable.

| Revisión | Rutas | Casos | Accesos | Liberaciones observadas | Casos con vínculo o exceso de capacidad |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base | 118 | 1 527 | 6 527 | 2 397 | 485 |
| Candidata | 118 | 1 527 | 6 527 | 2 879 | 0 |

La base presentó los 485 defectos previstos. En 419 se observó vínculo y capacidad sobrante, en 48 un vínculo con capacidad ajustada y en 18 exceso de capacidad sin vínculo con la entrada observada, por ejemplo al retener la máscara. Los 1 042 controles restantes pasaron. La sonda identifica los respaldos vivos mediante generaciones. Registra longitud y presencia de búfer, y cuando existe también `used`, `cap` y desplazamiento. La última liberación se observa antes de liberar la memoria. Se cuenta una vez cada respaldo, aunque se consulte por dos vías como ID y anclaje. Un corte estricto breve exige ausencia de búfer, una copia dinámica exige desplazamiento cero e igualdad de longitud, uso y capacidad. Los acumuladores propios de HTML admiten `2 × (n + 1)` bytes por crecimiento y posible supresión del primer LF.

[Los negativos](scripts/text_negative.py) detectaron 13 cambios aislados en copias de la biblioteca. Mantener la fuente de HTML se detectó en 94 casos, usar `Append` para el selector en 25, compartir el prefijo manual truncado en 24, copiar cada alta íntegra en 221, retener un valor de bloque en 143, conservar el nombre de la máscara en 73, mantener una parte intermedia de división en cuatro, la única en 98 y la última en dos. La devolución de texto sin separar en `StripImportant`, `SingleIdentifier` y `DecodeIdentifier` falló en 54, 47 y 46 casos, respectivamente. La pérdida de `OriginalValue` falló al comprobar su presencia y sus bytes. Se rechazaron también la omisión de un caso de 23 bytes, un duplicado, una salida parcial, una liberación desconocida, una entrada sin la reserva grande, un error adicional de la sonda y una fase ausente.

### Reproducir la comparación extensa

La revisión extensa necesita la base de Git y `patch` para reconstruir en copias los paquetes que se devolvieron a A y B. El verificador habitual incluye la comprobación de capacidad de la candidata sin depender del historial. En Linux se usó la CPU lógica 4 para los tiempos. En las pausas de memoria se distribuyeron tres rondas entre las CPU 2, 3 y 4. Cada pareja mantiene la misma CPU y archivos de trabajo separados. En otro equipo se deben elegir CPU permitidas. Se puede omitir `--memory-cpus 2 3 4` para usar una sola.

```bash
export LC_ALL=C
mkdir "$TMPDIR/base"
git archive 9f4922c6aee82333dde27c1e95512641d2f77a2a | tar xf - -C "$TMPDIR/base"
python3 -B scripts/text_memory.py "$TMPDIR/actual"
python3 -B scripts/text_memory.py "$TMPDIR/anterior" --base "$TMPDIR/base"
cmp "$TMPDIR/actual/run.out" "$TMPDIR/anterior/run.out"
python3 -B scripts/text_negative.py "$TMPDIR/actual" "$TMPDIR/negativos"
for phase in prepare counts matrix memory; do
    python3 -B scripts/text_measure.py "$phase" "$TMPDIR/costes" --cpu 4 --memory-cpus 2 3 4 || exit 1
done
python3 -B scripts/text_focus.py prepare "$TMPDIR/costes" "$TMPDIR/diagnostico" --cpu 4
python3 -B scripts/text_paths.py "$TMPDIR/costes" "$TMPDIR/diagnostico" "$TMPDIR/rutas" --cpu 2
python3 -B scripts/text_publication.py "$TMPDIR/costes" "$TMPDIR/diagnostico" "$TMPDIR/publicacion" --cpu 2
python3 -B scripts/test_text_inference.py
# Detener antes las cargas concurrentes y conservar la misma CPU hasta terminar.
python3 -B scripts/text_focus.py timing "$TMPDIR/costes" "$TMPDIR/diagnostico" --cpu 4
for phase in timing repeat; do
    python3 -B scripts/text_measure.py "$phase" "$TMPDIR/costes" --cpu 4 || exit 1
done
python3 -B scripts/text_tiebreak.py "$TMPDIR/costes" --cpu 4
python3 -B scripts/text_confirm.py plan "$TMPDIR/costes" "$TMPDIR/publicacion" "$TMPDIR/confirmacion" --cpu 4
python3 -B scripts/text_confirm.py run "$TMPDIR/costes" "$TMPDIR/publicacion" "$TMPDIR/confirmacion" --cpu 4
python3 -B scripts/text_measure.py summary "$TMPDIR/costes" --cpu 4
```

En la revisión independiente se añade `--also /ruta/a/third/confirm/plan.json` **solo** a la orden `text_confirm.py plan`. Así se incluyen todas las comparaciones que C debía confirmar y las que exijan las nuevas ternas. Se sortean nuevas secuencias en un directorio vacío. Para volver a leer los registros ya tomados, `text_confirm.py summary` usa los mismos directorios sin volver a medir.

[El controlador](tests/textmeasure.n), con SHA-256 `9851c2423c34377246b0feef19f1d7c4f4f5a178f91ad7635274385fc8b8dcb1`, usa [188 cargas](scripts/text_loads.py) y 116 ficheros generados una vez. El SHA-256 del manifiesto `inputs.sha256` es `9e52cfc82488521e91b22220fee551cce6e2e77f2a42487b594594c090cf969a` y el de `jobs.json` es `29372e6bc6f89e2435c5bd1e2665b66db40e925ad7fcce1e9e7f979b909b3b19`. [El lanzador](scripts/text_measure.py) extrae la base y copia la biblioteca candidata en directorios separados. Verifica los bloqueos y las huellas de los ficheros entre fases. Usa un binario normal y otro instrumentado por revisión. El control de materialización toma la base y añade copias de los campos finales susceptibles de compartir en el ejecutable. Los nombres ya decodificados o plegados conservan su escritura original. En directo se elige la referencia según las copias que ya hacía la base. Si la base ya desprendía el texto mediante `Append` de un corte estricto, se conserva ese camino. En el bloque con NUL la base copiaba además los 26 bytes del prefijo temporal.

Los registros `*.jsonl` conservan todas las muestras, incluidas las de calentamiento. [Las tablas derivadas](scripts/text_summary.py) separan los datos por proceso, carga, byte de entrada y campo. Se valida la cantidad de campos y se compara el total de bytes y la huella ordenada de los valores con la base. Cada repetición dentro de una tanda compara además su lista íntegra con la primera, fuera del intervalo de análisis.

### Reservas y capacidad útil

[Los contadores](scripts/text_counts.py) miden altas, bajas, capacidad solicitada, bytes escritos, capacidad viva y máximo simultáneo de `nx_strbuf` en preparación, lectura, descarte de entradas y descarte de resultados. No incluyen cabeceras. Los valores cortos se contabilizan aparte. Un cambio de capacidad por `realloc` se registra como baja y alta sin atribuir movimiento físico de bytes. No se añadieron listas ni índices de producción. En `Split` se visita la lista desde la primera pieza larga si la hay. Esta pasada ocurre solo tras validar el último componente. La última pieza se separa al añadirla. En las 188 cargas se verificó el balance al finalizar y la correspondencia de la escritura dinámica con las copias del control, descontando los 26 bytes temporales del caso de NUL.

| Carga compilada | Bytes retenidos por la base | Bytes retenidos por la candidata |
| --- | ---: | ---: |
| Cuatro valores de 24 bytes con `Replace` y cola de 4 MiB, conservados por HTML, selector o identificador | 16 777 312 | 96 |
| Cuatro valores de 24 bytes de un corte sobre la misma forma de entrada, conservados por `DecodeIdentifier` | 33 554 624 | 96 |
| Cuatro bloques de nombre y valor de 24 bytes, `Replace` y cola de 4 MiB | 16 777 412 | 192 |
| Cuatro bloques iguales por corte, incluido `Inline` manual | 33 554 824 | 192 |
| Solo el valor de 24 bytes vecino de otro de 1 MiB | 1 048 605 | 24 |
| Solo el valor de 1 MiB del mismo bloque | 1 048 605 | 1 048 576 |
| 32 altas del mismo valor manual compacto de 1 MiB | 1 048 576 | 1 048 576 |
| 32 lecturas HTML independientes de ese mismo texto | 1 048 576 | 33 554 432 |

Al pasar de 1 a 2 y 4 MiB de cola se mantuvo la misma capacidad final para resultados iguales de los lectores. Conservar la entrada o darla íntegra al mutador manual mantuvo su respaldo. La copia exacta conservó 96 bytes en los dos orígenes de cuatro valores y `Append` solo se desprendió del corte estricto. En 4 096 declaraciones de nombres y valores de 24 bytes se escribieron 196 608 bytes de resultado. Con comentarios se añadieron los 221 184 de la máscara una vez. La división de 4 096 piezas de 24 bytes escribió 98 304 bytes. A 23 bytes no hubo almacenamiento dinámico de los campos. En la división inválida al final tampoco se copiaron piezas largas. El texto HTML normalizado de 1 048 575 bytes retuvo 2 097 150 y el texto decodificado de 1 048 572 bytes retuvo 2 097 142, iguales a la base.

En bloques y divisiones los intervalos de cada campo son disjuntos. Una alternativa original se conserva solo si es necesaria. La copia adicional cuesta `O(K + Z)` para K resultados con Z bytes. La lectura de bloques mantiene trabajo amortizado `O(N + K + Z)`, espacio total `O(N + D + K + Z)` y retención `O(K + Z)`, con N bytes efectivos y profundidad D. En directo una porción larga puede copiarse al cortarla y otra vez al publicarla. Se evita cortar el intervalo íntegro antes de copiar. En HTML se conserva el crecimiento geométrico de las transformaciones y en el selector único se copia la fuente efectiva una sola vez tras tener éxito. Conservar una referencia a un paso conserva toda la compilación. Conservar solo uno de sus textos mantiene el almacenamiento del propio texto.

Al duplicar dos veces las cargas se observó este crecimiento en el ejecutable. El pico incluye entrada, resultados y temporales de texto simultáneos dentro de la lectura. La columna final corresponde al momento en que ya se soltaron la entrada y los contenedores. Todas las cantidades son bytes de capacidad útil de texto dinámico, excepto la escritura, que cuenta los bytes depositados incluso al crecer un acumulador.

| Carga y tamaños | Escritura | Pico de capacidad | Capacidad final |
| --- | ---: | ---: | ---: |
| Bloques con 1 024, 2 048 y 4 096 declaraciones de campos de 24 bytes y comentario | 104 448 / 208 896 / 417 792 | 159 744 / 319 488 / 638 976 | 49 152 / 98 304 / 196 608 |
| División de 1 024, 2 048 y 4 096 partes de 24 bytes | 24 576 / 49 152 / 98 304 | 50 175 / 100 351 / 200 703 | 24 576 / 49 152 / 98 304 |
| Misma división con error al final | 0 / 0 / 0 | 25 602 / 51 202 / 102 402 | 0 / 0 / 0 |
| Texto HTML literal o selector único de 256, 512 y 1 024 KiB | 262 144 / 524 288 / 1 048 576 | 524 288 / 1 048 576 / 2 097 152 | 262 144 / 524 288 / 1 048 576 |
| Lista con la misma entrada que el selector | 0 / 0 / 0 | 262 144 / 524 288 / 1 048 576 | 0 / 0 / 0 |
| 8, 16 y 32 lecturas del mismo HTML de 1 MiB | 8 388 608 / 16 777 216 / 33 554 432 | 9 437 184 / 17 825 792 / 34 603 008 | 8 388 608 / 16 777 216 / 33 554 432 |

### Memoria del proceso

Se fijaron `MALLOC_MMAP_THRESHOLD_=4096`, `MALLOC_TRIM_THRESHOLD_=8192` y `MALLOC_ARENA_MAX=1`. Por modo se ejecutaron tres parejas de procesos nuevos para cada una de 98 cargas. Se observó `/proc/PID/status` en cinco pausas por proceso, 5 880 instantáneas en total. Estas corresponden al estado inicial, la preparación de la entrada, la convivencia de entrada y resultados, solo los resultados y la liberación final. Las tablas de memoria incluyen el control de solo preparación. Las cifras de los procesos dependen del asignador, las páginas tocadas y las reservas que el proceso mantiene para reutilizarlas. Para probar la liberación de cada respaldo se usa el seguimiento de generaciones en una copia del C emitido. [#44](https://github.com/Hackerprod/Nexo/issues/44) solicita poder consultar de forma opcional la capacidad, la identidad del almacenamiento compartido y la última liberación desde las herramientas de Nexo. Estas medidas permiten distinguir los textos vivos de las páginas del asignador.

Los picos del proceso de la primera candidata y sus controles están contaminados por la memoria que heredó el hijo de Python antes de `exec`. Se conservan los registros antiguos por separado. Los tiempos, las pausas y las capacidades no dependen de ese pico. En la nueva comparación, [el lanzador mínimo](tests/textmeasure.cpp) crea al consumidor después de su propio `exec`. Envía el PID por un descriptor separado de la entrada y las salidas de prueba. Espera a ese mismo hijo con `wait4` y registra su estado, tiempo de pared monótono, CPU y máximo residente en KiB. [El controlador](scripts/text_process.py) verifica ambos estados y usa ese PID para las dos lecturas de `/proc`.

Al ejecutar `/bin/true` sin y con 64 MiB adicionales en el controlador, tocando cada página, el máximo directo desde Python pasó de 18 048 a 83 292 KiB. El salto fue de 65 244 KiB. Desde el lanzador fue de 384 KiB en ambos casos. No se resta ese suelo de las muestras. La huella de las herramientas se calcula por tramos para evitar que el propio controlador retenga otra copia completa de Nexo.

En los 588 procesos compilados el tramo de `NX_SLAB_SPAN` de 64 GiB ya era visible en la primera pausa como reserva sin acceso en `/proc/PID/maps`. No apareció durante la medición ni se detectó en los 588 procesos directos. No se carga a los textos. La reserva virtual de la pila compilada es de 256 MiB. Se conservan los valores iniciales y las cinco pausas de cada proceso. Las matrices de una lectura por caso y los ensayos con pausas compartieron cuota de CPU con otras comprobaciones. Se registraron períodos limitados en ellos. Solo se usan las series aisladas para tomar decisiones de tiempo.

La tabla muestra medianas de diferencias en KiB respecto al inicio de cada proceso. Cada celda da `VmData / VmSize / VmRSS`. En las reducciones y cortes, la cola mide 4 MiB por origen. El momento de observación principal conserva solo las salidas. La última columna corresponde a la candidata tras liberarlas.

| Modo y salidas | Base | Candidata | Tras liberar |
| --- | ---: | ---: | ---: |
| `build`, solo preparar cuatro reducciones | 132 / 132 / 88 | 0 / 0 / 84 | 0 / 0 / 84 |
| `build`, guardar las cuatro reducciones | 16 400 / 16 400 / 100 | 16 400 / 16 400 / 104 | 0 / 0 / 88 |
| `build`, cuatro reducciones de 24 bytes en html | 16 400 / 16 400 / 176 | 0 / 0 / 100 | 0 / 0 / 100 |
| `build`, cuatro identificadores de 24 bytes por corte | 32 784 / 32 784 / 16 484 | 0 / 0 / 84 | 0 / 0 / 84 |
| `build`, cuatro bloques inline por corte | 32 784 / 32 784 / 16 520 | 0 / 0 / 120 | 0 / 0 / 120 |
| `build`, valor de 24 bytes vecino de 1 mib | 1 028 / 1 028 / 1 120 | 0 / 0 / 92 | 0 / 0 / 92 |
| `build`, 4 096 declaraciones de 24 bytes por campo y comentario | 416 / 416 / 576 | 1 220 / 196 / 744 | 1 024 / 0 / 548 |
| `build`, 32 altas manuales de 1 mib | 1 028 / 1 028 / 1 136 | 1 028 / 1 028 / 1 136 | 0 / 0 / 108 |
| `build`, 32 lecturas html de 1 mib | 1 028 / 1 028 / 1 132 | 32 896 / 32 896 / 33 068 | 0 / 0 / 172 |
| `run`, solo preparar cuatro reducciones | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, guardar las cuatro reducciones | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, cuatro reducciones de 24 bytes en html | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, cuatro identificadores de 24 bytes por corte | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, cuatro bloques inline por corte | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, valor de 24 bytes vecino de 1 mib | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, 4 096 declaraciones de 24 bytes por campo y comentario | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `run`, 32 altas manuales de 1 mib | 1 028 / 1 028 / 1 028 | 1 028 / 1 028 / 1 028 | 0 / 0 / 0 |
| `run`, 32 lecturas html de 1 mib | 32 896 / 32 896 / 32 896 | 32 896 / 32 896 / 32 896 | 0 / 0 / 0 |

El coste depende de qué valores se guardan. Con 32 altas manuales de la misma cadena de 1 MiB se mantuvo un solo respaldo. El pico mediano de la candidata fue de 2 084 KiB en compilado y 32 824 KiB en directo. Al conservar 32 lecturas HTML independientes subió a 35 016 y 64 184 KiB. El ejecutable de la base compartía en esas lecturas y el intérprete ya copiaba. Una reducción grande por `Replace` puede dejar muchas páginas sin tocar. Tras un corte de una fuente escrita antes de recortarla, el ahorro se aprecia también en `VmRSS`. En directo, ni siquiera el control de conservar cuatro entradas reducidas mostró un cambio apreciable en la pausa de preparación.

Hay un coste de asignación adicional al conservar campos separados. En `build block-4096-24-comment`, la base mantuvo una máscara de 221 184 bytes y la candidata 8 192 respaldos de 24 bytes, 196 608 bytes útiles. El pico mediano del proceso pasó de 2 128 a 2 384 KiB. El límite inferior de la zona sin acceso de `/proc/PID/maps` avanzó 1 024 KiB durante la lectura en los tres procesos de la candidata y mantuvo esa posición al liberar los textos. En la base siguió en su posición inicial. En `rt/nx_core.h:450–467,528–535`, `nx_slab_take` habilita al menos 1 MiB cuando se agota la porción disponible. Esto explica el MiB adicional de `VmData` tras la liberación sin crecimiento virtual neto de `VmSize`. La traza de los respaldos confirmó las 8 192 liberaciones y cero bytes de texto vivos al terminar.

### Dónde cambia el trabajo

[El diagnóstico de lectura](scripts/text_focus.py) reconstruye en copias la segunda candidata con [un parche de pruebas](scripts/text_second.patch) y después la primera deshaciendo solo la búsqueda de NUL. Exige las cuatro huellas de paquete. [El mismo programa](tests/textfocus.n) ejecuta 18 cargas en la base y las tres candidatas. Cronometra el análisis y consulta el resultado después. Se obtienen trazas del C emitido por separado del ejecutable que se cronometra.

En el selector se llama a `IndexOf` una vez después del control estricto de 65 536 bytes. En `Compile` y `CompileList` el índice recibe 262 144 bytes con el comentario grande y un byte con `p`, tanto sin cola como con NUL y colas de 1, 2 y 4 MiB. La lista omite la publicación de fuente. En el diagnóstico, las cuatro versiones hicieron dos calentamientos y se midieron 12 rondas en compilado y cuatro en directo. En cada ronda se hicieron 32 768 análisis compilados o 256 directos para el selector corto y las colas, y 32 o uno, respectivamente, para el comentario grande. Esta tabla compara la tercera candidata con la primera mediante la mediana de cocientes emparejados.

| Selector | `Compile` en `build` | Lista en `build` | `Compile` en `run` | Lista en `run` |
| --- | ---: | ---: | ---: | ---: |
| Comentario de 256 KiB | 0,801 | 0,808 | 0,693 | 0,750 |
| Un tipo de un byte | 0,988 | 0,958 | 1,065 | 0,946 |
| Un tipo, NUL y cola de 1 MiB | 1,024 | 0,950 | 0,906 | 0,949 |
| Un tipo, NUL y cola de 2 MiB | 1,005 | 1,011 | 1,063 | 1,049 |
| Un tipo, NUL y cola de 4 MiB | 0,976 | 1,037 | 1,352 | 0,850 |

En `run source-nul-4`, la primera ronda dio 48,245 ms en la tercera candidata y 7,365 ms en la base. Las demás rondas de la candidata dieron 5,291, 8,311 y 4,831 ms. Se conservaron todas. Frente a la base las medianas por orden fueron 0,864 y 4,105, con solo dos cocientes por orden. Para determinar qué parte de la entrada llega al índice se usan las trazas del argumento, que coinciden en las cuatro versiones.

Con el identificador de 256 KiB se contaron tres entradas a `ReadName_Free`, una por `TokenAt`, `StripImportant` y `Split` sin delimitador. La primera consulta solo devuelve metadatos. En la base compilada, cada operación textual comparte la entrada. La candidata y el control que materializa escriben 262 144 bytes en una reserva por operación. En la repetición completa, el cociente de `StripImportant` fue 1,079 frente a la base y 0,989 frente al control. En `Split` fue 1,136 y 0,961, respectivamente. En las 18 cargas de diagnóstico, la base cortó cuatro veces un intervalo completo de 256 KiB. Corresponden al selector único, la prioridad, la división sin delimitador y el HTML literal. Las tres candidatas sustituyeron esos cortes por concatenaciones con literal izquierdo vacío. Se mantuvieron los cortes parciales del texto normalizado y del texto con entidad.

Tras la segunda candidata se preparó otra sonda con 23 entradas. Se compararon los bytes, la cantidad de campos y la huella de la base, la base con materialización y la segunda candidata en los dos modos y en C instrumentado. Se verificaron los saldos de referencias de las 69 trazas y de las 564 del consumidor original. El [diagnóstico de la publicación](docs/etapas/10-retencion-texto-plan.md#diagnóstico-de-la-publicación) recoge las tres huellas y los recuentos originales. La corrección se probó de forma progresiva con esas 23 entradas en copias independientes. Se aisló primero la búsqueda de ampersand, después la pieza única, después el índice de la primera larga y por último la lectura del nombre ya validado. Guardar el token en otra variable local añadía 1 024 adquisiciones y bajas en la carga con escapes. Al pasarlo como `view` al auxiliar privado se evitó ese trabajo.

[El contraste por ruta](scripts/text_paths.py) contiene 250 casos. Se ejecutó en la base, la segunda candidata y la tercera, en directo, compilado y C instrumentado. Se usaron [el mismo consumidor](tests/textpaths.n) y los mismos ficheros con los bytes esperados. El SHA-256 de `cases.txt` es `65ba06acedf66cd16a4d1de94a9df2121f64cbe37989edce3af7c1f3ae586f92`. Se conservaron bytes, orden, presencia, metadatos y límites de los tokens. La tercera candidata mantuvo las escrituras de texto dinámico de la segunda en los 250 casos. [Otra comparación](scripts/text_publication.py) examinó las seis cargas heredadas y el error tardío, también con el control de materialización. Se validaron los 84 resultados. La comprobación inicial esperaba por error una sustitución en la lista de una pieza de la segunda candidata. Esa versión añadía directamente la cadena preparada. Se corrigió el recuento del control antes del cronometraje y se conservó la salida inicial.

- En HTML, `entities-256k` produjo 262 140 bytes. Pasó de 786 458 a 524 320 llamadas a `ByteAt`. Una búsqueda de `&` reemplazó el recorrido inicial de 262 138 bytes. Se mantuvieron los cortes de 262 138 y un byte y las escrituras de 524 278 bytes en los acumuladores. En el diagnóstico de lectura el cociente frente a la segunda candidata fue 0,670 en compilado y 0,700 en directo. Se contrastaron también texto literal, normalización, referencias densas o dañadas y texto crudo. Solo se busca al principio del texto íntegro con decodificación. Con NUL tras 24 bytes y una cola de hasta 4 MiB no se buscó en el intervalo parcial. Con CRLF antes del NUL se buscó solo en los 25 bytes de texto ya normalizado.
- En los nombres, `Single` exige primero un identificador y el fin significativo. El lector léxico ya ha ejecutado `HasIdent` y consumido el nombre con `NextCode`. Se busca una barra inversa en el intervalo exacto validado. Si la hay se conserva la decodificación, también cuando `EscapeTail` falta. La ruta de `DecodeIdentifier` libre sigue haciendo todas las comprobaciones. En `folded` y `block-1024-23` se sustituyeron 1 024 relecturas por 1 024 búsquedas. Se evitaron 25 600 y 24 576 llamadas a `ByteAt`, respectivamente. El bloque plegado escribió 24 576 bytes en texto dinámico y el de campos breves, cero. Se verificaron también mayúsculas finales, nombres personalizados, escapes y sus terminadores, comentarios y NUL, con lecturas de tokens, identificadores, bloques e inline.
- En `Split` de una pieza, la tercera candidata construye una lista literal y el control sustituye la entrada de su lista. El control conserva un corte completo, una adquisición y una baja al sustituir el campo. Se declara esta diferencia al interpretar el coste. En 1 024 piezas de 23 bytes se añadió una comprobación de la anchura al encontrar el delimitador mientras no se haya visto una pieza larga. Se suprimió la segunda pasada sobre la lista. Las llamadas a `Long` bajaron de 1 024 a una para la última pieza. En 1 024 piezas de 24 bytes la candidata y el control escribieron 24 576 bytes en 1 024 reservas. La candidata sustituyó 1 023 piezas y añadió la última ya separada. En el error tardío no se hicieron concatenaciones de salida. Las listas de 1 024 piezas crecieron nueve veces. [La sonda](scripts/text_work.py) incluye los sitios de crecimiento que se integran en los bucles. No hubo duplicación de la lista al consumir la opción por movimiento.

### Tiempos de lectura y contraste por orden

Se fijaron 22 cargas en los dos modos. El tiempo de lectura suma intervalos de `std.time.Ticks`. Se midió aparte la preparación, incluida la construcción de las colas. Incluye el análisis, la extracción de resultados y el descarte de los contenedores locales. Las comprobaciones de igualdad y el descarte explícito de las listas devueltas quedan fuera. La pared y la CPU del proceso incluyen arranque, preparación, comprobaciones, liberación y E/S. Cada variante recibió dos calentamientos. Se alternaron los órdenes base, materialización, candidata y candidata, materialización, base. Se midieron primero 12 parejas en compilado y cuatro en directo y después 24 y ocho, duplicando las lecturas por tanda. Durante la repetición compilada, una consulta de los registros de memoria con `grep` en la CPU 2 duró 9,3 s. Se mantuvieron todas las muestras de la CPU 4. Las dos CPU corresponden a núcleos distintos. Los ensayos de memoria y otras compilaciones estaban detenidos.

En compilado se compara con la base salvo en las filas con †, donde el control de materialización es la referencia R. En directo la referencia es la base salvo en `split-1024-24`, que añade una copia por cada parte larga. En los demás casos en directo se retiraron cortes completos que ya copiaban o se conservaron las escrituras anteriores. Las tablas en `timing-*.summary.json` y `repeat-*.summary.json` mantienen los cocientes frente a ambas variantes en las dos series.

[El desempate](scripts/text_tiebreak.py) se fijó para las 22 cargas en ambos modos antes de lanzarlo. Cada carga se ejecutó aislada una sola vez con las tandas de la repetición, dos calentamientos y 24 u ocho ternas de procesos nuevos. Se alternaron R′, R, C y C, R, R′, con dos ejecuciones idénticas de la referencia y una de la candidata. Se compararon los tiempos enteros sin redondear. En los dos modos el control de referencias cruzadas del plan quedó pendiente como exigía la prueba, con tres pérdidas frente a cada referencia y solo dos simultáneas por cada cuatro ternas del mismo orden.

La tabla da las medianas de los cocientes por pareja. C/B compara la candidata con la base en la segunda serie. C/R da la serie inicial y la repetición. Las dos columnas finales cuentan las ternas en que C tardó más que ambas referencias, con C primero y con C último. Hay 12 observaciones por orden en compilado y cuatro en directo. Las tablas `tiebreak-*.csv` conservan por carga y orden los cuartiles y los recuentos por encima, por debajo e iguales a uno para C/R, C/R′, R′/R y C/máx(R, R′).

| Receta | C/B `build` | C/R `build` | C/B `run` | C/R `run` | Pérdidas `build` | Pérdidas `run` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `documents` | 0,997 | 0,972 / 0,997 | 0,977 | 1,136 / 0,977 | 4 / 4 | 1 / 3 |
| `registration` | 0,952 | 0,970 / 0,952 | 1,095 | 1,131 / 1,095 | 5 / 4 | 1 / 1 |
| `inline` | 1,012 | 0,976 / 1,012 | 0,969 | 1,052 / 0,969 | 3 / 3 | 0 / 0 |
| `markup` | 1,057 | 0,983 / 1,057 | 1,018 | 1,052 / 1,018 | 3 / 5 | 3 / 2 |
| `edit` | 1,015 | 0,962 / 1,015 | 0,586 | 0,651 / 0,586 | 2 / 0 | 0 / 0 |
| `queries` | 1,045 | 1,011 / 1,045 | 1,101 | 0,944 / 1,101 | 5 / 4 | 1 / 2 |
| `folded` | 0,845 | 0,875 / 0,845 | 0,853 | 0,967 / 0,853 | 4 / 0 | 1 / 1 |
| `escaped` | 0,970 | 0,969 / 0,970 | 1,086 | 1,031 / 1,086 | 1 / 3 | 1 / 0 |
| `block-1024-23` | 1,006 | 0,952 / 1,006 | 0,964 | 0,924 / 0,964 | 2 / 3 | 1 / 1 |
| `split-1024-23` | 1,007 | 1,099 / 1,007 | 0,989 | 1,100 / 0,989 | 3 / 4 | 2 / 0 |
| `block-1024-24` † | 0,940 | 0,898 / 0,906 | 0,900 | 1,116 / 0,900 | 3 / 2 | 2 / 0 |
| `split-1024-24` † | 1,164 | 1,071 / 1,025 | 1,024 | 1,067 / 1,052 | 11 / 9 | 1 / 2 |
| `late-1024-24` | 0,945 | 0,955 / 0,945 | 0,953 | 1,043 / 0,953 | 3 / 5 | 1 / 1 |
| `html-256k` † | 0,842 | 0,644 / 0,711 | 0,732 | 0,892 / 0,732 | 0 / 0 | 0 / 0 |
| `normalized-256k` | 0,765 | 0,648 / 0,765 | 0,705 | 0,738 / 0,705 | 0 / 1 | 0 / 0 |
| `entities-256k` | 0,780 | 0,717 / 0,780 | 0,730 | 0,912 / 0,730 | 0 / 0 | 0 / 1 |
| `strip-256k` † | 1,079 | 0,979 / 0,989 | 0,981 | 1,170 / 0,981 | 4 / 3 | 0 / 0 |
| `split-256k` † | 1,136 | 0,999 / 0,961 | 0,987 | 1,114 / 0,987 | 3 / 4 | 2 / 0 |
| `source-256k` † | 0,887 | 0,830 / 0,836 | 0,710 | 0,920 / 0,710 | 1 / 0 | 0 / 0 |
| `list-256k` | 0,786 | 0,777 / 0,786 | 0,740 | 0,781 / 0,740 | 0 / 1 | 0 / 0 |
| `value-256k` † | 1,085 | 1,020 / 1,001 | 1,012 | 1,047 / 1,012 | 3 / 4 | 1 / 1 |
| `name-256k` † | 0,871 | 0,880 / 0,815 | 0,787 | 0,880 / 0,787 | 1 / 0 | 0 / 0 |

Medianas de proceso en la repetición completa, excluidos los calentamientos. La pared y la CPU de la tanda abarcan las 22 cargas. La decisión se toma por carga.

| Modo | Variante | Procesos | Pared, s | CPU, s | Pico, KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| `build` | Base | 24 | 1,717 | 1,700 | 3 720 |
| `build` | Materialización | 24 | 1,865 | 1,837 | 4 072 |
| `build` | Candidata | 24 | 1,680 | 1,667 | 4 332 |
| `run` | Base | 8 | 10,250 | 10,217 | 36 162 |
| `run` | Materialización | 8 | 10,064 | 10,005 | 36 164 |
| `run` | Candidata | 8 | 9,424 | 9,338 | 36 362 |

Solo `split-1024-24` superó la unidad en ambos órdenes de las dos series respecto a la referencia elegida. Ocurrió tanto en `build` como en `run`. En el ejecutable, el control copia cada pieza directamente desde la primera lista a la segunda. La candidata separa antes las piezas para que el lector entregue una lista propia y al extraerlas adquiere 1 024 referencias más. En ambos casos se escriben 24 576 bytes en texto dinámico. El consumidor que mide la publicación permite comparar el resultado del lector sin atribuirle el traslado de todos esos valores a otra lista.

En directo, `strip-256k` pasó de 1,170 a 0,981 y `split-256k` de 1,114 a 0,987. Según qué versión comenzara, las medianas en la repetición fueron 1,033 y 0,971 para la primera carga y 0,932 y 1,041 para la segunda. En `value-256k` se pasó de 1,047 a 1,012, con 0,962 y 1,025 por orden. En las ternas de estas tres cargas se observaron cero, dos y dos pérdidas simultáneas, respectivamente, de ocho posibles en cada una.

Se verificaron los 2 376 procesos de las ternas, incluidos los calentamientos. Las 528 filas del resumen dieron 41 comparaciones sin señal sostenida, dos pendientes y una con deterioro en este paso. La tabla conserva las tres alertas y las medianas de C/R y C/R′ en cada orden.

| Modo y carga | C primero | C último | Pérdidas simultáneas | Decisión de las ternas |
| --- | ---: | ---: | ---: | --- |
| `build split-1024-24` | 1,146 / 1,102 | 1,049 / 1,079 | 11 + 9 = 20/24 | deterioro |
| `build late-1024-24` | 1,003 / 1,004 | 1,024 / 1,010 | 3 + 5 = 8/24 | pendiente |
| `run markup` | 1,216 / 1,253 | 1,044 / 0,983 | 3 + 2 = 5/8 | pendiente |

### Confirmación de ocho comparaciones

Antes de confirmar se congeló `third/confirm/plan.json` con SHA-256 `20d86b029a50ebf902bc5d1f5e4041e0bf313fa98c476dbe37f2e88caed60cf9`. La familia reunió las seis comparaciones heredadas, incluida `build split-1024-24`, y dos nuevas. Se añadió en compilado el error al final de la lista de 1 024 piezas de 24 bytes y en directo la lectura de estilos desde HTML.

[El consumidor de publicación](tests/textpublication.n) mide desde la llamada a `Split` hasta tener la lista definitiva. Consume la opción con `(move result).Or([])`. En `build` la pieza única se separa en la misma lista de la base, aun si es corta o vacía. En `run` el corte completo ya la copia. Con varias piezas el control separa únicamente los cortes estrictos mayores de 23 bytes. Se verificaron las dos marcas de tiempo en el C emitido y la ausencia de clonación de la lista. En `run folded`, `run block-1024-23` y `run entities-256k` se mide hasta disponer del bloque o del documento. Se conserva la primera publicación durante las repeticiones. Preparación, extracción, validación y liberación se registran aparte. Antes del cronometraje se verifica cada opción, además del número de campos, los bytes y los metadatos. En las demás cargas se conserva la operación completa con la referencia ya fijada.

El [control del contraste](scripts/test_text_inference.py) verificó el ejemplo cruzado de las ternas, las calibraciones, los empates, la inversión de los puestos, las familias de 6 y 44 comparaciones, 930 distribuciones y 168 comprobaciones por escala. Rechazó 13 registros alterados y dejó pendiente el control con cuota limitada.

En [la confirmación](scripts/text_confirm.py), por comparación se hicieron dos verificaciones aisladas antes de medir. Se usaron después 164 procesos nuevos en una sola CPU, con dos calentamientos de la referencia, 16 parejas de referencia contra sí misma, dos calentamientos de la candidata y 32 bloques de cuatro procesos. La mediana de los 16 cocientes entre el mayor y el menor tiempo de la misma referencia fijó `h` antes de calentar C. El sorteo guardó 16 órdenes con dos C en los extremos y 16 con dos C en el interior. Las dos ejecuciones restantes de cada bloque usan la referencia. El cociente C/R mostrado es la raíz del cociente `q` entre los productos de tiempos de ambas variantes. Los cocientes se presentan redondeados. Las medianas de `q` y ambas colas inclusivas se compararon como fracciones exactas.

Los numeradores de las dos colas tienen denominador común 601 080 390. [El cálculo](scripts/text_inference.py) agrupa los órdenes por el número de signos de cada tipo. Se contrastó por separado acumulando frecuencias de puntuación al asignar cada posición a los extremos o al interior. En `result.json` se conservan los cuartiles por orden, los signos, los empates y las dos colas de las dos escalas. En los archivos `*-aa.json` se guardan la calibración y su dispersión antes de medir la candidata.

| Modo y carga | h de A/A | Mediana C/R | Extremos / interior | p₊(1), numerador | p₋(h), numerador | Estado |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `build late-1024-24` | 1,1365 | 1,0192 | 1,0348 / 1,0043 | 300 540 195 | 2 057 | sin exceso |
| `build split-1024-23` | 1,0766 | 1,0066 | 1,0169 / 1,0066 | 217 721 745 | 22 720 081 | sin exceso |
| `build split-1024-24` | 1,1449 | 1,0307 | 1,0307 / 1,0188 | 142 019 547 | 51 357 | sin exceso |
| `build split-256k` | 1,1022 | 1,0134 | 0,9927 / 1,0134 | 217 108 275 | 73 457 | sin exceso |
| `run block-1024-23` | 1,0795 | 0,9469 | 0,9528 / 0,9389 | 600 122 049 | 1 | sin exceso |
| `run entities-256k` | 1,0412 | 0,7171 | 0,7056 / 0,7307 | 601 080 390 | 1 | sin exceso |
| `run folded` | 1,1376 | 0,9038 | 0,8924 / 0,9395 | 601 080 237 | 1 | sin exceso |
| `run markup` | 1,0842 | 0,9710 | 0,9710 / 0,9697 | 578 360 309 | 257 | sin exceso |

La tabla siguiente resume las 16 parejas A/A sin invertirlas, las 32 razones de tiempos por bloque y la variación entre las dos referencias de cada bloque. La última columna da las medianas del cociente entre la segunda y la primera referencia en los bloques 1–16 y 17–32. Los signos corresponden a la comparación con uno.

| Modo y carga | A/A, Q1–Q3 de b/a | Razón por bloque, Q1–Q3 | Por encima / igual / por debajo de 1 | R₂/R₁, primera / segunda mitad |
| --- | ---: | ---: | ---: | ---: |
| `build late-1024-24` | 0,945–1,179 | 0,958–1,084 | 17 / 0 / 15 | 1,035 / 1,004 |
| `build split-1024-23` | 0,929–1,074 | 0,940–1,088 | 18 / 0 / 14 | 0,975 / 1,011 |
| `build split-1024-24` | 0,969–1,171 | 0,934–1,081 | 19 / 0 / 13 | 1,020 / 1,038 |
| `build split-256k` | 0,871–1,060 | 0,950–1,065 | 18 / 0 / 14 | 0,969 / 0,983 |
| `run block-1024-23` | 0,951–1,106 | 0,908–1,023 | 9 / 0 / 23 | 1,024 / 0,993 |
| `run entities-256k` | 0,952–1,024 | 0,689–0,754 | 0 / 0 / 32 | 1,027 / 0,987 |
| `run folded` | 0,896–1,142 | 0,858–0,980 | 4 / 0 / 28 | 1,018 / 0,998 |
| `run markup` | 0,928–1,091 | 0,909–1,022 | 12 / 0 / 20 | 0,978 / 1,064 |

Para investigar las tres alertas se hizo un desglose separado de las 22 cargas. Se marcó el comienzo del lector, la entrega del resultado y el final de la extracción en una copia de `textmeasure.n`. Se ejecutó una sola lectura por carga en la base, el control, la segunda candidata y la tercera, en directo, compilado y C instrumentado. El descarte de los contenedores locales queda fuera de esos dos intervalos. El desglose conserva el trabajo de preparación de DOM dentro del lector en `markup`. Estas mediciones auxiliares compartieron CPU con otras comprobaciones. Solo se emplean para separar el trabajo de cada fase.

- En `split-1024-24` el ejecutable instrumentado del control histórico escribió los 24 576 bytes al extraer. La candidata los escribió dentro del lector y realizó 1 024 adquisiciones al extraer. Cuando se usa la misma lista para materializar en el control de la confirmación, la extracción de los 1 024 campos vuelve a tener el mismo trabajo en las dos variantes. La mediana de esa extracción, fuera del tiempo de publicación, fue de 0,415 ms por tanda en R y 0,416 ms en C.
- En `late-1024-24` la base y la candidata hicieron 35 848 llamadas a `ByteAt`, 1 024 cortes largos, 1 024 bajas y nueve crecimientos de lista. Ninguna publicó piezas, escribió texto dinámico durante el análisis ni hizo adquisiciones al extraer. La candidata comprueba si ya se vio una pieza larga en cada delimitador, pero el error termina antes de recorrer la lista para desvincular las piezas.
- En `markup` se sigue llamando a `ReplaceHtml` y a `Inline`. Se escribió un único texto dinámico de 44 bytes. La candidata hizo cuatro búsquedas de barra inversa sobre 20 bytes y pasó un nombre con escape al decodificador. Se evitó releer los otros tres nombres. Las llamadas a `ByteAt` bajaron de 786 a 766. La extracción hizo ocho inserciones, dos crecimientos y ninguna reserva de texto en todas las variantes. La confirmación en directo mantuvo el intervalo completo.

El archivo de muestras de C incluye el desglose en `third/breakdown` y la reproducción de las 23 entradas y los cinco pasos de la corrección. Con `datos` apuntando a ese archivo ya descomprimido, tras finalizar los tiempos se pueden repetir los dos diagnósticos con estas órdenes. Para el segundo se usan las CPU 3 y 4.

```bash
PYTHONPATH="$PWD/scripts" python3 -B "$datos/third/breakdown.py" "$TMPDIR/costes" "$TMPDIR/diagnostico" "$TMPDIR/desglose" --cpu 3
python3 -B "$datos/replay.py" "$TMPDIR/costes" "$TMPDIR/diagnostico" "$TMPDIR/auxiliar"
```

### Interpretación de C

Las dos series completas, el diagnóstico de lectura, las ternas y las 1 328 ejecuciones de la confirmación transcurrieron sin períodos limitados. El contador del grupo permaneció en 41 351. Las referencias variaron entre bloques y según su posición. En `run markup` las medianas de R₂/R₁ pasaron de 0,978 a 1,064 entre mitades. Por orden de los bloques fueron 0,980 y 1,030. Las medianas C/R por orden se mantuvieron en 0,971 y 0,970. La diferencia entre referencias es compatible con la dispersión observada en A/A. Se conservan los tiempos de las cuatro posiciones y de cada ejecución. No se identificó un cambio de entorno o de control que invalidase el contraste.

En las ocho comparaciones `p₊(1)` superó 0,05, por encima también del umbral conjunto de 0,00625. El mayor `p₋(h)` fue 22 720 081 / 601 080 390, aproximadamente 0,0378. Ambas medianas de `q` por orden quedaron por debajo de `h²` en cada carga. Con la regla fijada se descarta un exceso uniforme del tamaño de la calibración en las ocho comparaciones. La variación fue apreciable, con `h` entre 1,0412 y 1,1449. Las cuatro medianas compiladas C/R fueron superiores a uno. Los datos dejan margen para efectos menores o concentrados en otros casos. No se deduce igualdad de tiempos ni se extrapolan las capacidades del ejecutable al intérprete.

### Límites y seguimiento de Nexo

El contraste se refiere a Nexo `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. Las pruebas de capacidad dependen de su representación de cadenas. Si cambia `origin/main`, revisar la guía y el runtime y repetirlas en una compilación aislada.

- [#3](https://github.com/Hackerprod/Nexo/issues/3) afecta al tamaño virtual de la pila de entrada del ejecutable. Para interpretar las medidas se observa el proceso desde antes de preparar los datos.
- [#13](https://github.com/Hackerprod/Nexo/issues/13) explica la diferencia entre cortes de `run` y `build`. Un intervalo íntegro puede seguir compartiendo un búfer aun si tiene cero bytes. Se aprovecha el límite de 23 bytes únicamente en cortes estrictos.
- [#16](https://github.com/Hackerprod/Nexo/issues/16) afecta a la búsqueda acotada. En bloques se conservan tramos de hasta 64 KiB para no recorrer una cola arbitraria tras el máximo permitido.
- [#29](https://github.com/Hackerprod/Nexo/issues/29) afecta a la capacidad sobrante de `Replace`. [#30](https://github.com/Hackerprod/Nexo/issues/30) sigue dejando al consumidor sin una operación que comparta solo si la capacidad ya es proporcional. Para separar el almacenamiento se usa `"".Concat(s)` en ese orden. En las altas manuales se mantiene la posibilidad de compartir el argumento íntegro. El llamador puede copiarlo una vez si su respaldo es demasiado grande.
- [#31](https://github.com/Hackerprod/Nexo/issues/31) afecta a las garantías descritas para `text_append`. En la construcción de ejemplos se observó que una extensión del texto podía aumentar `used` del respaldo compartido sin alterar los bytes visibles del dueño anterior. Se parte de una copia independiente antes de añadir el relleno cuando se necesitan respaldos distintos.
- [#32](https://github.com/Hackerprod/Nexo/issues/32) afecta al diagnóstico de `nexo run --no-hot -- hola` en un paquete con raíz declarada. Se interpretó `--` como nombre del programa y se obtuvo el código 2. Se usó `nexo run --no-hot main.n -- …`. También funciona el punto explícito `nexo run --no-hot . -- …`, de acuerdo con la guía, líneas 2428–2429.
- [#41](https://github.com/Hackerprod/Nexo/issues/41) documenta una comprobación redundante de límites en código compilado de lectura por bytes. En el consumidor de la segunda candidata, el bucle de `Fold` vuelve a comparar el mismo índice y la misma longitud antes de leer un byte. En un programa separado con 16 llamadas a cada variante del plegado, GCC conservó esa doble comparación tanto con el indicador de procedencia como sin él. Con una sola llamada por variante integró los bucles y eliminó la comparación duplicada. Los resultados coincidieron en directo y compilado. No se atribuye la diferencia entre los tiempos al indicador por sí solo.

### Validación independiente de D

**PASS** de D el 28 de diciembre de 2026. El manifiesto de los 142 archivos antes de este dictamen fue `dc9c9a3e11fadd1ea653abe3364c9af04b8e35748eebf85bf4c68c1846987d7a`. D comprobó la base `9f4922c6aee82333dde27c1e95512641d2f77a2a`, el [plan aprobado](docs/etapas/10-retencion-texto-plan.md) de huella `7917e31dca4a6f3a6534122e33eeaaef08e6f4bb97614752c31162ad67093c5f`, el paquete `8b888fc1622bd97fa9a4e12977bb0f1b3ac19c325aa7d2031b610e9a48f28f09` y el bloqueo `717a2d51ad9cb8c96f61fb5079d948cdc71966f9968480efd027782b8bb25dc3`. Se usaron Nexo `b87b8031` y AetherUI `8e40bce9` en copias separadas.

En una copia limpia D repitió `bash scripts/check.sh --both`, `bash scripts/check-variable-runtime.sh` y los controles de la biblioteca y sus consumidores. Verificó las ocho huellas de los flujos, con 289 133 y 1 521 186 filas por modo, los diez ejemplos, los rechazos de privacidad y propiedad y las pruebas del motor. No hubo diferencias frente a la referencia. La sonda de vida reprodujo los 485 casos defectuosos de la base y ninguno en la candidata. En ambas se verificaron 6 527 accesos en 1 527 casos. D contó 2 879 liberaciones en la candidata. Sus negativos detectaron trece cambios aislados y siete registros inválidos. Doce de esos cambios en los lectores conservaban íntegramente la salida.

D volvió a preparar las 188 cargas, las rutas, los controles de publicación, las 5 880 capturas de memoria de 1 176 procesos y las dos series temporales. En el desempate de 2 376 procesos, 43 de las 44 combinaciones quedaron sin señal sostenida. En `build value-256k` la candidata superó ambos tiempos de referencia en 13 de las 24 ternas, nueve al principio y cuatro al final. Se conservó la alerta y se agregó a las ocho de C. Tanto el control con copia como la candidata escriben una sola vez 262 144 bytes, al extraer el campo en el control y al publicarlo en la candidata.

El plan de D quedó fijado antes de la confirmación con SHA-256 `539955ce343f7f2ce7f5c92aa8c46f09a665c486fa870ec4ae33be9ac1d6869f`. Se verificaron 18 salidas y se ejecutaron 1 476 procesos adicionales, con otras semillas. Las columnas de orden corresponden a la candidata en las posiciones exteriores e interiores de cada bloque. Se muestra la mediana de la raíz cuadrada de `q`, definida para cada bloque en la [sección de confirmación](#confirmación-de-ocho-comparaciones).

| Comparación | Mediana | Exterior | Interior | Resolución h |
| --- | ---: | ---: | ---: | ---: |
| `build-late-1024-24` | 1,019176 | 1,028075 | 1,018614 | 1,106199 |
| `build-split-1024-23` | 0,970988 | 0,983736 | 0,970444 | 1,048658 |
| `build-split-1024-24` | 1,003606 | 1,009689 | 0,981473 | 1,044329 |
| `build-split-256k` | 1,004440 | 1,018677 | 0,987554 | 1,091762 |
| `build-value-256k` | 1,005239 | 1,042674 | 0,992547 | 1,066328 |
| `run-block-1024-23` | 0,938543 | 0,930640 | 0,942611 | 1,054388 |
| `run-entities-256k` | 0,698218 | 0,671168 | 0,708781 | 1,026358 |
| `run-folded` | 0,897971 | 0,903767 | 0,897183 | 1,035305 |
| `run-markup` | 0,988202 | 0,977885 | 1,001049 | 1,057778 |

D y coordinación recalcularon las decisiones por separado. Entre las 601 080 390 asignaciones posibles, el menor numerador de `p₊(1)` fue 86 848 145 y el mayor de `p₋(h)` fue 21 991 353. Las 18 medianas de `q` por orden quedaron por debajo de `h²`. Se observaron 4 118 identificadores distintos en las fases temporales, sin períodos de cuota limitada. Se conservaron incluso los dos tiempos de referencia de `build split-1024-23` con razones de tiempo real sobre CPU de 1,648 y 1,550. Los controles detectaron 24 adulteraciones. La limitación simulada dejó pendiente la decisión. Las nueve comparaciones se resolvieron sin exceso a la resolución indicada. Pueden quedar diferencias menores o efectos dependientes del orden.

El desglose de lector y extracción cubrió 22 cargas, cuatro variantes y tres modos. Al repetir los contadores sobre el paquete definitivo, D obtuvo 564 trazas con saldo final nulo y comprobó los doce contadores originales en 2 256 fases. En las copias históricas volvió a comprobar las 23 rutas en nueve combinaciones y las cinco variantes de publicación. Estos diagnósticos explican el trabajo de los lectores sin sustituir las series cronometradas. La matriz y las pausas de memoria se ejecutaron con recursos compartidos y sus duraciones quedaron excluidas de la decisión. D verificó además 3 158 entradas propias en ambos modos y revisiones, 30 pruebas internas y 99 funciones sin reservas.

En otro ensayo de coordinación, 858 de 2 808 resultados mantenían vivos 642 búferes de al menos 128 KiB en la base. Esos búferes sumaban 119 638 341 bytes de capacidad. Ninguno de ese tamaño quedó en la candidata. Sus 1 944 búferes distintos sumaron 151 632 bytes, con un máximo de 256, tanto con contadores ordinarios como con `NX_ATOMIC`. Son medidas de los resultados vivos de esta muestra. Las altas manuales que reciben un valor íntegro aún pueden compartir el almacenamiento elegido por la aplicación. Los ensayos adicionales de lectores, declaraciones, variables y su interacción dieron 5 035 016 filas coincidentes por modalidad en ejecución directa, en el binario habitual y en el binario con ASan y UBSan.

Las huellas SHA-256 de los archivos de evidencia entregados por separado permiten identificar cada ejecución.

| Archivo | SHA-256 |
| --- | --- |
| `resultados-C.zip` | `91523bc9a148c75a6e4eff75ac94871a019840cf2e9d5a577fe207097522a41c` |
| `resultados-D.zip` | `e2af2ae345e0b5aa4044d5cc8f68367ea1452b886cc249f8914918e4d11520a0` |
| `flujos-D.zip` | `3774ec7fa1629a0bccf71806e972e9cec1ebb252f6f084979c97cfc0cbd9a82c` |

## Etapa 10 · Propiedades personalizadas y sustitución de `var()` por ámbito

### Ejecución de C

[Plan aprobado por B](docs/etapas/10-variables-plan.md), SHA-256 `51502c0464842d8260e96646bb95ba4fa74fb6a9503e41d2151f85212363e656`. Base Nexo.UI `e00a579896093ad42936f9429000508275c4f79b`. En [el bloqueo](tests/nexo.lock) solo cambió el SHA-256 de `ui`, de `a11c193d158a16ce41a4e21ad435422f8ae47f8b6abf64fc78c051425b623ecb` a `23f692d4cbfc8612532ed0727667b2c1736c3af2ff5d33117c7775616be13555`.

D encontró dos fallos en la primera entrega de C, árbol `8a28076562f65fd773d299d79b5e2991b69601c370e91988590a79349937115c` y paquete `ca772a63607221402138bf7d65ec301392c4ebeb7abfff42813a42b592238357`. Una clave corta conservaba una reserva grande tras `Replace` y el comparador aceptaba ciertas respuestas contradictorias si se cambiaban por igual en los tres flujos. Esta segunda ejecución de C conserva el plan y la API. Incluye controles de ambas regresiones.

Nexo 0.9.0 `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` del clon de seguimiento actualizado por coordinación. Ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`. AetherUI `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Originales limpios. Linux 6.18.64 x86-64, AMD EPYC 9V74, cuota de cuatro CPU y 16 GiB, glibc 2.41, GCC y G++ 14.2.0, CMake 3.31.6 y Python 3.12.14.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
command -v nexo
nexo version
cat nexo.rev
git -C ../Nexo-seguimiento rev-parse origin/main
sha256sum "$(command -v nexo)" docs/etapas/10-variables-plan.md
(cd tests && nexo lock && nexo lock --check && nexo check)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check
nexo test --timeout 240 --json
nexo check --costs --json
nexo check --trust --json
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
AETHER=../AetherUI CXX=g++ bash scripts/check-variable-runtime.sh
git diff --check
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

[El control de pruebas](scripts/internal.py) exigió los 30 nombres completos, una vez cada uno con `passed = true`, 30 éxitos, cero fallos, `errors` vacío y salida 0. Se conservan las 20 anteriores. `declaration.textual.TestUnicodeEscapes` pasó a `textual.TestUnicodeEscapes` y `declaration.lexer.TestLexicalTails` a `lexer.TestLexicalTails` al pasar [el lector](lexer.n) y [el auxiliar UTF-8](textual.n) al ámbito privado común. Las diez nuevas cubrieron el mismo token con intervalos y cargos exactos, canales compartidos, terminal literal, generaciones, colisiones, aritmética de cobros, adquisición y dos patrones de activación. El control rechazó en copias temporales la ausencia de una prueba, una duplicación, una prueba fallida, errores declarados, dos totales falsos, la pérdida de una promesa y un enlace externo añadido. Se verificó el formato de 55 archivos y pasaron ambos paquetes, incluido [RepeatedSiblings](tests/htmlchecks.n).

### Referencia e integración del motor

[El adaptador diferencial](tests/variable_reference.cpp) usó los ganadores de `compile_direct` y `style_source_compile_inline` o las fuentes explícitas de cada operación. El [puente](tests/declaration_bridge.cpp) siguió siendo la única unidad con `style_source_compiler.cpp`. La comprobación se hizo con localidad C, aserciones activas, C++20, `-pthread -ffunction-sections -fdata-sections` y `-Wl,--gc-sections`.

- El adaptador enlazó los objetos `style_source_compiler`, `selector_parser`, `rule_index`, `media_condition`, `css_variable_tokens`, `css_length`, `linear_gradient`, `color_rgba`, `aether_abi`, `variable_resolver`, `custom_property_scope`, `frozen_runtime_metadata` y `frozen_c_string`. Los originales de ámbitos y fronteras y el control parcial de cadenas compartieron `css_variable_tokens` y los últimos cuatro objetos.
- [Las dos referencias](tests/variable_original.h) compararon raíces, consumidores, estados, texto, agotamiento y saldo. Se creó un presupuesto independiente en cada ruta para cada cálculo. Se congelaron los terminales y se comprobaron también las funciones de cálculo completo con presupuesto predeterminado. En un fallo, las dos rutas vaciaron el texto centinela del consumidor.
- [El control del motor](scripts/check-variable-runtime.sh) construyó en un directorio temporal limpio `aether_core` y ocho objetivos originales con `BUILD_TESTING` y `AETHERUI_BUILD_TESTS` activos, tipo de compilación vacío y `-UNDEBUG`. Se comprobaron las opciones de cada objetivo y los resúmenes de los binarios. Las cifras nativas se cuentan aparte.

| Original completo | Resultado |
| --- | --- |
| `test_computed_custom_property_scope.cpp` | 7 937 comprobaciones |
| `test_css_variable_boundaries.cpp` | 57 991 comprobaciones |
| `test_css_variable_strings.cpp` | G1–G12, identificadores decodificados y `measured5` |
| `test_custom_property_case.cpp` | 3 312 comprobaciones |
| `test_inherited_custom_properties.cpp` | Resúmenes de 18 y 183 comprobaciones, cero fallos |
| `test_shorthand_var.cpp` | `shorthand-with-var resolves to gradient` |
| `test_tailwind_var_chains.cpp` | 98 casos y 1 692 comprobaciones |
| `test_backdrop_blur_semantics.cpp` | 208 casos y 8 071 comprobaciones activas |

[El observador](tests/variable_runtime.cpp) se enlazó con los 109 objetos del núcleo para acceder a `style_runtime_set_value_audit` con visibilidad oculta. Se usó `work = nullptr` sin filtro. En los [14 casos compartidos](scripts/variable_events.py) coincidieron 28 ámbitos normales identificados por nombres locales exclusivos y 21 eventos de valor por nodo, destino, fuente y resultado o ausencia. Se comprobaron además los ámbitos vacíos sin marca, uno por caso con hoja y siete cuando solo había atributos. Los dos nombres de backdrop dieron cinco eventos unificados, cuatro con texto diferente del normal. Se cubrieron padre e hijo, hojas y atributos, alias, palabras globales, ciclos, alternativa, vacío, `width` y `margin`. No se exigió evento para `content`.

La biblioteca recibe los ganadores ya seleccionados. Siguen pendientes las decisiones de cascada, el registro y las gramáticas de destino, el recorte por propiedad individual, las consecuencias sobre el estilo y el dibujo. La incertidumbre tipográfica futura tendrá que conservar información sobre definiciones ocultas además del índice visible.

### Paridad en las diez etapas

[El verificador común](scripts/check.sh) generó una entrada y una referencia por serie y reutilizó el binario optimizado de `nexo build --no-hot`. Corrió una vez por serie el consumidor con `nexo run --no-hot` y una vez el binario. [El comparador](scripts/compare.py) contrastó cada modo con la referencia. Las cifras excluyen las cabeceras de sección. Hubo cero discrepancias. Al cortar cada fichero antes de `@variables` se recuperaron las ocho huellas publicadas en la etapa 9.

| Etapa | Habitual por modo | Ampliada por modo |
| --- | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 |
| 2 · Flex | 4 369 | 89 795 |
| 3 · Longitudes | 3 415 | 21 415 |
| 4 · Colores | 7 360 | 34 351 |
| 5 · DOM | 4 585 | 13 674 |
| 6 · HTML | 13 092 | 42 468 |
| 7 · Selectores | 88 784 | 264 430 |
| 8 · Coincidencias | 10 368 | 30 068 |
| 9 · Declaraciones | 32 142 | 265 742 |
| Subtotal anterior | 172 505 | 770 333 |
| 10 · Variables | 116 628 | 750 853 |
| **Total** | **289 133** | **1 521 186** |

Las etapas 2 a 9 conservaron, en orden, las semillas `72134`, `39173`, `48197`, `5052026`, `6062026`, `0x5E1EC707`, `827031` y `927031`. Se mantuvieron los 2 522 y 5 532 casos de HTML y los 3 942 y 8 972 de declaraciones. Los 11 cuerpos de RegistrationView aportaron 45 declaraciones en ambas series.

| [Variables](scripts/variable_cases.py) | Habitual | Ampliada |
| --- | ---: | ---: |
| Escenarios | 2 003 | 6 019 |
| Operaciones | 13 212 | 65 585 |
| Versiones identificadas | 2 141 | 14 264 |
| Resultados | 101 413 | 679 249 |
| Válidos | 44 468 | 264 049 |
| Inválidos | 1 445 | 178 420 |
| Agotados | 42 540 | 151 088 |
| Ausencias | 12 960 | 85 692 |

Los 41 fragmentos originales dieron 1 681 parejas y 6 724 consultas con comprobación de la secuencia de tokens normalizada en C++. Hubo además 21 pares de salida explícita y 25 particiones en tres tramos de CDO y CDC. Se incluyeron reinserción durante tres generaciones, nombres escapados, NUL explícito, cadenas, URL, alternativas opacas, herencia, dos vistas, las 24 permutaciones del ciclo superpuesto y seis de la cadena de alias. Para los seis cuerpos con duplicados de `test_custom_property_case.cpp` se comprobó primero el error de `Collect` y después se descartó por posición el perdedor documentado.

Se hicieron 76 barridos, incluidos los cinco de `budgets()` del original. Tras medir cada coste `C` frente a una cota pequeña se contrastaron los saldos iniciales de 0 a `C + 1`, 42 533 intentos adicionales. Para el consumidor vacío bastaron seis unidades, con saldo cero válido. Con `9223372036854775808` y `18446744073709551615` sobraron `9223372036854775802` y `18446744073709551609`. Con `--x:ok` y 260 unidades, `var(--x)` se agotó con 207 disponibles. Un terminal inyectado en pruebas internas con `var(--missing,ok)` se insertó literalmente. En copias temporales se cotejaron también los saldos de ese ejemplo con `freeze_custom_scope`, 1 047 952 al insertarlo y 1 048 106 al consultar el texto como consumidor.

La ampliada añadió 16 cargas dirigidas y 4 000 escenarios aleatorios distintos de uno a cinco niveles, semilla `1027031`. Sus 28 000 consultas dieron 1 384 válidas vacías, 10 004 válidas no vacías, 9 015 inválidas, 2 642 agotadas sin saldo y 4 955 agotadas con saldo. Hubo 4 000 recuperaciones con alternativa y 4 383 diferencias de texto entre vistas de raíces publicadas.

[El esquema de variables](scripts/variable_compare.py) comprobó la identidad y continuidad de las operaciones, las lecturas de versiones retenidas, la igualdad de raíz, terminal local y terminal visible en cada publicación y los límites del productor de cada respuesta. En cada serie se rechazaron 80 alteraciones de filas, 61 anteriores y 19 nuevas, además de 40 copias de coincidencias, 80 de declaraciones y [171 de variables](scripts/variable_negative.py) inválidas. Los lectores de C++, Nexo directo y Nexo compilado rechazaron cada uno 19 presupuestos y 13 recetas inválidas. Pasaron [los diez ejemplos aislados](scripts/examples.py) y su ejecución conjunta en ambos modos, incluido `20px 90px 7px`. Se exigieron un rechazo `NX-E0201` y cinco `NX-E1308`, incluidos los intentos de fabricar `Sources` y `Scope` fuera del módulo.

De las 171 copias de variables, 18 añadieron contradicciones comunes a los tres flujos a partir de proyecciones de `root-budgets`. Se cotejaron las raíces de `R`, de cada intento de `Y` y de `C` con el mismo lote, padre, nombre, canal y límites. Los consumidores se compararon por versión, canal, texto efectivo y límites incluso tras preparar otro lote. Se exigió igualdad entre canales cuando se pudo establecer que sus entradas coincidían. Una raíz presente válida requiere profundidad mínima uno y una fuente explícita con `Initial` nunca produce ese estado. También se rechazaron por separado los seis ejemplos de D con `R` antes y después de `C`, `Q` repetida, profundidad cero, `Initial` y canales compartidos. El comparador conserva las respuestas observadas sin ejecutar de nuevo la sustitución.

Fuera de las series, siete escenarios temporales dieron 348 filas idénticas entre C++, ejecución directa y el C emitido con sanitizadores. Se combinaron `D`, `I` y `P`, liberación del padre, cambio de lote y textos con el mismo prefijo hasta NUL. Una raíz con el mismo texto en ambas vistas conservó saldos distintos, 1 048 518 y 1 047 694. Al consumir ese terminal en el hijo quedaron 1 048 173 en ambas. Se rechazaron 60 alteraciones comunes de valor o saldo sin confundir estos casos con los de terminales distintos.

### Profundidad, memoria y saldo

- [El índice de ámbitos](variable.n) conserva el nivel actual y el de cada terminal visible. El último incremento de `I64` y la infracción siguiente se comprobaron antes de sumar. Para la búsqueda se compara la distancia con el cociente entre el saldo y el coste de un fallo de nivel. Solo se multiplican niveles completos pagables y se intenta por separado el primer nivel incompleto. [El resolutor](variable/engine.n) contrastó 55 386 combinaciones con cargos escalares y los cinco extremos sintéticos de `U64` del plan. Una definición del nivel uno sigue visible con el nivel máximo aunque la búsqueda cobrada se agote.
- Se comprobaron 100 000 niveles vacíos, una rama hermana conservada, redefinición reciente y consulta tras liberar la rama profunda. Una cadena de 10 000 fuentes dio `end` y saldo 12 095 284 con profundidad 10 000, fallo semántico con saldo 12 195 362 a 9 999 y agotamiento con saldo 2 al restaurar el trabajo predeterminado. También se contrastaron 20 000 bloques, 10 000 alternativas, un árbol doble de profundidad 20, expansión a ambos lados de 65 536 bytes y 45 000 escapes de cada ancho solicitado.
- Bajo 4 096 fuentes, repetir la misma dependencia vacía 2 048, 4 096 y 8 192 veces dejó saldos 14 257 812, 13 411 988 y 11 720 340. Los contadores privados dieron `4096 + repeticiones` altas y otras tantas bajas, cero activas al final, máximo 4 097 activas y 4 097 retenidas. Dos raíces independientes con 4 096 dependencias distintas en serie dieron 4 097 altas y bajas cada una, máximo dos activas, 4 097 retenidas por cálculo y saldo 14 915 974. Los tres índices distinguieron 64 claves con hash forzado idéntico.
- En una copia temporal de `(cd tests && nexo build --no-hot --emit-c)` recompilada con GCC `-O2` se redujeron `NX_STACK_BYTES` y `NX_STACK_MARGIN` a 512 y 64 KiB. `pthread_getattr_np` y `pthread_attr_getstacksize` comprobaron 524 288 bytes en el hilo de entrada. El binario instrumentado reprodujo las 750 853 filas de variables. Los marcos y cierres forman listas explícitas. Construcción, consulta y liberación de una versión recorren a lo sumo la profundidad del índice por ruta, independiente del número de generaciones, sin una cadena de punteros de padre.
- En esa misma copia se contaron 4 756 739 lecturas de adquisición en 63 406 llamadas. Cada `ByteAt` exigió un cargo previo y ninguna lectura siguió al primer NUL. En la fuente `ok`, NUL y 16 MiB más, se leyeron tres bytes o solo uno con trabajo uno. Para la clave de 24 bytes, `Add` ejecutó una sola compactación con `CompactName`, el búfer original de 16 MiB se liberó antes de las tres llamadas a `Lookup` y la clave compacta se liberó al final.
- Para las cuatro preparaciones con la clave de 1 MiB al principio o al final y otros 4 095 nombres, se contaron 28 hashes textuales, cuatro entradas y 24 consultas por nombre. Hubo 86 llamadas al hash guardado, cuyo cuerpo devuelve un campo entero. Cada terminal dio `x`. Para las 5 000 raíces de 32 bytes y una adicional agotada se vio una pasada de publicación de 5 001 entradas, 15 003 cálculos incluyendo las proyecciones aisladas en dos vistas y ninguna función de copia de la lista de entradas en el C generado.

[La prueba de retención](tests/variablememory.n) ejercitó `Prepare` y `Collect` con una porción de `SliceBytes` y con un texto entero de `Replace`. En la revisión fijada, reducir 16 777 240 bytes a 24 mediante `Replace` conserva la capacidad de 16 777 240. Al usar `Append` sobre una cadena vacía el texto entero se compartía con esa reserva. [La sonda](scripts/variable_memory.py) observó la última liberación de las tres entradas de cada combinación en una copia temporal de `nexo build --no-hot --emit-c variablememory.n`. Al conservar solo el hijo y las respuestas, los 12 búferes originales ya se habían liberado. Los 36 resultados comprobados ocuparon 24 bytes útiles con capacidad de 24, incluidos errores de nombre, raíces, consultas heredadas y consumidores en las dos vistas. También se verificaron los textos con `nexo run --no-hot variablememory.n`.

La sonda rechazó el paquete anterior. Otras cinco copias temporales conservaron de una en una la entrada de la clave de `Add`, la de `DuplicateName`, la de `InvalidName`, la del resultado de un consumidor y la de un terminal. La sonda rechazó cada copia por conservar el origen de 16 MiB antes de consultar la versión retenida. Una sexta copia devolvió un texto de 24 bytes procedente de una reserva nueva de 25. Se liberaron los orígenes y la comprobación de capacidad detectó el byte sobrante. La instrumentación depende de la representación del C emitido y exige encontrar cada punto de observación una sola vez.

El árbol doble publicó `--a3` válido vacío y `--a20` agotado con saldo 126. El fallo de trabajo alcanzó al hijo y al nieto pese a la alternativa. Una redefinición local produjo `fixed` y dejó el fallo en la rama previa, también con dos vistas.

### Costes, confianza e incidencias de Nexo

Todas las entradas públicas nuevas prometen `no_io`. En `nexo check --costs --json`, `declaration.TokenAt`, `declaration.HasVariable`, `variable.Defaults` y `variable.LocalCount` dieron `allocates = never`, `certainty = verified`, cero sitios, máximo cero y promesas `no_alloc` y `no_io`. También dieron cero sitios `Key.Hash`, `Local`, `Lookup`, `Charge` y `Length`. `Empty` tiene una reserva verificada. Se estimaron un sitio en `CompactName`, cuatro en `Add`, dos en `Collect`, uno en `Prepare`, dos en cada una de `Compute` y `Publish` de ámbitos, nueve en `engine.Run`, uno en cada operación de alta y baja y uno en `Balance`. En [la salida](variable/output.n) se estimaron cuatro en `Literal`, tres en `Join`, dos en `Decode` y uno en `Compact`. Los sitios incluyen llamadas y posibles crecimientos. Son datos estáticos, independientes de los bytes retenidos.

`nexo check --trust --json` conservó los 17 símbolos de `std.prelude` y `std.arena`, sin bibliotecas externas de producción. Se contrastaron las operaciones de préstamo, copia y actualización con `std/prelude.n`, `std/persistent.n` y `std/shared.n`. La prueba de compatibilidad `d09_lista_y_mapa_persistentes.n`, migrada en copia temporal con `nexo fmt --migrate`, reprodujo en ambos modos la salida esperada con 3 000 claves y conservación de la versión anterior.

Con dispersión habitual, preparar `K` entradas cuesta en promedio amortizado `O(S + K)` para `S` bytes inspeccionados. Una resolución con presupuesto `W` e índice de altura `H` cuesta `O((W + 1) × (H + 1))` más la selección inicial de clave en `Root`. `Compute` suma las resoluciones e inserciones por vista efectiva y el avance de nivel, constante incluso si está vacío. Indexar y conservar las claves cuesta sus bytes aunque la operación se agote. Las colisiones pueden requerir sondeos y comparaciones de claves completas. `PersistentMap` divide por hasta 16 niveles y puede conservar un grupo de colisiones. Se comparten las rutas sin cambios, se copian los nodos modificados que estuvieran compartidos y al soltar la última referencia se liberan los nodos que quedan sin dueño.

La memoria viva incluye entradas, claves, resultados compactos y nodos compartidos contados una vez. Los valores de los bloques y de `Sources` pueden retener textos mayores. El índice de fuentes también guarda las claves omitidas hasta descartarlo. Los marcos, cierres, activos y bloques crecen según lo procesado, sin reservar el presupuesto por adelantado. La sustitución repetida puede volver a explorar el mismo texto. No se garantiza tiempo lineal en los bytes de entrada ni recuperación ante falta de memoria.

Se verificaron en GitHub los enlaces y el estado abierto de las incidencias de Nexo #3 a #30 en esta revisión.

| Incidencias | Tratamiento y coste |
| --- | --- |
| [#3](https://github.com/Hackerprod/Nexo/issues/3), [#17](https://github.com/Hackerprod/Nexo/issues/17) | Se comprobó el tamaño efectivo del hilo en una copia de `--emit-c` y se compiló el C directamente para separar sus diagnósticos. La serie ordinaria usa la herramienta sin instrumentar. |
| [#5](https://github.com/Hackerprod/Nexo/issues/5), [#7](https://github.com/Hackerprod/Nexo/issues/7), [#8](https://github.com/Hackerprod/Nexo/issues/8), [#9](https://github.com/Hackerprod/Nexo/issues/9) | `Pop` y `move` para cambiar de marco. Lectura y emisión seguras de UTF-8, por byte para tramos de texto, y `Append` por vista de bytes al transferir una salida. |
| [#10](https://github.com/Hackerprod/Nexo/issues/10), [#12](https://github.com/Hackerprod/Nexo/issues/12), [#19](https://github.com/Hackerprod/Nexo/issues/19), [#20](https://github.com/Hackerprod/Nexo/issues/20) | Baja lógica con índice `-1` en lugar de `Map.Remove`. Se retienen todas las claves activadas, incluso retiradas, hasta terminar la operación. Se paga el hash guardado por clave y un mapa auxiliar de posiciones junto a la lista densa para evitar materializar copias al recorrer las fuentes. |
| [#13](https://github.com/Hackerprod/Nexo/issues/13) | `text_slice` declara efecto de reserva y su explicación indica memoria compartida. `run` copia el intervalo con `to_owned` en `src/rt.rs`. `build` copia hasta 23 bytes para porciones estrictas y puede compartir las mayores según `rt/nx_core.h` y `rt/nx_std.h`. Se mantienen índices en los marcos y se compactan las claves una vez durante la preparación. |
| [#29](https://github.com/Hackerprod/Nexo/issues/29), [#30](https://github.com/Hackerprod/Nexo/issues/30) | `CompactName` usa `"".Concat(name)`. Solo el primer operando puede reutilizarse en `src/interp.rs:719–727` y `rt/nx_core.h:749–769`. La copia de los bytes útiles se paga una vez por nombre de entrada, incluso si ya era compacto. El índice, la lista, ambas vistas y el diagnóstico de duplicado reutilizan la clave. También se compacta el nombre inválido. Los valores salen de `Bytes.ToText`. |
| [#16](https://github.com/Hackerprod/Nexo/issues/16), [#26](https://github.com/Hackerprod/Nexo/issues/26) | Sin fin explícito para `IndexOf`, el consumidor adquiere hasta `min(Work, ByteLen)` bytes con un cargo por lectura y otro por el terminador implícito si se alcanza. El hexadecimal conserva CR finales sin `String.Lines`. |
| [#11](https://github.com/Hackerprod/Nexo/issues/11), [#21](https://github.com/Hackerprod/Nexo/issues/21), [#22](https://github.com/Hackerprod/Nexo/issues/22) | [El consumidor](tests/variablecases.n) lee `U64` por dígitos con comprobación previa del rango. Pruebas libres sin parámetros, nombres reconocibles y cotejo exacto del JSON. |
| [#23](https://github.com/Hackerprod/Nexo/issues/23), [#24](https://github.com/Hackerprod/Nexo/issues/24), [#27](https://github.com/Hackerprod/Nexo/issues/27) | Condiciones de serialización directas, sin listas de registros o textos constantes. Un solo lector genérico especializa `Current`, `Read` y el recorrido de blancos para omitir llamadas de cobro vacías en la ruta libre. Persisten llamadas en los puntos de cobro lógico sin recargar un byte. |
| [#4](https://github.com/Hackerprod/Nexo/issues/4), [#6](https://github.com/Hackerprod/Nexo/issues/6), [#14](https://github.com/Hackerprod/Nexo/issues/14), [#15](https://github.com/Hackerprod/Nexo/issues/15), [#18](https://github.com/Hackerprod/Nexo/issues/18), [#25](https://github.com/Hackerprod/Nexo/issues/25), [#28](https://github.com/Hackerprod/Nexo/issues/28) | Se conserva la cobertura numérica anterior. La sustitución conserva los números como texto. |

### Tiempo de pared y pico residente

Las mediciones del consumidor completo incluyen arranque y E/S, con una ejecución por modo y serie. Excluyen generación, compilación y comparación. La máquina tenía otras comprobaciones en curso. Se midieron el reloj monótono y el pico residente del proceso hijo en Linux, en KiB. El pico puede incluir memoria previa a `exec` y no equivale a la memoria viva de los ámbitos ni a la reserva virtual de pila de 256 MiB del hilo ordinario.

| Serie | Modo | Tiempo, s | Pico, KiB |
| --- | --- | ---: | ---: |
| Habitual | `run` | 39,697 | 45 588 |
| Habitual | `build` | 0,322 | 8 448 |
| Ampliada | `run` | 284,967 | 135 728 |
| Ampliada | `build` | 3,182 | 54 620 |

[Las dos cargas separadas](scripts/variable_measure.py) se extrajeron del catálogo ampliado. Se reutilizó el mismo binario optimizado con `--variables`, una ejecución de calentamiento y diez medidas por carga alternando el orden. [El lanzador](tests/variable_measure.cpp) midió desde `fork` hasta `wait4`, incluidos arranque y E/S, con cotejo posterior de cada salida completa. Se indican mediana y cuartiles primero y tercero.

| Carga en `build` | Tiempo, ms | Pico, KiB |
| --- | ---: | ---: |
| `scope-load`, 100 000 niveles vacíos, hermano y consultas | 6,023 [5,175–6,483] | 1 572 [1 545–1 653] |
| `repeat-8192`, 4 096 fuentes y 8 192 llamadas a la misma dependencia | 10,143 [9,005–13,182] | 3 984 [3 881–4 064] |

### Huellas de los flujos completos

| Serie | Fichero | SHA-256 |
| --- | --- | --- |
| Habitual | `input` | `618e503d7e4a3cf6f430f4a3def3e809b4a00cb56db67c089d318977a8466d16` |
| Habitual | `expected` | `9ac8f5d04987f126dfd93c7406c83351084df923c6bf23814f75a0215f92ef51` |
| Habitual | `run` | `4a80c2e940e901dbde86f6376882645630d926c2b1df2592572311ddccf897a6` |
| Habitual | `build` | `4a80c2e940e901dbde86f6376882645630d926c2b1df2592572311ddccf897a6` |
| Ampliada | `input` | `4c0c74235b6eda306b7934b804d25948dd5c4192ec3ea375320d73e502df59e6` |
| Ampliada | `expected` | `f4e821b03a81fd9951ac8a7b3404917f13237efe1ce51453d03fc33bb90c19eb` |
| Ampliada | `run` | `9cb245d8be2fa624e38ec3a2d73e5af446207d01caaed8dd4d4e247d84f70a04` |
| Ampliada | `build` | `9cb245d8be2fa624e38ec3a2d73e5af446207d01caaed8dd4d4e247d84f70a04` |

La salida ampliada de Nexo coincidió además en dos comprobaciones temporales del C generado. Una ejecutó las diez etapas con la pila de 512 KiB e instrumentación descritas arriba. La otra usó GCC `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer` sobre el C sin modificar, con detección de fugas y sin diagnósticos. La referencia C++ tiene otra huella por el formato numérico de las primeras etapas. Desde `@variables` los tres flujos fueron idénticos byte a byte.

### Validación independiente de D

**PASS**. En la segunda revisión, D verificó el manifiesto de 117 archivos `c9eaaf6d64931028ac0022d28ec8d24f8ad08f3b000d63918f7f37b8e9d00ede` antes de añadir este dictamen, el plan aprobado por B, el bloqueo y el paquete `23f692d4cbfc8612532ed0727667b2c1736c3af2ff5d33117c7775616be13555`. Repitió las series habitual y ampliada con `bash scripts/check.sh --both` y la integración con `bash scripts/check-variable-runtime.sh`. Coincidieron las ocho huellas y los recuentos de las diez etapas en los dos modos. En la serie ampliada el intérprete tardó 300,197 s con un pico de 135 768 KiB y el compilado 2,747 s con 54 436 KiB. D reprodujo la salida con ASan y UBSan y, por separado, con 256 KiB de pila. Una cadena de 65 536 niveles superó seis comprobaciones con 128 KiB.

Para los fallos de la primera entrega, la sonda propia de D cubrió 48 combinaciones de doce tamaños de 4 a 65 bytes, `Prepare` y `Collect`, `SliceBytes` y `Replace`. Tras descartar las listas, tanto en compilación ordinaria como con `NX_ATOMIC` se habían liberado los 120 búferes grandes. Se verificaron 240 nombres y 294 resultados compactos. La alteración de la raíz en `inherited-1`, operación 8 R, fue rechazada en la fila 65 349 del flujo de variables, incluso al cambiar del mismo modo las tres salidas. Cuando los tres textos modificados son idénticos, el diagnóstico señala la operación y la fila actual, pero no muestra el valor de la operación anterior que la contradice.

Las cuatro baterías propias de D sumaron 677 casos, 70 212 operaciones y 202 922 filas. Se rechazaron además 1 344 contradicciones de saldo en resultados válidos e inválidos y 300 en agotamientos. En un segundo montaje de AetherUI, un observador separado del adaptador comprobó los 14 escenarios de integración con 28 ámbitos, 67 terminales normales y 21 eventos. En 48 escenarios adicionales coincidieron 96 ámbitos, 244 terminales y 144 eventos, 48 por cada una de las tres propiedades observadas.

La comprobación complementaria de coordinación comparó byte a byte 1 937 501 filas por modo con la referencia original. Fueron 1 497 433 del lector de declaraciones, 392 215 de variables, 45 207 de ramas y 2 646 de la vista de registro. Coincidieron en ejecución directa, compilada y con ASan y UBSan. Otra serie de 1 886 parejas de consultas de medios y 15 entornos produjo 28 290 lecturas con 9 278 cambios en los valores. En esta serie AetherUI decidió qué consultas se cumplían y proporcionó la referencia, tanto con un documento persistente como con uno nuevo en cada paso. Nexo.UI procesó las declaraciones ganadoras y la herencia de cinco propiedades personalizadas. El archivo entregado con los datos y los consumidores, `paridad-etapa-10.zip`, tiene SHA-256 `4556599c329f40c03dddcea014c5d57c12f42ea6add7519d6bc9aa6fbbabc37b`.

También se rechazaron 1 342 alteraciones por modo, 178 contradicciones entre operaciones y 133 manipulaciones de los informes de pruebas, costes y confianza. La salida ampliada conservó la misma huella en depuración y con 512 KiB de pila. Para ocho claves de 27 bytes con colas de 4 MiB eliminadas con `Replace`, la variación de `VmSize` entre antes de construir los ámbitos y después de descartar las fuentes pasó de 32 800 KiB a 0 KiB. Es memoria virtual en este entorno. La comprobación de los búferes en el C emitido verifica la liberación independientemente de glibc.

Para medir el efecto del lector común frente a `e00a579`, se alternó el orden de las dos versiones en una CPU fija. Con 24 parejas compiladas se redujo la mediana del tiempo relativo por pareja en las seis entradas. En los 11 cuerpos con 45 declaraciones de la vista de registro se redujo un 18,39 % y con 16 000 espacios antes de una letra un 26,96 %. El intérprete mostró mayor variación. Para la vista de registro el cambio fue −7,06 % en 18 parejas y +2,32 % en otras 36 con tandas más largas. No se concluye una mejora general en ese modo. La segunda serie directa registró limitación de CPU en tres parejas de la variante ampliada de la vista de registro.

D reprodujo también [Nexo #31](https://github.com/Hackerprod/Nexo/issues/31). Con el ejecutable ordinario, `text_append` pudo aprovechar espacio sobrante aun cuando había dos referencias al búfer. Con `NX_ATOMIC` se observaron dos búferes en el mismo caso. En ambos se preservaron los contenidos. La explicación de `--trust` por sí sola no determina la retención. Las incidencias de Nexo [#3](https://github.com/Hackerprod/Nexo/issues/3) a [#31](https://github.com/Hackerprod/Nexo/issues/31) seguían abiertas en la revisión probada.

## Ajuste del índice de etiquetas HTML

### Ejecución de C

[Plan aprobado por B](docs/etapas/06-indice-html-plan.md), SHA-256 `9e7bfe80c7a32d5accb2d1951114be1bf337090985d7a384eadf6bb39d4cadde`. Base de las tres comparaciones, Nexo.UI `898934b3ed0f185598029cdfc09435a71caf9509` con `ui` `4ab69b18199bda517ebad514c9ec25d5989da047a0bd10199e4ebe61a7b2ada8`. Manifiesto de los 97 archivos probados antes de añadir este registro, `647b155ad9873ab97165aa4dac4c6997e3ea63c08b25f2d67649099f0eebeae4`.

1. **Primera candidata**, `397955bf82704cec52664547570f493cdcce97cd173a4db4cc4930cb1ea7d051`. Marcaba las bajas y compactaba el mapa. Con un padre y 1 024, 8 192 y 32 768 hermanos únicos tardó un 7,0 %, 7,6 % y 8,5 % más. Con 32 antepasados y 24 000 únicos el aumento llegó al 17,2 %.
2. **Segunda candidata**, `961416ec34705f035918f96e0039800bf8df304c3725c96e5b374493dce8ca73`. Difería la inserción de la cima. Con 4 096 antepasados y 1 024 hermanos iguales redujo el tiempo un 82,5 %. Sin hermanos, en 24 parejas de 320 análisis, pasó de 1,021470 a 1,306568 ms. La mediana de los cocientes emparejados empeoró un 21,1 % y en el otro consumidor un 9,7 %. Con el nombre largo y 10 000 hermanos únicos con un hijo cada uno, empeoró un 4,3 %. Con 24 000 hermanos únicos con hijo bajo un solo padre hubo 3 428 compactaciones y resultados dispares según el consumidor.
3. **Tercera candidata**, `a11c193d158a16ce41a4e21ad435422f8ae47f8b6abf64fc78c051425b623ecb`, único cambio en [el bloqueo](tests/nexo.lock). La [pila privada](dom/html.n) guarda la cima de cada nombre y el orden de las primeras aperturas activas. Al retirar un sufijo, una celda vaciada queda fuera de los recorridos necesarios para alcanzar las cimas que quedan. El crecimiento conserva ese orden. No se tocaron el léxico, los atributos, las claves, la API ni los contratos públicos.

Nexo 0.9.0 `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` del clon de seguimiento tras `fetch`. Ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`. AetherUI `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Originales limpios. Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, GCC y G++ 14.2.0, Python 3.12.14.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch/chtmlv3
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
command -v nexo
nexo version
sha256sum "$(command -v nexo)" docs/etapas/06-indice-html-plan.md
(cd tests && nexo lock && nexo lock --check)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
git ls-files -co --exclude-standard -z | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
AETHER=../AetherUI CXX=g++ taskset -c 0,2,3,4 bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

### Pruebas del índice y del lector

`dom.html.TestOpenIndex` contrastó cada paso con una pila independiente y búsqueda inversa. Verificó el padre, cada marco, todos los homónimos anteriores, las cimas de 49 claves incluidas las ausentes, las celdas ocupadas y su orden. Con hashes idénticos de 64 bits a uno y con hashes que comparten los tres bits bajos, creció de 8 a 128 celdas. Cubrió el paso de la última celda a la cero, la retirada de sufijos, la reutilización tras volver a raíz y una traza de 1 024 operaciones con semilla `6062026`. En copias temporales se ejecutaron las dos pruebas internas de la pila y las claves en ambos modos. La prueba del índice rechazó 11 alteraciones, entre ellas perder la vuelta a cero, reconstruir por última aparición, omitir la restauración y dejar una celda retirada ocupada.

[RepeatedSiblings](tests/htmlchecks.n) verificó iterativamente los 4 096 antepasados, los 1 024 hermanos, el cierre ajeno dentro de `b`, el hijo `t`, el hermano de raíz `z` con estilo 5 123, los enlaces, la versión y el reemplazo. Con ambas versiones y en ambos modos coincidieron con el adaptador C++ los árboles completos de las 47 operaciones adicionales de la segunda candidata (11 223 filas) y de las cinco páginas (13 969 filas). El consumidor iterativo comprobó los nodos, estilos, enlaces y reemplazos de 34 fuentes sintéticas, incluidas las profundas.

### Sondeos, reservas e incidencias

Se verificaron los enlaces y el estado abierto de [#10](https://github.com/Hackerprod/Nexo/issues/10), [#12](https://github.com/Hackerprod/Nexo/issues/12), [#19](https://github.com/Hackerprod/Nexo/issues/19), [#20](https://github.com/Hackerprod/Nexo/issues/20), [#21](https://github.com/Hackerprod/Nexo/issues/21) y [#22](https://github.com/Hackerprod/Nexo/issues/22). La prueba tiene nombre detectable y carece de parámetros. En las reproducciones aisladas de `Map` persistieron los 11 cálculos del hash de una clave larga inicial frente a uno al final, la retención tras `Remove` hasta `Clear`, `NX-E1501` en el recorrido directo y `NX-E0412` con `Values` y `no_alloc`.

En copias de `nexo build main.n --no-hot --emit-c` recompiladas con `gcc -O2` se contaron las lecturas de `slots` de la pila, sin los mapas de atributos. El ensayo de #10 deja abiertos los 4 096 antepasados. Cada documento conservó un hijo de raíz y el número previsto de hijos del último antepasado.

| Pares | Base, y | Candidata, y | Base, y con k | Candidata, y con k |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 39 283 | 23 168 | 39 283 | 23 168 |
| 1 | 39 289 | 23 169 | 39 307 | 23 172 |
| 256 | 435 193 | 23 424 | 803 425 | 24 192 |
| 512 | 1 617 313 | 23 680 | 3 126 595 | 25 216 |
| 1 024 | 6 374 719 | 24 192 | 6 506 528 | 27 264 |

En el prefijo, la base leyó 21 592 celdas al buscar, 10 785 al insertar y 6 906 al reconstruir. Para 1 024 pares simples fueron 4 245 216, 1 066 691 y 6 906, más 1 055 906 en el segundo recorrido de `Remove`. En el prefijo de la candidata hubo 10 811 lecturas de búsqueda y, al crecer, 5 451 de tablas anteriores y 6 906 de tablas nuevas. Aparte, `order` recibió 4 096 inserciones y, al crecer, 5 451 lecturas y otras tantas escrituras. Cada par simple añadió una lectura de `slots` y una inserción y extracción de `order`. Con hijo, cuatro lecturas y dos inserciones y extracciones. Tras cada uno de los 3 586 pares se cotejó byte por byte el contenido lógico de ambas listas con el prefijo. No creció `slots`.

Los nombres de 100 000 letras se procesaron dos veces por documento para calcular el hash, al abrir y al cerrar con mayúsculas, incluso con otros 4 096 antepasados distintos y diez duplicaciones. Al cerrar 7, 8, 15 y 16 padres de nombres largos bajo un antepasado todavía activo, ninguna celda los señalaba. Sus datos seguían en el DOM. `--costs` verificó cero reservas para `Key.Hash`, `Locate`, `LocateValue` y `Close`. `Grow` tiene un sitio posible y `Enter` cuatro, incluido el crecimiento. `--trust` enumeró 17 operaciones de memoria de la biblioteca, sin módulos de confianza ni bibliotecas de C.

### Tiempos de ParseHtml

Copias aisladas y consumidores idénticos compilados con `nexo build main.n --no-hot --cc gcc` sin instrumentación. Se usó `std.time.Ticks` alrededor de `dom.ParseHtml`, con preparación, comprobación y liberación fuera del intervalo. Para cada carga se alternó el orden de los ejecutables en la CPU 1. Se excluyeron dos parejas iniciales y el primer análisis de cada proceso. Las 684 parejas medidas abarcaron 2 599 períodos del grupo de CPU, sin limitación. Se guardaron las muestras por proceso, tiempos de CPU y diferencias de `cpu.stat`. Las 1 508 filas de datos de `samples.csv` incluyen las parejas de calentamiento. Las 210 de `summary.csv` desglosan los tiempos del análisis y de CPU por orden y en conjunto. La ejecución de `--both` fue posterior.

Cada carga sintética indica antepasados + hermanos. `k` señala un hijo adicional por hermano. En las filas «Largo» se abrieron 10 000 hermanos bajo un antepasado cuyo nombre tenía 100 000 letras. Los tiempos son medianas en ms por análisis con cuartiles primero y tercero entre corchetes. Se calculó Δ como `100 × (mediana(candidata/base) − 1)` sobre los cocientes de cada pareja. BC empieza por la base y CB por la candidata. Una victoria es una pareja en que la candidata tarda menos.

| Carga | Análisis × parejas | Base, ms | Candidata, ms | Victorias | Δ (%) | BC / CB (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 096 + 1 024 y | 8 × 24 | 7,794 [7,216–8,151] | 1,069 [1,011–1,154] | 24 | −85,5 | −85,3 / −86,0 |
| 4 096 + 1 024 y con k | 8 × 24 | 7,864 [7,297–8,707] | 1,183 [1,073–1,281] | 24 | −85,4 | −85,0 / −85,7 |
| 4 096 sin hermanos, memoria | 320 × 24 | 0,938 [0,921–0,970] | 0,779 [0,754–0,816] | 24 | −19,1 | −17,0 / −19,7 |
| 4 096 sin hermanos, archivo | 320 × 24 | 0,874 [0,863–0,906] | 0,812 [0,799–0,831] | 20 | −7,7 | −8,0 / −7,5 |
| 2 048 sin hermanos, memoria | 280 × 24 | 0,468 [0,457–0,499] | 0,377 [0,370–0,404] | 23 | −19,4 | −19,4 / −19,9 |
| 8 192 sin hermanos, memoria | 100 × 24 | 2,035 [1,950–2,127] | 1,580 [1,550–1,611] | 24 | −22,5 | −23,1 / −21,8 |
| 4 096 + 1 y | 220 × 24 | 1,078 [1,040–1,127] | 0,921 [0,875–0,994] | 22 | −16,8 | −12,6 / −19,1 |
| 10 000 homónimos | 96 × 24 | 2,585 [2,446–2,803] | 1,972 [1,878–2,087] | 24 | −24,3 | −25,3 / −24,1 |
| Largo, únicos con k | 64 × 24 | 5,697 [5,081–6,022] | 3,947 [3,774–4,171] | 24 | −28,7 | −28,7 / −28,5 |
| 1 + 1 024 únicos | 110 × 24 | 0,211 [0,202–0,233] | 0,155 [0,140–0,176] | 23 | −25,7 | −26,2 / −24,2 |
| 1 + 8 192 únicos | 24 × 24 | 1,907 [1,775–2,046] | 1,405 [1,260–1,503] | 23 | −28,3 | −30,2 / −27,3 |
| 1 + 32 768 únicos | 6 × 24 | 7,411 [7,084–8,259] | 5,384 [5,209–6,037] | 22 | −28,1 | −28,5 / −28,1 |
| 1 + 24 000 de 12 nombres | 8 × 24 | 4,678 [4,488–5,316] | 3,772 [3,299–4,310] | 22 | −21,1 | −24,8 / −11,4 |
| 32 + 24 000 únicos | 8 × 24 | 5,592 [5,270–6,114] | 4,137 [3,892–4,801] | 22 | −27,8 | −27,7 / −27,8 |
| 1 + 24 000 p0 | 8 × 24 | 4,633 [4,388–5,112] | 2,945 [2,795–3,562] | 23 | −37,4 | −38,6 / −36,5 |
| 1 + 24 000 únicos con k | 48 × 24 | 10,566 [10,062–11,042] | 6,911 [6,520–7,117] | 24 | −33,5 | −34,7 / −32,6 |
| 32 + 24 000 únicos con k | 32 × 24 | 13,906 [13,297–14,427] | 7,126 [6,563–7,614] | 24 | −49,2 | −49,8 / −48,2 |
| 0 + 24 000 únicos con k | 48 × 24 | 10,241 [9,709–10,724] | 6,484 [6,274–6,879] | 24 | −35,2 | −35,2 / −35,5 |
| 0 + 24 000 p0 con k | 48 × 24 | 9,249 [8,494–10,068] | 5,884 [5,497–6,231] | 24 | −37,5 | −36,2 / −38,4 |
| 1 + 24 000 p0 con k | 48 × 24 | 8,819 [8,465–9,661] | 5,847 [5,599–6,310] | 24 | −35,9 | −35,9 / −34,9 |
| 32 + 24 000 p0 con k | 32 × 24 | 13,216 [13,054–13,729] | 5,784 [5,588–6,214] | 24 | −56,4 | −55,4 / −57,4 |
| 4 096 + 256 y | 32 × 12 | 1,393 [1,380–1,419] | 0,876 [0,848–0,881] | 12 | −38,2 | −38,6 / −37,3 |
| 4 096 + 512 y | 32 × 12 | 2,590 [2,577–2,680] | 0,888 [0,877–0,907] | 12 | −65,6 | −65,7 / −65,5 |
| 4 096 + 1 024 alternos | 20 × 12 | 4,340 [4,295–4,473] | 0,946 [0,926–0,964] | 12 | −78,3 | −78,2 / −78,3 |
| 4 096 + 256 alternos | 20 × 12 | 1,254 [1,214–1,294] | 0,945 [0,922–0,960] | 12 | −26,8 | −27,5 / −23,5 |
| 4 096 + 512 alternos | 20 × 12 | 1,941 [1,906–1,981] | 0,951 [0,930–0,957] | 12 | −50,6 | −49,7 / −53,5 |
| Largo, únicos | 16 × 12 | 2,651 [2,503–2,682] | 1,983 [1,958–2,068] | 12 | −21,1 | −24,7 / −20,0 |
| Largo, y | 16 × 12 | 2,687 [2,633–2,783] | 1,819 [1,762–2,384] | 12 | −30,5 | −32,3 / −19,3 |
| Largo, y con k | 16 × 12 | 4,524 [4,068–4,790] | 3,457 [3,147–3,617] | 12 | −23,7 | −22,7 / −24,3 |
| Login estático | 12000 × 12 | 0,00682 [0,00642–0,00696] | 0,00607 [0,00581–0,00639] | 12 | −10,9 | −10,7 / −10,9 |
| Login interactivo | 12000 × 12 | 0,00556 [0,00532–0,00572] | 0,00492 [0,00481–0,00510] | 11 | −10,0 | −11,8 / −8,9 |
| Registro | 12000 × 12 | 0,00681 [0,00664–0,00714] | 0,00626 [0,00610–0,00649] | 12 | −7,5 | −6,5 / −11,8 |
| Panel | 12000 × 12 | 0,00848 [0,00809–0,00894] | 0,00838 [0,00811–0,00858] | 7 | −3,2 | 0,3 / −7,7 |
| Flexbox | 48 × 12 | 4,559 [4,454–4,646] | 4,001 [3,723–4,124] | 11 | −14,4 | −15,0 / −14,3 |
| Panel (repetición) | 48000 × 24 | 0,00820 [0,00773–0,00877] | 0,00730 [0,00701–0,00760] | 21 | −10,8 | −10,1 / −12,5 |

La primera medición del panel dio signos distintos según el orden. Al repetir sin otras cargas, con tandas cuatro veces más largas y 24 parejas, mejoró en ambos órdenes. En las otras 33 cargas mejoró en ambos órdenes en la primera pasada. Para 4 096 antepasados y 1 024 pares simples, la mediana de CPU del proceso completo fue de 72,1065 ms para la base y 12,0165 ms para la candidata. El tiempo de proceso incluye preparación, calentamiento y control de la salida. Los resultados corresponden al equipo y a las entradas indicados. No se fijaron umbrales de tiempo en las pruebas.

### Memoria de la pila y del proceso

En el C generado, `sizeof(Open)` pasó de 112 a 104 bytes. El marco mantuvo sus 72 bytes. El descriptor del índice pasó de 56 a 48 bytes. Cada celda de `slots` ocupa 8 bytes, cada entrada de `entries` de la base 48 y cada elemento de `order` 8. Se observaron las capacidades físicas al abrir y cerrar y con ambas tablas vivas en cada crecimiento. Se excluyeron los encabezados del asignador, las cadenas y el propio DOM de los totales de vectores. Se verificaron `slots.Len() ≤ max(8, 3D)`, `cap(order) ≤ max(4, 2D)` y `cap(frames) ≤ max(4, 2H)` para los máximos de nombres distintos D y profundidad H.

Capacidades en elementos, en orden `frames / slots / entries` para la base y `frames / slots / order` para la candidata. Los máximos de bytes son simultáneos. El pico del índice incluye la tabla antigua hasta la transferencia de la nueva y el de los tres vectores añade los marcos.

| Carga | Capacidades base | Capacidades candidata | Pico índice, B / C (bytes) | Pico tres vectores, B / C (bytes) |
| --- | ---: | ---: | ---: | ---: |
| Cadena 4 096 | 4096 / 8192 / 4096 | 4096 / 8192 / 4096 | 262 144 / 131 072 | 557 056 / 425 984 |
| 4 096 + 1 024 y | 8192 / 8192 / 8192 | 8192 / 8192 / 8192 | 458 752 / 131 072 | 1 048 576 / 720 896 |
| 4 096 + 1 024 y con k | 8192 / 16384 / 8192 | 8192 / 8192 / 8192 | 524 288 / 131 072 | 1 114 112 / 720 896 |
| Cadena 8 192 | 8192 / 16384 / 8192 | 8192 / 16384 / 8192 | 524 288 / 262 144 | 1 114 112 / 851 968 |
| 10 000 homónimos | 16384 / 8 / 4 | 16384 / 8 / 4 | 256 / 96 | 1 179 904 / 1 179 744 |
| 0 + 24 000 únicos con k | 4 / 8 / 8 | 4 / 8 / 4 | 448 / 96 | 736 / 384 |
| 32 + 24 000 únicos con k | 64 / 128 / 128 | 64 / 64 / 64 | 7 168 / 1 024 | 11 776 / 5 632 |
| Largo, únicos con k | 4 / 8 / 8 | 4 / 8 / 4 | 448 / 96 | 736 / 384 |
| Ambos login y registro | 4 / 16 / 8 | 4 / 8 / 4 | 512 / 96 | 800 / 384 |
| Panel | 8 / 16 / 8 | 8 / 8 / 4 | 512 / 96 | 1 088 / 672 |
| Flexbox | 16 / 32 / 32 | 16 / 16 / 16 | 1 792 / 256 | 2 944 / 1 408 |

Durante las primeras 4 096 aperturas, la duplicación mayor de `slots` solapó 4 096 y 8 192 celdas (98 304 bytes). Con el primer hermano se duplicaron las capacidades físicas de `frames` y `order` de 4 096 a 8 192. Aumentaron sus reservas en 294 912 y 32 768 bytes respectivamente. Los hermanos posteriores las reutilizaron. El coste constante por par observado en #10 se refiere a los sondeos.

El pico residente del proceso completo se midió con `wait4` en KiB para 39 entradas. Por entrada y pasada se tomaron tres parejas compiladas (mediana), una en ejecución directa y sendos controles que preparaban la misma fuente sin llamar al analizador. La primera pasada, con limitación de CPU del grupo, dio una mediana de las diferencias de 0 KiB en compilado y +380 KiB en directo (+336 KiB en la preparación directa). Se conservó y se repitió invirtiendo el orden inicial. En la repetición solo un control de preparación registró limitación y se midió de nuevo la pareja. La tabla recoge la segunda pasada. Las columnas indican base / candidata.

| Carga | Preparación compilada | Con DOM compilado | Preparación directa | Con DOM directo |
| --- | ---: | ---: | ---: | ---: |
| Cadena 4 096, archivo de 27 571 bytes | 768 / 768 | 2 176 / 2 048 | 26 616 / 26 900 | 26 680 / 26 884 |
| 4 096 + 1 024 y | 768 / 768 | 2 304 / 2 176 | 27 432 / 27 540 | 27 348 / 27 620 |
| 4 096 + 1 024 y con k | 768 / 768 | 2 560 / 2 304 | 27 256 / 27 584 | 27 444 / 27 704 |
| 10 000 homónimos | 896 / 896 | 3 456 / 3 456 | 28 080 / 28 612 | 28 144 / 28 436 |
| 0 + 24 000 únicos con k | 1 792 / 1 792 | 8 896 / 8 892 | 39 876 / 40 536 | 39 924 / 40 256 |
| 1 + 32 768 únicos | 1 792 / 1 792 | 6 312 / 6 312 | 38 904 / 39 912 | 38 856 / 39 920 |
| Largo, únicos con k | 1 536 / 1 536 | 4 668 / 4 668 | 36 248 / 36 692 | 36 276 / 36 544 |
| Login estático | 768 / 768 | 768 / 768 | 26 696 / 26 944 | 26 600 / 27 092 |
| Login interactivo | 768 / 768 | 768 / 768 | 26 484 / 26 972 | 26 660 / 26 896 |
| Registro | 768 / 768 | 768 / 768 | 26 604 / 26 936 | 26 556 / 27 032 |
| Panel | 768 / 768 | 768 / 768 | 26 680 / 26 936 | 26 712 / 26 868 |
| Flexbox | 1 664 / 1 664 | 5 360 / 5 360 | 37 492 / 38 256 | 37 592 / 38 372 |

En la repetición, el pico compilado bajó en 18 entradas, fue igual en 19 y subió en dos bajo el nombre largo (+4 KiB con nombres únicos y +24 KiB con `y` y un hijo). En directo, con la CLI y el intérprete incluidos, subió en las 39 entradas, con mediana de +308 KiB. El control de preparación directa ya aumentó una mediana de 332 KiB. Estos máximos corresponden a procesos distintos y no se pueden restar para aislar la memoria del DOM.

### Comparación de las nueve etapas

Pasaron las 19 pruebas anteriores y `dom.html.TestOpenIndex`, el formato de 48 archivos, la comprobación de ambos paquetes, el bloqueo, los originales de AetherUI, los nueve ejemplos en ambos modos y los cuatro rechazos de propiedad y privacidad. Las semillas, recuentos y [ocho huellas SHA-256](#mediciones-y-huellas) de entrada, referencia y ambas salidas coincidieron con los de la etapa 9 de la base. En cada serie se rechazaron 61 cambios de filas, 40 copias inválidas de coincidencias y 80 de declaraciones.

| Serie | Casos HTML | Filas HTML por modo | Total por modo | Diferencias |
| --- | ---: | ---: | ---: | ---: |
| Habitual | 2 522 | 13 092 | 172 505 | 0 |
| Ampliada | 5 532 | 42 468 | 770 333 | 0 |

Los tiempos de los consumidores completos incluyen su E/S. En la serie habitual fueron 17,836 s y 40 508 KiB en directo, 0,169 s y 8 320 KiB en compilado. En la ampliada fueron 179,913 s y 101 536 KiB en directo, 1,788 s y 54 448 KiB en compilado. Coincidieron con otros controles.

La evidencia de C se conservó por separado en `indice-html-c-evidencia.zip`, SHA-256 `1e60c527ad7b71b01ae19a660369bb7f5b53433d119c39cd785030915be95f6b`. Incluye el manifiesto, los cambios respecto a `898934b`, los programas de reproducción, las muestras, los resúmenes por orden, los contadores y los registros. Se verificaron sus huellas y la reconstrucción de los 97 archivos en una carpeta nueva.

### Validación independiente de D

**PASS** sobre el manifiesto de 97 archivos `03162f4eeb6bbdc94b092c7092d1dccd82d9922e6acab30bc38394bc4338ab67`, antes de añadir este dictamen, con el paquete `a11c193d158a16ce41a4e21ad435422f8ae47f8b6abf64fc78c051425b623ecb`. D verificó el bloqueo, el formato de 48 archivos, los costes, la confianza y las 20 pruebas. Repitió `bash scripts/check.sh --both`. Coincidieron las ocho huellas de la etapa 9, las 172 505 y 770 333 filas por modo y los recuentos HTML. Se detectaron las 61 alteraciones y las 40 y 80 copias inválidas en cada serie. Pasaron los nueve ejemplos y cuatro rechazos externos. El consumidor ampliado empleó 171,988 s y 101 600 KiB en ejecución directa, 1,604 s y 54 644 KiB en compilada.

D confirmó los 49 perfiles de contadores por revisión, la simulación de [#10](https://github.com/Hackerprod/Nexo/issues/10) y la detección de once mutaciones. Una prueba propia con 173 claves de igual hash vació dos veces 512 celdas. Otras 202 operaciones, con semilla `412062026`, dieron 26 817 filas idénticas a AetherUI en ambas revisiones y modos. También se comprobaron 32 768 niveles y 1 024 grupos de homónimos, incluso con pila nativa de 512 KiB. No hubo reservas en 547 105 llamadas a `Current`, 539 963 a `Locate`, 85 488 a `LocateValue`, 484 430 a `Close` y 23 548 a `Key.Hash`.

En la repetición de D mejoraron las 34 cargas en ambos órdenes. La candidata ganó 670 de 684 parejas compiladas sin limitación de CPU, incluidas 24 parejas adicionales del panel. Con 4 096 antepasados y 1 024 pares simples, las medianas e intervalos intercuartílicos fueron 7,975 [7,032–9,632] y 1,092 [0,927–1,331] ms por análisis. La mediana del cambio por pareja fue −86,2 %, con −85,7 % y −87,4 % por orden. Con hijo fue −85,6 %. En la cadena sin hermanos el cambio fue −19,9 % con fuente construida y −9,1 % con archivo.

D obtuvo dos series de picos residentes sobre 39 cargas. Repitió las parejas afectadas por limitación de CPU. En ambas la mediana de la diferencia compilada fue 0 KiB y tres cargas subieron 4 KiB. En directo la mediana aumentó 368 y 352 KiB. La preparación sin análisis aumentó 300 y 384 KiB. Esas diferencias corresponden al proceso completo.

La coordinación repitió por separado la serie ampliada con GCC y ASan + UBSan, incluida la comprobación de fugas, y una ejecución nativa con pila de 512 KiB. Las dos dieron la huella publicada de la serie ampliada. Otro consumidor contrastó 106 199 entradas, con 1 275 001 filas por modo, en ejecución directa, compilada y con los mismos detectores. En 347 páginas y 2 428 entradas de texto literal, el orden, el identificador y los bytes de 6 550 elementos `style` coincidieron con `dom_style_source` de AetherUI.

En una copia de prueba con hash fijo 65 535, los 1 384 documentos de la traza de cierres conservaron 106 509 filas al analizar y otras tantas al reemplazar, tanto en ejecución directa como compilada. Con el hash de producción y 4 096 antepasados, la instrumentación independiente del C generado contó 1, 4, 5, 9 y 3 lecturas adicionales de celdas por repetición para pares simples, pares con hijo, cierre de antepasado, dos nombres alternos y homónimos anidados. Se midieron 0, 1, 2, 256, 512 y 1 024 repeticiones. La tabla permaneció en 8 192 celdas. Esta mejora local no resuelve [#10 en Nexo](https://github.com/Hackerprod/Nexo/issues/10).

Se volvieron a comprobar los originales y la revisión de Nexo. Las incidencias [#23](https://github.com/Hackerprod/Nexo/issues/23) y [#24](https://github.com/Hackerprod/Nexo/issues/24), confirmadas durante la preparación del registro de propiedades, afectan a listas constantes. Este índice utiliza listas mutables de enteros.

## Etapa 9 · Lectura de declaraciones CSS y estilos en línea

### Ejecución de C

[Plan aprobado por B](docs/etapas/09-declaraciones-plan.md), SHA-256 `ac52fb5496c7a0cc8757a0744ef5beaefd74f0362fc95573c058bca2db8bcbe0`. Base de Nexo.UI `557ba5244810e1afa57436ab02707f06a8b999de`. El manifiesto de los 96 archivos de la copia probada, antes de actualizar este registro, dio `1405c60b0eb402018ea359e3ba4b32b102c6bedfda11f6cdc44a394a54701930`. En el bloqueo del consumidor solo cambió la huella SHA-256 del paquete `ui`, ahora `4ab69b18199bda517ebad514c9ec25d5989da047a0bd10199e4ebe61a7b2ada8`.

Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` tras actualizar el clon independiente. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, GCC y G++ 14.2.0, Python 3.12.14. Comandos desde la raíz de Nexo.UI.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
command -v nexo
nexo version
cat nexo.rev
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
sha256sum docs/etapas/09-declaraciones-plan.md
(cd tests && nexo lock && nexo lock --check)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
git ls-files -co --exclude-standard -z | sort -z | xargs -0 sha256sum | sha256sum
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

### Cobertura y comparación

Pasaron el formato de los 48 archivos Nexo, la comprobación de ambos paquetes, el bloqueo y las 19 pruebas internas. Las siete nuevas cubren la búsqueda acotada del NUL, UTF-8, escapes, colas de token, componentes exteriores, fases de `var()`, enmascarado y publicación atómica. Los [controles del consumidor](tests/declarationchecks.n) comprobaron la vida de los resultados tras cambiar o destruir la fuente y el documento, la identidad de nodos ajenos o antiguos, el atributo vacío o ausente, elementos separados, lecturas sin mutación, límites inline e índices de byte inválidos.

El [catálogo](scripts/declaration_cases.py) se genera una vez por serie. El [adaptador](tests/declaration_reference.cpp) y el [consumidor](tests/declarationcases.n) reciben los mismos intervalos, incluidos NUL internos. El [comparador](scripts/compare.py) comprueba el esquema y coteja cada canal por flujo. Se excluyen las cabeceras de sección.

| Etapa | Habitual, run | Habitual, build | Ampliada, run | Ampliada, build |
| --- | ---: | ---: | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 | 8 390 | 8 390 |
| 2 · Flex | 4 369 | 4 369 | 89 795 | 89 795 |
| 3 · Longitudes | 3 415 | 3 415 | 21 415 | 21 415 |
| 4 · Colores | 7 360 | 7 360 | 34 351 | 34 351 |
| 5 · DOM | 4 585 | 4 585 | 13 674 | 13 674 |
| 6 · HTML | 13 092 | 13 092 | 42 468 | 42 468 |
| 7 · Selectores | 88 784 | 88 784 | 264 430 | 264 430 |
| 8 · Coincidencias | 10 368 | 10 368 | 30 068 | 30 068 |
| 9 · Declaraciones | 32 142 | 32 142 | 265 742 | 265 742 |
| Total | 172 505 | 172 505 | 770 333 | 770 333 |

Cero diferencias por modo. En las etapas 2 a 8 se mantuvieron las semillas `72134`, `39173`, `48197`, `5052026`, `6062026`, `0x5E1EC707` y `827031`. Las 2 248 consultas de coincidencia habituales pasaron a 5 448 en la ampliada, incluidas las 3 200 aleatorias.

Los 3 942 casos habituales de declaraciones incluyen los 41 fragmentos léxicos por separado y sus 1 681 parejas, los 128 bytes ASCII en ocho posiciones, Unicode, escapes, comentarios, nombres ordinarios y personalizados, prioridades, recuperación y atributos de DOM y HTML. Los 11 cuerpos de RegistrationView conservaron sus blancos y sus 45 declaraciones tanto por separado como tras buscar anfitriones con los 11 preámbulos y el HTML original. Nueve consultas dieron un anfitrión. Las otras dos, `.submit-button` y `.submit-button.highlighted`, dieron cero con la clase sin interpolar.

La ampliada reunió 8 972 casos. La semilla `927031` añadió 5 000 fuentes distintas de hasta 256 bytes. En 2 566 se publicaron elementos sin errores léxicos ni segmentos mal formados. Hubo 2 407 con errores y en 890 se comprobó la publicación de un elemento tras un segmento mal formado. Las 30 cargas adicionales cubrieron los dos lados de los límites de 16 MiB y 65 536 segmentos, NUL temprano y en el límite, concurrencia de ambos errores, segmentos vacíos y mal formados, 20 000 bloques, 10 000 llamadas anidadas de `var()`, 10 000 identificadores y 10 000 comas exteriores, nombres, comentarios y URL de 200 000 bytes y una secuencia de 45 000 escapes. Las recetas de límites verificaron cada elemento internamente antes de comparar los recuentos.

En cada serie se rechazaron las 61 alteraciones de filas, las [40 copias inválidas de coincidencias](scripts/match_negative.py) y las [80 de declaraciones](scripts/declaration_negative.py). Las últimas incluyen daños individuales de cada modo y errores idénticos en los tres canales, como posiciones dentro de UTF-8, recuentos imposibles, desorden y pérdida del salto final. El [consumidor aislado](scripts/examples.py) comprobó los nueve ejemplos por separado y los ejecutó juntos en los dos modos sin AetherUI. La nueva salida fue `2 color var(--Ink) true true true`. Se conservaron los rechazos `NX-E0201` y tres `NX-E1308`.

En una comprobación temporal del transporte, cada modo aceptó un control válido y rechazó diez variantes defectuosas. Incluían una sección ausente, desconocida o vacía, una operación desconocida, un identificador repetido, UTF-8 inválido, hexadecimal ilegible, un índice dentro de un escalar, un índice negativo y una línea sobrante.

### Originales y enlaces verificados

El [puente](tests/declaration_bridge.cpp) incluyó `style_source_compiler.cpp` una vez para llamar a sus cinco auxiliares internos. Su objeto se compartió con las etapas 7 y 9. El [registro privado sellado](tests/declaration_compiler.cpp) contrastó `compile_declarations`, `style_source_compile_inline` y `style_source_compile` mediante cuerpos equilibrados. Se verificaron el orden, los descartes de nombres desconocidos, la prioridad, el vector de contenido de hoja, los dos nombres de backdrop, la alternativa original de propiedades personalizadas, el recorte específico de `str_trim`, una propiedad individual diferida y la aceptación y rechazo de abreviadas pendientes. Fallar por bytes o segmentos dejó intactos los centinelas, el presupuesto y el contador de reglas.

Se compilaron los originales con C++20, aserciones activas, `-pthread -ffunction-sections -fdata-sections` y `-Wl,--gc-sections`. La referencia de declaraciones se ejecutó en la localidad C. Cada nombre de la última columna corresponde a un objeto `.o`.

| Ejecutable o fuente | Resultado | Objetos enlazados |
| --- | --- | --- |
| `test_important_tokens.cpp` | 456 comprobaciones | `css_variable_tokens` |
| `test_pending_declaration_syntax.cpp` | 50 válidos, 41 inválidos, profundidad, fin y presupuesto | `css_variable_tokens` |
| `test_shorthand_compiler.cpp` y `declaration_compiler.cpp` | 125 comprobaciones del original y contraste del registro | `style_source_compiler`, `selector_parser`, `rule_index`, `media_condition`, `css_variable_tokens`, `css_length`, `linear_gradient`, `color_rgba`, `aether_abi` |
| `test_background_layers.cpp` | Salida 0, sin resumen numérico | `background_layers`, `linear_gradient`, `color_rgba`, `css_variable_tokens`, `css_length`, `aether_abi` |
| `test_css_variable_boundaries.cpp` y [`declaration_strings.cpp`](tests/declaration_strings.cpp) | 57 991 comprobaciones y cuatro funciones de cadenas | `css_variable_tokens`, `variable_resolver`, `frozen_runtime_metadata`, `frozen_c_string` |
| `declaration_reference.cpp` | Referencia de ambas series | `style_source_compiler`, `css_variable_tokens`, `selector_parser`, `selector_matcher`, `aether_abi`, `document_node`, `element_node`, `node`, `html_parser` |

Los cinco originales nuevos se ejecutaron completos. De `test_css_variable_strings.cpp` se ejecutaron únicamente `string_decoder`, `identifier_decoder`, `lexical` y `string_hex_spans`. El símbolo `FrozenCString::view()` del resolutor requirió `frozen_c_string.o`. Los casos de `test_css_component_consumers.cpp`, `test_custom_property_case.cpp`, `test_important.cpp` y `test_stylesheet_eof_compiler.cpp` sirvieron para preparar entradas dirigidas. La sustitución de variables, las gramáticas de propiedades y el cálculo de estilos siguen fuera de la biblioteca.

En pruebas adicionales con copias temporales instrumentadas, los bytes y el orden de 455 entradas de prioridad y 91 de sintaxis pendiente coincidieron con el catálogo. El único caso de prioridad fuera de UTF-8 comienza por `FF` y se ejecutó en el original. También se comprobó la presencia de las 80 fuentes representables distintas entre 88 capturadas en las cuatro funciones de cadenas y de 70 entradas entre las 73 pruebas de URL de `test_background_layers.cpp:23–75`. Las restantes contienen UTF-8 inválido.

Otra serie temporal combinó las 512 variantes de mayúsculas y minúsculas de `important` con escapes de seis cifras y CRLF por letra. Se compararon la palabra de 81 bytes y la que añadía una letra, los valores de propiedades personalizadas con este marcador, escapes en los límites de escalares y consultas en fronteras UTF-8 dentro de tokens. Los 2 706 casos dieron 10 674 filas idénticas por modo, con SHA-256 `da43ebf2876b846664707df36cccc3b68d89de2e6e6c99f4735fd0a9fe364141` para cada salida con su cabecera.

### Costes, confianza y carencias

En [el lector de bloques](declaration/block.n), una pasada identifica los comentarios y otra separa los segmentos. Se prepara un búfer de enmascarado solo al encontrar un comentario, conservando cada LF y el número de bytes. Las pasadas de nombre, prioridad, detección y validación trabajan sobre intervalos disjuntos entre declaraciones. Cada apertura añade como máximo un marco por pasada y cada cierre lo retira una vez. Los nombres y los escapes se leen por índices de byte. El reconocimiento de la palabra `important` limita la decodificación a 81 bytes, el máximo de nueve escapes con sus terminadores CRLF. Los intervalos de los resultados conservan su almacenamiento aunque se suelte el dueño original.

Para N bytes efectivos, D de profundidad, K elementos y Z bytes de resultados, el trabajo amortizado es `O(N + K + Z)` y el espacio con los resultados es `O(N + D + K + Z)`. La búsqueda de `style` añade `O(log(A + 1))` para A atributos. Ningún recorrido ni liberación depende de una pila de llamadas proporcional a la entrada. No se garantiza recuperación si se agota la memoria.

`nexo check --costs` verificó que `TokenAt` y `HasVariable` no reservan. Las pilas crecen con `Push` solo al abrir bloques, con raíz implícita en `ValidPending`. El enmascarado puede reservar al convertir a bytes y a texto. Los decodificadores pueden ampliar su búfer y materializar una cadena. Los resultados pueden reservar al cortar textos y ampliar listas de declaraciones, componentes o partes. Se transfieren las listas con `move` y se reciben los bloques por `view`. `nexo check --trust` no encontró módulos de confianza ni bibliotecas de C. Enumeró 17 operaciones de memoria de la biblioteca estándar al comprobar el paquete completo.

En la revisión probada se reprodujeron las siguientes carencias de Nexo. Las tres primeras se abordan en el [auxiliar UTF-8](https://github.com/Hackerprod/Nexo.UI/blob/898934b3ed0f185598029cdfc09435a71caf9509/declaration/textual.n) sobre `String` válido.

- [#7](https://github.com/Hackerprod/Nexo/issues/7). `Bytes.PushScalar` dio `NX-E1402`. `Emit` añade directamente entre uno y cuatro bytes por escalar válido.
- [#8](https://github.com/Hackerprod/Nexo/issues/8). `String.ScalarAt` dio `NX-E1402`. `Scalar` usa `ByteAt` en una frontera comprobada y avanza por los bytes de continuación.
- [#9](https://github.com/Hackerprod/Nexo/issues/9). `Bytes.Append` con una porción de `String` dio `NX-E0102` al exigir `Slice<U8>`. `Identifier` usa `ByteAt` y `Push` para los tramos literales cuando un escape exige decodificación. Las entradas sin escapes pueden compartir el texto original.
- [#13](https://github.com/Hackerprod/Nexo/issues/13). `SliceBytes` copia el intervalo en `run`. Se evita cortar la fuente completa antes de buscar un NUL.
- [#16](https://github.com/Hackerprod/Nexo/issues/16). `String.IndexOf` no permite acotar el fin de la búsqueda. Para fuentes mayores que el límite se buscan bytes por tramos completos de UTF-8.

Se mantienen los antecedentes [#3](https://github.com/Hackerprod/Nexo/issues/3), [#4](https://github.com/Hackerprod/Nexo/issues/4), [#5](https://github.com/Hackerprod/Nexo/issues/5) y [#6](https://github.com/Hackerprod/Nexo/issues/6).

### Mediciones y huellas

Un consumidor aislado de `nexo build` repitió 32 768 veces el par `--Ink:x/**/y; COLOR:var(--Ink) !important;`, para un total de 1 376 256 bytes y 65 536 declaraciones. Tras un calentamiento, se cronometraron 21 llamadas a `Parse` con `std.time.Ticks`. La creación de la fuente y la verificación posterior de todos los elementos quedaron fuera de esos intervalos. La mediana fue 126,759 ms, el mínimo 67,896 ms y el máximo 170,826 ms. El proceso completo duró 2,770 s y alcanzó 12 372 KiB de memoria residente.

Las mediciones del consumidor agregado incluyen ejecución y E/S. Excluyen la compilación, la generación de catálogos y la comparación. Se usaron el reloj monotónico y el máximo residente del proceso hijo en Linux. Hubo otras tareas en paralelo. No se imponen umbrales de tiempo.

| Serie | Modo | Segundos | Pico residente en KiB |
| --- | --- | ---: | ---: |
| Habitual | run | 20,216 | 40 140 |
| Habitual | build | 0,187 | 8 320 |
| Ampliada | run | 163,624 | 100 744 |
| Ampliada | build | 1,541 | 54 484 |

Las huellas abarcan los archivos completos de cada serie, incluidas sus cabeceras. Las primeras etapas admiten representaciones textuales distintas de valores numéricos equivalentes. Cada fila de la etapa 9 se exige idéntica byte por byte.

| Serie | Canal | SHA-256 |
| --- | --- | --- |
| Habitual | `input` | `8d57825bd83c7db7d108be0086159afa30c546df3071b15fb9880f26e56260b5` |
| Habitual | `expected` | `1c7a94f1d1c89c4f3285022f7399fa9917bc6eecaa5e3db3a84324e2310193d1` |
| Habitual | `run` | `0d564232b2f22066e6431705ce57f861a01e912877d8b2b2a5174efda9f13c83` |
| Habitual | `build` | `0d564232b2f22066e6431705ce57f861a01e912877d8b2b2a5174efda9f13c83` |
| Ampliada | `input` | `6e410cdef1d1eeb5a25c32738b93949018d3843c47dba0f03ebafedcfb378bd8` |
| Ampliada | `expected` | `481419dfaca6cede6664e1092f4a8079aa97a8f97e0aa9a4f675bb1d8e181920` |
| Ampliada | `run` | `c44765abd33e84ccc2cdf303fbacd4eceb2c3e279f3af78a81876a0079596f1f` |
| Ampliada | `build` | `c44765abd33e84ccc2cdf303fbacd4eceb2c3e279f3af78a81876a0079596f1f` |

Ambos árboles originales quedaron sin cambios.

### Corrección tras la revisión de D

D emitió `FAIL` sobre el manifiesto `c05fc283475b8ff4bbbf8ab860db80fbd720ea2a62d3163ea3dc382023d2b4fa`, paquete `a789cfb7ae8ca5f8725d2ba3498a1b06d068257f641727c1604989f0a0cbbe33`. Encontró una copia proporcional a la cola descartada y tres corrupciones de esquema que pasaban si se repetían en todos los canales. Los recuentos, huellas y mediciones anteriores corresponden a la repetición completa tras corregirlos.

En [`EffectiveBytes`](declaration/block.n), `IndexOf` busca el primer NUL directamente si el texto cabe en el límite. Para textos mayores se examinan tramos disjuntos que empiezan en 16 bytes y duplican su anchura hasta 64 KiB. Cada extremo se retrasa como máximo tres bytes para respetar UTF-8. La suma de las longitudes examinadas es lineal en el prefijo efectivo, incluso si `SliceBytes` copia cada tramo. Se comprueba el byte del límite por separado. Si la cola descartada supera al prefijo, `Append` sobre texto vacío permite conservar solo el prefijo al liberar la fuente en la revisión probada. `nexo check --costs` muestra tres posibles reservas en `Effective` contando la de los tramos, el corte del prefijo y su copia condicional.

`TestEffectiveBytes` cubre los cortes, el primer NUL, su ausencia antes del límite y un escalar que atraviesa los 16 MiB. Una copia aislada de las funciones de búsqueda superó otras 38 112 consultas por modo, con ocho patrones de texto, terminaciones de distintas anchuras y desplazamientos entre −8 y 14 alrededor de los bordes. Se aceptaron exactamente 16 777 216 bytes con y sin NUL a continuación. Se rechazaron un byte más, los tres cortes interiores de un escalar de cuatro bytes y 48 MiB sin NUL. Con 11 mediciones tras un calentamiento, la mediana de la búsqueda y extracción con el NUL justo en el límite fue de 6,368 ms en `run` y 0,304 ms en `build`.

Para `x:1`, un byte cero y colas de 0, 256, 65 536, 1 048 576, 16 777 216 y 33 554 432 bytes, se tomaron 21 mediciones de ocho llamadas a `Parse` tras calentar otro grupo. La fuente se construyó fuera del intervalo. En `run`, las medianas por llamada con las dos mayores colas bajaron de 1 187 319 y 1 467 680 ns a 72 281 y 76 742 ns. En `build` dieron 373 y 378 ns tras el cambio.

En otra ejecución con `MALLOC_MMAP_THRESHOLD_=65536 strace -f -e trace=mmap,mremap,munmap,write`, dos escrituras delimitaron ocho lecturas por tamaño tras construir la fuente. Para las colas de 1, 16 y 32 MiB había ocho llamadas a `mmap` anónimas privadas de lectura y escritura en cada grupo de `run`. Reservaban 1 052 672 bytes por llamada para 1 MiB y 16 781 312 para las otras dos. Tras la corrección hubo cero en ambos modos. Esta observación no mide las reservas pequeñas del montón. La validación habitual funciona sin `strace`.

El [comparador](scripts/compare.py) exige el extremo completo de los prefijos numéricos publicados y comprueba los pares admitidos de `Kind` y `Serialization` para tokens y componentes. También verifica si los intervalos omitidos pueden alojar los segmentos declarados. Los [controles de copias](scripts/declaration_negative.py) pasaron de 68 a 80. Se incluyen `12px` con `NumericEnd = 1`, decimales y exponentes truncados, `Other` con `Whitespace` o `Ident` y cambios del índice de segmento incompatibles con los separadores presentes.

En una comprobación temporal se observaron 24 pares de tipo y categoría en la referencia ampliada. Los otros 176 se probaron sobre una fila de secuencia, una de componente y una de consulta aislada. Se rechazaron los 528 cambios simultáneos de los tres canales. Con signos, enteros, fracciones, exponentes y unidades, incluidos comienzos y finales multibyte, se admitieron los 480 extremos numéricos exactos y se rechazaron los otros 4 328.

### Validación independiente de D

**PASS** en la segunda revisión del manifiesto de 96 archivos `8f4ba7f27337b24ebc2c9137edd1bb0f69b03a30426378e925c0965f5e04bab4`, antes de añadir este dictamen. El paquete probado es `4ab69b18199bda517ebad514c9ec25d5989da047a0bd10199e4ebe61a7b2ada8`. La repetición independiente de `bash scripts/check.sh --both` terminó sin diferencias en 172 505 y 770 333 filas por modo. Coincidieron las ocho huellas con las de C. Pasaron las 19 pruebas internas, los originales previstos, nueve ejemplos, cuatro rechazos de propiedad y privacidad y, por serie, 61 alteraciones de filas y 40 y 80 copias inválidas de las etapas 8 y 9.

D repitió la validación de la etapa completa. Los casos de NUL con tres bytes efectivos y 16 MiB de cola pasaron de 42 568 KiB sin análisis y 58 932 KiB con análisis a 42 472 y 42 612 KiB, respectivamente, en ejecución directa. El comparador rechazó los fallos que motivaron la primera devolución, 98 563 sustituciones de extremos numéricos y 176 combinaciones incompatibles de categorías.

Las dos baterías adicionales de D, con semillas `721114` y `927114`, aportaron 6 549 y 18 032 casos con 126 411 y 59 046 filas idénticas por modo. Otras siete entradas cubrieron hasta 100 000 funciones `var()` y 299 997 aperturas mixtas. Las comprobaciones adicionales de fronteras, NUL y UTF-8 sumaron 520 en ejecución directa y 540 en el ejecutable. El adaptador C++ con los originales y el C emitido por Nexo pasaron por separado 451 228 filas de declaraciones con sanitizadores sin avisos. D reprodujo las carencias [#7](https://github.com/Hackerprod/Nexo/issues/7), [#8](https://github.com/Hackerprod/Nexo/issues/8), [#9](https://github.com/Hackerprod/Nexo/issues/9), [#13](https://github.com/Hackerprod/Nexo/issues/13), [#16](https://github.com/Hackerprod/Nexo/issues/16) y [#17](https://github.com/Hackerprod/Nexo/issues/17).

Un consumidor externo comparó 1 497 433 filas por modo con el motor original. Las 105 181 entradas incluían combinaciones de tokens, 44 233 casos aleatorios con semilla `897277`, fragmentos reales, búsquedas por desplazamiento, intervalos de bloques y 449 textos HTML. Coincidieron la ejecución directa, el ejecutable y el ejecutable con GCC, AddressSanitizer, detección de fugas y UndefinedBehaviorSanitizer. En el formulario de registro se tomaron explícitamente dos reglas y se alternó la clase del botón. Coincidieron las medidas 440 × 44 y los bits del color en los tres estados. Este ensayo no implementa la cascada general.

El consumidor de la serie ampliada reprodujo las 770 333 filas y la huella de salida de la tabla con esos sanitizadores y, por separado, con una pila nativa de 512 KiB verificada en el hilo de entrada. Otras pruebas con esa pila y en ejecución directa cubrieron 200 000 funciones `var()` anidadas, 200 000 escapes en nombres y URL, el límite de bytes con escalares multibyte y 65 536 segmentos. Al preparar la prueba de pila, una ruta errónea de un adaptador de GCC produjo una atribución incorrecta de la causa en la CLI de Nexo, registrada en [#17](https://github.com/Hackerprod/Nexo/issues/17). La prueba se repitió con la ruta corregida.

Comprobé por separado la retención de memoria en el ejecutable. Cada una de doce entradas distintas contenía tres declaraciones, dos con valores de más de 23 bytes, un NUL y 16 MiB de sufijo. Conservé los doce bloques y verifiqué nombres, valores y el total de 2 282 bytes efectivos tras liberar las entradas. La mediana del máximo residente de tres procesos por configuración, medida con `wait4`, bajó de 213 720 KiB en `a789cfb7` a 33 664 KiB en `4ab69b18`. Un único bloque alcanzó 33 408 y 33 544 KiB, respectivamente. El control reproduce las diferencias de almacenamiento de [#13](https://github.com/Hackerprod/Nexo/issues/13).

Por último, comparé la versión de desarrollo `f8703404`, con un marco inicial, y la candidata `4ab69b18`, con la raíz implícita. Al contar llamadas internas mediante `NX_COUNT` en una copia del C generado, el bloque de 45 declaraciones formado con los once cuerpos de `RegistrationView.view.css` pasó de 50 a 5 reservas. Para `ValidPending("1px")` se pasó de una a cero. El contador incluye las reservas internas de Nexo, incluso las que aprovechan memoria ya solicitada al sistema. En 28 parejas alternadas de 6 600 lecturas, la mediana de CPU fue de 213 y 204 ms, respectivamente. Otro bloque de siete propiedades pasó de 247 a 265 ms en 54 000 lecturas. Los tiempos varían con la carga y el orden de ejecución. La mejora reproducible es la reducción de reservas.

## Etapa 8 · Coincidencias de selectores en el DOM

### Ejecución de C

[Plan aprobado por B](docs/etapas/08-coincidencias-plan.md), SHA-256 `457aef74339c37b82df38d59e7785471083104b820aacefabee0fd3d961f3c24`. El plan parte de Nexo.UI `3725740d3a13f432c257b3a6eea2add896b91a4f`. La copia de trabajo incorpora la norma de reporte de `a5dd506137584cfe61d1b5ef22a04f37b29d852e` y los archivos del borrador `f0d5ec54eea2a62f08ca2d7b0b50b1749dfd2fbe`. El bloqueo del consumidor solo cambió en la huella SHA-256 de `ui`, ahora `fda84fdd752bc027b1c3ac81ca990a29cbe6fe386dafc70ea5c91f81b8abdc87`.

Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` tras actualizar el clon independiente. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14. Comandos desde la raíz de Nexo.UI.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
sha256sum docs/etapas/08-coincidencias-plan.md
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

### Comprobaciones y resultados

El formateador comprobó 40 archivos Nexo. Pasaron `nexo check` en biblioteca y consumidor, `nexo lock --check` en el consumidor y las 12 pruebas internas. Las tres nuevas prueban los extremos de An+B hasta el máximo de `I64`, la frontera de `:has` y el uso de dos columnas para 512 niveles lógicos con alternativas laterales.

Se ejecutó el [consumidor común](tests/main.n) una vez por modo en cada serie. El script compartió la compilación de los adaptadores, las pruebas de los originales, los ejemplos y un solo ejecutable generado con `nexo build`. Cada serie conservó su entrada y su referencia. Se excluyen las cabeceras de sección en los recuentos. Ambos árboles originales terminaron sin cambios.

| Etapa | Habitual, run | Habitual, build | Ampliada, run | Ampliada, build | Diferencias por modo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 | 8 390 | 8 390 | 0 |
| 2 · Flex | 4 369 | 4 369 | 89 795 | 89 795 | 0 |
| 3 · Longitudes | 3 415 | 3 415 | 21 415 | 21 415 | 0 |
| 4 · Colores | 7 360 | 7 360 | 34 351 | 34 351 | 0 |
| 5 · DOM | 4 585 | 4 585 | 13 674 | 13 674 | 0 |
| 6 · HTML | 13 092 | 13 092 | 42 468 | 42 468 | 0 |
| 7 · Selectores | 88 784 | 88 784 | 264 430 | 264 430 | 0 |
| 8 · Coincidencias | 10 368 | 10 368 | 30 068 | 30 068 | 0 |
| Total | 140 363 | 140 363 | 504 591 | 504 591 | 0 |

Las etapas 2 a 7 conservaron, respectivamente, las semillas `72134`, `39173`, `48197`, `5052026`, `6062026` y `0x5E1EC707`. La serie habitual incluye 2 522 casos de HTML y 7 047 fuentes de selectores. La ampliada incluye 5 532 y 10 253 respectivamente.

El [catálogo de coincidencias](scripts/match_cases.py) parte de las 46 entradas de política HTML y los 26 nombres ordinarios de AetherUI, 37 expresiones de posiciones y el HTML y los 11 preámbulos de RegistrationView. El [adaptador de referencia](tests/match_reference.cpp) contrasta las dos sobrecargas de `selector_match` para el sujeto y cada visita, con contexto nuevo por consulta. El [consumidor](tests/matchcases.n) usa las cuatro funciones públicas y comprueba cada identidad antes de imprimirla. Cada fila de entrada da lugar a una fila de salida, a la que se suman los resultados de cada rama y, en las listas, una unión por consulta.

| Serie | Operaciones | Compilaciones incluidas | Consultas incluidas | Resultados de rama | Uniones | Filas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Habitual | 7 622 | 2 087 | 2 248 | 2 652 | 94 | 10 368 |
| Ampliada | 19 522 | 5 287 | 5 448 | 8 152 | 2 394 | 30 068 |

En cada serie se comprobaron siete fallos de compilación y dos preámbulos válidos sin ramas. La semilla `827031` añadió 3 200 consultas distintas en 100 árboles con ediciones. De las consultas aleatorias, 1 222 acertaron sobre el sujeto y 1 978 dieron falso. En un ensayo temporal adicional con semilla `821034`, 80 árboles de 22 nodos de autor se sometieron a 1 154 separaciones y 725 inserciones o movimientos. Se probaron 3 200 listas de tres ramas con argumentos anidados desde tres pares de sujeto y raíz por lista. Las 9 600 consultas produjeron 59 026 filas idénticas a las de AetherUI por modo.

El [comparador](scripts/compare.py) rechazó 45 alteraciones independientes por serie. A las 37 anteriores se añadieron en la etapa 8 las de respuesta puntual, índice, cantidad e identidad de la fila 7, unión de la fila 10, orden y duplicado de la fila 23 y publicación de una lista vacía de la fila 38. [Otras 40 copias alteradas](scripts/match_negative.py) por serie probaron el rechazo de catálogos, operaciones, referencias, resultados y límites imposibles incluso al alterar simultáneamente las tres salidas. Se ensayaron por separado en ambos modos la ausencia o vaciado de la sección, truncamientos, falta de salto final, filas extra, desorden y cantidades excesivas. Otra prueba temporal alteró 27 campos de topología, compilación y resultados en cada modo por separado y en las tres salidas a la vez. Los 81 intentos fueron rechazados con diagnóstico de etapa 8.

El [script de verificación](scripts/check.sh) compiló una vez cada objeto del analizador y evaluador nativos, con aserciones activas y `-O1` para el evaluador y las dos pruebas de caché. Pasaron los originales anteriores, incluidas las 242 254 comprobaciones de selectores de la etapa 7. Los siete originales adicionales pasaron sin fallos.

| Prueba de AetherUI | Comprobaciones |
| --- | ---: |
| `test_selector_attribute_case` | 9 305 |
| `test_selector_attribute_values` | 68 906 |
| `test_selector_dom_boundary` | 50 |
| `test_selector_ancestor_ids` | 474 |
| `test_selector_adjacent_cache` | 1 742 141 |
| `test_selector_nth_cache` | 2 049 812 |
| `test_class_token_consumers`, 25 pares de configuraciones regionales | 14 501 |
| Total | 3 885 189 |

El [consumidor aislado](scripts/examples.py) comprobó por separado los ocho ejemplos del [README](README.md) y los ejecutó juntos en ambos modos sin AetherUI. El nuevo ejemplo imprimió `true 2 true`, con `menu` y `save` en ese orden. Se reprodujeron los rechazos de propiedad y privacidad, uno `NX-E0201` y tres `NX-E1308`.

### Costes, memoria y límites

Los [controles Nexo](tests/matchchecks.n) comprueban referencias ajenas, propietarios destruidos, traslado, reemplazo, ediciones y ramas y listas conservadas. En ambos modos de la serie ampliada, una cadena de 10 000 elementos `a` y un `b` final dio 10 000 resultados para `a:has(b)`, 9 999 para `a:has(a > b)` y ninguno para `a:has(.missing)`. Entre 10 000 hermanos alternados con texto y comentarios se verificaron los identificadores en orden antes y después de mover el primero al final. Se probaron además 10 000 tipos distintos, 10 000 niveles de cada función `:is`, `:not` y `:has`, 10 000 pasos y 10 000 ramas. Se combinaron 512 nodos con 512 niveles y se buscaron patrones repetitivos de 100 001 bytes sobre valores de 200 001, con y sin plegado ASCII.

`nexo check --costs` confirmó que `Nth`, `Identity`, `Accept`, `Follow`, `Has` y `Combine` no reservan. La construcción del plan, las filas del árbol, el mapa de primeras etiquetas cuando se necesita, las pilas explícitas, las columnas y la salida sí pueden reservar. Para `*=` con más de 16 bytes se prepara una tabla de prefijos KMP por operando, reutilizada en todas las filas. El informe `--trust` no encontró módulos de confianza ni bibliotecas de C en la biblioteca.

Cada enlace de la componente se visita un número constante de veces para preparar filas en preorden. El evaluador solo expande las ramas alcanzables. Una o dos pasadas por relación propagan la mayor profundidad de inicio. Una pasada inversa permite exigir en `:has` que ese inicio sea más profundo que el sujeto. Se evalúa primero el operando de mayor necesidad de columnas. Solo un empate exige otra columna, por lo que cada aumento requiere al menos el doble de hojas. Para `N` nodos, `S` pasos, términos y ramas, `L` bytes de patrones largos y `R` resultados, el trabajo estructural amortizado es `O(N × (S + 1) + L + R)` y el espacio con resultados es `O(S + L + N × (1 + log(S + 1)) + R)`. A ese trabajo se suman las consultas de atributos, el recorrido de bytes y el cálculo de hashes de las claves. Se supone coste esperado constante de las operaciones de mapa, aparte de sus claves.

La [incidencia Nexo #5](https://github.com/Hackerprod/Nexo/issues/5) limita el préstamo mutable simultáneo de dos posiciones de una misma lista. En [`Evaluate`](selector/evaluation.n) las columnas son `List<List<I64>>`. Se extrae la segunda con `Replace`, se combinan ambas y se devuelve por `move` a su posición. Durante la operación esa ranura queda vacía. Se conserva el almacenamiento de la columna y se evita copiar las filas. En la revisión de Nexo indicada se reprodujo `NX-E1105` con `Combine(edit columns[0], edit columns[1])` y se comprobó que la extracción temporal permite modificar ambas listas.

La medición del [consumidor completo](tests/main.n) abarca la ejecución y la E/S de cada serie. Se excluyen la generación de catálogos, la construcción del ejecutable y la comparación. Se usaron el reloj monotónico y el máximo residente del proceso hijo en Linux. Otras pruebas se ejecutaban en paralelo.

| Serie | Modo | Segundos | Pico residente en KiB |
| --- | --- | ---: | ---: |
| Habitual | run | 23,665 | 37 024 |
| Habitual | build | 0,219 | 8 448 |
| Ampliada | run | 82,467 | 59 516 |
| Ampliada | build | 0,919 | 26 632 |

Una medición aislada con un consumidor temporal de `nexo build` construyó la cadena anterior y compiló `a:has(a > b)` en 1,603 ms. Tras un calentamiento se midieron 21 llamadas a `FindAll` con `std.time.Ticks`, dejando la comprobación del orden de los 9 999 resultados fuera del intervalo. Mediana de 0,798 ms, mínimo de 0,736 y máximo de 1,145. El máximo residente del proceso completo fue de 10 240 KiB según `getrusage`. Son mediciones de este entorno, sin umbral de aceptación.

### Equivalencia de las tres invocaciones

La coordinación ejecutó `bash scripts/check.sh` y `bash scripts/check.sh --stress` por separado sobre los mismos 80 archivos. Antes de actualizar este registro, el SHA-256 del manifiesto de archivos en orden de ruta era `1639fa8524877754301ce5dbc356118b056bbfac70676f92598ed2654ccf3ae4` en ambas copias. Comparadas con `--both`, coincidieron todos los recuentos, los diagnósticos de los controles y las ocho huellas, emparejando siempre el mismo canal y serie. Las etapas numéricas iniciales admiten distintas representaciones textuales de una misma magnitud.

| Serie | Canal | SHA-256 |
| --- | --- | --- |
| Habitual | `input` | `226bb78599dad53762a3f374a50a4b7358697f2a306ac77450234fd7e0d2118e` |
| Habitual | `expected` | `8f6cee9c465d19f3c55f54c1e007b82135da176eba807ac93f1682a4bde2bc87` |
| Habitual | `run` | `d72aaeb96a22e7db55f9ca30eb223c039c793fb6c5fc0f39f11dd4ba1af33359` |
| Habitual | `build` | `d72aaeb96a22e7db55f9ca30eb223c039c793fb6c5fc0f39f11dd4ba1af33359` |
| Ampliada | `input` | `a003e1bdd790105f47463b4534575e482b602ec19aa2a5e59e334cf74c685c04` |
| Ampliada | `expected` | `ea5949c3174faa9299b4e8a298b966fdebd868f8be8a3b0e89fea8cc4bf7b1e0` |
| Ampliada | `run` | `d984e35ae45d62eaa0322660ab0dcbd38892827ee2e1ff194fba44e4dd505c0d` |
| Ampliada | `build` | `d984e35ae45d62eaa0322660ab0dcbd38892827ee2e1ff194fba44e4dd505c0d` |

### Validación independiente de D

**PASS** sobre los 80 archivos de la revisión `932e3e1b410bcf617938bd0360968081fdc1aa512bca05cdf9565d51c3191331` (SHA-256 del manifiesto ordenado antes de añadir este dictamen). D repitió `bash scripts/check.sh --both` y verificó las 140 363 y 504 591 filas por modo sin diferencias. Los diagnósticos, recuentos y ocho huellas coinciden con las ejecuciones independientes. En un ensayo adicional de D con semilla `17290008`, las 4 316 consultas produjeron 33 613 filas idénticas, con 1 915 aciertos puntuales. El comparador rechazó 150 alteraciones más. D reprodujo la limitación [#5](https://github.com/Hackerprod/Nexo/issues/5) y comprobó la solución con `Replace` y `move`.

Como comprobación adicional, un consumidor aislado recorrió 357 documentos, incluidas 347 entradas HTML del repositorio y el ejemplo de registro. Contrastó los resultados de 41 334 ramas compiladas con `selector_match` del original, con 5 032 060 pares de elemento y rama y 326 881 aciertos. Se ensayaron también cambios de estado, atributos, separaciones y reinserciones, hermanos, posiciones y anclajes de `:has`. Hubo coincidencia exacta en ejecución directa y compilada.

La misma comprobación y el consumidor común de la serie ampliada pasaron también al compilar con GCC, AddressSanitizer, detección de fugas y UndefinedBehaviorSanitizer. El consumidor común reprodujo las 504 591 filas y la huella de salida de la tabla. Estos controles externos complementan las pruebas versionadas.

## Etapa 7 · Compilación de selectores CSS

### Ejecución de C

[Plan aprobado por B](docs/etapas/07-selectores-plan.md), SHA-256 `ee30ccd13366a78300b6f6c998322917c3bfc41e9b2806e2485457c034c7bb17`. Base de Nexo.UI `53c120c282c03081af2c412bab5a43305e1f948a`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y la referencia `origin/main` del clon independiente. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

El SHA-256 de `ui` probado en el bloqueo del consumidor es `478297249463b617c39d6e6742f44b4c9240617f80a1c9f21b7b58c4a2dbf59f`. Solo cambió esa huella en `tests/nexo.lock`. El formateador reunió en una línea cada llamada a `Insets` de `Resolve` y `Border` en `box.n`. Se conservaron los argumentos y su orden. La consulta de `NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh` confirmó la coincidencia a las 19:12:58 UTC del 27 de diciembre de 2026 en el clon de seguimiento. Comprobaciones desde la raíz de Nexo.UI.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
git -C ../Nexo-seguimiento rev-parse origin/main
sha256sum docs/etapas/07-selectores-plan.md
nexo fmt box.n
nexo fmt . --check
(cd tests && nexo lock)
git diff -- box.n tests/nexo.lock
nexo check --costs
nexo check --trust
(cd tests && nexo check --costs --filter selectorchecks.Walk)
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

En las dos series pasaron el formato de los 34 archivos Nexo, `nexo check` en la biblioteca y el consumidor, `nexo lock --check` en el consumidor y las nueve pruebas de `nexo test`. A las seis anteriores se suman `selector.tokens.TestSelectorTokens`, `selector.parser.TestSelectorRollback` y `selector.parser.TestSelectorRecovery`. Los dos árboles originales terminaron sin cambios.

Cada serie genera un catálogo por etapa, ejecuta una vez el [consumidor común](tests/main.n) con `nexo run --no-hot`, compila una vez con `nexo build` y ejecuta el binario. Se compara cada salida con la misma referencia nativa. Las cifras excluyen las cabeceras de sección. La serie ampliada contiene la habitual.

| Etapa | Habitual, run | Habitual, build | Ampliada, run | Ampliada, build | Diferencias por modo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 | 8 390 | 8 390 | 0 |
| 2 · Flex | 4 369 | 4 369 | 89 795 | 89 795 | 0 |
| 3 · Longitudes | 3 415 | 3 415 | 21 415 | 21 415 | 0 |
| 4 · Colores | 7 360 | 7 360 | 34 351 | 34 351 | 0 |
| 5 · DOM | 4 585 | 4 585 | 13 674 | 13 674 | 0 |
| 6 · HTML | 13 092 | 13 092 | 42 468 | 42 468 | 0 |
| 7 · Selectores | 88 784 | 88 784 | 264 430 | 264 430 | 0 |
| Total | 129 995 | 129 995 | 474 523 | 474 523 | 0 |

Se conservaron los 2 522 y 5 532 casos de HTML y las semillas `72134`, `39173`, `48197`, `5052026` y `6062026` de las etapas 2 a 6. El [catálogo de selectores](scripts/selector_cases.py) incluye las cinco tablas de pseudos y los 46 atributos extraídos de AetherUI, los 11 preámbulos de RegistrationView con sus blancos finales, los 128 bytes ASCII en diez posiciones y las fronteras de 32 niveles y 65 536 bytes. La semilla `0x5E1EC707` genera 3 200 fuentes distintas entre sí de hasta 1 024 bytes. Otras seis entradas amplían los comentarios a 200 000 bytes y 10 000 comentarios consecutivos, y las magnitudes a 100 000 dígitos de ceros iniciales o de desbordamiento.

| Serie | Fuentes | Éxitos de Compile | Éxitos de CompileList | Éxitos de CompilePrelude | Éxitos del perfil |
| --- | ---: | ---: | ---: | ---: | ---: |
| Habitual | 7 047 | 3 256 | 4 168 | 3 914 | 2 400 |
| Ampliada | 10 253 | 3 352 | 6 988 | 5 682 | 3 934 |

El [adaptador C++](tests/selector_reference.cpp) llama a las cinco entradas nativas y comprueba con un centinela la publicación y el reinicio del diagnóstico. El [consumidor Nexo](tests/selectorcases.n) lee exclusivamente la API pública. Ambos contrastan el predicado del perfil con la compilación estricta y comprueban la universalidad del anclaje y el orden de especificidad entre ramas consecutivas. Hubo 257 preámbulos válidos sin ramas en cada serie. La ampliada produjo 41 012 cabeceras de operación, 65 886 filas de selector, 81 602 de paso, 29 093 de atributo y 46 837 de pseudo.

El [comparador](scripts/compare.py) rechazó los 26 cambios previos y otros 11 en copias independientes de filas de la misma pasada. En las filas 144 a 149 de `control-tree` detectó cambios de éxito, descarte, especificidad, dependencias, anclaje, relación, orden de IDs, modo del atributo, coeficiente An+B y presencia de un argumento vacío. En la fila 162 de `control-scroll` detectó el cambio de calificador. En una prueba temporal se rechazaron también ocho catálogos incorrectos y doce alteraciones de la estructura aplicadas por separado a cada modo y a las tres salidas a la vez, 44 rechazos adicionales. Un ensayo temporal de combinaciones léxicas y contextos con semilla `707117` añadió 31 136 fuentes distintas y 193 514 filas idénticas entre el ejecutable y C++.

Cada serie comparte un objeto de `selector_parser.cpp` entre el adaptador y los diez originales. Se reutilizan los objetos de CSS, color y ABI de las etapas previas. Los originales previos y los diez de la tabla finalizaron correctamente con las aserciones activas. H5 también ejercita medios y fallos de reserva del original.

| Prueba original | Comprobaciones |
| --- | ---: |
| `test_has_strict_list_parser` | 7 949 |
| `test_has_pseudo_element_parser` | 199 273 |
| `test_pseudo_name_parser`, modo completo | 13 896 |
| `test_selector_comments_parser` | 10 915 |
| `test_selector_escape_parser` | 337 |
| `test_selector_identifier_start_parser` | 2 670 |
| `test_selector_multiple_ids_parser` | 559 |
| `test_forgiving_empty_list_parser` | 5 645 |
| `test_selector_list_rule` | 962 |
| `h5_core_tests` | 48 |
| Total | 242 254 |

Los [controles propios de Nexo](tests/selectorchecks.n) verifican índices, transferencias, textos y referencias que sobreviven al origen, cambios con `PrepareUnique`, compilaciones intercaladas y los dos ejemplos de metadatos del plan. En ambos modos ampliados se recorrieron 10 000 niveles de `:is` y de `:has`, además de validar relativos profundos, el fallo interior de `:not`, cierres incompatibles, 10 000 pasos, 10 000 ramas, 10 000 IDs y la recuperación tras descartar una rama grande. Se conservaron 32 fuentes de más de 24 bytes seguidas de NUL y sufijos independientes de 1 MiB. En otra ejecución aislada, un binario que conservó 192 prefijos de 29 bytes y 96 resultados tras descartar ramas de 10 000 selectores alcanzó 10 592 KiB de memoria residente máxima según `getrusage` en Linux. Es una observación de ese proceso, sin garantía de recuperación ante agotamiento de memoria.

El trabajo amortizado y el espacio son lineales en la entrada efectiva y los datos construidos. Se delimita el prefijo antes de reservar. Una pasada enlaza aperturas, cierres y comas. La lectura semántica salta directamente al fin de cada función y entra en sus intervalos mediante marcos explícitos. Cada parte relativa de `:has` se inicia en su intervalo. Los cuerpos de An+B admiten un número constante de pasadas y carecen de subanálisis lógico. Cada paso se invierte una vez en su lista. Cada registro se confirma o se retira hasta la marca, incluyendo los argumentos ya cerrados. Si se retiraron filas, una compactación al publicar evita retener la capacidad sobrante de las tablas. La última referencia libera listas de profundidad fija sin seguir los índices lógicos.

El informe de costes confirmó las 17 consultas públicas y el recorrido `selectorchecks.Walk` sin reservas. El constructor puede reservar para índices, marcos, tablas, búferes y valores compartidos. El informe de confianza de la biblioteca no encontró módulos de confianza ni bibliotecas de C. Los siete ejemplos de [README.md](README.md) pasaron individualmente y se ejecutaron juntos en ambos modos con una copia del paquete sin AetherUI. La nueva salida fue `true 1 save 1 1 2`. El consumidor aislado recibió un rechazo `NX-E0201` y tres `NX-E1308`, incluido el intento de construir un selector desde fuera del módulo.

### Validación independiente de D

**PASS** para la biblioteca `478297249463b617c39d6e6742f44b4c9240617f80a1c9f21b7b58c4a2dbf59f`. D repitió las dos series con 129 995 y 474 523 filas idénticas por modo. Pasaron nueve pruebas Nexo, 242 254 comprobaciones de los diez originales, 37 controles negativos y los siete ejemplos con sus cuatro rechazos. La verificación de costes confirmó las 17 consultas y el recorrido sin reservas. Los 34 archivos Nexo pasaron el formato. D comparó `box.n` byte por byte con el resultado de formatear la base y reprodujo el bloqueo en una copia.

Con semilla `7072026`, D obtuvo 957 132 filas idénticas en C++, ejecución directa y compilada para otras 50 000 fuentes. El comparador rechazó 96 alteraciones adicionales. Se probaron 50 000 niveles de `:has` con dos ramas por nivel y 128 compilaciones retenidas tras recortar sufijos de 1 MiB y descartar ramas de 20 001 selectores. El ensayo de memoria virtual de 64 MiB usó una pila de 512 KiB y `MALLOC_ARENA_MAX=1`. Las cargas también pasaron con el entorno normal de Nexo sin ese límite.

Otra comparación, con lectura completa del árbol, cubrió 168 342 consultas y 445 214 filas sin diferencias en ambos modos ni avisos de ASan o UBSan. Un consumidor recorrió 150 000 niveles combinados y compiló 50 001 pasos y 50 001 ramas. Nexo reserva por defecto 256 MiB de pila virtual para su hilo. Para comprobar el tamaño efectivo se repitieron en ejecutables temporales los ensayos de profundidad de las etapas 5, 6 y 7 limitando la pila de ese hilo a 512 KiB mediante el enlazador. Las tres cargas pasaron sin cambios en la biblioteca.

## Etapa 6 · Análisis de HTML y reemplazo del documento

### Ejecución de C

[Plan aprobado por B](docs/etapas/06-html-plan.md), SHA-256 `5841c0af63fd4247c13edfb75779e82b0a42434df5f20b91b7eb644afb3f38f1`. Base de Nexo.UI `a7a967b24b1cea4b3f713a255883bf72c9ee9404`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` del clon independiente de seguimiento. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0, Python 3.12.14.

La actualización del bloqueo del consumidor cambió únicamente la huella de `ui`. El SHA-256 probado de la biblioteca es `85cb6f8064abcdcb5b7669639fd67892ca3f911713c5912c0595b3139b41240b`. La consulta de `NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh` se gestionó por separado y se comprobó la referencia del clon de seguimiento. Los comandos de validación parten de la raíz.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
git -C ../Nexo-seguimiento rev-parse origin/main
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo check
nexo test
(cd tests && nexo lock --check && nexo check)
nexo check --costs
nexo check --trust
nexo fmt ui.n css.n css/*.n dom.n dom/*.n dom/html/*.n tests/{main,flexcases,lengthcases,codec,colorcases,domcases,domchecks,htmlcases,htmlchecks}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

El [consumidor](tests/main.n) se ejecuta con `nexo run --no-hot` y se compila una sola vez con `nexo build` por serie. El [comparador](scripts/compare.py) lee la referencia una vez y contrasta por separado cada salida con ella. Las filas excluyen las cabeceras de sección. En HTML cada caso aporta una fila de consultas y una por nodo, incluida la raíz. La serie ampliada incluye toda la habitual.

| Etapa | Serie | Filas directas | Filas compiladas | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |
| 4 · Colores | Habitual | 7 360 | 7 360 | 0 |
| 4 · Colores | Ampliada | 34 351 | 34 351 | 0 |
| 5 · DOM | Habitual | 4 585 | 4 585 | 0 |
| 5 · DOM | Ampliada | 13 674 | 13 674 | 0 |
| 6 · HTML | Habitual, 2 522 casos | 13 092 | 13 092 | 0 |
| 6 · HTML | Ampliada, 5 532 casos | 42 468 | 42 468 | 0 |
| Total | Habitual | 41 211 | 41 211 | 0 |
| Total | Ampliada | 210 093 | 210 093 | 0 |

El [catálogo HTML](scripts/html_cases.py) habitual incluye 2 490 análisis en documentos nuevos, 10 reemplazos y 22 operaciones de creación o edición manual. Recorre los 251 nombres extraídos de la cabecera C++, las referencias numéricas, los límites ASCII y las entradas incompletas en cada modo. Incorpora los dos formularios de acceso, la vista de registro y el panel de AetherUI sin modificar sus bytes. Se verificó por separado la correspondencia exacta de las 251 entradas y las 32 sustituciones C1 con la cabecera original. Se compararon los textos y atributos de esos archivos, incluidos estilos, expresiones y eventos, sin ejecutar código de plantilla, cascada ni distribución.

Con semilla `6062026`, la serie ampliada aporta 3 000 fuentes aleatorias distintas hasta el primer NUL, en grupos de un análisis y cuatro reemplazos. Los otros diez casos adicionales son la página completa de validación de Flexbox, cuatro referencias con al menos 100 000 dígitos, un comentario largo y 4 096 falsos cierres en cada uno de los cuatro modos de texto especial. Se conservaron las semillas `72134`, `39173`, `48197` y `5052026` de Flex, longitudes, colores y DOM. Durante el ajuste del catálogo el control de recuentos rechazó la serie preliminar de 42 034 filas al exigir ya 42 468. Las cifras de la tabla corresponden a las dos ejecuciones completas posteriores con el catálogo definitivo.

El [adaptador HTML](tests/html_reference.cpp) usa directamente la API de AetherUI y comparte los cinco objetos nativos con el adaptador de DOM y los originales. Pasaron las pruebas previas y las nueve pruebas nuevas sin cambios.

| Original en `native/tests` | Comprobaciones | Fallos |
| --- | ---: | ---: |
| `test_html_comments.cpp` | 258 881 | 0 |
| `test_html_end_tag_suffix.cpp` | 494 455 | 0 |
| `test_html_numeric_references.cpp` | 595 164 | 0 |
| `test_html_pre_leading_lf.cpp` | 11 120 | 0 |
| `test_html_raw_text.cpp` | 262 536 | 0 |
| `test_html_rcdata.cpp` | 2 765 404 | 0 |
| `test_html_source_newlines.cpp` | 22 406 | 0 |
| `test_html_start_tag_eof.cpp` | 111 771 | 0 |
| `test_html_tag_names.cpp` | 1 017 | 0 |
| Total | 4 522 754 | 0 |

Una ejecución adicional del adaptador y las cinco unidades originales con `-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` y `UBSAN_OPTIONS=halt_on_error=1` reprodujo las 42 468 filas sin diagnósticos.

Las [pruebas de Nexo](tests/htmlchecks.n) comprobaron en ambos modos la transferencia, la invalidez de identificadores de la raíz, hijos y ramas separadas tras reemplazar, la conservación de las cadenas y los 32 bits de estado de la raíz. Se probó también un sufijo de más de 1 MiB tras NUL. En la serie ampliada se probaron más de 1 MiB de texto con y sin CR, profundidad de 10 000 elementos con otros 10 000 cierres ajenos y el cierre de todos los niveles, 10 001 hijos directos y 4 097 atributos con duplicados y un primer nombre de 40 960 bytes. Bajo un ancestro de nombre de 100 000 bytes se reconocieron 10 000 pares `<y></y>` y el cierre en mayúsculas. Quedaron dos hijos directos de la raíz, con número de estilo 10 002 para `z`. Las cargas gigantes se verifican en memoria sin pasar los árboles profundos por las consultas recursivas nativas.

`nexo test` detectó y superó las tres pruebas previas y `dom.html.TestKeyCollision`, `dom.html.entities.TestReferenceBounds` y `dom.html.tokens.TestTokenLimits`. El formato pasó en 21 archivos. La revisión de costes confirmó `no_alloc` en `Key.Hash`, la búsqueda de referencias y las rutinas de avance léxico. El hash se calcula al leer el nombre y se conserva en los dos mapas. `Rebuild` consulta el campo guardado y la igualdad comprueba el nombre completo incluso con colisiones. Cada marco de la pila entra y sale como máximo una vez. Con dispersión ordinaria el coste esperado es lineal en bytes y nodos más la ordenación de atributos. Con k nombres distintos de B bytes por apertura, la mezcla admite O(k log(k + 1)) comparaciones y O(B log(k + 1)) bytes examinados. El espacio es lineal. El informe estático señala las reservas de construcción del documento, del texto y de las colecciones. La tabla de nombres se calcula en compilación. `--trust` enumeró 15 operaciones internas de memoria de la biblioteca estándar, sin módulos de confianza ni bibliotecas C.

Se rechazaron 26 controles negativos de filas independientes, los 17 previos y 9 cambios de HTML que alteran versión, consulta de ID, orden de hijos, atributo ganador, número de estilo, padre, texto decodificado, comentario y texto literal. Una comprobación temporal adicional rechazó 76 variantes de catálogo o salida con filas inválidas, ausentes, repetidas, sobrantes, desordenadas o incoherentes. El consumidor rechazó once entradas inválidas en cada modo y aceptó el control válido.

Los [seis ejemplos](scripts/examples.py) pasaron `nexo check` individualmente desde una copia con el manifiesto y los módulos de producción, sin AetherUI. En ejecución conjunta, cada bloque con su propio `Main`, las seis salidas exactas en ambos modos fueron `20.0 8.0 160.0 64.0`, `0..<2 110.0 80.0`, `192.0`, `1.0 0.25 1.0 0.0`, `Guardar true false` y `Café & té 2 false`. Se mantuvieron los rechazos `NX-E0201` al copiar un documento y `NX-E1308` al fabricar un nodo o acceder a `dom.html.Fill`. Ambos árboles originales terminaron sin cambios.

### Validación independiente de D

**PASS** para la biblioteca `85cb6f8064abcdcb5b7669639fd67892ca3f911713c5912c0595b3139b41240b`. D confirmó las 41 211 y 210 093 filas por modo sin diferencias. Pasaron las seis pruebas internas, 4 522 754 comprobaciones de los nueve originales HTML por serie, 26 controles negativos, seis ejemplos y los rechazos de compilación previstos.

D añadió 13 137 operaciones con semilla `13062026`, que dieron 70 733 filas idénticas por modo. La referencia C++ y el consumidor Nexo compilado pasaron con ASan y UBSan en esta serie y en la ampliada. Otro consumidor realizó 2 048 reemplazos consecutivos. El comparador rechazó 207 alteraciones y el lector rechazó 16 entradas inválidas por modo.

En una comparación adicional entraron 95 191 fuentes, incluidas las 347 páginas HTML de AetherUI, referencias de caracteres, fragmentos de pruebas y combinaciones de cierres y comentarios. Los 582 972 nodos, incluidos los documentos, coincidieron con la biblioteca original en ambos modos. Se probaron también 4 096 reemplazos, 100 000 niveles con cierres ajenos, hasta 320 000 pares de etiquetas bajo un nombre largo y un sufijo de 16 MiB tras NUL. La lectura se detiene en NUL incluso al detectar retornos de carro. El consumidor que conecta atributos del DOM con medidas, colores y Flex pasó 4 002 comprobaciones desde HTML.

Los 21 archivos previstos pasaron el formato. Al extender la comprobación a los 24 archivos Nexo, D reprodujo en `box.n` un aviso de formato que ya existía en la base `a7a967b2`. El archivo permaneció intacto en esta etapa.

## Etapa 5 · Árbol DOM, documento, nodos y elementos

### Ejecución de C

[Plan aprobado por B](docs/etapas/05-dom-plan.md), SHA-256 `5cd0283a6b58884adcc4aefdb2639d356e27c261be4632dc66d8d639d82a72a7`. Base de Nexo.UI `67527509793dd39f1620c929ea72796869f934db`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` del clon de seguimiento. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

Comandos desde la raíz. El consumidor conserva su dependencia local. En `tests/nexo.lock` cambió solo la huella de `ui` a `sha256:35a1ce0481182ac6b6edc58f60ace520f5763c2cc6b7514de2b87306d671873d`.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo check
(cd tests && nexo check && nexo lock --check)
nexo test
nexo check --costs
nexo check --trust
nexo fmt ui.n css.n css/*.n dom.n dom/*.n tests/{main,flexcases,lengthcases,codec,colorcases,domcases,domchecks}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada columna compara las filas de ese modo con los originales C++20, sin contar cabeceras. La serie ampliada incluye la habitual.

| Etapa | Serie | Filas de `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |
| 4 · Colores | Habitual | 7 360 | 7 360 | 0 |
| 4 · Colores | Ampliada | 34 351 | 34 351 | 0 |
| 5 · DOM | Habitual | 4 585 | 4 585 | 0 |
| 5 · DOM | Ampliada | 13 674 | 13 674 | 0 |

El [catálogo DOM](scripts/dom_cases.py) incluye 29 documentos habituales y 258 comprobaciones del documento junto con las de sus nodos, incluidos los separados. La serie ampliada añade cuatro bosques de 24 nodos más la raíz. Con semilla 5052026 se ejecutan 1 300 pasos por bosque y una comprobación completa inicial y cada 50 pasos. Los 5 200 pasos aleatorios más la preparación y las comprobaciones añaden 9 089 filas. Las semillas anteriores son 72134 para Flex, 39173 para longitudes y 48197 para colores.

El [adaptador C++](tests/dom_reference.cpp) comparó primero un documento manual mixto con el resultado del analizador HTML de AetherUI. Coincidieron tipo, texto, etiqueta, orden y número de estilo de cada nodo. La versión manual fue 0 y la del análisis fue 1. Se reutilizaron los mismos cinco objetos de AetherUI en el adaptador y las cuatro pruebas originales de DOM, sin cambios.

| Prueba de AetherUI | Resultado |
| --- | --- |
| `test_dom_mutation_boundary.cpp` | Superada |
| `test_dom_id_order.cpp` | 125 comprobaciones, 0 fallos |
| `test_html_attribute_case.cpp` | 2 055 comprobaciones, 0 fallos |
| `test_html_space_tokens.cpp` | 658 736 comprobaciones, 0 fallos |

También pasaron las pruebas originales de las etapas anteriores. Una ejecución adicional del adaptador con los cinco originales compilados con `-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` y `UBSAN_OPTIONS=halt_on_error=1` dio las mismas 13 674 filas, sin diagnósticos.

En ambos modos, las [pruebas propias](tests/domchecks.n) cubrieron claves de mapa, nodos de otros documentos y de un documento ya liberado, transferencia con `move`, cadenas conservadas, errores específicos, índices fuera de `int32_t` y límites de `I64`. También construyeron, consultaron, reordenaron y soltaron una cadena de 10 000 nodos y una raíz con 10 000 hijos. `nexo test` detectó y superó `dom.TestOwnerAndBounds`, `dom.TestNonreciprocalRemove` y `css.tokens.TestBoundedNumber`. El análisis de costes confirmó que las 26 consultas del módulo, `RemoveChild` y `SetState` no reservan memoria. El informe de confianza no encontró módulos de confianza ni bibliotecas C, y enumeró 14 operaciones internas de memoria de la biblioteca estándar.

El [comparador](scripts/compare.py) validó completas las dos salidas por serie y rechazó 17 alteraciones en copias independientes de filas de la salida directa. A los once controles previos se añadieron el orden de los hijos (fila 281), el ganador de ID (282), el rechazo de ciclo (652), la ausencia frente al valor vacío (3 124), un byte de atributo (3 131) y la máscara de estado (4 574). Cada rechazo identificó etapa, modo, caso, fila y ambos resultados.

En una comprobación temporal se probaron 27 salidas DOM mal formadas, primero alterando solo la de Nexo y luego ambas salidas. Se rechazaron las 54 comparaciones y otras 17 entradas de catálogo mal formadas. Una serie adicional con semilla 6543210 generó 500 pares de nombres y valores con mayúsculas, acentos, caracteres suplementarios, NUL y separadores blancos. Sus 4 504 filas coincidieron en ambos modos con el adaptador instrumentado.

Los cinco ejemplos del README pasaron en los dos modos con una copia aislada del paquete. El nuevo imprimió `Guardar true false`. En el mismo consumidor, copiar el documento produjo `NX-E0201` y construir un nodo por sus campos privados produjo `NX-E1308`. Las comprobaciones de biblioteca, consumidor, formato y bloqueo terminaron sin errores. Los dos comandos de estado de los originales terminaron sin salida.

### Validación independiente de D

**PASS** en la revisión de la biblioteca `35a1ce0481182ac6b6edc58f60ace520f5763c2cc6b7514de2b87306d671873d`. D repitió las dos series por separado. Las 28 119 y 167 625 filas por modo coincidieron con AetherUI. Pasaron los cuatro originales de DOM, los 17 controles negativos, los cinco ejemplos, los dos rechazos de compilación y las comprobaciones de formato, costes, confianza y pruebas internas.

D comprobó también 10 661 filas con la semilla `11052291`. Las 24 335 filas de DOM de esta prueba y la ampliada pasaron con ASan y UBSan tanto en el adaptador como en el C emitido por Nexo. El comparador rechazó 76 comparaciones alteradas y 17 entradas inválidas. D verificó 4 096 referencias de documentos liberados, la edición de una copia de cadena compartida y una rama de 25 002 nodos con 512 KiB de pila en el ejecutable.

Un consumidor adicional reprodujo 15 021 ediciones frente a la biblioteca original y obtuvo las mismas 20 171 filas en ambos modos. También recorrió una cadena de 100 000 nodos junto con 50 000 hermanos. Otro ejemplo leyó medidas y colores desde atributos, calculó las cajas y el eje principal Flex y repitió los cálculos tras mover un elemento. Pasaron 4 002 comprobaciones por modo para 2 001 anchos de ventana. El consumidor conectó los valores manualmente, sin cascada CSS.

## Etapa 4 · Colores CSS y `currentColor`

### Ejecución de C

[Plan aprobado por B](docs/etapas/04-color-plan.md). Base de Nexo.UI `9933b5fd21b4d97c1be7d44b8949f88ece8af3ca`. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y `origin/main` del clon de seguimiento tras actualizarlo. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

Comandos desde la raíz. En `tests/nexo.lock` cambió solo la huella de `ui`. SHA-256 probado `9b9c151691c97fb360261cd228eb928cf490494bd462d48c6ba82cddbe06289b`.

```bash
export PATH=/workspace/scratch/target/release:$PATH
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo test
nexo check --costs
nexo check --trust
nexo fmt ui.n css.n css/*.n tests/{main,flexcases,lengthcases,codec,colorcases}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada modo se comparó por separado con los originales C++20. Los recuentos excluyen cabeceras y la serie ampliada incluye la habitual.

| Etapa | Serie | Filas de `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |
| 4 · Colores | Habitual | 7 360 | 7 360 | 0 |
| 4 · Colores | Ampliada | 34 351 | 34 351 | 0 |

El [catálogo de color](scripts/color_cases.py) recorre los 256 valores de cada canal por separado, con 1 024 construcciones desde bytes. Las tres entradas recibieron los mismos 2 112 textos habituales y 11 109 en la serie ampliada. La serie habitual dio 3 547 éxitos y 3 813 rechazos. La ampliada dio 17 727 éxitos y 16 624 rechazos. Con semilla 48197 se añadieron 2 400 funciones válidas, 2 400 mutaciones, 400 grupos de empates y vecinos decimales y 1 800 tonos. Las otras semillas de `--stress` fueron 72134 para Flex y 39173 para longitudes.

El [adaptador](tests/color_reference.cpp) comprueba la puesta a cero al fallar la API pública y la conservación de la salida al fallar la estricta. Consulta `bi_try_color` y `resolve_symbolic_colors` en las fuentes de estilo. El [consumidor](tests/colorcases.n) resolvió cada valor de estilo válido con los contextos `#12345680` y `#fe437600`. Comparó los canales concretos y los dos resultados por sus bits, incluido el signo de cero. El alfa de `rgba(10,20,30,0.5000000298023224)` dio `0x3f000001` y el empate `0.5000000298023223876953125` dio `0x3f000000`.

Se ejecutaron sin cambios `test_flex_resolver.cpp` y `test_css_calc_trivia.cpp`. Los objetos originales de `color_rgba.cpp` y `css_variable_tokens.cpp` se compilaron una vez por serie para el adaptador y las cuatro pruebas siguientes.

| Prueba original | Comprobaciones | Fallos |
| --- | ---: | ---: |
| `test_css_numeric_conversion.cpp` | 351 | 0 |
| `test_named_colors.cpp` | 3 326 | 0 |
| `test_rgb_tokens.cpp` | 497 | 0 |
| `test_color_modern.cpp` | 299 | 0 |

El comparador rechazó las once alteraciones en copias independientes de la salida directa, con etapa, modo, caso, fila y ambos resultados. Se conservaron los seis controles anteriores de signo de cero, congelación, objetivo, unidad, original y coeficiente. Los cinco nuevos se detallan a continuación.

| Fila de color | Caso | Cambio rechazado |
| ---: | --- | --- |
| 3 770 | `symbol-rgba` | Fallo por éxito |
| 3 772 | `symbol-color` | Símbolo por concreto |
| 3 776 | `zero-alpha-rgba` | Verde de cero al menor subnormal positivo |
| 6 348 | `round-alpha-strict` | Último bit del alfa de 1 a 0 |
| 3 775 | `same-context-color` | Alfa de la segunda resolución de un concreto a cero |

Fuera del catálogo, otras 20 700 consultas por modo con semilla 802741 dieron 8 006 éxitos y 12 694 rechazos idénticos a C++. Incluyeron tokens contiguos, decimales largos, tonos y comentarios exteriores. Ambos modos rechazaron cinco entradas incompletas al retirar por separado cada una de las tres secciones de datos o una de las dos marcas. También se comprobó el rechazo de cinco canales inválidos aun cuando fueran iguales en ambos archivos de salida, con valores 2, −1, infinito, NaN y el menor subnormal positivo de `F64`.

Pasaron `nexo check` en biblioteca y consumidor, `nexo lock --check` en el consumidor y la revisión de formato de los 12 archivos Nexo. El análisis de costes comprobó que `RgbaFromBytes`, `ResolveColor`, la consulta de nombres y el cálculo de HSL no reservan memoria. La conversión decimal puede reservar. El informe de confianza de la biblioteca no detectó módulos de confianza ni bibliotecas de C. Los cuatro ejemplos del README dieron `20.0 8.0 160.0 64.0`, `0..<2 110.0 80.0`, `192.0` y `1.0 0.25 1.0 0.0` en los dos modos con una copia aislada del paquete. Ambos comandos de estado de los originales terminaron sin salida.

### Corrección tras la revisión de D

D encontró un caso de espacio auxiliar sin acotar. Si el punto de una fracción caía en el byte 127 de una función estricta, `text.NumberAt` podía leer y copiar las cifras posteriores al límite. El [lector](css/tokens.n) ahora entrega a la conversión solo las cifras delimitadas si la lectura podría prolongarse, incluidos el punto y el exponente. La nueva prueba `css.tokens.TestBoundedNumber` fallaba con `1.5` al acotar la lectura a los dos primeros bytes. Tras la corrección pasó con las cinco terminaciones probadas. El consumidor también rechaza en ambos modos la entrada grande de D con el punto antes, justo en el límite y después.

Para medir el caso en Linux se construyó una vez por proceso la cadena de `StrictLimit` en [tests/colorcases.n](tests/colorcases.n), con 1 048 576 ceros tras el empate de `F64`. Se llamó a `ParseLegacyRgbaStrict` tres veces sobre la misma cadena en un consumidor aislado. Con `MALLOC_MMAP_THRESHOLD_=131072 strace -f -e trace=mmap nexo run --no-hot` se contaron las llamadas `mmap(NULL, 1052672`. Para 119, 120 y 121 espacios tras `rgba(` se observaron 2, 5 y 2 llamadas antes del cambio y 2, 2 y 2 después. La prueba de Nexo del lector se ejecuta en cada serie sin necesitar `strace`.

### Validación independiente de D

**PASS** sobre la huella corregida `9b9c151691c97fb360261cd228eb928cf490494bd462d48c6ba82cddbe06289b`. D reprodujo la regresión de memoria antes y después del cambio y confirmó los resultados de ambas series, los once controles negativos y los cuatro ejemplos. Otros dos barridos con semillas 412062 y 412063 sumaron 68 637 consultas por modo, sin diferencias con la referencia. Incluyeron tonos de la forma 360 × 2^k y sus vecinos, porcentajes próximos a empates y tokens contiguos.

## Etapa 3 · Longitudes CSS, literales y `calc()`

### Ejecución de C

[Plan aprobado por B](docs/etapas/03-longitudes-plan.md). Base de Nexo.UI `ee9692e419134ab26446ee201079cf0dbcf0a46f`. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y `origin/main` tras actualizar las referencias del clon de seguimiento. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

Comandos desde la raíz. La actualización del bloqueo cambió solo la huella de `ui`, que quedó en `bf778166dd5215624288d1878cfa5b048811c3fea80917416a26301057835220`. Las dos series se ejecutan con el bloqueo ya actualizado.

```bash
export PATH=/workspace/scratch/target/release:$PATH
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo check --costs --filter css
nexo check --trust
nexo fmt css.n css/*.n tests/{main,flexcases,lengthcases}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada modo se contrastó por separado con el código original de AetherUI. Se excluyen las cabeceras de las tres secciones. La serie ampliada incluye los casos habituales.

| Etapa | Serie | Filas de `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |

El [catálogo de longitudes](scripts/length_cases.py) contiene 55 consultas de unidad y 560 entradas de texto. Cada entrada se analiza como literal, como longitud pública y como longitud interna y `calc()` con y sin llamadas anidadas. La serie habitual dio 1 235 éxitos y 2 180 rechazos. Con `--stress`, la semilla 39173 añade 1 000 combinaciones, 1 000 mutaciones y 1 000 literales para las mismas seis consultas por entrada. Flex conserva las 1 000 consultas habituales y 10 500 adicionales con semilla 72134.

El [adaptador](tests/length_reference.cpp) enlaza directamente con `css_length.cpp`. Para cada dimensión se contrastaron la variante, todos los coeficientes y tres resoluciones escaladas, incluidos los signos de cero. `calc(50% - 8px)` dio 192 con referencia 400 y escala 4. De los 17 valores exactos `2^-1022 − i × 2^-1078`, ambas bibliotecas aceptaron como literales los índices 0 a 4 y 16. El [consumidor](tests/lengthcases.n) verificó además el rechazo de NaN y ambos infinitos como argumento de unidad y probó 8 192 grupos adicionales, completos e incompletos, con paréntesis y con llamadas anidadas. Los casos profundos se ejecutaron solo en Nexo para evitar agotar la pila recursiva de la referencia.

Fuera de los recuentos del catálogo, ambos modos rechazaron entradas sin la marca de longitudes o con cualquiera de las dos secciones de entrada vacía. Una prueba adicional con 539 escrituras decimales de subnormales y vecinos, a partir de 9 mantisas dirigidas y 40 aleatorias con semilla 39201, dio cero diferencias por modo frente a C++.

Las dos series comprobaron el bloqueo del consumidor con `nexo lock --check`, la biblioteca y el consumidor con `nexo check` y el formato de los siete archivos Nexo modificados o añadidos. Pasaron sin cambios los originales `test_flex_resolver.cpp`, `test_css_calc_trivia.cpp` y `test_css_numeric_conversion.cpp`. El último informó de 351 comprobaciones y cero fallos.

El comparador rechazó los seis cambios por separado en copias de la salida directa. Cada diagnóstico identificó etapa, modo, caso, fila y ambos resultados.

| Etapa y fila | Caso | Cambio rechazado |
| --- | --- | --- |
| 1, fila 2 | Geometría | +0 por −0 |
| 2, fila 34 | `grow`, elemento 0 | `Frozen` de verdadero a falso |
| 2, fila 34 | `grow`, elemento 0 | `Target` de 100 a 101 |
| 3, fila 1 525 | `unit-px` | Unidad px por em |
| 3, fila 757 | `round-literal` | Último bit de `Original` de 0 a 1 |
| 3, fila 4 | `half-calc0` | Coeficiente de −8 px a +8 px |

Los tres ejemplos de [README.md](README.md) se ejecutaron con una copia aislada del paquete, incluidos sus submódulos Nexo. Las salidas en ambos modos fueron `20.0 8.0 160.0 64.0`, `0..<2 110.0 80.0` y `192.0`. El análisis de costes confirmó que la identificación de unidades y las operaciones de suma, producto y escala no reservan memoria. La pila de grupos y las conversiones pueden reservar. El informe de confianza de la biblioteca no detectó módulos de confianza ni bibliotecas de C. Ambos comandos de estado de los originales terminaron sin salida.

### Validación independiente de D

**PASS** con la huella indicada. En una copia separada D reprodujo ambas series sin diferencias, los controles, los ejemplos y las 351 comprobaciones de conversión del original. La regeneración del bloqueo dejó el mismo contenido. Otras 10 141 consultas por modo con semilla 900301 dieron 2 123 éxitos y 8 018 rechazos idénticos a los de AetherUI. Incluyeron empates entre valores de `F64`, subnormales, aritmética, comentarios y NUL. El comparador detectó diez alteraciones adicionales y el consumidor rechazó las secciones incompletas.

## Etapa 2 · Flexbox en el eje principal

### Ejecución de C

[Plan y contratos de la etapa](docs/etapas/02-flex-plan.md). Base de Nexo.UI `e7493b6e5ba88af5e9d58c82d573c10cc696f835`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` del clon de seguimiento tras el fetch. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Pruebas en Linux con GCC y G++ 14.2.0 y Python 3.12.14.

Desde la raíz se actualizó el bloqueo del consumidor con `(cd tests && nexo lock)` y se revisó `git diff -- tests/nexo.lock`. Solo cambió la huella de `ui`. El SHA-256 probado es `8fc7399342186d6d9f1f916635950f39855a36a4a5dd177d0ce7df87461b9ec7`. Estas comprobaciones no requieren regenerarlo.

```bash
export PATH=/workspace/scratch/target/release:$PATH
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
nexo check --costs --filter flex.ResolveLine
nexo fmt ui.n flex.n tests/{main,geometry,flexcases}.n --check
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada columna de ejecución compara las filas de ese modo con C++20. Las cabeceras de sección quedan fuera del recuento. Las cifras de la prueba ampliada incluyen las del catálogo habitual.

| Serie | Casos Flex | Filas con `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | ---: | ---: | ---: | ---: |
| Etapa 1 en ambas pruebas | — | 8 390 | 8 390 | 0 |
| Etapa 2 habitual | 1 000 | 4 369 | 4 369 | 0 |
| Etapa 2 con `--stress` | 11 500 | 89 795 | 89 795 | 0 |

El [catálogo](scripts/flex_cases.py) habitual contiene 7 consultas de construcción, 22 de base, 18 de mínimo automático, 42 de tamaño hipotético y 911 de reparto. Las respuestas incluyen 2 478 filas de elementos y 891 de líneas con sus índices. Hay 21 errores esperados de tamaño hipotético y 39 de reparto. El barrido combina factores, límites y espacio en 700 consultas. La opción `--stress` añade 3 500 listas de hasta 10 elementos con semilla 72134 y tres resoluciones por lista.

El script verificó la biblioteca y el consumidor con `nexo check` y comprobó el bloqueo con `nexo lock --check`. Ejecutó `native/tests/test_flex_resolver.cpp` sin cambios y enlazó el [adaptador C++](tests/flex_reference.cpp) con el mismo objeto de `flex_resolver.cpp`. Ambos terminaron con código 0. El [comparador](scripts/compare.py) rechazó tres alteraciones separadas de la salida directa.

| Etapa y fila | Caso | Cambio rechazado |
| --- | --- | --- |
| 1, fila 2 | Geometría | +0 por −0 |
| 2, fila 34 | `grow`, elemento 0 | `Frozen` de verdadero a falso |
| 2, fila 34 | `grow`, elemento 0 | `Target` de 100 a 101 |

Los dos ejemplos del README se ejecutaron desde un consumidor temporal con una copia de `nexo.toml`, `ui.n`, `css.n`, `box.n` y `flex.n`. En ambos modos dieron `20.0 8.0 160.0 64.0` y `0..<2 110.0 80.0`. El informe estático confirmó que `flex.ResolveLine` no reserva memoria. Los cinco archivos Nexo comprobados pasaron el formato y los dos comandos de estado de los originales terminaron sin salida.

### Validación independiente de D

**PASS** tras revisar la implementación respecto del plan aprobado por B. En una copia independiente D repitió las dos series y obtuvo los recuentos anteriores en ambos modos. Las 8 390 filas de la primera etapa también coinciden byte a byte con la revisión anterior. D comprobó otros 6 000 casos Flex con la semilla 65302, con 8 249 filas por modo y cero diferencias. El comparador rechazó otras 15 alteraciones del ejecutable, incluidos cambios de índices, orden, tipos, errores y signo de infinito. El análisis de costes confirmó que `ResolveLine` no reserva memoria.

### Observaciones sobre la referencia

En una ejecución adicional y separada de 78 pruebas de AetherUI en Linux x86-64 pasaron 77. En `aether.flex-negative-space` fallan las dos comprobaciones de identidad de la ABI. La biblioteca informa versión 3604480 y capacidades 65535, frente a 2228224 y 127 esperados por ese test. El test de inversión `test_flex_reverse.cpp` tampoco se puede compilar con estas cabeceras porque exige un estilo calculado de 1 352 bytes y mide 1 424. La inversión y la ABI quedan fuera del contrato de esta etapa. La prueba original del resolutor sí pasa sin modificaciones.

## Etapa 1 · Geometría, longitudes y cajas

### Ejecución de C

- Nexo 0.9.0 compilado desde `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. La consulta del clon de seguimiento confirmó la coincidencia de `origin/main` y `nexo.rev`.
- AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`.
- Huella de `ui` fijada en `tests/nexo.lock` tras ejecutar `nexo lock` desde `tests` con el paquete actualizado. SHA-256 `46a7e970763b6fa04c7d071949271a2a9345798e2a4dbc2004de2ac1e4f6b756`.

Comandos desde la raíz de Nexo.UI en el entorno de prueba.

```bash
export PATH=/workspace/scratch/target/debug:$PATH
NEXO_REPO=../scratch/seguimiento-c bash scripts/upstream.sh
bash scripts/check.sh
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

| Comprobación | Resultado |
| --- | --- |
| `nexo check` y `nexo lock --check` del consumidor | Sin errores ni cambios pendientes en el lock |
| `nexo run` frente a C++ | 8 390 filas, 0 diferencias |
| Ejecutable de `nexo build` frente a C++ | 8 390 filas, 0 diferencias |
| Control negativo en el directorio temporal | El comparador rechazó el cambio de +0 a −0 en la fila 2 de `run` |
| Estado de ambos árboles originales | Ambos comandos de estado sin salida |

Cada modo incluye las 8 326 filas de la serie original, 23 de geometría, 29 de longitudes y 12 de cajas adicionales. Se comparan indicadores exactos y patrones de bits F32. Los casos adicionales incluyen NaN, desbordamientos con entradas finitas, cancelación en F64 y espacio libre no finito con uno y dos márgenes automáticos.

También se copió el paquete a una carpeta temporal con solo `ui.n`, `css.n`, `box.n` y `nexo.toml`. Desde un consumidor hermano se ejecutó el ejemplo del README con `nexo run` y `nexo build -o demo && ./demo`. Ambos dieron `20.0 8.0 160.0 64.0`. El listado de `ldd ./demo` mostró únicamente las bibliotecas del sistema y el cargador.

### Corrección tras la revisión de D

La primera revisión detectó que `Vmin` y `Vmax` conservaban el signo del ancho cuando las dimensiones eran ceros de signo opuesto. La referencia probada conserva el signo de la altura. C cambió el orden de los argumentos de `Min` y `Max` y mantuvo el uso de la otra dimensión cuando una es NaN. Las filas 8 387 a 8 390 cubren las dos unidades en ambos órdenes y dan −0, −0, +0, +0. Los resultados y la huella de arriba corresponden a la repetición completa tras la corrección.

## Traslado a Nexo.Libraries

La biblioteca se mantiene en `Nexo.UI/` de [Nexo.Libraries](https://github.com/Hackerprod/Nexo.Libraries). El cambio de ubicación conserva el paquete `ui` 0.1.0, sus fuentes, licencia, manifiestos, planes y el árbol completo de pruebas `5bdefe3e1fecd6515e794dda0788ee5d270c3ecf`. La adaptación se limita a la documentación, la localización de repositorios y las comprobaciones de las herramientas. El [registro original](https://github.com/Hackerprod/Nexo.UI/blob/a8621d3bf7a26624045753806fdb4ac20e64d8d2/VALIDACION.md) y su [dictamen de D](https://github.com/Hackerprod/Nexo.UI/blob/a8621d3bf7a26624045753806fdb4ac20e64d8d2/VALIDACION.md#validación-independiente-de-d) documentan el ajuste anterior. En el texto histórico de este archivo solo se convirtió en dos saltos de línea el separador literal anterior a «El desglose de lector y extracción».

### Procedencia y corte

La ficha del 28 de diciembre de 2026 a las 04:23:14 UTC tiene SHA-256 `bc6be1f665865b14647998aa02cae61377023a3526d299f570793dffab4d31c5` y el plan de traslado A4 validado por B, `f3068fce93b19fa7a15d8e5647eb46229428bdc359d5868a79b3985e229e7ce6`.

| Referencia | Commit | Árbol |
| --- | --- | --- |
| `B0`, [etapa 10](https://github.com/Hackerprod/Nexo.UI/commit/9f4922c6aee82333dde27c1e95512641d2f77a2a) | `9f4922c6aee82333dde27c1e95512641d2f77a2a` | `3a47f2829a7ada91fc202fc86a4c47508dbb0455` |
| `U`, [ajuste publicado](https://github.com/Hackerprod/Nexo.UI/commit/a8621d3bf7a26624045753806fdb4ac20e64d8d2) | `a8621d3bf7a26624045753806fdb4ac20e64d8d2` | `dcfceb8ebf6b2a9190c25fc5780d452699724976` |
| `L`, [base de Libraries](https://github.com/Hackerprod/Nexo.Libraries/commit/e1a2b367f65dfb5b8f75496da84ade35df9c33a9) | `e1a2b367f65dfb5b8f75496da84ade35df9c33a9` | `9399fb03aadfb721520881c9538c2b6a71b59078` |
| `I`, importación con padres `L` y `U` en ese orden | `27eb5dc63bf1c5a103727e3eeaa1fc520bfbf985` | `d4f94908f92f5be59cec66a7b8db41a1c95705ed` |

`I:Nexo.UI` es idéntico al árbol de `U`, con 142 archivos y tres ejecutables. El segundo padre conserva los 13 commits de la [historia original de main](https://github.com/Hackerprod/Nexo.UI/commits/main/). El [borrador de coincidencias](https://github.com/Hackerprod/Nexo.UI/commit/f0d5ec54eea2a62f08ca2d7b0b50b1749dfd2fbe) y su [antecesor divergente](https://github.com/Hackerprod/Nexo.UI/commit/6bb4a67f6f2d98d61b4410dc4c8a184670c71ee3) siguen en origen. Se mantiene el [plan de texto de U](https://github.com/Hackerprod/Nexo.UI/blob/a8621d3bf7a26624045753806fdb4ac20e64d8d2/docs/etapas/10-retencion-texto-plan.md), SHA-256 `7917e31dca4a6f3a6534122e33eeaaef08e6f4bb97614752c31162ad67093c5f`.

### Lecturas históricas desde Libraries

[Reproducir la comparación extensa de U](https://github.com/Hackerprod/Nexo.UI/blob/a8621d3bf7a26624045753806fdb4ac20e64d8d2/VALIDACION.md#reproducir-la-comparación-extensa) conserva las órdenes del repositorio autónomo. En Libraries, `git archive` ejecutado desde `Nexo.UI/` restringe la extracción al prefijo actual. Para `B0` devuelve cero y puede entregar un tar sin archivos. Este bloque de Bash parte del paquete, consulta únicamente objetos locales desde la raíz Git y deja en un directorio temporal nuevo los 117 archivos de `B0`. Requiere un clon completo, Git compatible con `--no-lazy-fetch` y un `TMPDIR` absoluto externo si se personaliza.

```bash
(
  set -euo pipefail
  export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=''
  B0=9f4922c6aee82333dde27c1e95512641d2f77a2a
  U=a8621d3bf7a26624045753806fdb4ac20e64d8d2
  git --no-lazy-fetch --version >/dev/null || {
    echo "Se requiere Git compatible con --no-lazy-fetch para $B0" >&2
    exit 1
  }
  TOP=$(git --no-lazy-fetch -C "$PWD" rev-parse --show-toplevel) || exit "$?"
  local_git=(git --no-lazy-fetch -C "$TOP")
  superficial=$("${local_git[@]}" rev-parse --is-shallow-repository) || exit "$?"
  test "$superficial" = false
  claves=$("${local_git[@]}" config --list --name-only) || exit "$?"
  while IFS= read -r clave
  do
    if [[ $clave == extensions.partialclone || $clave == remote.*.promisor ||
          $clave == remote.*.partialclonefilter ]]
    then
      echo "La base histórica $B0 requiere un clon completo" >&2
      exit 1
    fi
  done <<< "$claves"
  "${local_git[@]}" cat-file -e "$B0^{commit}"
  arbol=$("${local_git[@]}" rev-parse --verify "$B0^{tree}") || exit "$?"
  test "$arbol" = 3a47f2829a7ada91fc202fc86a4c47508dbb0455
  DEST=$(mktemp -d) || exit "$?"
  git --no-lazy-fetch -C "$TOP" archive --format=tar "$B0" | tar -xf - -C "$DEST"
  test -s "$DEST/ui.n"
  test -s "$DEST/nexo.toml"
  test -s "$DEST/tests/nexo.lock"
  "${local_git[@]}" cat-file blob "$B0:tests/nexo.lock" | cmp - "$DEST/tests/nexo.lock"
  archivos=$(find "$DEST" -type f | wc -l) || exit "$?"
  test "$archivos" -eq 117
  printf 'Etapa 10 en %s\n' "$DEST"

  # Comparar las formas de acceso en una carpeta aparte.
  cd "$TOP"
  ejemplos=$(mktemp -d) || exit "$?"
  git --no-lazy-fetch show "$U:ui.n" > "$ejemplos/ui-original.n"
  git --no-lazy-fetch archive --format=tar "$U" > "$ejemplos/original.tar"
  git --no-lazy-fetch show HEAD:Nexo.UI/ui.n > "$ejemplos/ui-actual.n"
  git --no-lazy-fetch archive --format=tar HEAD:Nexo.UI > "$ejemplos/paquete.tar"
  git --no-lazy-fetch archive --format=tar HEAD -- Nexo.UI/ > "$ejemplos/con-prefijo.tar"
  printf 'Ejemplos de archivos y paquetes en %s\n' "$ejemplos"
)
```

Las revisiones autónomas `U` y `B0` tienen `ui.n` en la raíz. Para consultar sus cambios usar `git --no-lazy-fetch log "$U" -- ui.n` en el mismo entorno. Las revisiones posteriores a la importación usan `Nexo.UI/ui.n`. En `paquete.tar` el archivo queda en la raíz y en `con-prefijo.tar` conserva la carpeta. Las demás órdenes `scripts/...` se ejecutan desde el paquete con las [rutas externas actuales](README.md#verificación).

Para auditar los sorteos y las muestras anteriores, usar por separado las [herramientas originales de U](https://github.com/Hackerprod/Nexo.UI/tree/a8621d3bf7a26624045753806fdb4ac20e64d8d2/scripts). `text_confirm.py` incluye en su inventario el SHA-256 de [text_measure.py de U](https://github.com/Hackerprod/Nexo.UI/blob/a8621d3bf7a26624045753806fdb4ac20e64d8d2/scripts/text_measure.py), `3e3f1b86ff143bb97264f7c7a0274c9a8d36fcb224493d02284994a0b83142f1`. La adaptación de rutas cambia esa huella. Conservar los sellos originales y las muestras de cada revisión por separado.

### Comprobaciones locales de C

C usó Nexo 0.9.0 de la [revisión fijada](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/GUIA.md) `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`, AetherUI `8e40bce9006dee8a6cf98426c47b456ecbc02c25`, Git 2.56.1 y Python 3.12.14. `bash scripts/upstream.sh` confirmó la misma revisión en `origin/main` del clon de seguimiento independiente.

- `python3 -B Nexo.UI/scripts/test_ui_paths.py` desde Libraries y `python3 -B scripts/test_ui_paths.py` desde UI contrastaron las 117 rutas, bytes y bits de ejecución con las entradas y blobs de `B0`. El bloqueo de aquella revisión conserva la huella de paquete `23f692d4cbfc8612532ed0727667b2c1736c3af2ff5d33117c7775616be13555`. Se rechazaron el tar vacío, la omisión del bloqueo, el objeto ausente, los repositorios parciales y superficiales y Git sin el modificador exigido. `GIT_TRACE` registró el intento de `fetch` del control contra un remoto temporal local vacío. Las consultas protegidas de extracción y contraste no iniciaron transportes.
- En copias desechables, C probó los tres scripts de Bash y los generadores HTML y de variables con rutas predeterminadas, absolutas, relativas, con espacios y desde una carpeta ajena. Los generadores conservaron sus salidas en las cinco disposiciones. Se rechazaron rutas erróneas, un seguimiento ligado al original y cambios locales en AetherUI. Con el SHA correcto y un índice ilegible, ambos arneses propagaron el error 128 antes de compilar. El control común también rechazó el fallo al simularlo solo en la segunda consulta de estado.
- En una copia de preparación, `nexo lock --check`, `nexo fmt . --check`, `nexo check`, `nexo test --timeout 240 --json`, los análisis `--costs` y `--trust` y `scripts/internal.py` verificaron 30 pruebas, 99 funciones sin reservas ni E/S y 17 símbolos de la biblioteca estándar. `python3 -B scripts/examples.py` verificó los diez ejemplos y sus salidas en los dos modos, un rechazo `NX-E0201` y cinco `NX-E1308`. El [bloqueo interno](tests/nexo.lock) conservó `path = ".."` y SHA-256 de archivo `717a2d51ad9cb8c96f61fb5079d948cdc71966f9968480efd027782b8bb25dc3`.
- El [primer ejemplo](README.md#uso-local) se ejecutó desde una aplicación hermana. `nexo lock --check` devolvió 1 primero por falta de archivo y luego por cambio de ruta, sin escribir. Tras apartar la copia temporal de `U`, la dependencia pasó de `../Nexo.UI` a `../Nexo.Libraries/Nexo.UI`. Después de cada `nexo lock` sin avisos, la relectura confirmó formato 1, un solo paquete `ui` 0.1.0, la ruta esperada y `checksum = "sha256:8b888fc1622bd97fa9a4e12977bb0f1b3ac19c325aa7d2031b610e9a48f28f09"`. Solo cambió la línea de ruta y `nexo lock --check` devolvió 0. Así se controlan los límites de [#45](https://github.com/Hackerprod/Nexo/issues/45) y [#46](https://github.com/Hackerprod/Nexo/issues/46). Tras `nexo check` y `nexo doc ui.declaration.Inline`, `nexo run --no-hot` y el ejecutable de `nexo build --no-hot -o demo` imprimieron `20.0 8.0 160.0 64.0` más LF. Una huella alterada en otra copia provocó el rechazo por cambio de código sin escritura.

La validación de la punta exacta comprende también `bash Nexo.UI/scripts/check.sh` desde Libraries para la serie habitual y `bash scripts/check-variable-runtime.sh` desde UI para las ocho pruebas nativas y los 14 escenarios del motor. El registro externo vincula la revisión final, su árbol, los resultados de integración y el dictamen independiente. El traslado excluye la serie ampliada y las campañas de rendimiento. Las cifras y los dictámenes anteriores conservan su alcance original.

## Etapa 11 · Consultas de medios

### Alcance y procedencia de las pruebas de C

C completó las dos series sin discrepancias frente a AetherUI. En directo y en el ejecutable se cotejaron 334 805 filas por modo en la habitual y 1 660 129 en la ampliada. Los controles detectaron todos los cambios deliberados. El [ejemplo de medios](README.md#etapa-11--consultas-de-medios) pasó en las dos disposiciones de carpetas.

[`ui.media`](media.n) permite guardar una condición y consultarla de nuevo con otras medidas y preferencias. La lectura ordinaria consume hasta el primer NUL. El perfil H5 considera la entrada entera. Las pruebas con selectores, declaraciones y variables usan reglas ya delimitadas. El compilador de hojas, la cascada y el dibujo siguen fuera del paquete.

| Elemento | Revisión de C |
|---|---|
| Base de Libraries | [`92718d549d08c536cc7a5b4a12422a1f677af414`](https://github.com/Hackerprod/Nexo.Libraries/commit/92718d549d08c536cc7a5b4a12422a1f677af414), árbol `339fddcec85f9c70797bdde4c6eaec018af286d0`, subárbol `2842b1cf8fea9f2f7575aa33c8483d6092b99666` |
| [Plan aprobado](docs/etapas/11-medios-plan.md) | SHA-256 `446d4ac345aa7ab305a6e8ab765328a9745d950b6892d83bdd5dd956bff3771f`, idéntico al texto con dictamen favorable de B |
| [Retención de texto](docs/etapas/10-retencion-texto-plan.md) | SHA-256 `7917e31dca4a6f3a6534122e33eeaaef08e6f4bb97614752c31162ad67093c5f` |
| AetherUI | `8e40bce9006dee8a6cf98426c47b456ecbc02c25` |
| [Nexo 0.9.0](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/GUIA.md) | `b87b8031c08f1e1afec119aa438cf64d5ae7d989` en el original, `nexo.rev` y `origin/main` del clon de seguimiento independiente tras `bash scripts/upstream.sh` |
| `nexo` de `PATH` | SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd` |
| Entorno | Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, Git 2.56.1, Python 3.12.14, GCC y g++ 14.2.0, CMake 3.31.6, `LC_ALL=C` |

C realizó el [cierre del plan](docs/etapas/11-medios-plan.md#órdenes-de-c-y-d) desde `Nexo.Libraries/Nexo.UI/` en una copia Git completa y limpia, sin remotos ni objetos prestados. La copia de prueba `ccb01e775a9e2ab53e7d634cead5efdf1354bf4d` contiene las fuentes, bloqueo, README, plan y arneses previos a añadir este registro. La identificación de la punta entregada y el dictamen independiente corresponden al registro externo. Se usaron temporales absolutos y cachés exteriores, con `GIT_OPTIONAL_LOCKS=0` y `PYTHONDONTWRITEBYTECODE=1`. Las comprobaciones de limpieza incluyeron archivos sin seguimiento y estado de salida de Git, al entrar y al salir.

- Las siete pruebas de `python3 -B scripts/test_ui_paths.py` incluyeron los controles locales del [traslado](#traslado-a-nexolibraries). Se verificó el arnés de medios desde Libraries, desde el paquete y desde una carpeta externa con espacios, con una referencia relativa que contenía espacios. La interceptación de CMake confirmó la fuente absoluta y el directorio de partida. El generador reprodujo los dos catálogos en los tres puntos de entrada con `--aether` y un `AETHER` incorrecto. Se rechazaron la ruta vacía, la inexistente, la copia con un archivo sin seguimiento y la revisión equivocada. Un `git status` simulado sin salida y con código 128 en otra copia propagó 128 antes de CMake. La ejecución real con Core se detalla más abajo.
- `nexo fmt . --check` verificó 70 archivos. `nexo check` pasó en el paquete y en `tests/`. `nexo test --timeout 240 --json` y [`internal.py`](scripts/internal.py) comprobaron por nombre las 30 pruebas previas y las siete nuevas de recuperación, diagnósticos, perfil, representación numérica, lógica, entorno y plegado. `nexo check --trust --json` mantuvo los 17 símbolos de `std.prelude` y `std.arena` y cero enlaces externos.
- Desde `tests/`, `nexo doc ui --json` pasó de 8 módulos y 194 entradas a 9 y 215. Los SHA-256 fueron `9c8343a11eaefe8ae4383f91186bacd64dbb7fbcaba0b5858da3831926e861b3` y `30b90561d604b567e0b8ecfa2c70fe0b48976d3493bdb5e2e11837ea51f64145`. Al comparar por ruta y omitir solo fichero y línea, las 194 entradas previas coincidieron. Los seis tipos, ocho funciones y siete constantes nuevos pertenecen a `ui.media`. Se cotejaron las firmas, los contratos, el orden y los tipos de los campos, las variantes y derivaciones de `Truth` y la representación privada de `Condition`.

### Consumo y bloqueo

C comprobó `nexo lock --check` en la base, tanto en el paquete como en el consumidor. Tras incorporar los tres módulos, el consumidor devolvió 1 por cambio de código sin escribir. `nexo lock` en `tests/` actualizó únicamente `checksum` sin avisos. Se volvió a leer el TOML y se repitió la comprobación sin cambios antes y después de las pruebas. El [manifiesto del consumidor](tests/nexo.toml) sigue apuntando a `..`. El [bloqueo](tests/nexo.lock) tiene formato 1 y una sola entrada `ui` 0.1.0.

| SHA-256 | Base | Etapa 11 |
|---|---|---|
| Paquete, tras `sha256:` | `8b888fc1622bd97fa9a4e12977bb0f1b3ac19c325aa7d2031b610e9a48f28f09` | `03b33eacd83ee2194814a04e881f59c564047c1f8a587f0541f1dda881aea11b` |
| Archivo `tests/nexo.lock` | `717a2d51ad9cb8c96f61fb5079d948cdc71966f9968480efd027782b8bb25dc3` | `55ae07eed01bf0ad9ba896dcadd53a10d2d9a3969e27c16baee5ba81716540a7` |

[`examples.py`](scripts/examples.py) recalcula la huella de `nexo.toml` y los 39 módulos alcanzables desde `ui.n`, sin `tests/`. Ordena rutas relativas con `/`, retira el BOM UTF-8 inicial y cambia CRLF por LF, conservando CR sueltos. Incorpora por cada archivo la ruta y después el contenido. Antes de cada tramo incorpora su número de bytes como entero sin signo de ocho bytes en orden de menor a mayor peso.

El mismo valor se comprobó en el [README](README.md#uso-local), en `tests/` y en las aplicaciones desechables con `../Nexo.Libraries/Nexo.UI` y `../Nexo.UI`. Sin `AETHER` ni `NEXO_REPO`, y sin Git en las copias aisladas del paquete, se comprobó por aplicación la ausencia inicial de bloqueo, salida 1 sin escribir, escritura sin avisos, lectura de TOML, ruta efectiva y comprobación final con estado 0. Un dígito alterado provocó estado 1 sin reparación. Además del ensayo sobre las copias aisladas se ejecutó el ejemplo de medios en una aplicación hermana del clon completo. Tanto `nexo run --no-hot` como el binario de `nexo build --no-hot` imprimieron `true false true 1 false` y LF. Los once ejemplos pasaron la comprobación individual y la ejecución conjunta en ambos modos. Las pruebas de privacidad y propiedad registraron un `NX-E0201` y seis `NX-E1308`, incluida la construcción externa de `media.Condition`.

### Costes estáticos y representación

`nexo check --costs --json` verificó `no_alloc`, `no_io`, `allocates=never`, `certainty=verified`, máximo cero y sitios vacíos en 105 funciones. Son las 95 consultas de DOM y selectores, `declaration.TokenAt`, `declaration.HasVariable`, `variable.Defaults`, `variable.LocalCount` y las seis operaciones de medios `DefaultEnvironment`, `Evaluate`, `Matches`, `And`, `Or` y `Not`. El [consumidor](tests/mediachecks.n) las invoca bajo las dos promesas con condición y entorno por `view`. En `tests/`, el informe de costes de `mediachecks.Borrowed` confirmó máximo verificado cero y sitios vacíos. En el C emitido, `Evaluate` pasa a `Run` la dirección del valor de `Shared` y el entorno prestado mediante `f495_Run(&(*l0).f0->v,&(*l1))` en el consumidor final. Ni esa lectura ni el recorrido copian las listas. `Run`, `Check` y `css.Resolve` presentan también cero sitios y máximo verificado cero.

| Función | Sitios | Marcados repetibles | Lectura de la evidencia |
|---|---:|---:|---|
| `Compile` | 5 | 4 | Dos rutas excluyentes hacia `Build` y `scan.Read` y un `SliceBytes` solo ante NUL. `always`, verificado, `no_io`. |
| `Build` | 3 | 2 | La creación de `Shared` se ejecuta una sola vez. Los demás sitios se atribuyen a `Add` y al crecimiento de diagnósticos. |
| `Add` | 4 | 3 | Cuerpo recortado, lectura del rasgo y crecimiento de las listas de rasgos y ramas. |
| `Profile` | 2 | 2 | `scan.Read` y `Admitted → Supported → Fold`. `maybe`, estimado, `no_io`. |
| `scan.Read` | 8 | 6 | Componentes, pila, alternativas, máscara y reparación al final. |
| `feature.Read` | 20 | 4 | Lectura y publicación de textos. `Size` alcanza `css.ParseCalc` y `css.ParseNumericLiteral`. |

Los sitios estáticos resumen llamadas transitivas. Dos sitios asociados a `Shared` en `Compile` no implican dos reservas por informe. La condición conserva vectores planos bajo un único dueño compartido. No se modificaron los lectores anteriores de texto, de números ni de componentes. Por ello se mantuvo su regresión de memoria y el estudio histórico anterior conserva el alcance documentado.

### Referencias y comparación diferencial

[`bash scripts/check.sh --both`](scripts/check.sh) construye los objetos C++20 con `-UNDEBUG -ffp-contract=off` y sin `AETHER_CSS_NUMERIC_ONLY`. Las dos pruebas directas de medios y el adaptador comparten `media_condition.o`, `css_variable_tokens.o` y `css_length.o`. El grupo de H5 añade el analizador de selectores. El adaptador reúne el compilador de reglas, DOM, coincidencias y resolutores de variables sin duplicar objetos. Un ámbito de asignación por escenario conserva las raíces. La consulta original y su negación distinguen verdadero, falso y desconocido. El adaptador recoge los cuatro campos de cada diagnóstico y evalúa el perfil nativo sobre la vista completa, aun con NUL.

| Original | Observaciones |
|---|---|
| `test_media_condition_parser.cpp` | 10 580, cero fallos. El catálogo conserva 5 279 casos de la matriz y las 11 extensiones por ancho, a 320 y 800. |
| `test_media_condition_iterative.cpp` | 44 comprobaciones, cero fallos. |
| `h5_core_tests.cpp` | 48 comprobaciones, 28 de medios. Fallos de reserva ejercitados en 29 puntos de selectores y 12 de medios. |
| `test_media_percentage_lengths.cpp` con Core | 12 de B y 4 de C, cero fallos. |
| `test_media_typed_values.cpp` con Core | 10 583 observaciones de ABI, cero fallos. |
| `test_media_dpi.cpp` con Core | `fails=0`, incluidas las 40 llamadas de medios. |

Las observaciones nativas son controles separados. La comprobación de sintaxis con g++ y `-Wall -Wextra -Wpedantic` de `media_reference.cpp` y `media_v3.cpp`, con las cabeceras externas como sistema, terminó sin avisos. [`check-media-runtime.sh`](scripts/check-media-runtime.sh) construyó los tres últimos objetivos mediante CMake fuera de AetherUI, `BUILD_TESTING=ON`, `AETHERUI_BUILD_TESTS=ON`, configuración vacía y `-UNDEBUG -ffp-contract=off`. Comprobó `flags.make`, aserciones y ejecutables. Para los tres, `ldd` identificó `libaether_core.so.0` de esa misma construcción, cotejada por identidad de archivo con `libaether_core.so`. También se cargaron `libstdc++.so.6`, `libgcc_s.so.1`, `libc.so.6` y `libm.so.6`. La construcción conservó los 79 avisos de los originales, incluidos seis por conversión de `round` a `float` en DPI. Los dos arneses nativos usaron `CMAKE_BUILD_PARALLEL_LEVEL=1` y directorios independientes. [`check-variable-runtime.sh`](scripts/check-variable-runtime.sh) siguió siendo independiente, con sus ocho objetivos de ámbito, límites, cadenas, caja, herencia, abreviaturas, cadenas de Tailwind y fondo. La auditoría enlazó los 109 objetos de Core y ejercitó 14 casos, 28 ámbitos, 21 valores y cinco eventos de fondo, cuatro distintos.

Los seis documentos de P0-12, VIS-01 y DPI-01 aportaron 22 preámbulos y 21 reglas. Hubo 62 evaluaciones aisladas, 58 activaciones por regla, 26 declaraciones y 32 vistas. Se comprobaron los bits de la tabla del plan, la proyección de anfitriones en preorden y las declaraciones, incluida la regla sin anfitrión `#m9`. La referencia de hojas confirmó 32 bloques y rechazó el 33 con `AETHER_ERROR_INVALID_STATE` y `AETHER-CSS-LIMIT`, sin cambiar las reglas previas ni el identificador siguiente. Este límite pertenece a las hojas. El filtro de medios se ejercitó con el padre y el hijo a 320, 800, 320 y una relectura del hijo de 800, en ambas vistas y con ausencia, texto, vacío válido, inválido y trabajo agotado. Las consultas de dimensión con `var()` siguieron siendo desconocidas también bajo `not`.

| Filas por modo, sin cabeceras de sección | Habitual | Ampliada | Semillas adicionales |
|---|---:|---:|---|
| Geometría | 8 390 | 8 390 | |
| Flexbox | 4 369 | 89 795 | 72134 |
| Longitudes | 3 415 | 21 415 | 39173 |
| Color | 7 360 | 34 351 | 48197 |
| DOM | 4 585 | 13 674 | 5052026 |
| HTML | 13 092 | 42 468 | 6062026 |
| Selectores | 88 784 | 264 430 | `0x5E1EC707` |
| Coincidencias | 10 368 | 30 068 | 827031 |
| Declaraciones | 32 142 | 265 742 | 927031 |
| Variables | 116 628 | 750 853 | 1027031 |
| Etapas 1 a 10 | 289 133 | 1 521 186 | |
| Medios | 45 672 | 138 943 | 110019, 110023, 110027 |
| Total | 334 805 | 1 660 129 | |

Variables conservó 2 003 y 6 019 escenarios, 13 212 y 65 585 operaciones, 2 141 y 14 264 versiones, 6 724 consultas de matriz, 21 pares, 25 particiones y 76 barridos con 42 533 intentos adicionales. La selección de las cargas de variables continúa restringida a `scope-load` y `repeat-8192`.

| Medios | Habitual | Ampliada |
|---|---:|---:|
| Escenarios | 508 | 1 869 |
| Consultas base | 13 636 | 24 693 |
| Entornos del catálogo, distintos | 716, 86 | 3 127, 1 112 |
| Evaluaciones de consultas base | 18 918 | 62 041 |
| Operaciones de composición, raíces publicadas | 31, 31 | 80 031, 39 |
| Resultados T, F, U con raíces | 5 158, 4 554, 9 296 | 15 211, 24 412, 22 532 |
| Admitidas por H5 | 209 | 1 136 |
| Diagnósticos | 11 998 | 49 696 |
| Por código de `AUIMED002` a `AUIMED006` | 63, 10 329, 249, 827, 530 | 768, 32 254, 1 544, 984, 14 146 |

La serie ampliada añadió 6 000 mezclas con cuatro entornos y vuelta al primero, 4 000 secuencias de tokens y 1 024 parejas cerca de umbrales. Solo las mezclas dieron 6 776 T, 13 047 F y 10 177 U, con 770 admisiones H5 y los cinco códigos alcanzables. Se compararon cadenas lógicas de 10 000 pasos, nodos con ambos hijos compartidos, conjunciones y listas de hasta 20 000 repeticiones, 10 001 errores con 10 000 comas, bloques profundos y fuentes de más de 16 MiB. Los 20 000 grupos de `calc` se comprobaron en Nexo en ambos modos, con cierres explícitos, implícitos e incompatibles. La comparación recursiva de `calc` con AetherUI quedó limitada a 64 grupos.

### Controles y huellas de los flujos

Cada serie exigió 104 controles de fila, 80 previos y 24 de medios. Además se rechazaron 40, 80, 171 y 190 copias inválidas en las etapas 8 a 11 respectivamente. Los tres lectores rechazaron individualmente 19 presupuestos y 13 recetas de variables y 62 catálogos de medios. En directo y en el ejecutable hubo dos empalmes correctos y doce rechazos por modo, con terminación distinta en `--variables` y en el flujo conjunto. Se comprobaron los terminadores en los bytes originales del catálogo y de cada salida, corrupciones individuales de `run` y `build`, y daños idénticos en las tres salidas. Se exigió el rechazo previsto.

[`media_hashes.py`](scripts/media_hashes.py) comprueba en binario una única línea `@media`. El prefijo conserva el LF anterior y la sección comienza después del LF de la cabecera. Los SHA-256 de las diez etapas anteriores permanecieron intactos. La sección nueva coincidió byte por byte entre referencia, directo y ejecutable. En el flujo completo, las primeras etapas admiten normalización numérica. Los dos modos se comprueban por separado aun cuando comparten huella.

| Serie y flujo | SHA-256 del prefijo | SHA-256 completo |
|---|---|---|
| Habitual, entrada | `618e503d7e4a3cf6f430f4a3def3e809b4a00cb56db67c089d318977a8466d16` | `f690a29b5ebc7d94a709b3942f1ad0d403b0e7c90710d71304d2249a2ed1db75` |
| Habitual, referencia | `9ac8f5d04987f126dfd93c7406c83351084df923c6bf23814f75a0215f92ef51` | `703c72ba6274b8dc3cd9badf6dbb7c73f028549025142dfcbc2988977e7b83da` |
| Habitual, run y build | `4a80c2e940e901dbde86f6376882645630d926c2b1df2592572311ddccf897a6` | `a8c86c5d3bd8ca0f8dcdc0b02d9c9b8bc8d2cb7dfeffad8ea20295d0951c05db` |
| Ampliada, entrada | `4c0c74235b6eda306b7934b804d25948dd5c4192ec3ea375320d73e502df59e6` | `32f393a91f5c7a01d6bdac019f25506068c81d264518441187363d33ba87e591` |
| Ampliada, referencia | `f4e821b03a81fd9951ac8a7b3404917f13237efe1ce51453d03fc33bb90c19eb` | `c5cc0f9c1c9a88c525122bea3e08f42fd6583e998a4364d87030e842d9be88ea` |
| Ampliada, run y build | `9cb245d8be2fa624e38ec3a2d73e5af446207d01caaed8dd4d4e247d84f70a04` | `5b95b3e4e860d5f3bd60d8dbf47e7de3ae389b6b9e3b48c223f98ccbff0c3dbc` |

| Sección de medios | SHA-256 del catálogo | SHA-256 de cada salida |
|---|---|---|
| Habitual | `1ba90fd682a86e06e08bf605eb483d08520657a9d97613cdc83d5c0df596b7f1` | `7848a9f809798583cbc3ec07320fba44d77664246500b271123d649a4136130d` |
| Ampliada | `24de10fb382d66210e11ba86e41358d4ae6dea189e11dc9d03feb9641e0b7ef1` | `8a1a1a6ea8c13eea517b2d0836d59072d0bf091516adff1a5b1996d6dd3022b0` |

### Consumidores completos y comprobaciones aisladas de variables

El [lanzador](tests/textmeasure.cpp) midió el proceso de cada consumidor desde el arranque hasta su salida. Quedaron fuera la generación del catálogo, la compilación y la comparación. La orden directa fue `nexo run --no-hot main.n --` en `tests/`, con `--stress` en la ampliada. El ejecutable de `nexo build --no-hot` recibió los mismos argumentos. Los valores incluyen arranque y E/S en la CPU 3. Son observaciones del proceso completo mientras corrían otros arneses en núcleos separados. Durante el cierre concurrente, dos lecturas en la ampliada registraron un aumento de `nr_throttled` de 47 904 a 48 523 y de `throttled_usec` de 3 588 118 719 a 3 591 195 190 para todo el grupo. Estas cifras no permiten atribuir una pausa a un proceso concreto. La comparación por tamaños se hizo en la franja aislada indicada más abajo.

| Serie | Modo | Pared en s | CPU en s | Pico en KiB |
|---|---|---:|---:|---:|
| Habitual | `run` | 63,924647 | 62,320803 | 48944 |
| Habitual | `build` | 0,510869 | 0,510540 | 5572 |
| Ampliada | `run` | 455,022550 | 448,525360 | 153976 |
| Ampliada | `build` | 4,455216 | 4,391766 | 54552 |

En `tests/` se ejecutó cada sección de variables por separado mediante `nexo run --no-hot main.n -- --variables` y el binario con `--variables`. Las salidas coincidieron con los bytes de las secciones nativas correspondientes, desde la primera fila tras `@variables` hasta el LF anterior a `@media`.

- Serie habitual, `f9d14eb312cd8a4ba295b0e865b695416b0607d73758002bee9049eb74ea9132`.
- Serie ampliada, `812c7ad5fcc4bd37f5882ff9fabd92f1fd8e2cb2211578d0da669c8c696103d6`.

[`variable_measure.py`](scripts/variable_measure.py) usó los dos subconjuntos habituales de la sección ampliada, con un calentamiento y diez muestras alternadas con arranque y E/S. Los cuartiles y la mediana se calcularon por carga en el ejecutable.

| Carga | Q1 en ms | Mediana en ms | Q3 en ms | Q1 en KiB | Mediana en KiB | Q3 en KiB |
|---|---:|---:|---:|---:|---:|---:|
| `scope-load` | 5,909 | 5,965 | 6,117 | 1916,000 | 2016,000 | 2016,000 |
| `repeat-8192` | 10,898 | 12,270 | 12,906 | 4398,000 | 4482,000 | 4493,000 |

### Memoria y liberaciones

El verificador común ejecutó [`mediamemory.n`](tests/mediamemory.n) mediante [`media_memory.py`](scripts/media_memory.py). Las ejecuciones `run`, `build` y el binario instrumentado de `nexo build --no-hot --emit-c` produjeron los mismos bytes, SHA-256 `c153021563d9306da52fe7c457f0c4739f700dc458ed66b5c2da684d6ccfc242`. Puede repetirse con `python3 -B scripts/media_memory.py "$TMPDIR/medios"`. Solo la última variante observa la representación interna. Las otras dos releen el contenido y verifican qué resultado sigue disponible al soltar el contenedor.

| Ruta, cifras por cada nombre | Casos | Textos | Condiciones | Fases 1 y 2, cada una | Fases 3 y 4, cada una | Liberaciones |
|---|---:|---:|---:|---:|---:|---:|
| `empty`, `syntax` | 63 | 563 | 81 | 63 | 63 | 91 |
| `screen`, `valid` | 18 | 58 | 36 | 18 | 18 | 26 |
| `missing`, `value`, `name`, `upper`, `enum` | 84 | 752 | 108 | 84 | 84 | 258 |
| `mask`, `implicit` | 7 | 61 | 9 | 7 | 7 | 35 |
| `double` | 7 | 93 | 9 | 7 | 7 | 42 |
| `padding` | 1 | 7 | 1 | 1 | 1 | 3 |
| `padded-mask` | 1 | 7 | 1 | 1 | 1 | 4 |
| `fold`, `tiny` | 1 | 2 | 2 | 1 | 1 | 1 |
| `reports`, `diagnostics` | 1 | 100 | 0 | 10 | 1 | 30 |
| Total | 609 | 5 435 | 807 | 627 | 609 | 1 705 |

Se observaron hasta 20 generaciones vivas a la vez, con límite de 128. Las fases son argumento preparado, informe sin origen ni máscara, resultado seleccionado y descarte final. En el control de colas hay diez entradas independientes antes de la tercera fase. El seguimiento registra la última liberación de cada búfer observado y cuenta cada generación una sola vez.

- Las fuentes cubrieron las nueve formas de preparación, incluidas reducciones de 1 MiB mediante `Replace` seguidas de cortes estrictos. Se detectó la capacidad sobrante de los nueve cortes completos de control, siete vacíos y dos de 24 bytes. Los campos publicados hasta 23 bytes y los literales carecían de búfer dinámico. El mensaje de `AUIMED006`, 27 bytes, mantuvo la identidad del literal estático. Las propiedades y valores largos tuvieron capacidad y uso exactamente iguales a su longitud, con desplazamiento cero. Los mensajes interpolados respetaron el límite de 64 bytes o el doble de su tamaño, el mayor de ambos.
- Tras 10 000 alternativas y un `all` final, ramas y rasgos tuvieron longitud y capacidad cero. En la consulta residual tras un `print` largo ambas listas tenían longitud 1 y capacidad 4, igual que con la dimensión aislada.
- En copias alteradas, conservar la propiedad o el valor largo impidió liberar el origen en la segunda fase. Conservar la reserva de `Replace` en el campo de 24 bytes falló por capacidad. Las tres salidas visibles seguían intactas. Se rechazaron además la generación cambiada de una liberación y la longitud alterada de una observación.
- El lector previo de texto conservó 1 527 casos, 6 527 accesos, 2 879 liberaciones y cero defectos. El control independiente de `text_negative.py` rechazó sus 13 cambios de código y siete trazas inválidas. La prueba de variables confirmó 12 orígenes liberados y 36 resultados compactos.

Cada proceso recibe `--resident` con el objeto, la cantidad y los bytes de relleno por fuente. En directo se usa `nexo run --no-hot mediamemory.n -- --resident reports 10 4194304`, por ejemplo. El binario recibe los mismos argumentos desde `--resident`. Tras el prefijo de 34 bytes se añaden NUL, un dígito y el relleno. En `sources` se conservan deliberadamente las diez fuentes junto a sus diagnósticos. Se lee `/proc/PID/status` en reposo. Las ternas son `VmData / VmSize / VmRSS` en KiB. El pico de `wait4` incluye arranque y preparación de una fuente a la vez. El control del lanzador con `/bin/true` dio 384 KiB con y sin la reserva de 64 MiB del controlador.

| Modo | Conservado | Cantidad | Cola en MiB | Pico en KiB | Antes | Vivos | Tras soltar |
|---|---|---:|---:|---:|---|---|---|
| run | reports | 1 | 0 | 32936 | 1074500/1125384/32812 | 1074500/1125384/32812 | 1074500/1125384/32812 |
| run | reports | 10 | 0 | 32936 | 1074540/1125384/32840 | 1074540/1125384/32840 | 1074540/1125384/32840 |
| run | reports | 1 | 4 | 40764 | 1074516/1125384/32668 | 1074516/1125384/32668 | 1074516/1125384/32668 |
| run | reports | 10 | 4 | 40952 | 1074512/1125384/32788 | 1082176/1125384/40468 | 1082176/1125384/40468 |
| run | diagnostics | 1 | 0 | 32824 | 1074528/1125384/32744 | 1074528/1125384/32744 | 1074528/1125384/32744 |
| run | diagnostics | 10 | 0 | 32700 | 1074524/1125384/32680 | 1074524/1125384/32680 | 1074524/1125384/32680 |
| run | diagnostics | 1 | 4 | 40904 | 1074520/1125384/32756 | 1074520/1125384/32756 | 1074520/1125384/32756 |
| run | diagnostics | 10 | 4 | 40904 | 1074528/1125384/32740 | 1082192/1125384/40420 | 1082192/1125384/40420 |
| run | sources | 10 | 4 | 77344 | 1074524/1125384/32860 | 1119188/1195020/77412 | 1110860/1125384/32476 |
| build | reports | 1 | 0 | 920 | 263720/67439548/936 | 263720/67439548/976 | 263720/67439548/976 |
| build | reports | 10 | 0 | 912 | 263720/67439548/936 | 263720/67439548/988 | 263720/67439548/988 |
| build | reports | 1 | 4 | 9100 | 263720/67439548/932 | 263720/67439548/988 | 263720/67439548/988 |
| build | reports | 10 | 4 | 9164 | 263720/67439548/932 | 275884/67439548/9188 | 275884/67439548/9188 |
| build | diagnostics | 1 | 0 | 920 | 263720/67439548/904 | 263720/67439548/968 | 263720/67439548/968 |
| build | diagnostics | 10 | 0 | 920 | 263720/67439548/936 | 263720/67439548/976 | 263720/67439548/976 |
| build | diagnostics | 1 | 4 | 8976 | 263720/67439548/932 | 263720/67439548/976 | 263720/67439548/976 |
| build | diagnostics | 10 | 4 | 9176 | 263720/67439548/932 | 275888/67439548/9180 | 275888/67439548/9180 |
| build | sources | 10 | 4 | 45896 | 263720/67439548/932 | 349660/67521508/46088 | 267700/67439548/5088 |

Con diez colas de 4 MiB, retener los informes o los diagnósticos produjo picos próximos a los de una única entrada con relleno. El control con diez fuentes aumentó el pico a 77 344 KiB en directo y a 45 896 KiB en el binario. Las cifras residentes pueden permanecer elevadas después de la última liberación. Los contadores del núcleo para el pico y para `VmRSS` tienen distinta precisión. `VmSize` incluye reservas virtuales. Por estas razones la comprobación de capacidad y liberación se basa en las generaciones observadas, sin atribuir al intérprete la representación de las cadenas compiladas.

### Mediciones por tamaños

En el clon de pruebas se ejecutó `taskset -c 2 python3 -B scripts/media_measure.py "$TMPDIR/costes"` con un temporal nuevo en Linux. La CPU 2 se reservó para el ensayo, con el otro verificador en la 3 y límite de grupo 400 000 µs por 100 000 µs. El reloj `std.time.Ticks` entrega nanosegundos. Se generó la entrada antes de cada intervalo y se imprimió el resultado después.

- Para 10 000 y 20 000 términos las conjunciones midieron 219 995 y 439 995 bytes. Todas las condiciones de ancho mínimo se cumplen. Las listas de 179 995 y 359 995 bytes descartan todas las alternativas de ancho máximo y deciden el resultado con la igualdad final. Se compiló una vez por tamaño y pareja. La misma condición se evaluó con `Matches` alternando 800 y 960 píxeles 4 veces en directo y 128 en el binario. Las sumas ponderadas de los aciertos fueron 10 y 8 256 para la conjunción, 4 y 4 096 para la disyunción.
- Para `Profile` se usaron 50 000 llamadas en directo y 4 000 000 compiladas en vacío, 65 537 y 16 777 217 bytes. Con 65 536 bytes se usaron 2 y 256 llamadas. Solo este último tamaño del ensayo admite el texto `screen` con espacios y da 65 536 bytes consumidos. Para `Compile` con el mismo prefijo de 34 bytes, NUL y cola de 0 o 4 194 304 bytes hubo 500 y 8 192 llamadas. Se comprobó la suma de los bytes efectivos, el número de diagnósticos y la longitud del valor en cada lote.
- Cada intento contiene un calentamiento por tamaño y cuatro parejas AB, BA, AB, BA. Las tablas dan nanosegundos por llamada, incluidos el bucle y la acumulación correspondiente. Los cuartiles son inclusivos. Los cambios de signo entre las diferencias medianas de ambos órdenes motivan repetir la medición en aislamiento. Se conservan todos los intentos.

#### `run`, intento 1

El signo cambió según el orden en el perfil fuera de tamaño y la compilación del prefijo.

| Consulta | Términos o bytes | Calentamiento | Cuatro muestras | Q1 | Mediana | Q3 |
|---|---:|---:|---|---:|---:|---:|
| Compilar conjunción | 10000 | 1129184246 | 1320555799 · 1142632736 · 1343825931 · 1303337490 | 1263161301,5 | 1311946644,5 | 1326373332 |
| Compilar conjunción | 20000 | 2364038334 | 2575957099 · 2728280519 · 2647201291 · 2727989715 | 2629390243 | 2687595503 | 2728062416 |
| Evaluar conjunción | 10000 | 12413966,5 | 17554376 · 11952327,25 · 18465447,75 · 16614446,25 | 15448916,5 | 17084411,125 | 17782143,938 |
| Evaluar conjunción | 20000 | 37705472 | 31799651,25 · 32398503,5 · 33125752 · 35553637,25 | 32248790,438 | 32762127,75 | 33732723,312 |
| Compilar lista | 10000 | 1256845931 | 1427221240 · 1195619562 · 1345873050 · 1437530585 | 1308309678 | 1386547145 | 1429798576,25 |
| Compilar lista | 20000 | 2657074152 | 2354841242 · 2556894671 · 2356273040 · 2543204738 | 2355915090,5 | 2449738889 | 2546627221,25 |
| Evaluar lista | 10000 | 27220840,25 | 32596273,75 · 28820553 · 28549236,25 · 27399901,25 | 28261902,5 | 28684894,625 | 29764483,188 |
| Evaluar lista | 20000 | 54183668,5 | 53293985,25 · 57891824 · 54618738,5 · 53382075,5 | 53360052,938 | 54000407 | 55437009,875 |
| Perfil | 0 | 537,322 | 488,453 · 513,369 · 501,551 · 534,528 | 498,277 | 507,460 | 518,659 |
| Perfil | 65536 | 187024359,5 | 190643306,5 · 186831265,5 · 189537524 · 203067734,5 | 188860959,375 | 190090415,25 | 193749413,5 |
| Perfil fuera de tamaño | 65537 | 552,946 | 540,966 · 530,604 · 532,740 · 615,379 | 532,206 | 536,853 | 559,569 |
| Perfil fuera de tamaño | 16777217 | 575,215 | 597,501 · 541,534 · 493,605 · 568,042 | 529,551 | 554,788 | 575,407 |
| Compilar prefijo | 0 | 119949,198 | 117749,76 · 111013,286 · 189381,898 · 122217,482 | 116065,641 | 119983,621 | 139008,586 |
| Compilar prefijo | 4194304 | 119227,056 | 114689,258 · 113763,434 · 112778,242 · 122889,268 | 113517,136 | 114226,346 | 116739,26 |

#### `run`, intento 2

El signo cambió según el orden en el perfil fuera de tamaño.

| Consulta | Términos o bytes | Calentamiento | Cuatro muestras | Q1 | Mediana | Q3 |
|---|---:|---:|---|---:|---:|---:|
| Compilar conjunción | 10000 | 1361026802 | 1322148894 · 1343352702 · 1239025096 · 1222049705 | 1234781248,25 | 1280586995 | 1327449846 |
| Compilar conjunción | 20000 | 2575183319 | 2519507827 · 2560647286 · 2539179438 · 2319305723 | 2469457301 | 2529343632,5 | 2544546400 |
| Evaluar conjunción | 10000 | 16425163,25 | 16588714 · 16608865,5 · 17057388,25 · 15792193,75 | 16389583,938 | 16598789,75 | 16720996,188 |
| Evaluar conjunción | 20000 | 33449809 | 34475885 · 34165981,25 · 32623231,5 · 34180786,75 | 33780293,812 | 34173384 | 34254561,312 |
| Compilar lista | 10000 | 1141404549 | 1157900153 · 1169324718 · 1203023270 · 1220992402 | 1166468576,75 | 1186173994 | 1207515553 |
| Compilar lista | 20000 | 2430299386 | 2375933829 · 2339858713 · 2300416782 · 2346055321 | 2329998230,25 | 2342957017 | 2353524948 |
| Evaluar lista | 10000 | 26980550,25 | 27545249,75 · 27804133,25 · 27423042,75 · 27543162,25 | 27513132,375 | 27544206 | 27609970,625 |
| Evaluar lista | 20000 | 68797943,5 | 54248519,75 · 76108028,25 · 56946052,5 · 53924347,75 | 54167476,75 | 55597286,125 | 61736546,438 |
| Perfil | 0 | 520,913 | 780,494 · 476,919 · 583,411 · 567,568 | 544,905 | 575,489 | 632,682 |
| Perfil | 65536 | 187479220 | 197335895 · 190862002 · 185300142 · 190638454,5 | 189303876,375 | 190750228,25 | 192480475,25 |
| Perfil fuera de tamaño | 65537 | 545,982 | 563,202 · 613,143 · 532,596 · 579,970 | 555,550 | 571,586 | 588,263 |
| Perfil fuera de tamaño | 16777217 | 552,282 | 564,021 · 536,193 · 548,918 · 578,982 | 545,737 | 556,470 | 567,762 |
| Compilar prefijo | 0 | 121130,39 | 152237,854 · 123097,928 · 118654,884 · 125599,374 | 121987,167 | 124348,651 | 132258,994 |
| Compilar prefijo | 4194304 | 131467,47 | 127162,218 · 119776,696 · 121251,85 · 123845,892 | 120883,062 | 122548,871 | 124674,974 |

#### `build`, intento 1

El signo cambió según el orden en el perfil fuera de tamaño y la compilación del prefijo.

| Consulta | Términos o bytes | Calentamiento | Cuatro muestras | Q1 | Mediana | Q3 |
|---|---:|---:|---|---:|---:|---:|
| Compilar conjunción | 10000 | 6182089 | 6030906 · 5691265 · 5744834 · 5787227 | 5731441,75 | 5766030,5 | 5848146,75 |
| Compilar conjunción | 20000 | 11954113 | 11366548 · 11855427 · 12129942 · 11858182 | 11733207,25 | 11856804,5 | 11926122 |
| Evaluar conjunción | 10000 | 34918,867 | 35095,070 · 36221,023 · 35565,766 · 36964,391 | 35448,092 | 35893,395 | 36406,865 |
| Evaluar conjunción | 20000 | 66902,164 | 70724,438 · 72325,781 · 71188,164 · 73642,016 | 71072,232 | 71756,973 | 72654,840 |
| Compilar lista | 10000 | 5749000 | 5918821 · 5621893 · 5306840 · 5863019 | 5543129,75 | 5742456 | 5876969,5 |
| Compilar lista | 20000 | 11874655 | 11992148 · 12063734 · 11590938 · 11757714 | 11716020 | 11874931 | 12010044,5 |
| Evaluar lista | 10000 | 89411,039 | 89623,531 · 98790,633 · 89314,398 · 91192,641 | 89546,248 | 90408,086 | 93092,139 |
| Evaluar lista | 20000 | 183305,156 | 180157,625 · 178173,141 · 177490,344 · 179345,414 | 178002,441 | 178759,277 | 179548,467 |
| Perfil | 0 | 2,360 | 2,325 · 2,242 · 2,263 · 2,343 | 2,258 | 2,294 | 2,330 |
| Perfil | 65536 | 978593,555 | 994422,777 · 941191,73 · 878592,398 · 964045,957 | 925541,897 | 952618,844 | 971640,162 |
| Perfil fuera de tamaño | 65537 | 2,353 | 2,320 · 2,331 · 2,241 · 2,411 | 2,300 | 2,325 | 2,351 |
| Perfil fuera de tamaño | 16777217 | 2,373 | 2,293 · 2,162 · 2,299 · 2,338 | 2,260 | 2,296 | 2,308 |
| Compilar prefijo | 0 | 654,157 | 657,781 · 649,083 · 621,670 · 666,065 | 642,230 | 653,432 | 659,852 |
| Compilar prefijo | 4194304 | 625,075 | 663,409 · 613,562 · 622,492 · 640,307 | 620,260 | 631,400 | 646,082 |

#### `build`, intento 2

El signo cambió según el orden en la compilación de la conjunción.

| Consulta | Términos o bytes | Calentamiento | Cuatro muestras | Q1 | Mediana | Q3 |
|---|---:|---:|---|---:|---:|---:|
| Compilar conjunción | 10000 | 6211234 | 5992803 · 27181488 · 4237398 · 4873615 | 4714560,75 | 5433209 | 11289974,25 |
| Compilar conjunción | 20000 | 12451341 | 11887261 · 12438813 · 13261595 · 8102750 | 10941133,25 | 12163037 | 12644508,5 |
| Evaluar conjunción | 10000 | 36964,812 | 36022,336 · 20106,953 · 19796,336 · 21441,336 | 20029,299 | 20774,145 | 25086,586 |
| Evaluar conjunción | 20000 | 74385,375 | 80198,930 · 174237,148 · 38832,562 · 45908,523 | 44139,533 | 63053,727 | 103708,484 |
| Compilar lista | 10000 | 4812575 | 3360147 · 3593801 · 4186433 · 5456964 | 3535387,5 | 3890117 | 4504065,75 |
| Compilar lista | 20000 | 12318776 | 8218039 · 7749118 · 9818726 · 12487655 | 8100808,75 | 9018382,5 | 10485958,25 |
| Evaluar lista | 10000 | 48325,055 | 46154,906 · 51004,156 · 48865,383 · 83565,375 | 48187,764 | 49934,770 | 59144,461 |
| Evaluar lista | 20000 | 91522,477 | 93122,883 · 100384,203 · 159872,32 · 166845,633 | 98568,873 | 130128,262 | 161615,648 |
| Perfil | 0 | 2,226 | 1,211 · 2,212 · 2,221 · 1,270 | 1,255 | 1,741 | 2,214 |
| Perfil | 65536 | 738578,934 | 583959,734 · 694222,617 · 974719,289 · 932461,562 | 666656,896 | 813342,09 | 943025,994 |
| Perfil fuera de tamaño | 65537 | 2,227 | 1,241 · 2,208 · 2,310 · 1,312 | 1,294 | 1,760 | 2,233 |
| Perfil fuera de tamaño | 16777217 | 1,312 | 1,336 · 2,220 · 3,394 · 1,763 | 1,656 | 1,991 | 2,513 |
| Compilar prefijo | 0 | 590,984 | 354,493 · 623,214 · 651,385 · 382,025 | 375,142 | 502,619 | 630,257 |
| Compilar prefijo | 4194304 | 339,324 | 393,953 · 614,424 · 380,016 · 332,878 | 368,232 | 386,985 | 449,071 |

#### `build`, intento 3

El signo cambió según el orden en el perfil fuera de tamaño y la compilación del prefijo.

| Consulta | Términos o bytes | Calentamiento | Cuatro muestras | Q1 | Mediana | Q3 |
|---|---:|---:|---|---:|---:|---:|
| Compilar conjunción | 10000 | 11055076 | 5685425 · 5669762 · 5455958 · 6025635 | 5616311 | 5677593,5 | 5770477,5 |
| Compilar conjunción | 20000 | 11760143 | 11303232 · 12270244 · 11911896 · 12688979 | 11759730 | 12091070 | 12374927,75 |
| Evaluar conjunción | 10000 | 34889,148 | 33031,172 · 35395,508 · 36022,688 · 36826,531 | 34804,424 | 35709,098 | 36223,648 |
| Evaluar conjunción | 20000 | 67005,773 | 68928,055 · 73857,336 · 72587,508 · 74796,930 | 71672,645 | 73222,422 | 74092,234 |
| Compilar lista | 10000 | 5866531 | 5231657 · 5490048 · 5194423 · 8220725 | 5222348,5 | 5360852,5 | 6172717,25 |
| Compilar lista | 20000 | 27075868 | 17625864 · 13276013 · 31103334 · 15486216 | 14933665,25 | 16556040 | 20995231,5 |
| Evaluar lista | 10000 | 165501,32 | 141683,383 · 82909,406 · 80995,031 · 108914,227 | 82430,812 | 95911,816 | 117106,516 |
| Evaluar lista | 20000 | 194519,641 | 206994,172 · 178621,875 · 282969,852 · 521973,234 | 199901,098 | 244982,012 | 342720,697 |
| Perfil | 0 | 2,340 | 2,263 · 2,329 · 2,490 · 2,348 | 2,313 | 2,339 | 2,384 |
| Perfil | 65536 | 1123684,801 | 1001501,996 · 1054373,438 · 987595,938 · 974096,574 | 984221,097 | 994548,967 | 1014719,856 |
| Perfil fuera de tamaño | 65537 | 4,430 | 2,236 · 4,148 · 2,362 · 2,389 | 2,331 | 2,375 | 2,829 |
| Perfil fuera de tamaño | 16777217 | 2,216 | 2,296 · 2,228 · 3,539 · 3,949 | 2,279 | 2,917 | 3,642 |
| Compilar prefijo | 0 | 899,503 | 614,084 · 691,687 · 697,511 · 639,373 | 633,050 | 665,530 | 693,143 |
| Compilar prefijo | 4194304 | 607,198 | 587,370 · 605,770 · 652,662 · 897,088 | 601,170 | 629,216 | 713,769 |

#### `build`, intento 4

El signo cambió según el orden en la compilación de la conjunción, el perfil fuera de tamaño y la compilación del prefijo.

| Consulta | Términos o bytes | Calentamiento | Cuatro muestras | Q1 | Mediana | Q3 |
|---|---:|---:|---|---:|---:|---:|
| Compilar conjunción | 10000 | 6711710 | 5855269 · 5329554 · 5428621 · 20147607 | 5403854,25 | 5641945 | 9428353,5 |
| Compilar conjunción | 20000 | 12526208 | 11317910 · 11669898 · 12054454 · 12449746 | 11581901 | 11862176 | 12153277 |
| Evaluar conjunción | 10000 | 40476,453 | 35240,000 · 34086,898 · 38374,617 · 39926,273 | 34951,725 | 36807,309 | 38762,531 |
| Evaluar conjunción | 20000 | 75621,234 | 75366,414 · 68899,625 · 74553,891 · 77889,344 | 73140,324 | 74960,152 | 75997,146 |
| Compilar lista | 10000 | 6327344 | 5194085 · 5644339 · 5254986 · 5651880 | 5239760,75 | 5449662,5 | 5646224,25 |
| Compilar lista | 20000 | 11644060 | 12021566 · 11889441 · 12082075 · 11102192 | 11692628,75 | 11955503,5 | 12036693,25 |
| Evaluar lista | 10000 | 87758,875 | 87647,383 · 86531,594 · 84733,555 · 89040,680 | 86082,084 | 87089,488 | 87995,707 |
| Evaluar lista | 20000 | 169489,719 | 182282,617 · 178749,375 · 179740,984 · 172367 | 177153,781 | 179245,18 | 180376,393 |
| Perfil | 0 | 2,294 | 2,206 · 3,043 · 2,653 · 2,463 | 2,399 | 2,558 | 2,750 |
| Perfil | 65536 | 925967,328 | 949946,613 · 948610,898 · 850288,742 · 966047,266 | 924030,359 | 949278,756 | 953971,776 |
| Perfil fuera de tamaño | 65537 | 2,250 | 2,179 · 4,185 · 2,063 · 2,351 | 2,150 | 2,265 | 2,810 |
| Perfil fuera de tamaño | 16777217 | 2,495 | 2,248 · 2,220 · 2,266 · 2,714 | 2,241 | 2,257 | 2,378 |
| Compilar prefijo | 0 | 582,404 | 560,925 · 739,969 · 575,239 · 644,322 | 571,660 | 609,781 | 668,234 |
| Compilar prefijo | 4194304 | 768,158 | 609,644 · 637,381 · 613,235 · 669,499 | 612,338 | 625,308 | 645,411 |

#### Lectura conjunta

El arnés ejecutó dos intentos por modo. Ante una muestra de 27,18 ms al compilar 10 000 términos de conjunción en el segundo intento del binario, se repitió dos veces más el mismo ejecutable con el argumento `build` bajo la misma afinidad desde `tests/`. El cuarto intento contiene otra muestra de 20,15 ms. Se registraron las 300 filas de los seis intentos. Los calentamientos aparecen solo en su columna y quedan fuera de los cuartiles. Los contadores de grupo permanecieron en `nr_throttled=47720` y `throttled_usec=3587552943` antes y después de cada proceso.

Las columnas muestran la mediana de todas las muestras posteriores al calentamiento por tamaño y el cociente de las medianas de B y A. Cada fila de directo combina ocho muestras por tamaño y cada fila del binario combina dieciséis. En `Perfil fuera de tamaño` se comparan 65 537 y 16 777 217 bytes, en `Compilar prefijo` se comparan 0 y 4 MiB de cola.

| Modo | Consulta | Mediana A en ns | Mediana B en ns | B / A |
|---|---|---:|---:|---:|
| `run` | Compilar conjunción | 1311946644,5 | 2568302192,5 | 1,958 |
| `run` | Evaluar conjunción | 16611655,875 | 33645866,625 | 2,025 |
| `run` | Compilar lista | 1212007836 | 2355557141 | 1,944 |
| `run` | Evaluar lista | 27674691,5 | 54433629,125 | 1,967 |
| `run` | Perfil fuera de tamaño | 552,084 | 556,470 | 1,008 |
| `run` | Compilar prefijo | 122657,705 | 120514,273 | 0,983 |
| `build` | Compilar conjunción | 5718049,5 | 11899578,5 | 2,081 |
| `build` | Evaluar conjunción | 35480,637 | 73114,762 | 2,061 |
| `build` | Compilar lista | 5381902 | 12006857 | 2,231 |
| `build` | Evaluar lista | 87089,488 | 178685,625 | 2,052 |
| `build` | Perfil fuera de tamaño | 2,315 | 2,280 | 0,985 |
| `build` | Compilar prefijo | 641,847 | 613,993 | 0,957 |

Al duplicar los términos se duplican las visitas, porque la conjunción se cumple por entero y ninguna alternativa de la lista decide antes de la última. En esas ocho comparaciones las diferencias medianas agrupadas por orden fueron positivas, pero el tiempo por visita varió. En particular, en el segundo intento del binario los cocientes de las medianas de evaluación de conjunción y lista fueron 3,035 y 2,606. El coste observado incluye tanto el recorrido de las listas como el efecto del sistema y del acceso a los datos. No se infiere una ley exacta de tiempo a partir de esos cocientes.

En las entradas descartadas por tamaño, `Profile` consulta primero la longitud. Las pequeñas diferencias observadas cambian de signo con el orden. En el prefijo con NUL no se apreció un coste proporcional a la cola. También aquí hay diferencias pequeñas en relación con la dispersión. El código detiene la búsqueda en el primer cero y el corte visible y los textos publicados se verificaron por separado. Los resultados no establecen un umbral absoluto de rendimiento.

### Límites y herramientas

El [plan de medios](docs/etapas/11-medios-plan.md#carencias-documentadas-de-nexo) reúne las reproducciones y los enlaces de Nexo para esta revisión. Las alternativas usadas en el cierre mantienen sus límites.

- Se adapta la grafía decimal de [#14](https://github.com/Hackerprod/Nexo/issues/14) después de validarla. Se separa finitud de magnitud y signo [#15](https://github.com/Hackerprod/Nexo/issues/15), con tolerancias desarrolladas en el código Nexo [#18](https://github.com/Hackerprod/Nexo/issues/18). Las longitudes conservan la política de rango de [#25](https://github.com/Hackerprod/Nexo/issues/25) y [#43](https://github.com/Hackerprod/Nexo/issues/43). La resolución admite un subnormal o cero con signo según el resultado en `F64`. Se comprobaron los patrones del [plan](docs/etapas/11-medios-plan.md#fronteras-de-rango-comprobadas-con-el-original), incluidos `1e-320x`, `-1e-324x` y el desbordamiento tras el producto de `dpcm`. El entorno se transporta ampliado exactamente a `F64`, con NaN canónico [#6](https://github.com/Hackerprod/Nexo/issues/6), [#39](https://github.com/Hackerprod/Nexo/issues/39) y [#40](https://github.com/Hackerprod/Nexo/issues/40). Los vecinos se generan por precisión y se conservan redondeos separados [#35](https://github.com/Hackerprod/Nexo/issues/35) y [#36](https://github.com/Hackerprod/Nexo/issues/36). Las igualdades usan dos comparaciones del delta [#38](https://github.com/Hackerprod/Nexo/issues/38).
- La búsqueda de NUL de `Compile` usa la entrada completa [#16](https://github.com/Hackerprod/Nexo/issues/16). La sonda del C identifica la capacidad y la última liberación [#29](https://github.com/Hackerprod/Nexo/issues/29), [#30](https://github.com/Hackerprod/Nexo/issues/30), [#31](https://github.com/Hackerprod/Nexo/issues/31) y [#44, comparación de literales y respaldos dinámicos](https://github.com/Hackerprod/Nexo/issues/44#issuecomment-8140872341). Las comprobaciones de profundidad ejercitan pilas explícitas sin deducir la pila efectiva de `ulimit` [#3](https://github.com/Hackerprod/Nexo/issues/3). Se mantuvieron los índices comprobados [#41](https://github.com/Hackerprod/Nexo/issues/41) y los `match` de opciones [#47](https://github.com/Hackerprod/Nexo/issues/47).
- Para pasar argumentos se indica la raíz antes de `--`, por ejemplo `nexo run --no-hot main.n -- --stress`. En la preparación de la medición se reprodujo el error 2 al omitir la raíz ante `--` [#32](https://github.com/Hackerprod/Nexo/issues/32) y se verificaron las alternativas con el archivo explícito y con `.`. Al comprobar la ayuda, `nexo build --help` y `nexo check --help`, también con `-h`, devolvieron 2. `nexo help build` y `nexo help check` dieron la misma ayuda global que `nexo --help`, alternativa usada para consultar las opciones [#51](https://github.com/Hackerprod/Nexo/issues/51). Se comprobaron salida estándar, avisos y bytes del bloqueo por separado [#45](https://github.com/Hackerprod/Nexo/issues/45) y [#46](https://github.com/Hackerprod/Nexo/issues/46).
- La preparación combinada conservó sus archivos para verificar primero los recuentos y fijar las huellas. La ejecución de cierre añadió los rechazos, las pruebas de memoria y las comprobaciones de cada huella. Los tiempos del consumidor completo se recogieron con el lanzador aislado, pues en la preparación `getrusage` tras el arranque desde Python podía incorporar memoria del controlador. Los datos de capacidad pertenecen al binario de esta revisión en Linux. Las comprobaciones no establecen recuperación ante agotamiento de memoria ni materializan preámbulos de varios GiB.

## Etapa 12 · Cascada por elemento

### Ejecución de C y alcance

La [etapa 12](docs/etapas/12-cascada-plan.md) añade [ui.cascade](cascade.n). Para una propiedad que el consumidor ya ha identificado, compara prioridades y devuelve la última oferta máxima. En el DOM selecciona por nombre exacto las personalizadas locales y conserva la declaración de `content` en `Before` o `After`. Las propiedades ordinarias requieren conocer los destinos del registro. Siguen fuera de la consulta el análisis de hojas completas, la generación de nodos, los presupuestos de expansión y la aplicación al estilo.

| Referencia | Identificación comprobada |
|---|---|
| Base de medios `M` | [4a8ea1affded4d0bff5de0b6fca8016b0d131794](https://github.com/Hackerprod/Nexo.Libraries/commit/4a8ea1affded4d0bff5de0b6fca8016b0d131794), árbol `cee0cdcc745d0c0c21e3193be46c8f9c04e588b7`, subárbol `e528527dfef932b846606eed1fd63d0ffa075c0b`. |
| Plan aprobado por B | SHA-256 `29ef65d243df2bad04019d08467a3143d6773cf785ec83ea53958fc7ef3735bf`, copia idéntica. Los planes de [medios](docs/etapas/11-medios-plan.md) y [retención](docs/etapas/10-retencion-texto-plan.md) conservan respectivamente `446d4ac345aa7ab305a6e8ab765328a9745d950b6892d83bdd5dd956bff3771f` y `7917e31dca4a6f3a6534122e33eeaaef08e6f4bb97614752c31162ad67093c5f`. |
| AetherUI | `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Lectura de la copia limpia sin escrituras opcionales ni descargas. |
| Nexo 0.9.0 | [b87b8031c08f1e1afec119aa438cf64d5ae7d989](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989). Ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`. `scripts/upstream.sh` consultó el `origin/main` del clon independiente de seguimiento de Hackerprod/Nexo y obtuvo la misma revisión. |
| Copia limpia para las pruebas de C, anterior a esta acta | Manifiesto SHA-256 `233d347056509c0abafce41887f53c4a40a331739fcadaeb900b5a4e0826886e` de los 190 archivos bajo `Nexo.UI/`. Se ordenaron las rutas relativas con `LC_ALL=C`, se calculó `sha256sum` por archivo y a continuación sobre el listado íntegro. La copia temporal es hija directa de `M`, sin objetos prestados. El identificador definitivo y la revisión de D se entregan aparte. |

El cierre de C se hizo sobre la base de medios `M` indicada arriba. Durante las pruebas el orquestador comunicó el avance de `main` a [658483207a18ec7331da7d99d6b7bb26f3b55cf3](https://github.com/Hackerprod/Nexo.Libraries/commit/658483207a18ec7331da7d99d6b7bb26f3b55cf3) al integrar Nexo.Math, con `M` como primer padre y sin cambios en el subárbol de UI. El orquestador conserva el intento local para integrar el mismo contenido de UI sobre la base actualizada. D comprobará en otra copia limpia la punta de integración, su nuevo padre, la identidad del subárbol y el cierre completo. Las mediciones de C pertenecen exclusivamente a la copia indicada.

Se usaron [las órdenes de cierre](docs/etapas/12-cascada-plan.md#órdenes-para-c-y-d) con temporales absolutos, cachés e informes fuera de Libraries. Se comprobó la limpieza al entrar y salir, incluyendo archivos sin seguimiento. Los tres arneses del motor se construyeron en directorios distintos. Para conservar los flujos se activó `NEXO_UI_KEEP_TESTS=1`. Desde la carpeta del paquete, con `dir` apuntando al directorio que imprime el arnés común, las comprobaciones adicionales son las siguientes.

```bash
NEXO_UI_KEEP_TESTS=1 taskset -c 2 bash scripts/check.sh --both
taskset -c 2 python3 -B scripts/cascade_measure.py "$TMPDIR/costes-cascada"
taskset -c 2 python3 -B scripts/media_measure.py "$TMPDIR/costes-medios"
taskset -c 2 python3 -B scripts/cascade_measure.py "$TMPDIR/confirmacion-cascada"
python3 -B scripts/cascade_isolated.py "$dir" habitual
python3 -B scripts/cascade_isolated.py "$dir" ampliada
```

Las dos últimas órdenes se ejecutaron en paralelo con temporales y cachés separados después de las medidas, en las CPU lógicas 3 y 2 respectivamente.

Linux x86-64, AMD EPYC 9V74 en KVM, cuota de 400 000 µs cada 100 000 µs y límite de memoria de 16 GiB. GCC y G++ 14.2.0, CMake 3.31.6, Python 3.12.14 y Git 2.56.1. El límite de pila de la sesión era 8 192 KiB. Con `strace -f -e trace=clone,clone3,mmap` en una reproducción mínima del mapa, el hilo de entrada usó una región `MAP_STACK` de 1 073 745 920 bytes en directo y 268 439 552 en binario. Corresponden a las solicitudes de 1 GiB y 256 MiB con guarda de 4 096 bytes.

Pasaron las siete pruebas de [rutas e historial](scripts/test_ui_paths.py). En otra copia desechable se interceptó la primera llamada de CMake y se verificó la ruta absoluta de `native` desde Libraries, desde UI y desde otra carpeta con espacios. Los catálogos habituales de medios y cascada coincidieron en las tres ubicaciones, también con `--aether` válido sobre `AETHER` inválido. Se comprobaron los rechazos por ruta vacía o inexistente, revisión anterior, archivo sin seguimiento y fallo de `git status` con estado 43. La ejecución completa de cada arnés se hizo sin interceptar órdenes.

### Consumo y API

Se conservaron los dos manifiestos y la versión `ui` 0.1.0. Pasaron `nexo lock --check` en el paquete y en `tests` antes de los cambios. En `tests` la modificación del código dio estado 1 sin reescribir el bloqueo. C ejecutó `nexo lock` allí, con estado 0, confirmación de escritura y sin avisos. Frente a `M` solo cambió `checksum`. El TOML sigue en formato 1, con un único paquete `ui`, ruta `..`. La raíz de Libraries y el paquete sin dependencias se mantuvieron sin bloqueo. En una copia desechable se probaron tanto el fichero de `M` como una cifra alterada del nuevo. En ambos casos se recibió `ui 0.1.0: su código ha cambiado`, estado 1 y bytes intactos. Se revalidó el fichero entregado antes y después del cierre.

| SHA-256 | Base `M` | Cascada |
|---|---|---|
| Paquete | `03b33eacd83ee2194814a04e881f59c564047c1f8a587f0541f1dda881aea11b` | `f833ddea603cbdfe8ac63cde1823895320c454f9e609eda65fe20e6a2745dfc7` |
| [tests/nexo.lock](tests/nexo.lock) | `55ae07eed01bf0ad9ba896dcadd53a10d2d9a3969e27c16baee5ba81716540a7` | `465d0160a2bc24b2761e2d569312af92517e15b02a8f6d0d426f57c9fb06a853` |
| `nexo doc ui --json` desde `tests` | `30b90561d604b567e0b8ecfa2c70fe0b48976d3493bdb5e2e11837ea51f64145` | `cacab4e3ae3979ec37e7c5bcf8c644e7941fb0afa639ec124b9340dd2dcb5323` |

Se recalculó la huella según `compilador/src/package.rs`, anteponiendo a cada ruta y a cada contenido normalizado su longitud de ocho bytes en orden menos significativo primero. [El verificador de ejemplos](scripts/examples.py) lo contrasta con el README y las aplicaciones hermanas. La entrada ordenada consta del manifiesto y los 40 módulos alcanzables.

```text
box.n cascade.n compact.n css.n css/calc.n css/colors.n css/decimal.n
css/palette.n css/tokens.n declaration.n declaration/block.n
declaration/components.n declaration/pending.n dom.n dom/html.n
dom/html/entities.n dom/html/tokens.n dom/names.n flex.n lexer.n
media.n media/feature.n media/scan.n nexo.toml selector.n
selector/attribute.n selector/conditions.n selector/data.n
selector/evaluation.n selector/nth.n selector/parser.n selector/policy.n
selector/pseudo.n selector/tokens.n selector/tree.n selector/values.n
textual.n ui.n variable.n variable/engine.n variable/output.n
```

El JSON pasa de 9 módulos y 215 entradas a 10 y 232. Al quitar las coordenadas de archivo y línea coinciden íntegramente los módulos anteriores. `ui.cascade` añade ocho tipos y nueve funciones. Los doce ejemplos se comprobaron por separado y se ejecutaron juntos en directo y en binario sin AetherUI. En las dos disposiciones independientes, `../Nexo.Libraries/Nexo.UI` y `../Nexo.UI`, los ejemplos 11 y 12 imprimieron también por separado `true false true 1 false` y `12px 20px true 1`. En cada aplicación se comprobó primero el estado 1 por ausencia de bloqueo sin creación, después el resultado de escribirlo, el TOML efectivo y la estabilidad ante `--check`. Se exigieron un rechazo `NX-E0201` y ocho `NX-E1308`, incluidos los constructores privados de `Rules` y `Winners`.

### Revisión de contratos y costes

`nexo fmt . --check` encontró 76 archivos y cero sin formato. Pasaron `nexo check` en ambos paquetes y las 45 pruebas de `nexo test --timeout 240 --json` cotejadas por nombre en [internal.py](scripts/internal.py), las 37 anteriores y ocho de cascada. Cubren extremos firmados, empate, reducción, atomicidad, especificidad por destino, orden estable, colisiones de hash, originales y niveles vacíos. [El consumidor](tests/cascadechecks.n) también llama a las seis consultas desde una función con ambas restricciones.

El informe de costes pasó de 510 a 539 funciones. Se conservaron las 105 consultas comprobadas y se añadieron `Compare`, `WinnerIndex`, `CustomCount`, `CustomAt`, `Custom` y `Content`. Las 111 cumplen `no_alloc` y `no_io`, con `allocates=never`, `certainty=verified`, máximo cero y lista de sitios vacía. Se verificaron también `media.Compile` y `media.Profile` sin E/S. El informe de confianza conserva los 17 símbolos de `std.prelude` y `std.arena` sin enlaces de producción.

| Operación sin E/S | Sitios estimados | Origen revisado |
|---|---:|---|
| `Prepare` | 4 | Posiciones únicas, reducción de cada bloque, lista de grupos y `Shared`. `Reduce` copia la lista de referencias a condiciones, reduce por nombre y separa una vez cada texto ganador en `Detach`. El mapa de posiciones del bloque se descarta. |
| `Select` | 5 | Oferta de grupo, lectura de `Inline`, oferta del atributo, índice definitivo y `Shared`. `selector.Matches` puede crear listas para el recorrido estructural. Se evalúa cada grupo y luego se ofrece una sola vez su reducción con la mejor rama que coincida para el destino. |
| `Compute` | 4 | Reserva y llenado de la lista local, separación de claves en `Collect` y publicación en el mapa persistente por canal. Se crea un nivel incluso sin entradas. |

La lectura de `Shared.Value` y la copia de un `Winner` comparten respaldos. `Custom` calcula el hash del nombre y busca la clave, comparando bytes en las colisiones. `CustomAt` recorre por índice la lista densa sin enumerar el mapa. Las cuentas estáticas no miden bytes ni acotan el número de ejecuciones de un sitio. Se mantuvieron sin cambios los lectores de texto de la base.

### Referencia de las ofertas y del motor

[check.sh](scripts/check.sh) construyó una copia de cada objeto común para su serie de pruebas. Se usó C++20 con `LC_ALL=C`, `-UNDEBUG`, `-ffp-contract=off`, `-pthread`, `-ffunction-sections`, `-fdata-sections` y `-Wl,--gc-sections`. `selector_matcher` usó también `-O1`. [El adaptador](tests/cascade_reference.cpp) enlazó los siguientes objetos.

```text
style_source_compiler.o selector_parser.o rule_index.o media_condition.o
css_variable_tokens.o css_length.o linear_gradient.o color_rgba.o aether_abi.o
selector_matcher.o document_node.o element_node.o node.o html_parser.o
variable_resolver.o custom_property_scope.o frozen_runtime_metadata.o
frozen_c_string.o cascade.o
```

[declaration_bridge.cpp](tests/declaration_bridge.cpp) es la única unidad del enlace que incluye el compilador de hojas. El [registro del adaptador](tests/cascade_original.h) añade `opacity` a la prueba de declaraciones y conserva `box` con sus dos destinos. Cada original tiene su propio registro. `test_stylesheet_source_order_compiler.cpp` enlazó los nueve primeros objetos de la lista y `cascade.o`. Pasaron sus 7 484 comprobaciones.

Cada par usó `cascade_priority_compare`. Cada prefijo de secuencia se ofreció a las dos representaciones nativas, con una marca por índice y en paralelo con literales repetidos o vacíos. Para las selecciones ordinarias, C++ ofreció cada declaración por cada rama que coincidía. La marca de grupo y elemento identificó el objeto completo, y una segunda entrada comprobó el texto. La proyección de `read_declarations` se contrastó con `compile_direct` solo tras una lectura admitida. Las cuatro pruebas de hojas completas contrastaron ramas, posiciones, condiciones, reconstrucción y consulta del índice, también en orden permutado. En el primer caso, las ramas 41, 42, 43 y 44 conservaron posiciones 41, 41, 43 y 44 y la segunda hoja comenzó en 45. En los ámbitos se comprobaron los dos canales, con raíces resueltas por separado y la comparación de la representación congelada. Los saldos proceden de esas operaciones.

Los arneses de [variables](scripts/check-variable-runtime.sh), [medios](scripts/check-media-runtime.sh) y [cascada](scripts/check-cascade-runtime.sh) usaron CMake fuera del original con `BUILD_TESTING=ON`, `AETHERUI_BUILD_TESTS=ON`, tipo de construcción vacío y aserciones activas. Medios y cascada fijaron también `-ffp-contract=off` en CMake. Se revisaron los enlaces, opciones y dependencias cargadas. Los tres objetivos públicos de medios y los dos nuevos objetivos públicos de cascada cargaron el `libaether_core.so.0` de su propia construcción. El original privado y su subconjunto usan el enlace de objetos del objetivo. Los dos observadores internos se enlazaron cada uno con los 109 objetos de su núcleo. En Linux se comprobaron además `libstdc++.so.6`, `libgcc_s.so.1`, `libm.so.6`, `libc.so.6` y el cargador `ld-linux-x86-64.so.2`.

- Variables conservó los ocho objetivos. Se verificaron los 7 937 controles de ámbitos, las 57 991 fronteras, las cadenas G1–G12, 3 312 comprobaciones de identidad, las 18 iniciales y 183 totales de herencia, la abreviada con variable, las 98 cadenas con 1 692 comprobaciones y los 208 casos de desenfoque con 8 071 controles activos. La auditoría conservó 14 casos, 28 ámbitos, 21 valores y cinco eventos de fondo, cuatro distintos.
- Medios conservó las 10 580 observaciones del analizador, 44 iterativas y 48 H5 con 29 y 12 fallos simulados de reserva. Se mantuvieron las 21 reglas en seis documentos y sus controles de activación y herencia. El núcleo obtuvo 16 observaciones de longitudes, 10 583 de la ABI y cero fallos de DPI, con las 40 llamadas esperadas.
- Cascada obtuvo 228 comprobaciones de orden de fuentes y 5 063 de importancia con la ABI pública. [Los casos de contenido](tests/cascade_content.cpp) confirmaron 16 textos generados para `before` y `after`. La comparación de declaraciones mantiene las comillas. [El observador](tests/cascade_runtime.cpp) verificó los 16 escenarios del catálogo con competidores reales, 64 ámbitos, 128 valores y 64 sustituciones de fondo distintas de la vista normal. Se usaron identificadores locales de control y `work = nullptr`. El evento de ámbito solo aporta la vista normal. El canal alternativo se comprobó mediante los dos nombres de consumidor de fondo, sin atribuir al observador los saldos ni un evento de `content`.

#### Discrepancia del original privado

El original íntegro `aether_stylesheet_source_order_runtime_test` **falló** con estado 1, salida estándar vacía y una sola línea en la salida de error.

```text
FAIL source order runtime: controlled add rejection
```

En `test_stylesheet_source_order_runtime.cpp`, las dos primeras funciones ejecutan seis rechazos y pasan 78 comprobaciones. El séptimo `fixture::reject`, en `source_and_inline_rejection`, espera rechazar una hoja de 170 bytes. La función simulada de `test_stylesheet_source_order_small_source.cpp` limita `style_source_size_fits` a 128 bytes. El compilador de esta revisión cobra mediante `source_charge_bytes` y su presupuesto operativo. Al repetir el alta tras la hoja inicial se admitió una regla, identificador 2.

[El enlace parcial](scripts/cascade_partial.py) sustituyó exclusivamente la unidad de entrada por [cascade_partial.cpp](tests/cascade_partial.cpp). Se ejecutaron `counter_transaction`, `handle_transaction`, `reentrant_metadata_and_cache`, las dos variantes de `reentrant_capacity_abort`, `reentrant_last_id`, `reentrant_handle_failure`, `diagnostic_payload_ownership` y `null_and_passive_counters`. Las 225 comprobaciones de ese subconjunto incluyen las 78 primeras. Quedaron fuera `source_and_inline_rejection` y `reentrant_source_failure`, que dependen de la simulación. GCC avisa de que falta un retorno al cambiar el nombre de `main` a `original_runtime_main`. Esa entrada renombrada nunca se invoca. Se conservaron también los avisos de las unidades originales sobre enumeraciones, inicializadores, copias de bucle, comentarios, funciones sin uso y la palabra `template`. También se observaron los avisos de sangría de `background_layers.cpp` y de conversión de doble a simple precisión en `test_media_dpi.cpp`.

Con el registro real y presupuestos nuevos, la hoja de 170 bytes y el cuerpo de 166 dieron una regla y seis entradas de propiedad respectivamente. Al fijar explícitamente `source_bytes_limit = 128` se obtuvieron dos rechazos de estado −2, cada uno con un diagnóstico `AETHER-CSS-LIMIT`, sin consumo ni publicación parcial. Se preservaron la salida precargada y el identificador siguiente. La biblioteca conserva los límites de lectura de la etapa 9.

#### Cuotas de expansión

En ambos casos se eligió `--x` del atributo frente a `--x:old` de autor. Se verificaron nombre, índice, bytes, original, intervalo y prioridad completa en ambos modos. Tras la lectura, el compilador inline predeterminado rechazó ambos casos de forma atómica, estado −2 y un único `AETHER-CSS-LIMIT` con `The cumulative inline input budget is exhausted.`. Se conservaron los vectores centinela, contabilidad anterior, indicadores de tipografía y presupuesto sin consumo. Otro presupuesto de prueba elevó `compiled_bytes_limit` a 67 108 864 y los dos límites de declaraciones a 131 072 sin cambiar el de entrada. Ambas compilaciones se admitieron y sus vectores coincidieron con `compile_direct`.

| Atributo | Lectura y selección | Admisión con cuotas elevadas |
|---|---|---|
| `--x:A/**/B` y 16 777 206 letras `b` | 16 777 216 bytes, un segmento, un elemento. Intervalo 0, 3, 16 777 216. Las dos vistas miden 16 777 212 bytes. | 1 entrada, 33 554 542 bytes compilados. |
| `--x:A;` y 32 768 repeticiones de `box:b;` | 196 614 bytes, 32 769 segmentos y elementos. Intervalo 0, 3, 5. Ganó `A` sin original alternativo. | 65 537 entradas, 8 126 582 bytes compilados. |

Los tamaños nativos de `custom_property_declaration_s` y `compiled_property_declaration_s` fueron 112 y 120 bytes respectivamente. Estas cifras de la ABI y el registro de `box` solo se usan en el verificador.

### Comparación diferencial

El [arnés común](scripts/check.sh) usó una entrada por serie, una referencia independiente de AetherUI y una ejecución de cada consumidor sobre esa entrada. [El comparador](scripts/compare.py) obtuvo cero discrepancias. Las doce cabeceras de salida quedan fuera de los recuentos. Las primeras cinco etapas conservan la normalización numérica de la base, que compara los F32 por bits y agrupa los NaN. Desde HTML se exigió la fila exacta, incluidos los separadores.

| Por modo | Habitual | Ampliada |
|---|---:|---:|
| Filas de las etapas 1 a 9 | 172 505 | 770 333 |
| Variables | 116 628 | 750 853 |
| Hasta variables | 289 133 | 1 521 186 |
| Medios | 45 672 | 138 943 |
| Hasta medios | 334 805 | 1 660 129 |
| Cascada | 47 679 | 188 414 |
| **Filas de las doce etapas** | **382 484** | **1 848 543** |

Variables conservó 2 003 y 6 019 escenarios, 13 212 y 65 585 operaciones, 2 141 y 14 264 versiones, 6 724 consultas de matriz, 21 pares, 25 particiones y 76 barridos con 42 533 intentos adicionales. Los 4 000 escenarios de semilla `1027031` dieron 28 000 consultas, 4 000 recuperaciones y 4 383 diferencias de texto entre vistas. Medios conservó 508 y 1 869 casos, 13 636 y 24 693 consultas, 18 918 y 62 041 evaluaciones, 86 y 1 112 entornos, 11 998 y 49 696 diagnósticos. Las semillas `110019`, `110023` y `110027` generaron respectivamente 6 000 mezclas, 4 000 secuencias y 1 024 umbrales.

#### Catálogo de cascada

Los datos de [cascade_cases.py](scripts/cascade_cases.py) se fijaron sin usar el resultado de Nexo. El [comparador de cascada](scripts/cascade_compare.py) cotejó el esquema, las referencias entre operaciones y cada campo de ambos modos con la referencia. Los grupos de esta tabla proceden de operaciones `G`. Las cargas por receta `L` se cuentan por separado.

| Observación | Habitual | Ampliada |
|---|---:|---:|
| Escenarios | 283 | 4 284 |
| Operaciones | 7 277 | 109 038 |
| Pares sobre 192 prioridades | 36 864 | 36 864 |
| Secuencias con verificación de prefijos | 1 474 | 11 474 |
| Grupos y ramas | 583 y 637 | 26 488 y 35 064 |
| Segmentos y elementos de los bloques | 1 208 y 1 205 | 130 948 y 130 945 |
| Preparaciones y versiones admitidas | 334 y 326 | 8 334 y 8 326 |
| Selecciones, incluida una ausencia | 760 | 13 260 |
| Relecturas de selecciones | 20 | 20 |
| Ganadores contando relecturas | 1 242 | 24 215 |
| Personalizadas y declaraciones de contenido | 1 202 y 40 | 22 758 y 1 457 |
| Ganadores del atributo | 143 | 1 644 |
| Ganadores con original | 49 | 2 089 |
| Ámbitos locales | 663 | 12 663 |
| Contenido calculado, literal y con referencia | 16 y 6 | 16 y 1 423 |
| Consultas con ambos canales | 2 014 | 14 014 |
| Resultados válidos, inválidos y agotados del consumidor | 3 828, 150 y 50 | 27 408, 150 y 470 |
| Cargas por receta | 0 | 21 |

Se incluyeron las 720 permutaciones de seis ofertas, otras 720 con empate en el máximo y los extremos firmados de los cinco enteros. La ampliada añade 10 000 secuencias de 0 a 32 ofertas con semilla `120037`. Las ocho preparaciones fallidas por serie fueron tres por posición, tres por repetición y dos por clasificación personalizada incorrecta. Se comprobó el primer error, sin publicación parcial.

Entre los casos dirigidos se comprobaron las 38 observaciones literales de prioridad, 59 marcadores de importancia en regla y en atributo, 28 admitidos y 31 rechazados en cada vía, seis casos de duplicados y cuatro cruces. Se añadieron las ocho variantes de contenido, 21 casos de herencia y el ciclo de anchuras 320, 800 y 320 en cuatro variantes de la declaración del padre, primero sin competidor y luego con `--p:old`. Se volvió a leer la versión anterior tras cambiar condiciones, atributo o documento. Se contrastaron por separado un literal sin descuento de trabajo y el texto resuelto de `content`.

Los 4 000 escenarios de semilla `120031` usaron de uno a doce grupos, dos preparaciones y al menos tres consultas por escenario. Hubo 3 102 cambios en la primera reevaluación y 1 097 diferencias entre canales. Se registraron 5 366, 6 985 y 9 121 victorias por capa y 1 501 de atributo, 17 296 del anfitrión, 3 292 de `Before` y 2 385 de `After`. Los estados visibles dieron 13 848 válidos, 4 970 inválidos y 420 agotados. Se comprobó la identidad de los ganadores con las entradas permutadas conservando las posiciones, sin exigir la misma enumeración entre permutaciones.

Las [recetas](tests/cascadeloads.n) y [su referencia](tests/cascade_loads.h) comprobaron grupos de 10 000 y 20 000, la combinación pequeña de 32 ramas y 32 candidatos y los recorridos de 10 000 ramas y declaraciones sin materializar su producto. Se resolvieron 10 000 condiciones con tres respuestas finales y se probó una clave de 1 MiB al inicio o al final entre 5 000 nombres. La cadena de 10 000 niveles conservó las dos versiones y sus dos canales. Se comprobaron las fronteras de 16 777 216 bytes y 65 536 segmentos con sus dos vecinos, la precedencia del error por tamaño, la sustitución del atributo grande, el primer NUL y las dos cuotas posteriores descritas arriba.

#### Controles negativos

Cada serie detectó los 104 cambios de fila anteriores y los 34 nuevos, 138 en total. Se alteraron por separado signo, identidad, destino, índice, presencia, orden, procedencia, campos de la declaración, prioridad, canal, estado, saldo y preparación. Se rechazaron 40, 80, 171, 190 y 241 copias inválidas de coincidencias, declaraciones, variables, medios y cascada respectivamente, 722 por serie. Los controles se comprobaron por su causa.

Cada lector de C++, directo y binario rechazó 19 presupuestos y 13 recetas inválidos de variables, 62 catálogos de medios y 90 de cascada. Por modo Nexo se comprobaron los dos empalmes válidos y doce inválidos anteriores, además de un empalme válido y trece inválidos en cascada. [La inspección del transporte](scripts/cascade_transport.py) exigió longitudes acotadas y un LF por registro antes de normalizar, con rechazo de CR, BOM, líneas vacías y cabeceras fuera de lugar.

#### Huellas de los flujos

[El verificador](scripts/media_hashes.py) comprobó el prefijo hasta variables, los medios aislados y el flujo exacto de `M`. También se tomó una copia verificada de los ocho flujos de D de la etapa 11. Se añadieron a esa copia las secciones de cascada obtenidas por separado y se contrastó el resultado con los ocho archivos del cierre. El cierre generó de nuevo todas las entradas y referencias. Los dos catálogos combinados contienen 76 067 y 363 187 líneas, de las cuales 7 560 y 113 322 pertenecen al catálogo de cascada.

| Serie y flujo | SHA-256 antes de `@cascade` | SHA-256 completo |
|---|---|---|
| Habitual, entrada | `f690a29b5ebc7d94a709b3942f1ad0d403b0e7c90710d71304d2249a2ed1db75` | `da4e973a4f8d4a440f14436bf796587b13c521cf3180c38397f1e667caf81c89` |
| Habitual, referencia | `703c72ba6274b8dc3cd9badf6dbb7c73f028549025142dfcbc2988977e7b83da` | `78a34d22b290eb68ccaff15733163d247de6b3389a6e7888463c474d4ff28a94` |
| Habitual, directo y binario | `a8c86c5d3bd8ca0f8dcdc0b02d9c9b8bc8d2cb7dfeffad8ea20295d0951c05db` | `2c2cd4b71d726220a589b9acd9c232a98dee1f0c89bdff353601597299014fa7` |
| Ampliada, entrada | `32f393a91f5c7a01d6bdac019f25506068c81d264518441187363d33ba87e591` | `bc490dbd99e19e657d0c0f122ec5a7c32496487c2e18f5f7b217ea062fd49199` |
| Ampliada, referencia | `c5cc0f9c1c9a88c525122bea3e08f42fd6583e998a4364d87030e842d9be88ea` | `466e75f93c2c4384b7a8083ebec7ba74e62e160a02faac43974a2805198dc1bd` |
| Ampliada, directo y binario | `5b95b3e4e860d5f3bd60d8dbf47e7de3ae389b6b9e3b48c223f98ccbff0c3dbc` | `1dbfc7c545277c01464df32664c6a596245d498b4f258d461ccff2c5780cfb56` |

| Sección tras el LF de `@cascade` | SHA-256 del catálogo | SHA-256 común a referencia, directo y binario |
|---|---|---|
| Habitual | `203d70fa065897af5d6630724b4e385b4972202222c129ac060498bd777b4544` | `8dcbdf847af1735dd90dc009f25ba877c70da268b184a45b38468d191d167d07` |
| Ampliada | `88937864395a34572a2dac7373c8c4a60acdb8383b9472e594f444a9f8b922fd` | `26a5769679cd065fb1e1a86b996362320cc2d891898529a3dee516ff0eb8c897` |

[Los recorridos aislados](scripts/cascade_isolated.py) usaron sus propios catálogos sin cabecera de sección y únicamente `@media` entre catálogos para la orden conjunta. Las salidas carecen de cabeceras. Cada una coincidió byte a byte con los tramos correspondientes de las tres salidas combinadas.

| Serie | Argumento | Filas por modo | SHA-256 de cada salida |
|---|---|---:|---|
| Habitual | `--variables` | 116 628 | `f9d14eb312cd8a4ba295b0e865b695416b0607d73758002bee9049eb74ea9132` |
| Habitual | `--media` | 45 672 | `7848a9f809798583cbc3ec07320fba44d77664246500b271123d649a4136130d` |
| Habitual | `--variables-media` | 162 300 | `2ae45bb73f11f04a4bb922fb393e8385518153a6befe1c47a1a6be1891f9bb98` |
| Ampliada | `--variables` | 750 853 | `812c7ad5fcc4bd37f5882ff9fabd92f1fd8e2cb2211578d0da669c8c696103d6` |
| Ampliada | `--media` | 138 943 | `8a1a1a6ea8c13eea517b2d0836d59072d0bf091516adff1a5b1996d6dd3022b0` |
| Ampliada | `--variables-media` | 889 796 | `35884bfd6e9354243cf167c249f8cf927198e4c4280d00b1a3f3c7740a42f690` |

Se verificó además la restauración de un archivo externo de C con 44 ficheros, incluidas entradas y salidas aisladas y combinadas. Se cotejaron los nombres y los SHA-256 de todos los ficheros tras extraerlos.

### Retención y vidas

Las sondas se aplicaron a copias externas del C emitido. Los recuentos internos de generaciones, capacidades y liberaciones pertenecen a esos binarios. En directo se comprobaron los bytes y la vigencia de los valores, con mediciones independientes del proceso.

- Variables conservó las 12 liberaciones de orígenes y los 36 resultados compactos. La [sonda de lectores](scripts/text_memory.py) verificó 1 527 casos, 6 527 accesos y 2 879 liberaciones sin defectos. [Los negativos](scripts/text_negative.py) rechazaron los 13 cambios aislados de código y los siete registros inválidos.
- [Medios](scripts/media_memory.py) conservó 609 casos, 5 435 observaciones de texto, 807 de capacidad y 1 705 liberaciones, con un máximo de 20 respaldos simultáneos. Hubo 627 pasos en cada una de las fases 1 y 2 y 609 en cada una de las fases 3 y 4. Las dos listas plegadas a constante quedaron sin reserva. Una alternativa útil y un rasgo conservaron cuatro plazas cada uno. Se detectaron la retención del origen de un campo ausente, la de un valor, la capacidad excesiva de 1 048 600 para un texto de 24 bytes y las alteraciones de una liberación y una observación. SHA-256 de la salida `c153021563d9306da52fe7c457f0c4739f700dc458ed66b5c2da684d6ccfc242`.
- En la prueba de medios con diez orígenes y relleno de 4 MiB, el RSS antes, con los orígenes y después de soltarlos fue 33 944, 78 496 y 33 560 KiB en directo y 920, 46 080 y 5 080 KiB en binario. El pico de `wait4` fue 78 492 y 45 944 KiB. La lectura de `/proc` y el máximo de `wait4` proceden de contadores diferentes. Los informes y diagnósticos también se probaron por separado conservando uno o diez, con y sin relleno.

#### Propiedad y liberaciones en cascada

[El consumidor de vidas](tests/cascadememory.n) y [su sonda](scripts/cascade_memory.py) obtuvieron la misma salida en directo, en binario y con instrumentación. SHA-256 `c96091e2191289c6ca34e2c7ded188e861c3752b784637120a864c5d9d46942d`. La traza de eventos dio `957423f25d4ec383651ae357e1fef73da32a649457633eae4dbb485991f9c524`. Los picos del consumidor sin instrumentar fueron 475 600 y 51 492 KiB, respectivamente en directo y en binario.

En 307 casos se comprobaron 11 602 observaciones de texto y la última liberación de 5 189 generaciones de respaldos. Se observaron 1 225 liberaciones de referencias compartidas, dos por caso de las compilaciones que se reciben, 306 de `Rules` y 305 de `Winners`. Se verificaron 1 193 llamadas a `Detach` para las declaraciones reducidas, 68 claves separadas en `Collect` y siete alias deliberados de la primera clave perdedora.

| Fase | Comprobaciones | Suma de generaciones dinámicas de texto vivas en cada caso |
|---|---:|---:|
| 1. Preparación con las entradas | 307 | 3 589 |
| 2. Versión preparada tras soltar entradas salvo alias de control | 307 | 948 |
| 3. Selección sin la versión, el informe ni el documento | 307 | 360 |
| 4. Solo el resultado retenido, un ganador, un campo o el ámbito | 307 | 194 |
| 5. Sin propietarios restantes | 307 | 0 |

Se rastreó cada generación desde la primera observación hasta su última liberación, contando una vez cada respaldo en una fase. Se observaron el texto del atributo, las dos reglas, la compilación de selectores, la condición compartida, los diagnósticos y las claves del índice. También se verificaron las salidas de error de `Prepare` y `Select`. Los textos de 0, 1, 22, 23, 24, 25 y 4 096 bytes se probaron con un mínimo de tres en el nombre, incluidos caracteres UTF-8, máscara, original vacío o ausente, cortes estrictos, cortes completos, `Replace` y orígenes de 16 MiB. En las copias compactas no quedó respaldo dinámico hasta 23 bytes. A partir de 24 se observó desplazamiento cero y `cap = used = longitud`. Los ganadores de reglas correspondieron a la misma generación preparada y los del atributo a la que entregó `Inline`.

Con 0, 100 y 10 000 descartes por duplicación u ordinarias, las capacidades del binario fueron las mismas. La lista de dos grupos conservó cuatro plazas, sus listas de condiciones una cada una y las de personalizadas cuatro cada una. En la selección las capacidades de la lista, entradas del mapa y cubetas fueron 4, 4 y 8. El verificador admite margen constante por la cantidad lógica de supervivientes.

Los controles de propiedad dieron estado 0 y conservaron todos los bytes publicados. La sonda distinguió cada defecto introducido.

| Cambio en una copia | Detección |
|---|---|
| Clave de un perdedor inicial | Generación distinta para el mismo nombre de 24 bytes. |
| Valor manual o su original, por separado | Capacidad de 1 048 600 para 24 bytes en los dos campos. |
| Porción estricta del valor | 24 bytes con desplazamiento 1, uso 1 048 601 y capacidad 2 097 202. |
| Reserva por todos los candidatos | Capacidad de 10 001 para una lista reducida a uno. |

Cambiar además un byte del valor dio un fallo de `AssertEq` en `CheckWinner`, estado 101. Se alteraron por separado el tamaño de una observación, una identidad de liberación, la presencia de la última liberación de una compilación y la de un texto. Se detectaron en la observación, la liberación y los conjuntos de generaciones esperadas en las fases 3 y 2 respectivamente.

### Consumidores y costes

Las medidas del consumidor completo y las series por operación usaron la CPU lógica 2 con afinidad de un núcleo. Los contadores de limitación del grupo se mantuvieron en 52 018 períodos y 3 786 006 341 µs al principio y al final de cada medición de esa franja. Más tarde, después de reanudar cargas concurrentes y completar las verificaciones sin cronometraje, se observaron 52 189 períodos y 3 787 056 109 µs. [El lanzador](tests/textmeasure.cpp) usó un reloj monótono para medir tiempo de pared y `wait4` para tiempo de CPU y máximo residente, con arranque y E/S. Se excluyeron la compilación del binario, la generación del catálogo, la referencia y la comparación.

| Serie | Modo | Pared en s | CPU en s | Pico en KiB |
|---|---|---:|---:|---:|
| Habitual | `run` | 53,678133 | 53,569937 | 52 820 |
| Habitual | `build` | 0,403130 | 0,402853 | 6 124 |
| Ampliada | `run` | 822,864130 | 817,012178 | 563 196 |
| Ampliada | `build` | 5,467972 | 5,328236 | 132 028 |

Cada fila es una ejecución. Al ampliar la serie se añaden, entre otras entradas, recetas con valores de hasta 16 MiB y reconstrucciones completas de atributos. En la base de once etapas D había medido 67,691 y 0,769 s en la serie habitual y 422,800 y 4,104 s en la ampliada. La serie de doce etapas incluye las cargas y catálogos nuevos. Para estudiar el crecimiento de cascada se midieron las operaciones por separado.

[Las dos cargas de variables](scripts/variable_measure.py) se extrajeron del catálogo ampliado y se cotejaron con la referencia. En binario se descartó un calentamiento por carga y se alternaron diez muestras con arranque y E/S. Las ternas de las tablas muestran Q1, mediana y Q3 inclusivos.

| Carga | Pared en ms | Pico en KiB |
|---|---:|---:|
| `scope-load` | 5,169 · 5,323 · 5,502 | 2 161,000 · 2 166,000 · 2 202,000 |
| `repeat-8192` | 9,122 · 10,545 · 11,647 | 4 518,000 · 4 586,000 · 4 654,000 |

#### Operaciones de cascada

[El consumidor](tests/cascademeasure.n) preparó fuera del intervalo la entrada de 10 000 grupos con 500 nombres distintos (A) o 20 000 con 1 000 (B). Alternó bloques de reglas incondicionales y reglas desde 700 px. Midió `Prepare`, dos `Select` en 320 y 900 px con la misma versión y `Compute` con los segundos ganadores. Fuera del reloj comprobó cada nombre, valor y posición, cada valor local normal y una nueva selección a 320 px. [El controlador](scripts/cascade_measure.py) observó el RSS en `/proc` con las entradas, versiones y ámbito vivos, y después del retorno. El RSS incluye las páginas que pueda conservar el asignador.

En cada intento hubo un calentamiento AB y ocho pares AB, BA alternados. Se guardaron 18 muestras de tiempo y 36 lecturas de memoria por modo e intento, incluidas las del calentamiento. En la repetición con otro directorio de salida se comprobó que ambos binarios de medida tenían SHA-256 `58cf08bcaa8c0e8e616b7290555e510171bb8e286c997e4bc94599d83ef276ef`. Cada modo numera todos sus intentos consecutivamente. Los datos por proceso incluyen la preparación de las entradas, las comprobaciones, las pausas para leer el RSS y la E/S.

| Modo | Intento | Pared en s | CPU en s | Pico en KiB |
|---|---:|---:|---:|---:|
| `run` | 1 | 20,723108 | 20,330223 | 58 744 |
| `run` | 2 | 21,099295 | 20,765689 | 58 848 |
| `run` | 3 | 23,340766 | 22,743253 | 58 832 |
| `build` | 1 | 0,266725 | 0,259140 | 26 052 |
| `build` | 2 | 0,343050 | 0,333116 | 26 056 |

`run`. Se incluyeron 24 muestras por tamaño y 12 por orden y tamaño. Los tiempos son milisegundos por llamada sin E/S. El RSS se expresa en KiB. Los cocientes comparan las medianas de B y A.

| Magnitud | Orden | A | B | B / A |
|---|---|---:|---:|---:|
| Prepare | ambos | 130,1201 · 140,9837 · 158,8515 | 276,4749 · 297,7552 · 331,1389 | 2,112 |
| Prepare | AB | 134,1844 · 142,7513 · 153,1810 | 281,4901 · 301,3514 · 371,4292 | 2,111 |
| Prepare | BA | 129,8479 · 139,5028 · 158,9914 | 264,7031 · 290,4787 · 317,4243 | 2,082 |
| Select 320 | ambos | 103,2390 · 120,8234 · 129,8901 | 227,6476 · 239,4813 · 263,0587 | 1,982 |
| Select 320 | AB | 104,9103 · 122,7444 · 147,6262 | 236,7072 · 244,4230 · 273,2052 | 1,991 |
| Select 320 | BA | 99,5300 · 114,8484 · 127,4842 | 224,5239 · 235,0183 · 256,3989 | 2,046 |
| Select 900 | ambos | 200,8906 · 218,0240 · 241,2784 | 393,8777 · 437,8344 · 477,8242 | 2,008 |
| Select 900 | AB | 210,1856 · 216,2074 · 258,1087 | 398,4382 · 444,6970 · 477,6754 | 2,057 |
| Select 900 | BA | 187,3418 · 220,7218 · 234,1075 | 383,4658 · 435,3213 · 477,8242 | 1,972 |
| Compute | ambos | 29,8165 · 34,0941 · 39,6570 | 58,1375 · 69,9567 · 80,3249 | 2,052 |
| Compute | AB | 30,8608 · 35,2775 · 40,2927 | 70,3696 · 76,1372 · 85,3577 | 2,158 |
| Compute | BA | 28,9561 · 33,0045 · 37,9990 | 57,3508 · 59,8933 · 69,9048 | 1,815 |
| RSS con versiones | ambos | 58 805,00 · 58 920,00 · 58 944,00 | 58 771,00 · 58 920,00 · 58 944,00 | 1,000 |
| RSS con versiones | AB | 58 219,00 · 58 784,00 · 58 932,00 | 58 706,00 · 58 920,00 · 58 944,00 | 1,002 |
| RSS con versiones | BA | 58 868,00 · 58 926,00 · 58 944,00 | 58 835,00 · 58 920,00 · 58 944,00 | 1,000 |
| RSS tras soltarlas | ambos | 58 805,00 · 58 920,00 · 58 944,00 | 58 862,00 · 58 924,00 · 58 944,00 | 1,000 |
| RSS tras soltarlas | AB | 58 219,00 · 58 784,00 · 58 932,00 | 58 760,00 · 58 920,00 · 58 944,00 | 1,002 |
| RSS tras soltarlas | BA | 58 868,00 · 58 926,00 · 58 944,00 | 58 868,00 · 58 926,00 · 58 944,00 | 1,000 |

`build`. Se incluyeron 16 muestras por tamaño y 8 por orden y tamaño. Los tiempos son milisegundos por llamada sin E/S. El RSS se expresa en KiB. Los cocientes comparan las medianas de B y A.

| Magnitud | Orden | A | B | B / A |
|---|---|---:|---:|---:|
| Prepare | ambos | 2,7513 · 3,8006 · 4,4188 | 6,7968 · 7,4072 · 8,6477 | 1,949 |
| Prepare | AB | 2,6082 · 2,7498 · 3,6401 | 6,3375 · 6,7662 · 7,0212 | 2,461 |
| Prepare | BA | 3,8494 · 3,9226 · 4,4598 | 7,9292 · 8,5040 · 9,0311 | 2,168 |
| Select 320 | ambos | 0,6558 · 0,6747 · 0,7287 | 1,4791 · 1,6344 · 1,7609 | 2,422 |
| Select 320 | AB | 0,6346 · 0,6965 · 0,7287 | 1,5150 · 1,6344 · 1,7340 | 2,347 |
| Select 320 | BA | 0,6639 · 0,6732 · 0,7053 | 1,4791 · 1,6200 · 2,2286 | 2,406 |
| Select 900 | ambos | 1,3083 · 1,4284 · 1,7279 | 2,7081 · 2,9029 · 3,2666 | 2,032 |
| Select 900 | AB | 1,3531 · 1,5935 · 1,7931 | 2,7204 · 2,8631 · 2,9857 | 1,797 |
| Select 900 | BA | 1,2755 · 1,3645 · 1,6226 | 2,7081 · 3,0019 · 3,7128 | 2,200 |
| Compute | ambos | 0,2051 · 0,2392 · 0,3459 | 0,4376 · 0,4655 · 0,5427 | 1,946 |
| Compute | AB | 0,1937 · 0,2211 · 0,2587 | 0,4330 · 0,4655 · 0,5006 | 2,105 |
| Compute | BA | 0,2283 · 0,2445 · 0,4516 | 0,4541 · 0,5012 · 0,7501 | 2,050 |
| RSS con versiones | ambos | 19 840,00 · 19 844,00 · 19 844,00 | 22 968,00 · 22 970,00 · 22 972,00 | 1,158 |
| RSS con versiones | AB | 19 840,00 · 19 844,00 · 20 439,00 | 22 968,00 · 22 970,00 · 22 972,00 | 1,158 |
| RSS con versiones | BA | 19 840,00 · 19 842,00 · 19 844,00 | 22 968,00 · 22 970,00 · 22 972,00 | 1,158 |
| RSS tras soltarlas | ambos | 19 840,00 · 19 844,00 · 19 844,00 | 15 044,00 · 15 046,00 · 15 048,00 | 0,758 |
| RSS tras soltarlas | AB | 19 840,00 · 19 844,00 · 20 439,00 | 15 044,00 · 15 046,00 · 15 048,00 | 0,758 |
| RSS tras soltarlas | BA | 19 840,00 · 19 842,00 · 19 844,00 | 15 044,00 · 15 046,00 · 15 048,00 | 0,758 |

<details>
<summary>Muestras de cascada por orden y tamaño</summary>

Los cuatro tiempos están en ns y las dos medidas de RSS en KiB. `cal` indica calentamiento.

```text
modo intento i orden tamaño Prepare Select320 Select900 Compute RSSvivo RSSdespués
run 1 0 cal A 151676735 122998270 226918635 40973437 37524 37616
run 1 1 cal B 309934827 267335487 383118547 179280985 58432 58616
run 1 2 AB A 116439181 87149371 205820506 32068630 58616 58616
run 1 3 AB B 309587140 240517491 369607251 175829584 58748 58748
run 1 4 BA B 236893274 182992301 384990651 58185859 58912 58916
run 1 5 BA A 136264429 114289021 352619429 36097320 58916 58916
run 1 6 AB A 142423435 86606871 230707655 27383394 58916 58916
run 1 7 AB B 437318538 308199961 604268075 73662530 58916 58916
run 1 8 BA B 233293651 200152583 352323533 53648062 58916 58924
run 1 9 BA A 347396797 94529362 168032512 25476588 58924 58924
run 1 10 AB A 143079115 105087712 184534466 21820787 58924 58924
run 1 11 AB B 258296437 184710770 364548815 272436669 58924 58924
run 1 12 BA B 325422851 341283541 486054172 81438986 58924 58928
run 1 13 BA A 158226657 115407860 183468330 22579345 58928 58928
run 1 14 AB A 160725960 104377911 214532935 36590118 58928 58928
run 1 15 AB B 281239326 223698364 791650953 89475930 58928 58928
run 1 16 BA B 230587003 225475685 378891435 49176580 58928 58932
run 1 17 BA A 107204536 97246198 188632937 31785846 58932 58932
run 2 0 cal A 154223980 112858554 231474096 29012824 37488 37580
run 2 1 cal B 373552118 292176098 436845972 58802767 58380 58564
run 2 2 AB A 138351207 307535436 259475587 43618473 58564 58564
run 2 3 AB B 392950778 261540340 396840096 50872297 58856 58856
run 2 4 BA B 314098072 267613614 428027791 57992226 58856 58868
run 2 5 BA A 139461637 124255156 235820209 194869844 58868 58868
run 2 6 AB A 150666044 145041595 259841156 46289991 57184 57184
run 2 7 AB B 293115623 236665584 456339993 72622514 58580 58764
run 2 8 BA B 278562573 221668705 397311752 73881999 58764 58856
run 2 9 BA A 268683321 99822466 223277453 34223204 58856 58856
run 2 10 AB A 145036012 126524694 211640679 33964923 56196 56196
run 2 11 AB B 290777250 247736785 398970837 67475535 58288 58472
run 2 12 BA B 349194758 296280826 442614892 68579050 58768 58864
run 2 13 BA A 161285505 127042158 229871985 36973466 58864 58864
run 2 14 AB A 168092165 122962642 214370318 31132116 54392 54392
run 2 15 AB B 281573721 244750727 418024559 63050361 58292 58476
run 2 16 BA B 302394755 228371511 346459777 57936396 58772 58868
run 2 17 BA A 154795626 133129416 204976541 29124963 58868 58868
run 3 0 cal A 125635048 137226995 276552787 46906962 37560 37652
run 3 1 cal B 328276799 348745674 1053664513 73821301 58472 58652
run 3 2 AB A 123206725 119120650 185095237 36593133 58652 58652
run 3 3 AB B 253785821 434786217 473786993 83984902 58944 58944
run 3 4 BA B 277308807 233655600 583369988 61600642 58944 58944
run 3 5 BA A 115041382 112057428 218166186 30868872 58944 58944
run 3 6 AB A 127854040 122526223 217881828 39184085 58944 58944
run 3 7 AB B 541608770 236721045 433053976 79953604 58944 58944
run 3 8 BA B 273973066 238445092 518098024 65304579 58944 58944
run 3 9 BA A 139544023 128810349 233536567 41075600 58944 58944
run 3 10 AB A 190371822 155380077 934784969 73306642 58944 58944
run 3 11 AB B 364255340 244095209 489340431 78611949 58944 58944
run 3 12 BA B 348287165 252660707 475080915 84416078 58944 58948
run 3 13 BA A 126764950 141012985 518294289 53051798 58948 58948
run 3 14 AB A 136294525 205227014 257653100 30046982 58948 58948
run 3 15 AB B 318107375 478256485 458735448 71334271 58948 58948
run 3 16 BA B 314758064 236381009 469835367 55593990 58948 58948
run 3 17 BA A 130875499 98652474 173065483 28449577 58948 58948
build 1 0 cal A 5462199 715754 1448031 345719 11368 8336
build 1 1 cal B 13037750 1951362 3578267 594926 26232 22168
build 1 2 AB A 2622259 742964 1740181 204942 22228 22228
build 1 3 AB B 5331108 1733301 2460051 522318 22972 15048
build 1 4 BA B 8028607 2243802 5091855 459436 22972 15048
build 1 5 BA A 4741018 672950 1155391 218992 19844 19844
build 1 6 AB A 2752702 1258662 1257151 241065 19844 19844
build 1 7 AB B 6520016 1308867 2752832 424404 22972 15048
build 1 8 BA B 7630921 1469193 2726052 460728 22972 15048
build 1 9 BA A 3302250 647193 1243380 205142 19844 19844
build 1 10 AB A 2464367 585762 1365590 186154 19844 19844
build 1 11 AB B 5789902 1811016 2837256 545653 22972 15048
build 1 12 BA B 8665294 1744217 2654327 438135 22972 15048
build 1 13 BA A 3898277 793048 1286173 460698 19844 19844
build 1 14 AB A 2746933 715604 1722956 195738 19844 19844
build 1 15 AB B 6827358 1432809 2622961 462110 22972 15048
build 1 16 BA B 8919368 1482342 2392281 878963 22972 15048
build 1 17 BA A 4366071 858934 1723777 448560 19844 19844
build 2 0 cal A 8678865 995736 1598132 339970 11364 8332
build 2 1 cal B 44219768 2231925 3082287 708232 26228 22164
build 2 2 AB A 4577067 637758 1951794 578661 22224 22224
build 2 3 AB B 8641860 1542371 3963944 435832 22968 15044
build 2 4 BA B 10486311 2223482 4383888 707091 22968 15044
build 2 5 BA A 3946669 673421 1336227 231410 19840 19840
build 2 6 AB A 3327718 677307 1315707 311719 19840 19840
build 2 7 AB B 6967074 1736015 2889043 414650 22968 15044
build 2 8 BA B 8342659 1495791 3489066 414380 22968 15044
build 2 9 BA A 3898438 658709 1588829 243468 19840 19840
build 2 10 AB A 2566217 625110 1464115 187496 19840 19840
build 2 11 AB B 7183423 1553587 3192398 468911 22968 15044
build 2 12 BA B 9366467 1434962 3079012 541667 22968 15044
build 2 13 BA A 6325510 665650 2275860 610128 19840 19840
build 2 14 AB A 5577840 723985 2202573 237329 19840 19840
build 2 15 AB B 6705109 1715174 2916854 493366 22968 15044
build 2 16 BA B 7165026 2516034 2924744 896219 22968 15044
build 2 17 BA A 3702910 675995 1392780 245591 19840 19840
```

</details>

La primera ejecución directa produjo un cociente de medianas B/A en `Compute` de 4,463 en orden AB y 1,953 en BA. Dos muestras B en AB duraron 175,830 y 272,437 ms. Al repetir de inmediato se obtuvieron 1,682 y 1,778 por orden. En una tercera ejecución aislada se obtuvieron 2,093 y 1,764. La dispersión también aparece en otras operaciones y tamaños. Una llamada a `Select` a 900 px para A en el tercer intento duró 934,785 ms. Se comprobó el orden, el mismo número de ganadores y la salida completa de cada llamada. Las muestras y los contadores del proceso no permiten atribuir esas duraciones a una causa concreta.

Con todas las muestras posteriores al calentamiento, las razones de `Prepare`, `Select` a 320 y 900 y `Compute` fueron 2,112, 1,982, 2,008 y 2,052 en directo. En binario fueron 1,949, 2,422, 2,032 y 1,946. El segundo tamaño duplica tanto los grupos visitados como los nombres ganadores. En el binario la selección a 320 px mostró el mayor cociente conjunto, con valores semejantes en ambos órdenes, 2,347 y 2,406. Usa el mismo recorrido de grupos, con la mitad de bloques desactivados por medios y 500 o 1 000 plazas finales. Los dos tamaños y la variabilidad entre ejecuciones limitan las conclusiones de escalabilidad. Las medidas carecen de umbrales absolutos de aceptación.

El RSS mediano en directo permaneció cerca de 59 000 KiB incluso tras soltar las versiones. En binario, al soltar B bajó de 22 970 a 15 046 KiB y para A se mantuvo en 19 844 KiB. La prueba de liberación corresponde a la sonda de generaciones. Las pausas reflejan la memoria residente del proceso y el historial de reservas al alternar los tamaños.

#### Operaciones de medios

[La medición conservada](scripts/media_measure.py) comprobó la salida y los tamaños de cada serie. Cada intento descartó un par de calentamiento y conservó cuatro pares AB, BA, AB, BA. Las entradas y las comprobaciones se hicieron fuera del intervalo. Las conjunciones y listas llevan 10 000 y 20 000 términos. Las pruebas de perfil usan las longitudes 0 y 65 536 dentro del límite y 65 537 y 16 777 217 fuera. En prefijo el relleno tras el NUL tiene 0 y 4 194 304 bytes. Para las consultas repetidas se dividieron los ns de cada lote por el número de llamadas.

| Modo | Intento | Operación | A en ns | B en ns | B / A |
|---|---:|---|---:|---:|---:|
| `run` | 1 | Compilar conjunción | 1 338 713 922,000 · 1 380 738 926,000 · 1 406 875 663,750 | 2 701 238 330,250 · 2 760 334 318,500 · 2 829 707 025,000 | 1,999 |
| `run` | 1 | Evaluar conjunción | 15 592 306,688 · 17 065 670,500 · 18 048 810,062 | 28 817 639,000 · 29 424 807,375 · 29 968 770,312 | 1,724 |
| `run` | 1 | Compilar lista | 878 314 291,000 · 905 030 026,500 · 970 376 029,250 | 1 791 822 659,250 · 1 825 367 528,000 · 1 844 020 044,750 | 2,017 |
| `run` | 1 | Evaluar lista | 19 509 872,125 · 20 691 996,625 · 21 594 011,125 | 34 856 290,688 · 35 899 238,500 · 36 987 908,625 | 1,735 |
| `run` | 1 | Perfil dentro | 415,486 · 434,496 · 453,999 | 160 935 388,500 · 161 601 173,250 · 163 930 296,000 | 371 928,156 |
| `run` | 1 | Perfil fuera | 451,201 · 478,699 · 505,786 | 476,652 · 509,858 · 541,950 | 1,065 |
| `run` | 1 | Compilar prefijo | 100 159,228 · 105 795,696 · 110 447,037 | 105 982,055 · 109 520,645 · 113 632,198 | 1,035 |
| `run` | 2 | Compilar conjunción | 1 173 078 602,750 · 1 197 276 508,500 · 1 218 050 763,000 | 2 472 764 354,250 · 2 534 358 807,000 · 2 584 420 254,500 | 2,117 |
| `run` | 2 | Evaluar conjunción | 13 477 076,750 · 14 099 392,750 · 14 455 435,438 | 24 902 496,938 · 27 141 680,250 · 29 195 414,688 | 1,925 |
| `run` | 2 | Compilar lista | 978 110 479,750 · 992 929 377,000 · 1 068 579 907,750 | 2 047 191 132,000 · 2 258 765 132,000 · 2 445 089 064,250 | 2,275 |
| `run` | 2 | Evaluar lista | 21 437 591,312 · 22 060 201,875 · 22 994 410,938 | 41 523 768,188 · 42 478 114,750 · 45 046 450,438 | 1,926 |
| `run` | 2 | Perfil dentro | 451,509 · 494,308 · 527,572 | 174 097 941,125 · 180 670 691,500 · 187 664 408,250 | 365 502,401 |
| `run` | 2 | Perfil fuera | 512,784 · 578,330 · 614,740 | 469,581 · 509,193 · 557,326 | 0,880 |
| `run` | 2 | Compilar prefijo | 93 517,076 · 102 551,008 · 111 009,660 | 110 519,069 · 116 148,235 · 118 612,512 | 1,133 |
| `build` | 1 | Compilar conjunción | 4 257 291,250 · 4 504 700,500 · 5 012 139,750 | 8 754 983,500 · 8 844 843,500 · 8 960 283,750 | 1,963 |
| `build` | 1 | Evaluar conjunción | 20 958,855 · 21 881,582 · 22 831,967 | 44 403,402 · 46 190,605 · 55 663,924 | 2,111 |
| `build` | 1 | Compilar lista | 3 745 260,250 · 3 934 806,500 · 4 849 076,750 | 8 640 960,250 · 8 998 624,500 · 9 316 204,750 | 2,287 |
| `build` | 1 | Evaluar lista | 48 903,326 · 50 676,660 · 53 099,816 | 103 095,785 · 111 842,352 · 137 128,145 | 2,207 |
| `build` | 1 | Perfil dentro | 1,203 · 1,251 · 1,443 | 597 099,244 · 628 943,029 · 663 168,216 | 502 573,649 |
| `build` | 1 | Perfil fuera | 1,223 · 1,285 · 1,358 | 1,170 · 1,230 · 1,287 | 0,958 |
| `build` | 1 | Compilar prefijo | 368,177 · 382,914 · 391,779 | 317,987 · 335,032 · 360,763 | 0,875 |
| `build` | 2 | Compilar conjunción | 4 175 610,750 · 4 438 923,500 · 4 640 377,750 | 8 279 537,000 · 8 678 609,000 · 9 273 354,000 | 1,955 |
| `build` | 2 | Evaluar conjunción | 22 171,854 · 24 182,312 · 26 411,395 | 46 360,311 · 50 801,180 · 53 490,516 | 2,101 |
| `build` | 2 | Compilar lista | 4 055 056,000 · 4 271 347,000 · 4 372 844,000 | 7 661 725,000 · 9 082 673,500 · 10 399 904,500 | 2,126 |
| `build` | 2 | Evaluar lista | 46 306,633 · 47 702,473 · 52 505,285 | 102 807,082 · 106 156,328 · 112 952,736 | 2,225 |
| `build` | 2 | Perfil dentro | 1,187 · 1,388 · 1,673 | 576 636,328 · 598 511,756 · 619 251,859 | 431 180,981 |
| `build` | 2 | Perfil fuera | 1,148 · 1,156 · 1,249 | 1,143 · 1,171 · 1,202 | 1,012 |
| `build` | 2 | Compilar prefijo | 320,257 · 329,831 · 371,877 | 321,031 · 333,224 · 346,853 | 1,010 |

Los tiempos de pared por intento, con arranque, fueron 40,489 y 40,167 s en directo y 1,304 y 1,254 s en binario. En ambos modos se repitió la primera medición porque el signo de la diferencia dependía del orden en el perfil fuera de límite y en el prefijo. El segundo intento directo conservó esa variación en el perfil fuera del límite. Este comprueba primero la longitud y ambas entradas superan 65 536. El prefijo encuentra el primer NUL antes del relleno. En las dos cargas los cocientes están entre 0,875 y 1,133, con muestras tanto por encima como por debajo de uno. El perfil dentro del límite compara la entrada vacía con otra que se recorre en su totalidad. En compilación y evaluación de listas y conjunciones al duplicar el número de términos, las razones de las medianas estuvieron entre 1,724 y 2,287.

### Incidencias de Nexo y alternativas

En la revisión fijada se mantienen las [limitaciones del plan](docs/etapas/12-cascada-plan.md#carencias-de-nexo) y las de las etapas anteriores.

- [#54](https://github.com/Hackerprod/Nexo/issues/54) documenta la ausencia de `Map.Reserve`, observada por el orquestador y reproducida por C. Con `var index = map.New<I64, I64>()`, `edit index.Reserve(20000)` da `NX-E1402`. La variante `map.WithCapacity<I64, I64>(20000)` da `NX-E0101`. El tamaño de `seen` en `Prepare` y el de `result.index` al terminar `Select` se pueden anticipar, pero la API pública del mapa exige crecimiento incremental. La prueba externa del orquestador sobre `variable.Prepare` de `M` con 20 000 nombres distintos observó 13 llamadas a `Rebuild`, incluido el inicio, y 21 834 reenlaces. Esas cifras corresponden a esa prueba. El índice de cascada usa `Key` con hash precalculado para evitar recorrer de nuevo el texto largo al reconstruirlo, según [#12](https://github.com/Hackerprod/Nexo/issues/12). Se probaron una clave de 1 MiB, las reconstrucciones y una colisión forzada entre 128 nombres distintos.
- Por [#5](https://github.com/Hackerprod/Nexo/issues/5), [#10](https://github.com/Hackerprod/Nexo/issues/10), [#19](https://github.com/Hackerprod/Nexo/issues/19) y [#20](https://github.com/Hackerprod/Nexo/issues/20), se reemplaza el ganador en la misma posición y se recorre directamente la lista de resultados. El índice transitorio se descarta entero porque `Set` puede conservar la primera clave. El índice definitivo se crea con los ganadores compactos.
- [#13](https://github.com/Hackerprod/Nexo/issues/13), [#29](https://github.com/Hackerprod/Nexo/issues/29), [#30](https://github.com/Hackerprod/Nexo/issues/30) y [#31](https://github.com/Hackerprod/Nexo/issues/31) afectan a la conservación de reservas con cortes, sustituciones y anexiones. `Detach` usa `Concat` con cadena vacía para independizar los campos manuales de los ganadores. Por [#44](https://github.com/Hackerprod/Nexo/issues/44) y [#53](https://github.com/Hackerprod/Nexo/issues/53) se observaron generaciones y capacidades fuera del código del paquete. El tamaño lógico tras un descarte no demuestra cuánta memoria se libera.
- [#3](https://github.com/Hackerprod/Nexo/issues/3), [#6](https://github.com/Hackerprod/Nexo/issues/6) y [#11](https://github.com/Hackerprod/Nexo/issues/11) motivan la comprobación de la pila y el transporte exacto de flotantes y presupuestos. Para [#47](https://github.com/Hackerprod/Nexo/issues/47) se usó `match` para proyectar valores opcionales.
- Se siguieron las alternativas de [#21](https://github.com/Hackerprod/Nexo/issues/21), [#22](https://github.com/Hackerprod/Nexo/issues/22), [#26](https://github.com/Hackerprod/Nexo/issues/26), [#32](https://github.com/Hackerprod/Nexo/issues/32) y [#52](https://github.com/Hackerprod/Nexo/issues/52). Se validaron los nombres de las pruebas libres, se indicó el archivo raíz al pasar argumentos y se comprobaron los bytes del transporte hexadecimal antes de que `ReadLine` pudiera normalizar terminadores y marcas iniciales.
- Por [#45](https://github.com/Hackerprod/Nexo/issues/45) y [#46](https://github.com/Hackerprod/Nexo/issues/46), se comprobaron ruta, escritura y huella del bloqueo por separado. La ayuda global y la guía de la revisión fijada permitieron contrastar las opciones de la CLI ante [#51](https://github.com/Hackerprod/Nexo/issues/51).
- [#55](https://github.com/Hackerprod/Nexo/issues/55) se abrió mientras se cerraba la etapa. En esta versión `String.IsBoundary` es privado. C reprodujo `NX-E1402` al comprobar `"á".IsBoundary(1)`. [TokenAt](declaration.n) valida el intervalo y usa `Peek` y `Continuation` de [textual.n](textual.n). El [lector de bloques](declaration/block.n) retrocede sobre bytes de continuación cuando limita un corte. Cascada conserva las posiciones del bloque y el comparador comprueba los límites con los bytes de la fuente. En una aplicación externa C verificó 18 posiciones en total. Recorrió desde −1 hasta un byte después del final en `A😀ñ` y en `A` seguido de NUL y `ñ`. También consultó el índice cero en la cadena vacía. Se aceptaron 0, 1, 5, 7 en el primer texto, 0, 1, 2, 4 en el segundo y 0 en la cadena vacía, en ambos modos. [El orquestador](https://github.com/Hackerprod/Nexo/issues/55#issuecomment-8143849255) comprobó además la combinación de emoji y NUL y que `SliceBytes(i,i).IsOk()` da `NX-E0412` bajo `no_alloc`.
- [#56](https://github.com/Hackerprod/Nexo/issues/56) identifica la falta de una operación que cambie la clave y el valor sin alterar el orden de inserción. C repitió la prueba del orquestador con dos `Shared<I64>` iguales de generaciones distintas. Tras insertar 7, 8 y de nuevo 7 con otro respaldo, `Len` dio 2 y ambas consultas de 7 devolvieron 5. `TryEdit` sobre el primer respaldo y el segundo dio `false` y `true` antes de `Clear`, y `true` y `true` después. Coincidieron el intérprete, el binario y el C emitido con ASan y UBSan. El caso no usa `Remove`. La reconstrucción de `result.index` en [Select](cascade.n) recorre todos los ganadores una vez más para publicar solo sus claves. Poder reservar el mapa reduciría reconstrucciones por crecimiento y seguiría haciendo falta reemplazar las claves.
