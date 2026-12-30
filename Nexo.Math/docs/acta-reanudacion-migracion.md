# Nexo.Math 0.1.0 · control de trabajo y continuación

## Alcance del acta de C

Este corte aplica el [apéndice de A](propuesta-reanudacion-migracion.md) tras el [PASS de diseño de B](validacion-propuesta-reanudacion-migracion.md), revisión `e3afe2e54de481ab964a2168534f1dd75c620187`. Se mantiene la misma distribución de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` en b87b8031 y 07ac8865. El control de signo en 4badaa41, los contratos, oráculos, cargas con cero repeticiones, comparadores y pruebas de memoria se conservan por sus [huellas](../pruebas/resultados/migracion/inventario.json).

**Estado inicial de la continuación.** Cero casos seleccionados de 36. Los siete primeros agotaron la CPU 3 por dos excesos de dispersión. El octavo caso, MM de orden 128 y salida preparada, falló en crecimiento en esa CPU. Las 846 filas y los 29 eventos de la [interrupción](interrupcion-migracion.md) conservan sus bytes y el inicio sin fin. El plan original, SHA-256 `f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa`, sigue fijando las entradas, ejecutables, límites y orden. La mediana observada en Y, 1,2274039579938505, permanece por debajo del mínimo 1,35. No se acepta ninguna observación de ese intento en X o Y.

[El acta](../pruebas/resultados/reanudacion/acta/acta.json) deja constancia de la identidad de cada archivo, las revisiones, el trabajo y la siguiente clave. Su huella SHA-256 es `412f43337cced25c62f1a9e9b4255b06a6d566b4adc3e2270d631a6b42dc2b58`. El paso requiere revisión favorable de este diagnóstico y autorización de una ventana exclusiva. La biblioteca y sus consumidores originales siguen intactos. Una sustitución del producto sigue requiriendo cerrar y publicar la comparación y recibir confirmación del coordinador.

## MM de 128 con salida preparada

En [Products](../benchmarks/nexo/main.n#L171) la operación 6 alterna por paridad dos pares de vistas. La [ruta contigua de Gemm](../dense.n#L259) comprueba el paso de columna de B. Con alfa 1 y beta 0, [RowsProduct](../dense.n#L240) inicializa cada fila y acumula los términos en orden creciente de k. [Matrix](../benchmarks/nexo/main.n#L83) visita todos los elementos y suma el resultado. El reloj se cierra en `Report`.

La [sonda](../pruebas/reanudacion/trabajo_mm.py) localiza las expresiones correspondientes en los dos C originales y extrae del desensamblado las tres funciones que contienen la ruta, incluidas `RowsProduct` integrada en `Gemm` y `Matrix` integrada en `Products`. La tabla da direcciones hexadecimales del archivo ejecutable de [X](../pruebas/resultados/reanudacion/acta/MM128/X/flujo.txt) y de [Y](../pruebas/resultados/reanudacion/acta/MM128/Y/flujo.txt). El orden es de ejecución, con saltos hacia atrás.

| Paso | X | Y |
|---|---|---|
| Lectura inicial, paridad, comparación con 6 | d930, d9a9, d9d1 | df77, dfda, e002 |
| Llamada a `Gemm`, comprobación de paso 1 | dfb9, 7a73 | e768, 8253 |
| Bucle contiguo, `mulpd`, `addpd`, escritura | 7dd6, 7dda, 7dde | 85b6, 85ba, 85be |
| Carga, suma del elemento y de la matriz | e0b5, e253, e300 | e9dc, e96f, e99b |
| Retorno al bucle, llamada a `Report`, segunda lectura | ddf5, de1d, 7f56 | e427, e455, 8846 |

Las direcciones acreditan la presencia de la ruta y los límites del reloj. Los [contadores enteros](../pruebas/reanudacion/mm128.c) se añaden solo en copias, con [parches de X](../pruebas/resultados/reanudacion/acta/MM128/X/cambios.patch) y [de Y](../pruebas/resultados/reanudacion/acta/MM128/Y/cambios.patch). Verifican la alternancia, las dimensiones y los parámetros. Cuentan por banco las llamadas a `Gemm` y a `RowsProduct`, las escrituras tras la multiplicación y suma en ambas ramas interiores, los índices leídos en orden y las acumulaciones completas. Los contadores volátiles pueden cambiar la vectorización. El recuento es de operaciones escalares del cálculo, sin inferir el número de instrucciones emitidas.

Los [recuentos, las sumas y las huellas](../pruebas/resultados/reanudacion/acta/MM128/trabajo.json) concuerdan en los dos compiladores. Por hijo y en cada carga, las llamadas a `Gemm`, las llamadas a `RowsProduct` y las acumulaciones de matrices completas coinciden con el número de productos. La rama lenta tiene cero actualizaciones. Cada banco aporta exactamente la mitad de los totales.

| Productos | Por banco | Actualizaciones | Componentes leídas | Control en los dos originales y las dos sondas |
|---:|---:|---:|---:|---:|
| 176 | 88 | 369.098.752 | 2.883.584 | `13894567573799829504` |
| 352 | 176 | 738.197.504 | 5.767.168 | `13899071173427200000` |

**Dictamen técnico de C favorable a continuar en el caso siguiente, pendiente de revisión y reserva.** En las cuatro combinaciones de carga y compilador se ejecutó el trabajo esperado de `n × 128³` actualizaciones y `n × 128²` lecturas de la salida. Las carpetas de [X](../pruebas/resultados/reanudacion/acta/MM128/X) y [Y](../pruebas/resultados/reanudacion/acta/MM128/Y) conservan las órdenes y los dos flujos completos de los originales y sus copias instrumentadas. El control de trabajo deja en pie el fallo de crecimiento y obliga a pasar MM128 con reuso a la siguiente CPU prevista.

La columna de tiempo en las salidas de control se archiva íntegra y queda fuera de cualquier serie. En el intento interrumpido los tres cocientes entre consumos de CPU del hijo entero de Y fueron 1,2203, 1,8568 y 1,3104. Estos tiempos de `wait4` incluyen preparación y salida. La falta del evento final impide conocer cuánto tiempo sustrajo el hipervisor en ese intento. No hay base para atribuirle una causa exclusiva ni para corregir `Ticks`.

## Reproducir antes de medir

Trabajar desde `Nexo.Math/`, con Python 3.12 y el [entorno del banco](banco-migracion.md). El directorio `ORIGINAL` es el externo de aquel banco, con sus tres extracciones, catálogos, ejecutables, C emitido, intermediarios, entradas y el registro interrumpido. Si se parte de otra copia hay que recuperar los artefactos con las huellas exactas. En cada invocación, `MATH_CLI_BASE`, `MATH_CLI_INTERMEDIO` y `MATH_CLI_DESTINO` deben indicar las rutas absolutas de las tres CLI. En `MATH_REF_BASE`, `MATH_REF_INTERMEDIO` y `MATH_REF_DESTINO` se indican los árboles de Nexo correspondientes.

La primera orden del nuevo controlador reconstruye el historial sin lanzar hijos. Además del [lector original](../pruebas/interrupcion.py) se exige que al reproducir el rechazo se hayan consumido todas las filas y eventos, incluso al encontrar la excepción. La preparación se escribe una sola vez en una carpeta nueva externa y separada de `ORIGINAL`.

```sh
set -eu
RUTA=pruebas/reanudacion/reanudar.py
SALIDA=$(mktemp -d)/continuacion
sha256sum -c pruebas/resultados/interrupcion-migracion/corte-banco.sha256
PYTHONPATH=pruebas python -B -c 'import interrupcion; print(interrupcion.verificar())'
python -B "$RUTA" "$SALIDA" origen
python -B "$RUTA" "$SALIDA" preparar --original "$ORIGINAL"
sha256sum "$SALIDA/acta/acta.json"
```

La preparación recompila únicamente las copias instrumentadas de C. El lector contrasta las órdenes, los recuentos, las sumas, las salidas originales y los SHA. Cada repetición de la preparación produce su propia acta con sus fechas y salidas. Para revisar la publicada sin regenerar artefactos ni medir, usar otra copia externa.

```sh
LECTURA=$(mktemp -d)
cp -R pruebas/resultados/reanudacion/acta "$LECTURA/"
python -B "$RUTA" "$LECTURA" comprobar --acta 412f43337cced25c62f1a9e9b4255b06a6d566b4adc3e2270d631a6b42dc2b58
```

## Qué se autoriza con cada ventana

[El controlador nuevo](../pruebas/reanudacion/reanudar.py) vuelve a verificar el historial y los artefactos antes de adquirir la CPU prevista. Llama a la medición, calibración, reglas de crecimiento y estadísticas del [banco congelado](../pruebas/migracion/cronometro.py). Se requieren las cinco CPU disponibles al iniciar la serie. Se aplica afinidad de un solo núcleo a cada proceso y un hilo en cada biblioteca.

La siguiente clave es C, serie `compilador`, etapa 0, CPU 3, `MM-128x128x128-nueva`, intento 1, objetivo 190 ms y cero excesos previos. Los casos 9 a 36 se tratan en ese orden. Luego solo se intentan los pendientes en CPU 2, 1, 4 y 0, incluidos los ocho pendientes anteriores. Los factores para las cinco etapas son 1, 3,5, 7, 14 y 28. Se conserva el primer intento válido incluso si el resultado es desfavorable.

- Los dos calentamientos, piloto común y crecimiento X antes de Y siguen las [reglas originales](propuesta-reanudacion-migracion.md#secuencia-coste-y-pausas). Cada intento exige 12 bloques completos alternos XYYX e YXXY. Un mínimo inferior a 100 ms exige una recalibración íntegra. El primer exceso de MAD relativa del 5 % exige investigar y repetir hacia el mayor de 320 ms por el factor y 1,25 veces el objetivo. Un segundo exceso agota esa etapa. Nunca se permiten más de cinco intentos en un caso y etapa.
- El [registro](../pruebas/reanudacion/registro_tramo.py) conserva los dos flujos de bytes en base64 antes de convertir las cifras, junto con las órdenes y el estado. Una salida mal formada deja las medidas desconocidas en blanco y el diagnóstico conserva el error. También se guardan el CSV y los eventos de inicio y fin o error. Las sumas se verifican por bits en cada hijo. Se sincronizan los archivos y sus directorios. Cada intento queda enlazado al anterior por SHA-256. El directorio solo admite un escritor. Un intento nuevo sin cierre, una identidad ajena, una pérdida de datos o un fallo de ejecución bloquean la cadena.
- Solo al reproducir exactamente la excepción de crecimiento con sus tres pares íntegros puede estudiarse otra contingencia. Se cierra la ventana inmediatamente, sin completar Y si falló X y sin rescatar parte del intento. Antes de continuar se requiere un nuevo control de trabajo de esa unidad, cargas, datos y ejecutables, su revisión y un acta adicional. Se reutiliza un diagnóstico anterior únicamente si todas las huellas y la carga coinciden.
- [Las transiciones](../pruebas/reanudacion/secuencia.py) se basan en los contadores nuevos. Tras sellar cada intento completo, dos consecutivos con al menos 20 % de tiempo sustraído en la CPU activa, o un solo aumento de `nr_throttled`, activan una pausa documentada de 60 s. Se reinicia solo la cuenta de presión. La siguiente activación en esa ventana cierra la reserva. Dos cierres consecutivos por presión exigen informar del estado inconcluso y esperar condiciones más estables. Se conservan selecciones válidas y rechazos. No se cambia la CPU por el valor del cociente, la dispersión o la presión.
- El cálculo de tiempo sustraído usa los incrementos de los primeros ocho contadores de cada CPU. Con retroceso o denominador nulo se registra una limitación y no se estima la fracción. Se registran cola, cuota, presión si está expuesta y espera del controlador. Se publican además tiempos de CPU del proceso entero por operación, por lado y bloque, su mediana y MAD, los cocientes de crecimiento, faltas de página y cambios de contexto. No se usan para sustituir las cifras de `Ticks`.

Solo con el acta aprobada, la reserva en vigor y su huella en `ACTA`, iniciar un tramo. `ULTIMO` es el SHA del último cierre publicado o, exclusivamente en la primera ventana, el propio `ACTA`. Puede indicarse un límite de reserva con `--hasta` en formato ISO 8601 y zona horaria. Se respeta al terminar el intento completo. El programa cierra y audita cada etapa antes de otro núcleo.

```sh
python -B "$RUTA" "$SALIDA" medir --original "$ORIGINAL" --acta "$ACTA" --último "$ULTIMO"
```

El [lector de la cadena](../pruebas/reanudacion/cadena.py) vuelve a ejecutar las reglas sobre los datos guardados, sin lanzar hijos. Usar en `CIERRE` el SHA de `tramos/NNNN/cierre.json` publicado. El código de salida 2 señala que quedan casos pendientes o inconclusos y el 1 indica fallo. La verificación de una etapa no cierra la comparación.

```sh
python -B "$RUTA" "$SALIDA" auditar --acta "$ACTA" --último "$CIERRE"
python -B "$RUTA" "$SALIDA" matriz --acta "$ACTA" --último "$CIERRE"
```

## Obligaciones independientes

La [matriz inicial de 36 casos](../pruebas/resultados/reanudacion/acta/obligaciones.json) fija una principal de C y una revisión independiente de D por caso. La decisión de inclusión, la CPU y el plan de D se dejan pendientes hasta completar las principales. Por encargo previo del coordinador, D hará la confirmación de todo efecto usado para decidir, incluidas mejoras, perjuicios y exclusiones de retraso. Su serie válida de 24 bloques y 48 pares en otra CPU, con las mismas identidades, cubre ambas obligaciones y cuenta una sola vez. Los resultados exclusivamente descriptivos se revisan con 12 bloques y 24 pares. Si se decide antes del dictamen de D, C debe confirmar por separado los efectos pertinentes.

Al cerrar los 36 casos, C registrará en un archivo JSON externo `DECISIONES` la huella del cierre en `cierre` y un objeto `casos` con las 36 claves en el orden inicial. Cada entrada tendrá `uso`, `confirmar` y `motivo`. Solo el uso `descriptivo` admite `false`. Los usos `mejora`, `perjuicio`, `ausencia de retraso` e `investigación decisiva` exigen `true`. El motivo debe justificar la inclusión o exclusión. Antes de medir se publicarán esta decisión, la matriz y los [grupos de D](../pruebas/reanudacion/obligaciones.py) con sus órdenes y huellas.

```sh
python -B "$RUTA" "$SALIDA" planes --acta "$ACTA" --último "$CIERRE" --decisiones "$DECISIONES"
```

Cada grupo de confirmación empieza después de su CPU principal en el ciclo 3, 2, 1, 4 y 0, excluyéndola en las cuatro etapas. Se aplican los cuatro primeros factores. Agotar las cuatro etapas deja la confirmación inconclusa. El grupo de revisiones descriptivas usa el ciclo completo. Una obligación fallida, inconclusa o pendiente impide el cierre.

Los intervalos por caso usan los estadísticos tercero y décimo de 12 bloques, séptimo y decimoctavo de 24. Sus coberturas binomiales nominales son 96,14 % y 97,73 % bajo independencia, continuidad y mediana común. Se conservarán los dos órdenes, mitades, empates, dependencia cronológica y todos los reintentos, sin garantía simultánea para el conjunto. Para descartar un retraso del 5 % se exige extremo superior menor que 1,05 en C, D y las confirmaciones aplicables. Una diferencia menor que se reproduzca también requiere explicación y corrección. Quedan pendientes las mediciones y el análisis de deriva, cocientes superiores a dos, aumentos de memoria, degradaciones y diferencias entre revisiones.

## Controles previos

[Las pruebas del controlador](../pruebas/reanudacion/comprobaciones.py) verificaron [41 rechazos sintéticos](../pruebas/resultados/reanudacion/acta/controles.json) por su motivo, incluidos el consumo completo tras fallo de X o Y, dos errores al convertir la salida y las 20 combinaciones de CPU principal y etapa de confirmación prohibidas. Se usaron archivos reales y procesos simulados para comprobar la escritura y relectura de una serie válida. Con un entero mal formado y con UTF-8 inválido se conservaron los dos flujos, el error, el estado y la fila con las medidas desconocidas en blanco.

Se reprodujeron tres paradas entre intentos sin perder la recalibración, el contador de dispersión ni la primera selección válida. Se comprobó el límite de cinco intentos, la pausa de 60 s con reloj simulado, las dos causas de presión y el bloqueo por cierres sucesivos. Una matriz sintética comprobó la cobertura sin duplicados y la división entre revisiones y confirmaciones. Su reparto ficticio no anticipa el de D.

El [control D6](../pruebas/resultados/reanudacion/destinos.json) verificó 17 lanzadores en una copia, la reproducción externa y el rechazo del bloqueo obsoleto. [Cinco controles adicionales](../pruebas/resultados/reanudacion/guardas.json) del lanzador de continuación rechazaron rutas internas relativas y absolutas, el directorio padre, un enlace al árbol y un enlace dentro del destino. Se compararon rutas, huellas y fechas de modificación del árbol antes y después de cada rechazo.

Durante la preparación se corrigieron tres controles. Las muestras cortas simuladas ahora duran 70 ms incluso tras recalibrar. La prueba de conversión usa archivos en disco porque un flujo en memoria fallaba durante la sincronización y no llegaba al entero inválido. El primer destino elegido para D6 estaba dentro del repositorio de la copia y se rechazó. Se usó después un directorio externo. Los controles se ejecutaron de nuevo sin abrir una serie de tiempos.

En el entorno de C no está disponible la herramienta `perf`. Se conserva el valor expuesto de `perf_event_paranoid` y se dejan sin dato las instrucciones retiradas y los tiempos activo y habilitado. Esta limitación impide usar esos contadores opcionales como diagnóstico complementario.
