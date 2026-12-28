# Condiciones de las mediciones

Las cifras del [banco principal](README.md) proceden de `100e811`. El [ensayo de QR](qr/README.md) se midió de nuevo sobre el paquete aprobado en `3fa3beb`. El trabajo se hizo el 28 de diciembre de 2026 en el mismo entorno, con cinco CPU lógicas en núcleos distintos y una cuota compartida de 400.000 μs por cada período de 100.000 μs. Cada programa usa un solo hilo.

El banco principal comenzó con `python -B benchmarks/ejecutar.py "$OUT/banco"` y continuó para los pendientes con `python -B benchmarks/confirmar.py "$OUT/banco" --reanudar --cpu 1 2 3 0`. La campaña de entonces coincidió parcialmente con el QR anterior en núcleos diferentes. Su cronología íntegra está en `Nexo.Math/benchmarks/condiciones.md` del commit `100e811`.

Para la nueva campaña se usó `taskset -c 1,2,3 python -B benchmarks/qr/comparar.py "$OUT/qr" --cpu 3 1 2`. Los núcleos se fijaron antes de comenzar. Se reservaron las CPU 1 y 2 para posibles confirmaciones en serie. La medición, el perfil instrumentado y los controles de mayor duración se ejecutaron uno después de otro. No se ejecutó otro cronometraje del proyecto en paralelo.

| Banco | Campaña | CPU | Intervalo UTC | Casos | Aceptados | Cortos | Dispersos | Carga de 1 min | Steal | Períodos limitados |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Principal | [inicial](resultados/resumen.json) | 1 | 04:11:44–04:29:13 | 20 | 5 | 1 | 31 | 1,09–3,05 | 5,13 % | 2 |
| Principal | [confirmación](resultados/confirmación/resumen.json) | 2 | 04:29:13–05:09:48 | 15 | 9 | 0 | 16 | 2,00–3,07 | 4,04 % | 2 |
| Principal | [ampliación](resultados/ampliación/resumen.json) | 3 | 05:09:48–05:35:44 | 6 | 3 | 0 | 6 | 1,04–2,06 | 4,54 % | 0 |
| Principal | [confirmación-larga](resultados/confirmación-larga/resumen.json) | 0 | 05:35:52–05:46:23 | 3 | 3 | 0 | 0 | 0,96–1,00 | 6,14 % | 0 |
| QR | [inicial](qr/resultados/resumen.json) | 3 | 07:27:10–07:34:15 | 3 | 3 | 0 | 0 | 0,85–1,03 | 8,17 % | 0 |

Cada enlace lleva al registro de intentos de la fila. Para reconstruir la tabla, ejecuta `python -B benchmarks/carga.py` desde `Nexo.Math/`. El [comprobador](carga.py) rechaza intervalos simultáneos del banco y de QR sobre la misma CPU.

- **Casos y aceptados** cuentan casos distintos en esa campaña. **Cortos** y **dispersos** cuentan intentos completos de 15 rondas. Un intento corto tiene alguna muestra inferior a 100 ms. Un intento disperso cumple la duración mínima pero supera el límite de MAD relativa del 5 % en algún programa. Un segundo exceso obliga a cambiar de campaña. Se conservan todos los intentos.
- **Carga** es el intervalo de valores del primer campo de `getloadavg` al comienzo y al final de cada intento. **Steal** indica el porcentaje de ticks sustraídos a la CPU virtual según `/proc/stat`. Se excluyen `guest` y `guest_nice` del total para evitar contar dos veces los invitados.
- **Períodos limitados** suma los incrementos de `nr_throttled` en el grupo de control durante los intentos. La cuota es compartida. Los contadores reflejan carga de fondo y por sí solos no permiten atribuir el ruido de una muestra concreta a una causa determinada.

## Condiciones anteriores del banco principal

Durante la campaña inicial, la confirmación y parte de la ampliación coincidieron tareas del QR de `100e811`, incluidas comprobaciones de copia y un perfil, en otras CPU. Para completar la ampliación se suspendió el coordinador del QR anterior de 05:29:00 a 05:47:34 UTC. Ningún hijo cronometrado se suspendió. La confirmación larga del banco principal se realizó sin ensayos auxiliares simultáneos. El [estudio de copias](qr/copias/README.md) conserva sus propias condiciones. Estos antecedentes no forman parte de la nueva medición de QR.

## Diagnósticos cortos

La orden `python -B benchmarks/carga.py` devuelve también `diagnósticos_cortos`. Agrupa los siete tiempos posteriores a los calentamientos por caso, programa y variante. Para cada grupo divide la mediana de las desviaciones absolutas de los tiempos por operación por su mediana. La MAD relativa superó el 5 % en 27 de 84 grupos del [banco principal](resultados/diagnóstico/muestras.csv) y en 3 de 9 grupos de [QR](qr/resultados/diagnóstico/muestras.csv). Estos turnos auxiliares se conservan por separado. Las 900 muestras del banco y las 135 de QR corresponden exclusivamente a series de 15 rondas.

## Cronología del QR corregido

El lanzador de QR comenzó a las 07:26:06 UTC, con compilación y validaciones. La tabla delimita las series medidas. El lanzador terminó los controles cortos y la auditoría a las 07:34:26 UTC. El [perfil con gprof](qr/perfil/control.json) empleó la CPU 3 de 07:34:32 a 07:34:59 UTC. Las [15 rondas aisladas](qr/variantes/condiciones.json) de las tres variantes se hicieron de 07:35:00 a 07:43:05 UTC en la CPU 1. Se conservaron los contadores al comienzo y al final de cada tamaño del ensayo de variantes.
